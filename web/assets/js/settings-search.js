(function(){
"use strict";
window.LocalCastSettingsSearch={init:function({activateTab,activateWorkspacePanel}){
 function refreshSettingsSearch(){
  const input=document.getElementById("settings-search"),root=document.getElementById("settings-search-results");
  if(!input||!root)return;
  const query=input.value.trim();
  root.replaceChildren();
  root.hidden=!query;
  input.setAttribute("aria-expanded",String(Boolean(query)));
  if(!query)return;
  const normalise=value=>String(value||"").normalize("NFKC").toLocaleLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim();
  const terms=normalise(query).split(/\s+/).filter(Boolean);
  if(!terms.length){root.hidden=true;input.setAttribute("aria-expanded","false");return}
  const score=value=>{
   const haystack=normalise(value);
   if(!haystack)return 0;
   let points=0;
   for(const term of terms){if(!haystack.includes(term))return 0;points+=haystack===term?12:haystack.startsWith(term)?8:haystack.includes(" "+term)?6:3}
   return points;
  };
  const getLabel=control=>{
   const labels=Array.from(control.labels||[]).map(label=>label.textContent||"");
   const wrapping=control.closest("label");if(wrapping)labels.push(wrapping.textContent||"");
   const explicit=control.id?Array.from(document.querySelectorAll("label[for]")).filter(label=>label.htmlFor===control.id).map(label=>label.textContent||""):[];
   labels.push(...explicit);
   const labelledBy=(control.getAttribute("aria-labelledby")||"").split(/\s+/).filter(Boolean).map(id=>document.getElementById(id)?.textContent||"");
   labels.push(...labelledBy,control.getAttribute("aria-label")||"",control.getAttribute("title")||"",control.getAttribute("placeholder")||"");
   return labels.join(" ")||control.textContent||control.name||control.id||control.tagName;
  };
  const visiblePanelText=(node,root=node)=>{
   if(node.nodeType===Node.TEXT_NODE)return node.nodeValue||"";
   if(node.nodeType!==Node.ELEMENT_NODE)return "";
   if(node!==root&&(node.hidden||node.classList.contains("hidden")||node.getAttribute("aria-hidden")==="true"))return "";
   return Array.from(node.childNodes).map(child=>visiblePanelText(child,root)).join(" ");
  };
  const results=[];
  const panels=Array.from(document.querySelectorAll("[data-workspace-panel]"));
  panels.forEach(panel=>{
   const tab=panel.dataset.tabSection||"overview";
   const nav=document.querySelector('[data-workspace-panel-link="'+CSS.escape(panel.id)+'"]');
   const title=(nav?.textContent||panel.querySelector(":scope > h2")?.textContent||panel.id).trim();
   const group=nav?.closest(".system-nav-group");
   const groupTitle=group?.querySelector("span")?.textContent||"";
   const panelText=[title,groupTitle,visiblePanelText(panel)].join(" ");
   const panelScore=score(panelText);
   const controls=Array.from(panel.querySelectorAll("input,select,textarea,button,[role=button]"));
   controls.forEach(control=>{
    let ancestor=control,unavailable=false;
    while(ancestor&&ancestor!==panel){if(ancestor.hidden||ancestor.classList.contains("hidden")||ancestor.getAttribute("aria-hidden")==="true"){unavailable=true;break}ancestor=ancestor.parentElement}
    if(control.type==="hidden"||control.disabled||unavailable)return;
    const label=getLabel(control);
    const detail=(control.getAttribute("aria-describedby")||"").split(/\s+/).map(id=>document.getElementById(id)?.textContent||"").join(" ");
    const ownText=[label,detail,control.name,control.id,control.value,control.getAttribute("data-description")].join(" ");
    const ownScore=score(ownText);
    if(ownScore)results.push({kind:"control",panel,tab,control,title,label:String(label).replace(/\s+/g," ").trim(),score:ownScore+score(title)*.2});
   });
   if(panelScore)results.push({kind:"panel",panel,tab,control:null,title,label:title+" — "+groupTitle,score:panelScore});
  });
  results.sort((a,b)=>b.score-a.score||a.title.localeCompare(b.title));
  const unique=[];
  const seen=new Set();
  for(const item of results){
   const key=item.kind==="control"?(item.control.id||item.label+"|"+item.title):"panel|"+item.panel.id;
   if(seen.has(key))continue;seen.add(key);unique.push(item);
   if(unique.length>=25)break;
  }
  const openResult=item=>{
   activateTab(item.tab);
   if(item.panel.id)activateWorkspacePanel(item.panel.id);
   root.hidden=true;input.setAttribute("aria-expanded","false");
   window.requestAnimationFrame(()=>{
    const target=item.control||item.panel;
    target.scrollIntoView({behavior:"smooth",block:"center"});
    if(item.control&&typeof item.control.focus==="function")item.control.focus({preventScroll:true});
    else{
     const heading=item.panel.querySelector(":scope > h2")||item.panel;
     if(!heading.hasAttribute("tabindex"))heading.setAttribute("tabindex","-1");
     if(typeof heading.focus==="function")heading.focus({preventScroll:true});
    }
   });
  };
  unique.forEach((item,index)=>{
   const button=document.createElement("button");
   button.type="button";button.className="settings-search-result";button.setAttribute("role","option");button.id="settings-search-result-"+index;
   const name=document.createElement("strong");name.textContent=item.label;
   const context=document.createElement("small");context.textContent=item.title;
   button.append(name,context);button.addEventListener("click",()=>openResult(item));
   button.addEventListener("keydown",event=>{
    const options=Array.from(root.querySelectorAll('[role="option"]'));
    if(event.key==="ArrowDown"){event.preventDefault();options[Math.min(index+1,options.length-1)]?.focus()}
    else if(event.key==="ArrowUp"){event.preventDefault();if(index===0)input.focus();else options[index-1]?.focus()}
    else if(event.key==="Escape"){event.preventDefault();input.value="";refreshSettingsSearch();input.focus()}
    else if(event.key==="Enter"){event.preventDefault();openResult(item)}
   });
   root.appendChild(button);
  });
  if(!unique.length){const empty=document.createElement("p");empty.className="muted";empty.setAttribute("role","status");empty.textContent="No matching settings or controls found.";root.appendChild(empty)}
 }
 document.getElementById("settings-search").addEventListener("input",refreshSettingsSearch);
 document.getElementById("settings-search").addEventListener("focus",refreshSettingsSearch);
 document.getElementById("settings-search").setAttribute("aria-controls","settings-search-results");
 document.getElementById("settings-search").setAttribute("aria-autocomplete","list");
 document.getElementById("settings-search").addEventListener("keydown",event=>{
  if(event.key==="Escape"){document.getElementById("settings-search").value="";refreshSettingsSearch()}
  else if(event.key==="ArrowDown"){const first=document.getElementById("settings-search-results").querySelector("button");if(first){first.focus();event.preventDefault()}}
 });
 document.addEventListener("click",event=>{
  if(!event.target.closest(".header-search")){document.getElementById("settings-search-results").hidden=true;document.getElementById("settings-search").setAttribute("aria-expanded","false")}
 });
}};
})();
