(function(){
"use strict";
window.LocalCastSettingsSearch={init:function({activateTab,activateWorkspacePanel}){
 const input=document.getElementById("settings-search"),root=document.getElementById("settings-search-results"),status=document.getElementById("settings-search-status");
 if(!input||!root)return;
 let activeIndex=-1,items=[];
 const close=({clear=false,restoreFocus=false}={})=>{
  root.hidden=true;input.setAttribute("aria-expanded","false");input.removeAttribute("aria-activedescendant");activeIndex=-1;if(status)status.textContent="";
  if(clear)input.value="";
  if(restoreFocus)input.focus();
 };
 const setActive=index=>{
  const options=Array.from(root.querySelectorAll('[role="option"]:not([aria-disabled="true"])'));
  if(!options.length){activeIndex=-1;input.removeAttribute("aria-activedescendant");return}
  activeIndex=Math.max(0,Math.min(index,options.length-1));
  options.forEach((option,i)=>option.setAttribute("aria-selected",String(i===activeIndex)));
  input.setAttribute("aria-activedescendant",options[activeIndex].id);
  options[activeIndex].scrollIntoView({block:"nearest"});
 };
 const refreshSettingsSearch=()=>{
  const query=input.value.trim();root.replaceChildren();items=[];activeIndex=-1;input.removeAttribute("aria-activedescendant");if(status)status.textContent="";
  root.hidden=!query;input.setAttribute("aria-expanded",String(Boolean(query)));
  if(!query)return;
  const normalise=value=>String(value||"").normalize("NFKC").toLocaleLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim();
  const terms=normalise(query).split(/\s+/).filter(Boolean);
  if(!terms.length){close();return}
  const score=value=>{
   const haystack=normalise(value);if(!haystack)return 0;let points=0;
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
  const visiblePanelText=(node,rootNode=node)=>{
   if(node.nodeType===Node.TEXT_NODE)return node.nodeValue||"";
   if(node.nodeType!==Node.ELEMENT_NODE)return "";
   if(node!==rootNode&&(node.hidden||node.classList.contains("hidden")||node.getAttribute("aria-hidden")==="true"||(node.dataset?.configAdvanced==="true"&&document.documentElement.dataset.configurationMode!=="advanced")))return "";
   return Array.from(node.childNodes).map(child=>visiblePanelText(child,rootNode)).join(" ");
  };
  const results=[];
  Array.from(document.querySelectorAll("[data-workspace-panel]")).forEach(panel=>{
   // Workspace panels are intentionally hidden until selected. Search must index
   // every workspace, while still excluding controls hidden inside a panel.
   // Inactive workspace panels are intentionally hidden; include them so global search spans every workspace.
   const tab=panel.dataset.tabSection||"dashboard";
   const nav=document.querySelector('[data-workspace-panel-link="'+CSS.escape(panel.id)+'"]');
   const title=(nav?.textContent||panel.querySelector(":scope > h2")?.textContent||panel.id).trim();
   const group=nav?.closest(".system-nav-group"),groupTitle=group?.querySelector("span")?.textContent||"";
   const panelTerms=panel.dataset.searchTerms||panel.dataset.description||panel.dataset.help||"";
   const panelScore=score([title,groupTitle,panelTerms,visiblePanelText(panel)].join(" "));
   panel.querySelectorAll("input,select,textarea,button,[role=button]").forEach(control=>{
    let ancestor=control,unavailable=false;
    while(ancestor){
     const advancedHidden=ancestor.dataset?.configAdvanced==="true"&&document.documentElement.dataset.configurationMode!=="advanced";
     if(ancestor!==panel&&((ancestor.hidden&&!advancedHidden)||ancestor.classList.contains("hidden")||ancestor.getAttribute("aria-hidden")==="true"||(ancestor.tagName==="FIELDSET"&&ancestor.disabled))){unavailable=true;break}
     if(ancestor===panel)break;ancestor=ancestor.parentElement
    }
    if(control.type==="hidden"||control.disabled||unavailable)return;
    const label=getLabel(control),described=(control.getAttribute("aria-describedby")||"").split(/\s+/).map(id=>document.getElementById(id)?.textContent||"").join(" ");
    const detail=[described,control.getAttribute("aria-description"),control.getAttribute("data-description"),control.getAttribute("data-help"),control.getAttribute("data-search-terms")].filter(Boolean).join(" ");
    // Search metadata and labels only: never index live field values, which may contain credentials, tokens or private configuration.
    const ownScore=score([label,detail,control.name,control.id].join(" "));
    if(ownScore)results.push({kind:"control",panel,tab,control,title,label:String(label).replace(/\s+/g," ").trim(),owner:groupTitle,advancedOnly:panel.dataset.configAdvanced==="true"||Boolean(control.closest('[data-config-advanced="true"]')),score:ownScore+score(title)*.2});
   });
   if(panelScore)results.push({kind:"panel",panel,tab,control:null,title,label:title+" — "+groupTitle,owner:groupTitle,advancedOnly:panel.dataset.configAdvanced==="true",score:panelScore});
  });
  results.sort((a,b)=>b.score-a.score||a.title.localeCompare(b.title));
  const seen=new Set();let totalMatches=0;
  for(const item of results){
   const key=item.kind==="control"?item.control:item.panel;
   if(seen.has(key))continue;seen.add(key);totalMatches++;if(items.length<25)items.push(item);
  }
  const openResult=item=>{
   const navigated=item.panel.id?activateWorkspacePanel(item.panel.id):activateTab(item.tab);
   if(navigated===false)return;
   if(item.panel?.dataset.configAdvanced==="true"||item.control?.closest('[data-config-advanced="true"]'))document.dispatchEvent(new CustomEvent("localcast:reveal-advanced-settings"));
   close();
   window.requestAnimationFrame(()=>{
    if(item.control){let disclosure=item.control.closest("details");while(disclosure){disclosure.open=true;disclosure=disclosure.parentElement?.closest("details")||null}}
    const target=item.control||item.panel;target.scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"center"});
    if(item.control&&typeof item.control.focus==="function")item.control.focus({preventScroll:true});
    else{const heading=item.panel.querySelector(":scope > h2")||item.panel;if(!heading.hasAttribute("tabindex"))heading.setAttribute("tabindex","-1");if(typeof heading.focus==="function")heading.focus({preventScroll:true})}
   });
  };
  items.forEach((item,index)=>{
   const option=document.createElement("div");option.className="settings-search-result";option.setAttribute("role","option");option.setAttribute("aria-selected","false");option.id="settings-search-result-"+index;
   const name=document.createElement("strong");name.textContent=item.label;
   const context=document.createElement("small");context.textContent=[item.owner,item.title].filter(Boolean).join(" · ");
   if(item.advancedOnly){const mode=document.createElement("span");mode.className="settings-search-result-mode";mode.textContent="Advanced view · selecting switches mode";option.append(name,mode,context)}else option.append(name,context);option.addEventListener("pointerdown",event=>event.preventDefault());option.addEventListener("click",()=>openResult(item));root.appendChild(option);
  });
  if(!items.length){const empty=document.createElement("div");empty.className="settings-search-empty";empty.setAttribute("role","option");empty.setAttribute("aria-disabled","true");empty.textContent="No matching settings or controls found.";root.appendChild(empty)}
  if(status)status.textContent=totalMatches===0?"No matching settings or controls found.":(totalMatches>items.length?"Showing the first "+items.length+" of "+totalMatches+" matching settings or controls.":totalMatches+" matching "+(totalMatches===1?"setting or control":"settings or controls")+" found.")+" Use the Up and Down arrow keys to review results, or Home and End to jump to the first or last result.";
 };
 input.addEventListener("input",refreshSettingsSearch);
 input.addEventListener("focus",refreshSettingsSearch);
 input.addEventListener("keydown",event=>{
  if(event.key==="Escape"){if(!root.hidden||input.value){event.preventDefault();close({clear:true})}}
  else if(event.key==="ArrowDown"&&!root.hidden){event.preventDefault();setActive(activeIndex+1)}
  else if(event.key==="ArrowUp"&&!root.hidden){event.preventDefault();setActive(activeIndex<0?items.length-1:activeIndex-1)}
  else if((event.key==="Home"||event.key==="End")&&!root.hidden&&items.length){event.preventDefault();setActive(event.key==="Home"?0:items.length-1)}
  else if(event.key==="Enter"&&!root.hidden&&activeIndex>=0&&items[activeIndex]){event.preventDefault();openResult(items[activeIndex])}
  else if(event.key==="Tab")close();
 });
 input.setAttribute("aria-controls","settings-search-results");input.setAttribute("aria-autocomplete","list");input.setAttribute("aria-describedby","settings-search-shortcut-hint");
 document.addEventListener("keydown",event=>{
  if(event.defaultPrevented||event.isComposing||event.altKey||event.ctrlKey||event.metaKey)return;
  if(event.key!=="/"||event.shiftKey)return;
  const target=event.target;
  if(target instanceof HTMLElement&&(target.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)||target.getAttribute("role")==="textbox"))return;
  event.preventDefault();input.focus();input.select();
 });
 document.addEventListener("click",event=>{if(!event.target.closest(".header-search"))close()});
}}})();
