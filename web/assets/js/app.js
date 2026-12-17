
let accessToken="";let lanAccess=false;const hasDashboardSession=()=>Boolean(accessToken)||lanAccess;let configurationOverview=null;let lastAnalyticsReport=null;let runtimePoll=null;let gpuTelemetryPoll=null;let lastCapabilityStatus="";let modelResults=[];let modelFiles=[];let selectedModelDetails=null;let lastCompletedDownload="";
const $=id=>document.getElementById(id);
async function api(path,options={}){
 const {timeoutMs=15000,...requestOptions}=options;const controller=new AbortController();const timeout=window.setTimeout(()=>controller.abort(),timeoutMs);
 try{
  const response=await fetch(path,{...requestOptions,signal:controller.signal,headers:{...(accessToken?{"Authorization":"Bearer "+accessToken}:{}),"Content-Type":"application/json",...(options.headers||{})}});
  let data={};try{data=await response.json()}catch{if(!response.ok)throw new Error("Server returned HTTP "+response.status+" without a readable error response.");throw new Error("Server returned an invalid response. Check the backend container logs.")}
  if(!response.ok)throw new Error(data.error||("HTTP "+response.status+" "+response.statusText));
  return data;
 }catch(error){
  if(error.name==="AbortError")throw new Error("The backend did not respond within "+Math.round(timeoutMs/1000)+" seconds. Check: sudo docker compose logs --tail=100 backend");
  if(error instanceof TypeError)throw new Error("Cannot reach the dashboard backend. Check that the backend container is healthy and port 8000 is reachable.");
  throw error;
 }finally{window.clearTimeout(timeout)}
}

function activateWorkspacePanel(id){
 const target=document.getElementById(id);
 if(!target||!target.hasAttribute("data-workspace-panel"))return;
 const tab=target.dataset.tabSection;
 document.querySelectorAll('[data-tab-section="'+tab+'"][data-workspace-panel]').forEach(panel=>{panel.hidden=panel!==target});
 document.querySelectorAll("[data-workspace-panel-link]").forEach(button=>{
  const selected=button.dataset.workspacePanelLink===target.id;
  button.classList.toggle("active",selected);
  button.setAttribute("aria-current",selected?"page":"false");
 });
 if(tab==="system"){
  const intro=document.getElementById("system-page-intro");
  const eyebrow=intro&&intro.querySelector(".system-eyebrow");
  const heading=intro&&intro.querySelector("h2");
  const description=intro&&intro.querySelector("p");
  const link=document.querySelector('[data-workspace-panel-link="'+target.id+'"]');
  const group=link&&link.closest(".system-nav-group");
  const category=group&&group.querySelector("span");
  const title=link?link.textContent.trim():(target.querySelector(":scope > h2")?.textContent.trim()||"System");
  const detail=target.querySelector(":scope > p.muted");
  if(eyebrow)eyebrow.textContent="SYSTEM / "+(category?category.textContent.trim():"WORKSPACE");
  if(heading)heading.textContent=title;
  if(description)description.textContent=detail?detail.textContent.trim():"Manage this LocalCast AI workspace.";
 }
 sessionStorage.setItem("nr5-active-workspace-panel-"+tab,target.id);
}
function activateTab(name){
 const allowed=["dashboard","overview","personality","streamerbot","models","memory","system"];
 const active=allowed.includes(name)?name:"overview";
 document.querySelectorAll("[data-tab-section]").forEach(section=>{section.hidden=section.dataset.tabSection!==active});
 const dashboard=document.getElementById("dashboard");
 if(dashboard)dashboard.classList.toggle("system-nav-active",active==="system");
 document.querySelectorAll("[data-tab-button]").forEach(button=>{
  const selected=button.dataset.tabButton===active;
  button.classList.toggle("active",selected);
  button.setAttribute("aria-selected",String(selected));
  button.tabIndex=selected?0:-1;
 });
 const defaults={dashboard:"live-dashboard",overview:"setup-wizard",personality:"personality-controls",streamerbot:"streamerbot-event-settings",models:"model-download-url",memory:"viewer-profile-editor",system:"system-configuration-overview"};
 const saved=sessionStorage.getItem("nr5-active-workspace-panel-"+active);
 const savedPanel=saved?document.getElementById(saved):null;
 const restored=savedPanel&&savedPanel.hasAttribute("data-workspace-panel")&&savedPanel.dataset.tabSection===active?saved:defaults[active];
 activateWorkspacePanel(restored);
 sessionStorage.setItem("nr5-active-tab",active);
}
document.querySelectorAll("[data-workspace-panel-link]").forEach(button=>{
 button.addEventListener("click",()=>{
  const id=button.dataset.workspacePanelLink;
  const panel=document.getElementById(id);
  if(!panel)return;
  activateTab(panel.dataset.tabSection);
  activateWorkspacePanel(id);
  window.scrollTo({top:0,behavior:"smooth"});
 });
});
window.LocalCastSettingsSearch.init({activateTab,activateWorkspacePanel});

function status(id,connected){window.LocalCastUI.setStatus(id,connected?"Connected":"Unavailable",connected?"ok":"bad")}
function announceStatus(id,message){const node=$(id);if(!node)return;if(["model-download-status","hardware-gpu-telemetry-status","dashboard-gpu-status","llama-status"].includes(id)){node.textContent=message;return}window.LocalCastUI.announce(node,message)}
function announceStatusNode(node,message){window.LocalCastUI.announce(node,message)}
function renderLlamaStatus(llama){
 const state=llama.state|| (llama.connected?"ready":"unavailable");
 const labels={ready:"Fully loaded · Ready for inference",loading:"Loading model weights…",starting:"Starting llama.cpp…",checking:"Waiting for llama.cpp health check…",degraded:"Server responding · Model not confirmed",unavailable:"Unavailable"};
 announceStatus("llama-status",labels[state]||"Unavailable");const node=$("llama-status");node.className="status "+(state==="ready"?"ok":(["loading","starting","checking"].includes(state)?"loading":"bad"));
 const lines=[];if(llama.models&&llama.models.length)lines.push("Loaded model: "+llama.models.join(", "));
 if(llama.detail)lines.push(llama.detail);
 if(state==="loading")lines.push("The model is not ready yet. This panel will update automatically; no manual refresh is needed.");
 $("models").textContent=lines.join("\n")||"Waiting for model status…";
}
async function refresh(){try{const data=await api("/api/v1/health");renderLlamaStatus(data.llama);status("sb-status",data.streamerbot.connected);$("sb-target").textContent=data.streamerbot.target;await refreshRuntime()}catch(e){$("notice").textContent=e.message}}
function renderModelDownload(download){if(!download)return;const total=download.total||0;const done=download.downloaded||0;const active=download.status==="downloading"||download.status==="cancelling";$("model-progress").value=total?Math.min(100,done/total*100):0;announceStatus("model-download-status",download.status==="downloading"?`Downloading ${download.path} · ${(done/1048576).toFixed(1)} MiB / ${total?(total/1048576).toFixed(1)+" MiB":"unknown"}`:download.status==="cancelling"?`Cancelling ${download.path}… Waiting for the partial file to close safely.`:download.status==="completed"?`Completed: ${download.result}\nThe GGUF is ready below. Select it under Downloaded models and click Set as active model.`:download.status==="failed"?download.error:download.status==="cancelled"?"Download cancelled; a valid partial file is retained for resume.":download.status);$("model-cancel").disabled=download.status!=="downloading";$("model-download").disabled=active||!selectedModelDetails||selectedModelDetails.access!=="public"||!modelFiles.length;const downloadHelp=active?"A download is already in progress. Wait for it to finish or cancel it before starting another.":!selectedModelDetails?"Inspect a public repository and select a GGUF file to enable downloading.":selectedModelDetails.access!=="public"?"This repository is not public. The dashboard downloader only downloads public GGUF repositories.":!modelFiles.length?"Choose a GGUF file from this public repository before downloading.":"A GGUF file is selected from a public repository. You can start the download.";$("model-download-help").textContent=downloadHelp;$("hf-direct-download").disabled=active;if(download.status==="completed"&&download.result&&download.result!==lastCompletedDownload){lastCompletedDownload=download.result;refreshModelFiles()}}
let streamerBotEventCatalog={};
const EVENT_CATEGORY_VISIBILITY_KEY="nr5-event-category-visibility-v1";
/* Compact, native disclosure controls for the Streamer.bot tab. */
function getHiddenEventCategories(){try{const value=JSON.parse(localStorage.getItem(EVENT_CATEGORY_VISIBILITY_KEY)||"[]");return new Set(Array.isArray(value)?value.filter(item=>typeof item==="string"):[])}catch(e){return new Set()}}
function renderEventCategoryVisibility(){
 const root=$("event-category-visibility");if(!root)return;root.innerHTML="";
 const categories=Object.keys(streamerBotEventCatalog||{}).sort((a,b)=>a.localeCompare(b));
 if(!categories.length){announceStatus("event-category-visibility-status","No categories discovered yet. Connect Streamer.bot and refresh capabilities.");return}
 const hidden=getHiddenEventCategories();
 categories.forEach(function(category){
  const label=document.createElement("label");label.className="card";label.style.cssText="display:flex;align-items:center;gap:10px;margin:0;padding:12px";
  const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.style.cssText="width:auto;margin:0";checkbox.checked=!hidden.has(category);
  const name=document.createElement("span");name.textContent=category+" — "+(checkbox.checked?"Shown":"Hidden");
  checkbox.addEventListener("change",function(){const next=getHiddenEventCategories();if(checkbox.checked)next.delete(category);else next.add(category);try{localStorage.setItem(EVENT_CATEGORY_VISIBILITY_KEY,JSON.stringify(Array.from(next)))}catch(e){}name.textContent=category+" — "+(checkbox.checked?"Shown":"Hidden");renderEventSubscriptions();});
  label.append(checkbox,name);root.appendChild(label);
 });
 announceStatus("event-category-visibility-status",categories.length+" categories discovered. Checked categories are shown in the event subscription selector.");
}

function renderEventSubscriptions(){
 const root=$("event-subscription-list");if(!root)return;
 const status=$("event-subscription-status");status.setAttribute("role","status");status.setAttribute("aria-live","polite");root.innerHTML="";
 let saved={},responseSaved={},guidanceSaved={};
 try{saved=JSON.parse($("stream-events-json").value||"{}")}catch(e){saved={}}
 try{responseSaved=JSON.parse($("event-response-events-json").value||"{}")}catch(e){responseSaved={}}
 try{guidanceSaved=JSON.parse($("event-reaction-guidance-json").value||"{}")}catch(e){guidanceSaved={}}
 const getReactionGuidance=(source,name)=>{const sourceKey=Object.keys(guidanceSaved).find(key=>key.toLowerCase()===source.toLowerCase());const events=sourceKey&&guidanceSaved[sourceKey]&&typeof guidanceSaved[sourceKey]==="object"?guidanceSaved[sourceKey]:{};const eventKey=Object.keys(events).find(key=>key.toLowerCase()===name.toLowerCase());return eventKey&&typeof events[eventKey]==="string"?events[eventKey]:null};
 const setReactionGuidance=(source,name,value)=>{let next={};try{next=JSON.parse($("event-reaction-guidance-json").value||"{}")}catch(e){next={}};const sourceKey=Object.keys(next).find(key=>key.toLowerCase()===source.toLowerCase())||source;const events=next[sourceKey]&&typeof next[sourceKey]==="object"?next[sourceKey]:{};const eventKey=Object.keys(events).find(key=>key.toLowerCase()===name.toLowerCase())||name;events[eventKey]=value;if(Object.keys(events).length)next[sourceKey]=events;else delete next[sourceKey];$("event-reaction-guidance-json").value=JSON.stringify(next)};
 const selected={},responding={};
 Object.keys(saved).forEach(function(k){selected[k.toLowerCase()]=new Set(Array.isArray(saved[k])?saved[k]:[])});
 Object.keys(responseSaved).forEach(function(k){responding[k.toLowerCase()]=new Set(Array.isArray(responseSaved[k])?responseSaved[k]:[])});
 const hiddenCategories=getHiddenEventCategories();const categories=Object.entries(streamerBotEventCatalog||{}).filter(function(entry){return Array.isArray(entry[1])&&!hiddenCategories.has(entry[0])}).sort(function(a,b){return a[0].localeCompare(b[0])});
 if(!categories.length){announceStatusNode(status,"No event catalog available yet. Connect Streamer.bot and use Refresh capabilities.");return}
 const toolbar=document.createElement("div");toolbar.className="event-catalog-toolbar";toolbar.setAttribute("role","search");toolbar.setAttribute("aria-label","Search and filter Streamer.bot events");
 const searchLabel=document.createElement("label");searchLabel.className="event-catalog-search";searchLabel.textContent="Search events or sources";
 const searchInput=document.createElement("input");searchInput.type="search";searchInput.id="event-catalog-search";searchInput.placeholder="Search event or source name";searchInput.setAttribute("aria-label","Search event names and source names");searchLabel.appendChild(searchInput);
 const sourceLabel=document.createElement("label");sourceLabel.textContent="Source";
 const sourceSelect=document.createElement("select");sourceSelect.id="event-catalog-source";sourceSelect.setAttribute("aria-label","Filter by event source");
 const allSources=document.createElement("option");allSources.value="";allSources.textContent="All sources";sourceSelect.appendChild(allSources);
 categories.forEach(function(entry){const option=document.createElement("option");option.value=entry[0];option.textContent=entry[0];sourceSelect.appendChild(option)});sourceLabel.appendChild(sourceSelect);
 const enabledLabel=document.createElement("label");enabledLabel.className="event-catalog-enabled";const enabledOnly=document.createElement("input");enabledOnly.type="checkbox";enabledOnly.id="event-catalog-enabled-only";enabledOnly.setAttribute("aria-label","Show only events currently enabled under On");const enabledText=document.createElement("span");enabledText.textContent="Enabled only";enabledLabel.append(enabledOnly,enabledText);
 toolbar.append(searchLabel,sourceLabel,enabledLabel);root.appendChild(toolbar);
 const applyFilters=function(){
  const query=searchInput.value.trim().toLowerCase(),sourceFilter=sourceSelect.value,onlyEnabled=enabledOnly.checked;
  let visibleSources=0,visibleEvents=0;
  root.querySelectorAll(".event-source-card").forEach(function(card){
   const sourceMatches=!sourceFilter||card.dataset.source===sourceFilter;let sourceVisibleEvents=0;
   card.querySelectorAll(".event-item").forEach(function(item){
    const listen=item.querySelector('input[data-control="subscription"]');
    const matches=sourceMatches&&(!query||item.dataset.eventSearch.includes(query)||card.dataset.source.toLowerCase().includes(query))&&(!onlyEnabled||(listen&&listen.checked));
    item.hidden=!matches;if(matches){sourceVisibleEvents++;visibleEvents++}
   });
   card.hidden=!sourceMatches||sourceVisibleEvents===0;if(!card.hidden)visibleSources++;
  });
  announceStatusNode(status,visibleEvents+" matching event(s) across "+visibleSources+" source(s). Search and filters affect only this view; they do not change saved subscriptions.");
 };
 searchInput.addEventListener("input",applyFilters);sourceSelect.addEventListener("change",applyFilters);enabledOnly.addEventListener("change",applyFilters);
 const updateSourceSubscriptions=async function(source,enabled){
  const controls=Array.from(root.querySelectorAll('input[data-control="subscription"]')).filter(function(input){return input.dataset.source===source});
  const changes=controls.filter(function(input){return input.checked!==enabled});
  if(!changes.length){announceStatusNode(status,"All "+controls.length+" events from "+source+" are already "+(enabled?"listened to.":"not being listened to."));return}
  if(!await window.LocalCastUI.confirmAction("This will "+(enabled?"enable listening for ":"stop listening for ")+changes.length+" event(s) from "+source+". Existing React choices and reaction guidance will not be changed. Continue?"))return;
  changes.forEach(function(input){input.checked=enabled;input.dispatchEvent(new Event("change",{bubbles:true}))});
  announceStatusNode(status,(enabled?"Enabled listening for ":"Stopped listening for ")+changes.length+" event(s) from "+source+". React preferences were left unchanged.");applyFilters();
 };
 let total=0;
 categories.forEach(function(entry){
  const source=entry[0],events=entry[1].map(function(item){return typeof item==="string"?item:(item&&typeof item.name==="string"?item.name:null)}).filter(Boolean).sort(function(a,b){return a.localeCompare(b)});
  const card=document.createElement("article");card.className="card event-source-card";card.style.margin="0";card.dataset.source=source;
  const heading=document.createElement("div");heading.className="event-source-heading";const title=document.createElement("h3");title.textContent=source;const count=document.createElement("small");count.className="muted";count.textContent=events.length+" events";const sourceActions=document.createElement("div");sourceActions.className="event-source-actions";const listenAll=document.createElement("button");listenAll.type="button";listenAll.className="secondary";listenAll.textContent="Listen to all";listenAll.setAttribute("aria-label","Enable listening for all "+source+" events");listenAll.onclick=()=>updateSourceSubscriptions(source,true);const listenNone=document.createElement("button");listenNone.type="button";listenNone.className="secondary";listenNone.textContent="Stop all";listenNone.setAttribute("aria-label","Disable listening for all "+source+" events");listenNone.onclick=()=>updateSourceSubscriptions(source,false);sourceActions.append(listenAll,listenNone);heading.append(title,count,sourceActions);card.appendChild(heading);total+=events.length;
  const controls=document.createElement("div");controls.className="event-control-head";
  const subscribeHeading=document.createElement("span");subscribeHeading.textContent="On";subscribeHeading.title="Listen for and subscribe to this event.";
  const responseHeading=document.createElement("span");responseHeading.textContent="React";responseHeading.title="Allow an AI response after this event is received. Requires On.";
  const eventHeading=document.createElement("span");eventHeading.textContent="Event";
  controls.append(subscribeHeading,responseHeading,eventHeading);card.appendChild(controls);
  events.forEach(function(name){
   const eventItem=document.createElement("div");eventItem.className="event-item";eventItem.dataset.eventSearch=(source+" "+name).toLowerCase();const label=document.createElement("label");label.className="event-option";
   const row=document.createElement("span");row.style.cssText="display:contents";
   const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.title="Subscribe to "+source+" / "+name;checkbox.style.cssText="width:auto;margin:4px 0 0";checkbox.dataset.control="subscription";checkbox.dataset.source=source;checkbox.dataset.eventName=name;
   checkbox.checked=selected[source.toLowerCase()]?selected[source.toLowerCase()].has(name):false;checkbox.setAttribute("aria-label","Listen for "+name+" from "+source);
   const responseCheckbox=document.createElement("input");responseCheckbox.type="checkbox";responseCheckbox.title="Allow the bot to react to "+source+" / "+name+" after the event is enabled under On";responseCheckbox.style.cssText="width:auto;margin:4px 0 0";responseCheckbox.dataset.control="response";responseCheckbox.dataset.source=source;responseCheckbox.dataset.eventName=name;
   responseCheckbox.checked=responding[source.toLowerCase()]?responding[source.toLowerCase()].has(name):false;responseCheckbox.setAttribute("aria-label","Allow an AI reaction to "+name+" from "+source+"; requires listening to be enabled");
   const textWrap=document.createElement("span");const title=document.createElement("strong");title.className="event-name";title.textContent=name;
   const description=document.createElement("small");description.className="event-description";description.textContent=window.LocalCastEventGuidance.describeStreamerBotEvent(name);
   const dependencyHelp=document.createElement("small");dependencyHelp.className="event-dependency-help";dependencyHelp.textContent="Turn on Listen to enable React for this event.";dependencyHelp.hidden=checkbox.checked;
   const reactionTooltip=window.LocalCastEventGuidance.describeEventReaction(source,name);title.title=reactionTooltip;description.title=reactionTooltip;
   checkbox.title="Subscribe to "+source+" / "+name+". "+window.LocalCastEventGuidance.describeStreamerBotEvent(name);
   responseCheckbox.title="Allow the bot to react to "+source+" / "+name+". "+reactionTooltip;
   textWrap.append(title,description,dependencyHelp);row.append(checkbox,responseCheckbox,textWrap);label.appendChild(row);eventItem.appendChild(label);
   const reactionConfig=document.createElement("div");reactionConfig.className="event-reaction-config";reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked);responseCheckbox.disabled=!checkbox.checked;
   const guidanceLabel=document.createElement("label");guidanceLabel.textContent="How should the bot react to this event?";
   const suggestedGuidance=window.LocalCastEventGuidance.describeEventReaction(source,name);
   const savedGuidance=getReactionGuidance(source,name);
   const guidance=document.createElement("textarea");guidance.maxLength=500;guidance.rows=2;guidance.value=typeof savedGuidance==="string"?savedGuidance:suggestedGuidance;guidance.setAttribute("aria-label","Reaction instructions for "+source+" / "+name);
   const guidanceHelp=document.createElement("small");guidanceHelp.textContent="Suggested instructions are filled into this text box, not shown as placeholder text. Edit or remove the text to customise the event response; the local model still generates a fresh, unique message each time. Event facts and safety rules take priority.";
   guidance.addEventListener("input",function(){setReactionGuidance(source,name,guidance.value)});
   guidanceLabel.appendChild(guidance);reactionConfig.append(guidanceLabel,guidanceHelp);eventItem.appendChild(reactionConfig);card.appendChild(eventItem);
   responseCheckbox.addEventListener("change",function(){reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked)});
   checkbox.addEventListener("change",function(){
    responseCheckbox.disabled=!checkbox.checked;dependencyHelp.hidden=checkbox.checked;reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked);
    let next={};try{next=JSON.parse($("stream-events-json").value||"{}")}catch(e){next={}}
    const checked=Array.from(root.querySelectorAll('input[data-control="subscription"]')).filter(function(input){return input.dataset.source===source&&input.checked}).map(function(input){return input.dataset.eventName});
    Object.keys(next).forEach(function(key){if(key.toLowerCase()===source.toLowerCase())delete next[key]});if(checked.length)next[source]=checked;
    $("stream-events-json").value=JSON.stringify(next);applyFilters();
   });
   responseCheckbox.addEventListener("change",function(){
    let next={};try{next=JSON.parse($("event-response-events-json").value||"{}")}catch(e){next={}}
    const checked=Array.from(root.querySelectorAll('input[data-control="response"]')).filter(function(input){return input.dataset.source===source&&input.checked}).map(function(input){return input.dataset.eventName});
    Object.keys(next).forEach(function(key){if(key.toLowerCase()===source.toLowerCase())delete next[key]});if(checked.length)next[source]=checked;
    $("event-response-events-json").value=JSON.stringify(next);
   });
  });root.appendChild(card);
 });
 announceStatusNode(status,total+" events available across "+categories.length+" event sources. On subscribes to an event; React allows an AI response and is available only while On is enabled. Source-level bulk actions change On only; existing React choices and guidance are preserved. Save connection and runtime settings to apply changes.");applyFilters();
}
async function refreshNetworkAllowlist(){
 try{const result=await api("/api/v1/security/network-allowlist");$("network-allowlist").value=(result.networks||[]).join("\n");announceStatus("network-allowlist-status","Current client IP: "+result.client_ip+" · "+(result.networks.length?"Restricted by "+result.networks.length+" network(s).":"No app-level network restriction."))}
 catch(error){announceStatus("network-allowlist-status","Network allowlist unavailable: "+error.message)}
}
$("network-allowlist-refresh").onclick=refreshNetworkAllowlist;
$("network-allowlist-save").onclick=async()=>{
 const networks=$("network-allowlist").value.split("\n").map(item=>item.trim()).filter(Boolean);
 const confirmation=window.prompt("Type APPLY NETWORK ALLOWLIST to apply these "+networks.length+" network entries. Your current client IP must be included.");
 if(confirmation!=="APPLY NETWORK ALLOWLIST")return;
 try{const result=await api("/api/v1/security/network-allowlist",{method:"POST",body:JSON.stringify({networks,confirmation})});announceStatus("network-allowlist-status","Saved "+result.networks.length+" network entry(s); current client "+result.client_ip+" remains allowed.")}
 catch(error){announceStatus("network-allowlist-status","Network allowlist not saved: "+error.message)}
};
$("dashboard-token-rotate").onclick=async()=>{
 const confirmation=window.prompt("Type ROTATE DASHBOARD TOKEN to invalidate the current dashboard token.");
 if(confirmation!=="ROTATE DASHBOARD TOKEN")return;
 try{
  const result=await api("/api/v1/security/token/rotate",{method:"POST",body:JSON.stringify({confirmation})});
  accessToken=result.token;localStorage.setItem("nr5-token",accessToken);$("token").value=accessToken;$("dashboard-token-new").value=accessToken;
  announceStatus("dashboard-token-status","Token rotated. The previous token is invalid. Copy and store the new token securely.");
 }catch(error){announceStatus("dashboard-token-status","Token rotation failed: "+error.message)}
};
$("dashboard-token-copy").onclick=async()=>{
 try{await navigator.clipboard.writeText($("dashboard-token-new").value);announceStatus("dashboard-token-status","New token copied to clipboard.")}
 catch(error){announceStatus("dashboard-token-status","Clipboard unavailable; select and copy the token manually.")}
};
async function refreshUpdateStatus(){
 try{
  const result=await api("/api/v1/update/status");
  $("update-details").textContent="Version: "+result.version+"\nBranch: "+result.branch+"\nCommit: "+result.commit+"\nConfiguration schema: "+result.configuration_schema+"\nRelease check: "+result.release_check+"\n"+result.release_source_note+"\n\nLast verified backup: "+(result.last_backup?result.last_backup.filename+" · "+result.last_backup.file_count+" files":"none")+
   "\n\nUpdate method: "+result.update_method+"\nAutomatic deployment: "+result.automatic_deployment+"\n"+result.deployment_boundary+"\nRecovery if interrupted: "+result.recovery_method+"\n\nInstalled release notes:\n"+result.release_notes;
  $("update-details").textContent+="\nPending migrations: "+(result.migrations.pending.map(item=>item.title).join(", ")||"none")+" (target schema "+result.migrations.target_version+").";
  announceStatus("update-status","Installed build information loaded.");
 }catch(error){announceStatus("update-status","Update status unavailable: "+error.message)}
}
$("update-refresh").onclick=refreshUpdateStatus;
$("migration-apply").onclick=async()=>{
 const confirmation=window.prompt("Type APPLY DATA MIGRATIONS to create a safety checkpoint and apply pending additive data migrations.");
 if(confirmation!=="APPLY DATA MIGRATIONS")return;
 try{const result=await api("/api/v1/migrations/apply",{method:"POST",body:JSON.stringify({confirmation})});announceStatus("update-status","Applied "+result.applied.length+" migration(s). Safety checkpoint: "+(result.safety_checkpoint||"not required"));await refreshUpdateStatus()}
 catch(error){announceStatus("update-status","Migration was not applied: "+error.message)}
};
$("update-backup").onclick=async()=>{
 const confirmation=window.prompt("Type CREATE PRE-UPDATE BACKUP to create and verify a pre-update checkpoint.");
 if(confirmation!=="CREATE PRE-UPDATE BACKUP")return;
 try{const result=await api("/api/v1/update/prepare",{method:"POST",body:JSON.stringify({confirmation})});announceStatus("update-status","Verified pre-update backup created: "+result.checkpoint.filename);await refreshUpdateStatus();await refreshBackups()}
 catch(error){announceStatus("update-status","Pre-update backup failed: "+error.message)}
};
async function refreshAnalytics(){
 try{
  const period=Number($("analytics-period").value||14);const result=await api("/api/v1/analytics?days="+period);lastAnalyticsReport=result;$("analytics-enabled").checked=result.enabled===true;const t=result.totals;const root=$("analytics-totals");root.replaceChildren();
  const metrics=[
   ["Inference requests",t.inference_requests],["Generated responses",t.generated_responses],["Delivered messages",t.delivered_messages],["Suppressed messages",t.suppressed_messages],["Delivery failures",t.delivery_failures],["Inference failures",t.inference_failures],
   ["Tokens",t.token_count],["Prompt throughput",t.prompt_tokens_per_second===null?"Not reported":t.prompt_tokens_per_second+" tokens/s"],["Generation throughput",t.completion_tokens_per_second===null?"Not reported":t.completion_tokens_per_second+" tokens/s"],["Average latency",t.inference_ms_average+" ms"],["Maximum latency",t.inference_ms_max+" ms"],["System load average",t.load_average_1m_average===null?"Not reported":t.load_average_1m_average],["Container memory (max)",t.container_memory_percent_max===null?"Not reported":t.container_memory_percent_max+"%"],
   ["Chat messages received",t.chat_messages_received],["Chat messages sent",t.chat_messages_sent],["Suppressed outputs",t.suppressed_outputs],["Event reactions",t.event_reactions_sent],
   ["Proactive messages",t.proactive_messages_sent],["Actions executed",t.actions_executed],["Offline previews",t.offline_previews]
  ];
  metrics.forEach(([name,value])=>{const card=document.createElement("article");card.className="card";const title=document.createElement("strong");title.textContent=String(value);card.appendChild(title);const label=document.createElement("p");label.className="muted";label.textContent=name;card.appendChild(label);root.appendChild(card)});
  $("analytics-daily").textContent=(result.daily||[]).map(day=>day.date+" · "+day.generated_responses+" generated · "+day.delivered_messages+" delivered · "+day.suppressed_messages+" suppressed · "+day.delivery_failures+" delivery failures · "+day.inference_failures+" inference failures · "+(day.load_average_1m_reports?((day.load_average_1m_milli_total/day.load_average_1m_reports/1000).toFixed(2)+" load avg"):"load unavailable")+" · "+(day.container_memory_percent_reports?((day.container_memory_percent_milli_max/1000).toFixed(1)+"% max memory"):"memory utilisation unavailable")+" · "+(day.prompt_tokens+day.completion_tokens)+" tokens · "+(day.inference_requests?Math.round(day.inference_ms_total/day.inference_requests):0)+" ms avg · "+day.chat_messages_sent+" chat messages").join("\n")||"No usage data recorded yet.";
  announceStatus("analytics-status","Loaded "+result.period_days+"-day aggregate report · "+result.retention_days+"-day retention.");
 }catch(error){announceStatus("analytics-status","Analytics unavailable: "+error.message)}
}
$("analytics-refresh").onclick=refreshAnalytics;
$("analytics-period").onchange=refreshAnalytics;
$("analytics-export").onclick=()=>{
 if(!lastAnalyticsReport){announceStatus("analytics-status","Load analytics before exporting.");return}
 const columns=["date","inference_requests","inference_successes","inference_failures","generated_responses","delivered_messages","delivery_failures","suppressed_messages","resource_samples","load_average_1m_milli_total","load_average_1m_reports","load_average_1m_milli_max","container_memory_current_bytes_max","container_memory_percent_milli_total","container_memory_percent_reports","container_memory_percent_milli_max","prompt_tokens","completion_tokens","inference_ms_total","inference_ms_max","chat_messages_received","chat_messages_sent","suppressed_outputs","event_reactions_sent","proactive_messages_sent","actions_executed","offline_previews"];
 const rows=[columns,...(lastAnalyticsReport.daily||[]).map(day=>columns.map(key=>day[key]??0))];
 const csv=rows.map(row=>row.map(value=>'"'+String(value).replace(/"/g,'""')+'"').join(",")).join("\r\n");
 const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));const link=document.createElement("a");link.href=url;link.download="localcast-ai-usage-analytics-"+lastAnalyticsReport.period_days+"d.csv";document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);
 announceStatus("analytics-status","Privacy-safe aggregate CSV export created; no viewer or chat content is included.");
};
$("analytics-enabled").onchange=async()=>{
 try{await api("/api/v1/settings",{method:"POST",body:JSON.stringify({usage_analytics_enabled:$("analytics-enabled").checked})});announceStatus("analytics-status","Analytics preference saved. New metrics collection is "+($("analytics-enabled").checked?"enabled":"disabled")+". The running runtime reads the current setting.")}
 catch(error){announceStatus("analytics-status","Could not save analytics preference: "+error.message);await refreshAnalytics()}
};
$("analytics-delete").onclick=async()=>{
 const confirmation=window.prompt("Type DELETE ANALYTICS to permanently delete the stored aggregate history.");
 if(confirmation!=="DELETE ANALYTICS")return;
 try{await api("/api/v1/analytics",{method:"POST",body:JSON.stringify({action:"delete",confirmation})});announceStatus("analytics-status","Analytics history deleted.");await refreshAnalytics()}
 catch(error){announceStatus("analytics-status","Could not delete analytics history: "+error.message)}
};

function formatDiscoveredEntries(result,field,label){if(!result||result.status!=="ok")return label+" unavailable. "+(result?.error||"Connect to Streamer.bot and refresh capabilities.");const entries=Array.isArray(result[field])?result[field]:[];if(!entries.length)return "0 "+label.toLowerCase()+" discovered.";const heading=entries.length+" "+label.toLowerCase()+" discovered.";return heading+"\\n\\n"+entries.map((item,index)=>{const title=item.name||item.eventName||item.id||("Entry "+(index+1));return title+"\\n"+JSON.stringify(item,null,2)}).join("\\n\\n").slice(0,60000)}
async function refreshStreamerBotCapabilities(){
 try{
  let result=await api("/api/v1/streamerbot/capabilities");
  let polls=0;
  while(result.status==="refreshing"&&polls<40){
   polls++;
   announceStatus("capability-status","Refreshing… ("+polls+"/40)");
   await new Promise(resolve=>window.setTimeout(resolve,1500));
   result=await api("/api/v1/streamerbot/capabilities");
  }
  const caps=result.capabilities||{};
  announceStatus("capability-status",result.status==="refreshing"
   ?"Discovery is taking longer than expected. Check the Streamer.bot connection and refresh again."
   :(result.status||"unknown"));$("capability-details").textContent=JSON.stringify(caps,null,2);$("command-discovery").textContent=formatDiscoveredEntries(caps.GetCommands,"commands","Commands");$("trigger-discovery").textContent=formatDiscoveredEntries(caps.GetCodeTriggers,"triggers","Code triggers");streamerBotEventCatalog=caps.GetEvents?.events||{};renderEventCategoryVisibility();renderEventSubscriptions();const actions=caps.GetActions?.actions||[];$("action-select").innerHTML="";actions.filter(item=>item&&typeof item.id==="string").forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=(item.name||item.id)+" ("+item.id+")";option.disabled=item.enabled===false;if(item.enabled===false){option.textContent+=" (disabled in Streamer.bot)";option.title="This action is disabled in Streamer.bot. Enable it there before using it."}$("action-select").appendChild(option)});if(!actions.length){const option=document.createElement("option");option.value="";option.textContent="No discovered actions";$("action-select").appendChild(option)}
 }catch(e){announceStatus("capability-status",e.message);$("command-discovery").textContent="Command discovery failed: "+e.message;$("trigger-discovery").textContent="Trigger discovery failed: "+e.message}
}
async function requestCapabilityRefresh(){try{await api("/api/v1/streamerbot/capabilities/refresh",{method:"POST",body:"{}"});announceStatus("capability-status","Refreshing…");await refreshStreamerBotCapabilities()}catch(e){announceStatus("capability-status",e.message)}}
async function searchModels(){try{selectedModelDetails=null;modelFiles=[];$("model-download").disabled=true;$("model-download-help").textContent="Choose and inspect a public repository, then select a GGUF file to enable downloading.";const result=await api("/api/v1/models/search?q="+encodeURIComponent($("model-search").value.trim()));modelResults=result.models||[];$("model-results").innerHTML="";modelResults.forEach((item,index)=>{const option=document.createElement("option");option.value=String(index);option.textContent=item.id;$("model-results").appendChild(option)});$("model-details").textContent=modelResults.length?"Choose a repository and inspect it.":"No GGUF repositories found."}catch(e){$("model-details").textContent=e.message}}
async function startDirectUrlDownload(url){
 const reference=(url||$("hf-direct-url").value).trim();
 if(!reference){$("model-details").textContent="Paste a direct Hugging Face .gguf URL first.";return}
 $("model-details").textContent="Starting direct GGUF download…";
 try{
  const result=await api("/api/v1/models/download-url",{method:"POST",body:JSON.stringify({url:reference})});
  renderModelDownload(result.download);
 }catch(e){$("model-details").textContent="Direct download failed: "+e.message}
}
async function inspectModel(){
 const reference=$("model-search").value.trim();
 if(/^https:\/\/huggingface\.co\//i.test(reference)){
  const parts=new URL(reference).pathname.split("/").filter(Boolean);
  if(parts.length>=5&&parts[2]==="resolve"&&parts.slice(4).join("/").toLowerCase().endsWith(".gguf")){
   await startDirectUrlDownload(reference);return;
  }
 }
 selectedModelDetails=null;modelFiles=[];$("model-download").disabled=true;$("gguf-files").innerHTML="<option value=\"\">Inspect a repository first</option>";$("model-suitability").textContent="";$("model-details").textContent="Inspecting repository…";
 try{
  const reference=$("model-search").value.trim();let repoReference="",fileHint="";
  if(/^https:\/\/huggingface\.co\//i.test(reference)){
   const parsed=new URL(reference);
   if(parsed.hostname.toLowerCase()!=="huggingface.co"||parsed.search||parsed.hash)throw new Error("Use a clean Hugging Face model or GGUF file URL without query parameters.");
   const parts=parsed.pathname.split("/").filter(Boolean).map(decodeURIComponent);
   if(parts.length===2)repoReference=parts.join("/");
   else if(parts.length>=5&&(parts[2]==="resolve"||parts[2]==="blob")&&parts.slice(4).join("/").toLowerCase().endsWith(".gguf")){
    repoReference=parts.slice(0,2).join("/");fileHint=parts.slice(4).join("/");
   }else throw new Error("Paste a model page URL or direct GGUF file URL (…/resolve/revision/file.gguf).");
  }else if(/^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$/.test(reference))repoReference=reference;
  else {const selected=modelResults[Number($("model-results").value)];repoReference=selected&&selected.id||""}
  if(!repoReference)throw new Error("Paste a Hugging Face model URL or choose a search result.");
  const result=await api("/api/v1/models/details",{method:"POST",body:JSON.stringify({repo_id:repoReference})});
  selectedModelDetails=result.details;modelFiles=result.files||[];$("model-details").textContent=JSON.stringify(result.details,null,2);$("gguf-files").innerHTML="";
  modelFiles.forEach((file,index)=>{const option=document.createElement("option");option.value=String(index);const size=file.size?(file.size/1073741824).toFixed(2)+" GiB":"size unknown";option.textContent=file.path+" · "+size+" · "+file.suitability.level;$("gguf-files").appendChild(option)});
  if(fileHint){const index=modelFiles.findIndex(file=>file.path===fileHint);if(index<0)throw new Error("That GGUF path was not found in the repository's current file listing. Inspect the repository and select the file manually.");$("gguf-files").value=String(index)}
  showSelectedModel();if(fileHint)$("model-details").textContent+="\n\nDirect GGUF link recognized. Matching file selected: "+fileHint;
  renderModelDownload(await api("/api/v1/models/download").then(x=>x.download))
 }catch(e){$("model-details").textContent="Repository inspection failed: "+e.message;$("model-download").disabled=true;$("model-download-help").textContent="Repository inspection failed. Review the error above before trying again."}
}function showSelectedModel(){const file=modelFiles[Number($("gguf-files").value)];if(!file){$("model-suitability").textContent="No GGUF files available.";$("model-download").disabled=true;$("model-download-help").textContent="Choose a repository and a GGUF file before downloading.";return}const fit=file.suitability;$("model-suitability").textContent=JSON.stringify(fit,null,2);const publicRepository=selectedModelDetails&&selectedModelDetails.access==="public";$("model-download").disabled=!publicRepository;$("model-download-help").textContent=!publicRepository?"This repository is not public. The dashboard downloader only downloads public GGUF repositories.":"A GGUF file is selected from a public repository. You can start the download."}
async function beginModelDownload(){try{const file=modelFiles[Number($("gguf-files").value)];if(!file||!selectedModelDetails)throw new Error("Inspect a repository and choose a GGUF file.");const result=await api("/api/v1/models/download",{method:"POST",body:JSON.stringify({repo_id:selectedModelDetails.id,path:file.path,revision:file.revision,size:file.size,sha256:file.sha256})});renderModelDownload(result.download)}catch(e){announceStatus("model-download-status",e.message)}}
async function cancelModelDownload(){try{await api("/api/v1/models/cancel",{method:"POST",body:"{}"})}catch(e){announceStatus("model-download-status",e.message)}}
async function refreshModelParameters(){
 try{
  const result=await api("/api/v1/models/parameters");$("model-parameters-model").textContent=result.model?"Active model: "+result.model+" · declared context: "+(result.context_limit||"unknown"):"No active model selected.";
  const fields={temperature:"model-param-temperature",top_p:"model-param-top-p",top_k:"model-param-top-k",repeat_penalty:"model-param-repeat-penalty",num_ctx:"model-param-num-ctx",num_predict:"model-param-num-predict",inference_timeout:"model-param-timeout"};
  const globals={temperature:"temperature",top_p:"top-p",top_k:"top-k",repeat_penalty:"repeat-penalty",num_ctx:"num-ctx",num_predict:"num-predict",inference_timeout:"inference-timeout"};
  Object.entries(fields).forEach(([key,id])=>{const input=$(id);input.value=result.parameters[key]??"";input.placeholder="Global: "+($(globals[key]).value||"default")});
  announceStatus("model-parameters-status","Loaded "+Object.keys(result.parameters).length+" model-specific override(s). Blank fields inherit global settings.");
 }catch(error){announceStatus("model-parameters-status","Model parameters unavailable: "+error.message)}
}
$("model-parameters-refresh").onclick=refreshModelParameters;
$("model-parameters-save").onclick=async()=>{
 const values={temperature:"model-param-temperature",top_p:"model-param-top-p",top_k:"model-param-top-k",repeat_penalty:"model-param-repeat-penalty",num_ctx:"model-param-num-ctx",num_predict:"model-param-num-predict",inference_timeout:"model-param-timeout"};
 const params={};
 Object.entries(values).forEach(([key,id])=>{const value=$(id).value;if(value!=="")params[key]=Number(value)});
 try{const result=await api("/api/v1/models/parameters",{method:"POST",body:JSON.stringify({parameters:params})});announceStatus("model-parameters-status","Saved "+Object.keys(result.parameters).length+" model override(s) for "+result.model+".");await refreshModelParameters()}
 catch(error){announceStatus("model-parameters-status","Model overrides were not saved: "+error.message)}
};
$("model-parameters-reset").onclick=async()=>{
 if(!await window.LocalCastUI.confirmAction("Clear all overrides for the active model and use global inference defaults?"))return;
 try{await api("/api/v1/models/parameters",{method:"POST",body:JSON.stringify({parameters:{}})});await refreshModelParameters();announceStatus("model-parameters-status","Model-specific overrides cleared.")}
 catch(error){announceStatus("model-parameters-status","Could not clear model overrides: "+error.message)}
};
async function refreshModelFiles(){
 try{
  const result=await api("/api/v1/models/files");const select=$("model-library");select.innerHTML="";
  const fallback=document.createElement("option");fallback.value="";fallback.textContent="Use MODEL_FILE from .env";select.appendChild(fallback);
  (result.models||[]).forEach(model=>{const option=document.createElement("option");option.value=model.path;option.textContent=model.path+" · "+(model.size/1073741824).toFixed(2)+" GiB";select.appendChild(option)});
  select.value=result.selection||"";
  announceStatus("model-selection-status",result.selection?"Selected for next startup: "+result.selection:"No dashboard selection. docker-up.sh will use MODEL_FILE from .env.");
  if(result.selection&&!Array.from(select.options).some(option=>option.value===result.selection))$("model-selection-status").textContent+="\nThe saved selection is not currently present in the models volume; choose another file or clear the selection.";
 }catch(e){announceStatus("model-selection-status",e.message)}
}
async function setActiveModel(){
 try{
  const result=await api("/api/v1/models/select",{method:"POST",body:JSON.stringify({path:$("model-library").value})});
  announceStatus("model-selection-status",result.selection?"Selected for next startup: "+result.selection+"\nRun bash docker-up.sh to load it. The current model is not interrupted.":"Selection cleared. The next startup will use MODEL_FILE from .env.");
  await refreshModelParameters();
 }catch(e){announceStatus("model-selection-status",e.message)}
}
function renderRuntime(runtime){const connected=runtime.connected;const running=runtime.running;const streamState=runtime.stream_state||"unknown";const offlineMode=runtime.offline_mode===true||(runtime.offline_mode===undefined&&$("offline-mode").checked);announceStatus("offline-mode-status",offlineMode?"ENABLED · all outbound chat suppressed":"Disabled");$("offline-output").textContent=(runtime.offline_outputs||[]).length?(runtime.offline_outputs||[]).join("\n\n"):"No offline test output yet.";if(runtime.capability_status&&runtime.capability_status!==lastCapabilityStatus){lastCapabilityStatus=runtime.capability_status;if(runtime.capability_status==="ready"||runtime.capability_status==="partial"||runtime.capability_status==="failed")void refreshStreamerBotCapabilities()}announceStatus("runtime-status",offlineMode?(connected?"Connected · OFFLINE TEST MODE":running?"OFFLINE TEST MODE · waiting for Streamer.bot":"Stopped · OFFLINE TEST MODE enabled"):(connected?(streamState==="live"?"Connected · stream live":streamState==="offline"?"Connected · stream offline":"Connected · "+(runtime.stream_state_detail||"stream state unknown")):(running?"Starting / reconnecting":"Chatbot stopped")));$("runtime-status").className="status "+(connected?"ok":"");$("runtime-details").textContent=`${runtime.generation_active?"Generating for "+runtime.current_viewer+" · ":""}Chat messages ${runtime.chat_messages_seen||0} · Events ${runtime.handled_events||0} · Replies ${runtime.replies_sent||0} · Context ${runtime.conversation_context_messages||0} · Stream topics ${runtime.stream_memory_topics||0} · Proactive ${runtime.proactive_messages_sent||0} · Event reactions ${runtime.event_reactions_sent||0} · Dropped ${runtime.dropped_events||0}${runtime.last_error?" · "+runtime.last_error:""}`;const recentLogs=Array.isArray(runtime.recent_logs)?runtime.recent_logs:[];let latestConnection=-1;recentLogs.forEach((entry,index)=>{if(/Connected to Streamer\.bot/i.test(entry))latestConnection=index});const visibleLogs=connected&&latestConnection>=0?recentLogs.slice(latestConnection):recentLogs.slice(-12);$("runtime-log-label").textContent=connected&&latestConnection>=0?"Current connection activity":"Recent runtime activity (last 12 entries)";$("runtime-logs").textContent=visibleLogs.join("\n")||"No runtime activity recorded yet.";$("runtime-start").disabled=running;$("runtime-stop").disabled=!running}
async function refreshRuntime(){try{const {runtime}=await api("/api/v1/runtime");renderRuntime(runtime);renderModelDownload((await api("/api/v1/models/download")).download)}catch(e){$("runtime-details").textContent=e.message}}
function dashboardStatus(id,connected,label){const node=$(id);announceStatus(id,label);node.className="status "+(connected?"ok":"bad")}
function dashboardEventLabel(event){const labels={runtime_started:"Bot runtime started",runtime_stopped:"Bot runtime stopped",settings_updated:"Settings updated",hardware_settings_saved:"Inference hardware settings saved",action_execution_requested:"Streamer.bot action requested",action_execution_completed:"Streamer.bot action completed",action_execution_failed:"Streamer.bot action failed",emergency_stop_enabled:"Emergency stop enabled",emergency_stop_cleared:"Emergency stop cleared",application_backup_created:"Backup created",application_backup_restored:"Backup restored",configuration_profile_applied:"Configuration profile applied",configuration_imported:"Configuration imported",setup_completed:"Setup marked complete",setup_reopened:"Setup reopened",model_removed:"Model removed",model_parameters_updated:"Model inference settings updated",character_loaded:"Character loaded",character_saved:"Character saved",character_created:"Character created",character_deleted:"Character deleted",viewer_memory_saved:"Viewer memory updated",viewer_memory_deleted:"Viewer memory deleted"};return labels[event]||String(event||"Activity").replace(/_/g," ").replace(/\b\w/g,c=>c.toUpperCase())}
const dashboardGpuUtilHistory=new Map();
const dashboardSystemHistory={cpu:[],memory:[]};
function renderDashboardGpuTelemetry(telemetry,selectedUuids=[]){
 telemetry=telemetry||{};
 const selectedGpuUuids=new Set(selectedUuids);
 const gpuRoot=$("dashboard-gpu-list");
 if(!gpuRoot)return;
 const sampleTime=Date.parse(telemetry.captured_at||"")||Date.now();
 gpuRoot.replaceChildren();
 const system=telemetry.system||{};
 const systemCard=document.createElement("article");systemCard.className="live-dashboard-gpu live-dashboard-system-card";
 const systemTitle=document.createElement("strong");systemTitle.textContent="Host system";systemCard.appendChild(systemTitle);
 function addSystemGraph(key,label,value,suffix){
  const history=dashboardSystemHistory[key];
  if(Number.isFinite(value)&&!history.some(point=>point.time===sampleTime))history.push({time:sampleTime,value:Math.max(0,Math.min(100,value))});
  const recent=history.filter(point=>point.time>=sampleTime-30000).slice(-31);dashboardSystemHistory[key]=recent;
  const wrap=document.createElement("div");wrap.className="live-dashboard-gpu-chart";
  const head=document.createElement("div");head.className="live-dashboard-gpu-chart-title";
  const name=document.createElement("span");name.textContent=label+" · last 30 seconds";
  const current=document.createElement("strong");current.textContent=Number.isFinite(value)?value.toFixed(0)+suffix:"N/A";
  head.append(name,current);wrap.appendChild(head);
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 300 76");svg.setAttribute("preserveAspectRatio","none");svg.setAttribute("role","img");svg.setAttribute("aria-label",label+" over the last 30 seconds");
  [10,38,66].forEach(y=>{const grid=document.createElementNS(svg.namespaceURI,"line");grid.setAttribute("x1","0");grid.setAttribute("x2","300");grid.setAttribute("y1",String(y));grid.setAttribute("y2",String(y));grid.setAttribute("class","live-dashboard-gpu-chart-grid");svg.appendChild(grid)});
  const coords=recent.map(point=>(((point.time-(sampleTime-30000))/30000)*300).toFixed(1)+","+(66-(point.value/100)*56).toFixed(1));
  if(coords.length){const poly=document.createElementNS(svg.namespaceURI,"polyline");poly.setAttribute("points",coords.join(" "));poly.setAttribute("class","live-dashboard-gpu-chart-line");svg.appendChild(poly)}
  wrap.appendChild(svg);const axis=document.createElement("div");axis.className="live-dashboard-gpu-chart-axis";axis.textContent="30s ago · 0%–100%";const now=document.createElement("span");now.textContent="Now";axis.appendChild(now);wrap.appendChild(axis);systemCard.appendChild(wrap);
 }
 addSystemGraph("cpu","CPU utilisation",system.cpu_utilization_pct,"%");
 addSystemGraph("memory","DRAM usage",system.memory_utilization_pct,"%");
 const memoryDetail=document.createElement("p");memoryDetail.textContent="DRAM: "+(Number.isFinite(system.memory_used_mb)?system.memory_used_mb.toFixed(0):"N/A")+" / "+(Number.isFinite(system.memory_total_mb)?system.memory_total_mb.toFixed(0):"N/A")+" MiB";systemCard.appendChild(memoryDetail);
 gpuRoot.appendChild(systemCard);
 (Array.isArray(telemetry.gpus)?telemetry.gpus:[]).forEach(gpu=>{
  const card=document.createElement("article");card.className="live-dashboard-gpu";
  const title=document.createElement("strong");title.textContent=gpu.name||gpu.uuid||"GPU";card.appendChild(title);
  const line=document.createElement("p");line.textContent="Utilisation: "+(gpu.utilization_gpu_pct===null?"N/A":gpu.utilization_gpu_pct.toFixed(0)+"%")+" · VRAM: "+(gpu.memory_used_mb===null?"N/A":gpu.memory_used_mb.toFixed(0))+" / "+(gpu.memory_total_mb===null?"N/A":gpu.memory_total_mb.toFixed(0))+" MiB";card.appendChild(line);
  const thermal=document.createElement("p");thermal.textContent="Temperature: "+(gpu.temperature_c===null?"N/A":gpu.temperature_c.toFixed(0)+" °C")+" · Power: "+(gpu.power_draw_w===null?"N/A":gpu.power_draw_w.toFixed(1)+" W");card.appendChild(thermal);
  const history=dashboardGpuUtilHistory.get(gpu.uuid)||[];
  if(Number.isFinite(gpu.utilization_gpu_pct)&&!history.some(point=>point.time===sampleTime)){
   history.push({time:sampleTime,value:Math.max(0,Math.min(100,gpu.utilization_gpu_pct))});
  }
  const cutoff=sampleTime-30000;
  const recent=history.filter(point=>point.time>=cutoff).slice(-31);
  dashboardGpuUtilHistory.set(gpu.uuid,recent);
  const graph=document.createElement("div");graph.className="live-dashboard-gpu-chart";
  const graphTitle=document.createElement("div");graphTitle.className="live-dashboard-gpu-chart-title";
  const graphLabel=document.createElement("span");graphLabel.textContent="GPU utilisation · last 30 seconds";
  const graphValue=document.createElement("strong");graphValue.textContent=Number.isFinite(gpu.utilization_gpu_pct)?gpu.utilization_gpu_pct.toFixed(0)+"%":"N/A";
  graphTitle.append(graphLabel,graphValue);graph.appendChild(graphTitle);
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 300 76");svg.setAttribute("role","img");svg.setAttribute("aria-label","GPU utilisation over the last 30 seconds");
  svg.setAttribute("preserveAspectRatio","none");
  [10,38,66].forEach(y=>{const grid=document.createElementNS(svg.namespaceURI,"line");grid.setAttribute("x1","0");grid.setAttribute("x2","300");grid.setAttribute("y1",String(y));grid.setAttribute("y2",String(y));grid.setAttribute("class","live-dashboard-gpu-chart-grid");svg.appendChild(grid)});
  const coords=recent.map(point=>{const x=recent.length<2?300:((point.time-(sampleTime-30000))/30000)*300;const y=66-(point.value/100)*56;return x.toFixed(1)+","+y.toFixed(1)});
  if(coords.length){const polyline=document.createElementNS(svg.namespaceURI,"polyline");polyline.setAttribute("points",coords.join(" "));polyline.setAttribute("class","live-dashboard-gpu-chart-line");svg.appendChild(polyline)}
  graph.appendChild(svg);
  const axis=document.createElement("div");axis.className="live-dashboard-gpu-chart-axis";axis.textContent="30s ago · 0%–100%";const now=document.createElement("span");now.textContent="Now";axis.appendChild(now);graph.appendChild(axis);
  card.appendChild(graph);
  const state=document.createElement("p");state.textContent="Telemetry: "+(gpu.telemetry_status||telemetry.status||"unavailable");card.appendChild(state);
  const allocation=document.createElement("p");allocation.textContent=selectedGpuUuids.has(gpu.uuid)?"Selected for llama.cpp inference":"Monitor only · not assigned to inference";card.appendChild(allocation);
  gpuRoot.appendChild(card);
 });
 if(!Array.isArray(telemetry.gpus)||!telemetry.gpus.length){const empty=document.createElement("p");empty.className="configuration-overview-muted";empty.textContent="No host GPUs found in inventory.";gpuRoot.appendChild(empty)}
 announceStatus("dashboard-gpu-status","Telemetry "+(telemetry.status||"unavailable")+(telemetry.age_seconds===null||telemetry.age_seconds===undefined?"":" · "+telemetry.age_seconds+"s old"));
}
function renderDashboardActivity(data){
 const runtime=data.runtime||{};const llama=data.llama||{};const streamerbot=data.streamerbot||{};window.dashboardInferenceGpuUuids=data.inference_gpu_uuids||[];
 const running=runtime.running===true;dashboardStatus("dashboard-app-status",running,running?"Running":"Stopped");
 $("dashboard-app-detail").textContent=runtime.last_error?"Last error: "+runtime.last_error:"Generation "+(runtime.generation??"—")+" · handled "+(runtime.handled_events??0)+" events · replies "+(runtime.replies_sent??0);
 const llamaReady=llama.state==="ready";dashboardStatus("dashboard-llama-status",llamaReady,llama.state==="ready"?"Ready":llama.state||"Unavailable");$("dashboard-llama-detail").textContent=(llama.models||[]).join(", ")||llama.detail||"No loaded model reported";
 const sbConnected=runtime.connected===true;const sbReachable=streamerbot.connected===true;dashboardStatus("dashboard-streamerbot-status",sbConnected,sbConnected?"WebSocket connected":sbReachable?"Reachable · runtime disconnected":"Unavailable");$("dashboard-streamerbot-detail").textContent=(streamerbot.target||"Configured Streamer.bot endpoint")+(sbReachable&&!sbConnected?" · TCP reachable":"");
 const streamLive=runtime.stream_live===true;const streamState=runtime.stream_state||"unknown";dashboardStatus("dashboard-stream-status",streamLive,streamLive?"Live":streamState==="offline"?"Offline":running?(runtime.stream_state_detail||"Waiting for stream status"):"Not running");const streamSource=runtime.stream_state_source==="obs_websocket"?"OBS WebSocket":runtime.stream_state_source==="streamerbot_event"?"Streamer.bot event":"";$("dashboard-stream-detail").textContent=[streamSource,runtime.stream_state_checked_at?"Checked "+runtime.stream_state_checked_at:""].filter(Boolean).join(" · ")||"Configure OBS WebSocket to reconcile the current stream state on startup; otherwise the next Streamer.bot lifecycle event will establish it.";
 renderDashboardGpuTelemetry(data.gpu_telemetry,data.inference_gpu_uuids||[]);
 const logs=Array.isArray(runtime.recent_logs)?runtime.recent_logs:[];$("dashboard-runtime-log").textContent=logs.slice(-60).join("\n")||"No runtime activity recorded yet.";
 const activityRoot=$("dashboard-bot-activity");activityRoot.replaceChildren();const activity=Array.isArray(runtime.recent_activity)?runtime.recent_activity:[];
 activity.slice(-80).reverse().forEach(item=>{const row=document.createElement("div");row.className="live-dashboard-audit-item";const label=document.createElement("strong");label.textContent=String(item.message||"Bot activity") ;const time=document.createElement("time");const parsed=Date.parse(item.timestamp||"");time.textContent=Number.isFinite(parsed)?new Date(parsed).toLocaleString():"Time unavailable";row.append(label,time);activityRoot.appendChild(row)});
 if(!activity.length){const empty=document.createElement("p");empty.className="configuration-overview-muted";empty.textContent="No bot activity yet. Incoming events and chatter interactions will appear here.";activityRoot.appendChild(empty)}
 $("dashboard-updated").textContent="Updated "+new Date(data.captured_at||Date.now()).toLocaleTimeString();
}
async function refreshLiveDashboard(){if(!hasDashboardSession())return;try{renderDashboardActivity(await api("/api/v1/dashboard"))}catch(error){$("dashboard-updated").textContent="Dashboard refresh failed: "+error.message}}
$("dashboard-refresh").onclick=refreshLiveDashboard;
async function connectRuntimeEvents(){while(hasDashboardSession()){try{const response=await fetch("/api/v1/events",{headers:accessToken?{"Authorization":"Bearer "+accessToken}:{}});if(!response.ok||!response.body)throw new Error("Runtime event stream unavailable");const reader=response.body.getReader();const decoder=new TextDecoder();let buffer="";while(hasDashboardSession()){const {value,done}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});const frames=buffer.split("\n\n");buffer=frames.pop()||"";for(const frame of frames){const line=frame.split("\n").find(item=>item.startsWith("data: "));if(line){const payload=JSON.parse(line.slice(6));if(payload.runtime)renderRuntime(payload.runtime);if(payload.download)renderModelDownload(payload.download);if(Array.isArray(payload.inference_gpu_uuids))window.dashboardInferenceGpuUuids=payload.inference_gpu_uuids;if(payload.gpu_telemetry)renderDashboardGpuTelemetry(payload.gpu_telemetry,window.dashboardInferenceGpuUuids||[])}}}}catch(e){if(!hasDashboardSession())return;await new Promise(resolve=>window.setTimeout(resolve,3000))}}}
async function loadSettings(){const {settings}=await api("/api/v1/settings");$("offline-mode").checked=settings.offline_mode??false;$("preset").value=settings.personality_preset||"Balanced companion";$("state").value=settings.personality_state||"auto";$("intensity").value=settings.personality_intensity??75;$("humour").value=settings.humour_level??60;$("response-length").value=settings.response_length||"concise";for(const key of ["trait_curiosity","trait_humour","trait_enthusiasm","trait_sarcasm","trait_friendliness","trait_eccentricity"])$(key).value=settings[key]??({trait_curiosity:85,trait_humour:65,trait_enthusiasm:80,trait_sarcasm:30,trait_friendliness:90,trait_eccentricity:60}[key]);$("bot-login").value=settings.bot_login||"";$("model-id").value=settings.model||"";$("custom-instructions").value=settings.custom_instructions||"";$("action-execution-enabled").checked=settings.action_execution_enabled??false;$("action-allowlist-json").value=settings.action_allowlist_json||"[]";renderActionAllowlist();$("action-cooldown").value=settings.action_cooldown_seconds??60;$("stream-url").value=settings.stream_url||"ws://host.docker.internal:8080/";$("send-platform").value=settings.send_platform||"twitch";$("inference-timeout").value=settings.inference_timeout??90;$("stream-events-json").value=settings.stream_events_json||'{"Twitch":["ChatMessage","StreamOnline","StreamOffline"]}';$("event-response-events-json").value=settings.event_response_events_json||"{}";$("event-reaction-guidance-json").value=settings.event_reaction_guidance_json||"{}";renderEventSubscriptions();$("temperature").value=settings.temperature??0.75;$("top-p").value=settings.top_p??0.9;$("top-k").value=settings.top_k??40;$("repeat-penalty").value=settings.repeat_penalty??1.1;$("num-ctx").value=settings.num_ctx??4096;$("num-predict").value=settings.num_predict??180;$("context-messages").value=settings.context_messages??20;$("max-pending-replies").value=settings.max_pending_replies??25;$("deduplicate-events").checked=settings.deduplicate_events??true;$("event-dedup-window").value=settings.event_dedup_window_seconds??10;$("stream-memory").checked=settings.stream_memory_enabled??false;$("stream-memory-max-topics").value=settings.stream_memory_max_topics??12;$("viewer-memory-enabled").checked=settings.viewer_memory_enabled??false;$("viewer-memory-retention").value=settings.viewer_memory_retention_days??0;$("proactive-enabled").checked=settings.proactive_enabled??false;$("proactive-quiet").value=settings.proactive_quiet_period_seconds??300;$("proactive-cooldown").value=settings.proactive_cooldown_seconds??900;$("proactive-hourly-cap").value=settings.proactive_max_per_hour??2;$("event-reactions-enabled").checked=settings.event_reactions_enabled??false;$("event-reaction-cooldown").value=settings.event_reaction_cooldown_seconds??120;$("event-reaction-hourly-cap").value=settings.event_reaction_max_per_hour??2}
async function unlockDashboard(){
 const button=$("unlock");const token=$("token").value.trim();
 if(!token&&!lanAccess){$("login-error").textContent="Paste the web UI token first.";return}
 accessToken=token;button.disabled=true;button.textContent="Connecting…";$("login-error").textContent="Checking token with the backend…";
 try{
  await loadSettings();
  $("login").classList.add("hidden");$("dashboard").classList.remove("hidden");
  activateTab(sessionStorage.getItem("nr5-active-tab")||"dashboard");if(accessToken)localStorage.setItem("nr5-token",accessToken);
  $("login-error").textContent="";
  // Start the live dashboard independently: a slow or broken optional overview must not leave it in its initial Checking state.
  void refreshLiveDashboard();
  if(runtimePoll===null){runtimePoll=true;connectRuntimeEvents();window.setInterval(()=>{if(hasDashboardSession()){void refresh();void refreshLiveDashboard()}},5000)}
  try{await refreshConfigurationOverview()}catch(error){console.warn("Configuration overview could not be refreshed:",error)}
  // Authentication is complete. Optional panels must never block dashboard access.
  if(gpuTelemetryPoll===null)gpuTelemetryPoll=window.setInterval(()=>{if(hasDashboardSession())void refreshGpuTelemetry()},1000);
  void refresh();void refreshViewers();void refreshStreamerBotCapabilities();void refreshAnalytics();void refreshUpdateStatus();void refreshNetworkAllowlist();void refreshModelFiles();void refreshModelParameters();void refreshEmergencyStop();void refreshDiagnostics();void refreshBackups();void refreshBackupSchedule();void refreshObsConfig();void refreshPermissions();void refreshProfiles();void refreshProfileTemplates();void refreshSetup();void refreshPromptDrafts();void refreshCharacterProfile();void refreshHardware().then(()=>refreshGpuTelemetry());void refreshAdvancedSettings();
 }catch(error){
  accessToken="";
  localStorage.removeItem("nr5-token");
  $("dashboard").classList.add("hidden");
  $("login").classList.remove("hidden");
  $("login").querySelector("h2").textContent=lanAccess?"Dashboard connection failed":"Dashboard access";
  $("login").querySelector("p").textContent=lanAccess
   ?"LAN access was detected, but the backend refused or could not complete the dashboard request. Check the backend logs and network allowlist; no token is required in LAN mode."
   :"Enter the dashboard token to connect.";
  $("token").hidden=lanAccess;
  $("login").querySelector('label[for="token"]').hidden=lanAccess;
  $("unlock").hidden=lanAccess;
  $("login-error").textContent=error.message||"Could not connect to the dashboard backend.";
 }finally{button.disabled=false;button.textContent="Connect"}
}
$("unlock").onclick=unlockDashboard;
$("token").addEventListener("keydown",event=>{if(event.key==="Enter"){event.preventDefault();unlockDashboard()}});
$("refresh").onclick=refresh;
$("capability-refresh").onclick=requestCapabilityRefresh;
function renderActionAllowlist(){
 const root=$("action-allowlist-list");root.replaceChildren();
 let ids=[];try{ids=JSON.parse($("action-allowlist-json").value||"[]")}catch(error){$("action-result").textContent="Saved action allowlist is invalid; correct it through a validated import or reset."}
 if(!Array.isArray(ids))ids=[];
 if(!ids.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No actions are allowlisted.";root.appendChild(empty)}
 ids.forEach(id=>{const row=document.createElement("div");row.className="row";const name=document.createElement("code");name.textContent=id;row.appendChild(name);const remove=document.createElement("button");remove.type="button";remove.className="secondary";remove.textContent="Remove";remove.onclick=()=>{const next=ids.filter(value=>value!==id);$("action-allowlist-json").value=JSON.stringify(next);renderActionAllowlist()};row.appendChild(remove);root.appendChild(row)});
}
$("action-allow-selected").onclick=()=>{try{const id=$("action-select").value;if(!id)throw new Error("Select a discovered action first.");const ids=JSON.parse($("action-allowlist-json").value||"[]");if(!Array.isArray(ids))throw new Error("Allowlist is invalid.");if(!ids.includes(id))ids.push(id);$("action-allowlist-json").value=JSON.stringify(ids);renderActionAllowlist()}catch(e){$("action-result").textContent=e.message}};
$("action-settings-save").onclick=async()=>{try{await api("/api/v1/settings",{method:"POST",body:JSON.stringify({action_execution_enabled:$("action-execution-enabled").checked,action_allowlist_json:$("action-allowlist-json").value,action_cooldown_seconds:Number($("action-cooldown").value)})});$("action-result").textContent="Action safety settings saved. The global switch remains off unless explicitly enabled."}catch(e){$("action-result").textContent=e.message}};
$("action-execute").onclick=async()=>{try{const result=await api("/api/v1/actions/execute",{method:"POST",body:JSON.stringify({action_id:$("action-select").value,confirmation:$("action-confirmation").value})});$("action-result").textContent=JSON.stringify(result,null,2)}catch(e){$("action-result").textContent=e.message}};
$("hf-direct-download").onclick=()=>startDirectUrlDownload();
$("hf-direct-url").addEventListener("paste",event=>{
 const pasted=(event.clipboardData||window.clipboardData)?.getData("text")?.trim()||"";
 if(/^https:\/\/huggingface\.co\//i.test(pasted)){
  event.preventDefault();$("hf-direct-url").value=pasted;startDirectUrlDownload(pasted);
 }
});
$("hf-direct-url").addEventListener("keydown",event=>{if(event.key==="Enter"){event.preventDefault();startDirectUrlDownload()}});
$("model-search-button").onclick=searchModels;
$("model-details-button").onclick=inspectModel;
// A pasted URL should act immediately; typing remains non-disruptive.
$("model-search").addEventListener("paste",event=>{
 const pasted=(event.clipboardData||window.clipboardData)?.getData("text")?.trim()||"";
 if(/^https:\/\/huggingface\.co\//i.test(pasted)){
  event.preventDefault();
  $("model-search").value=pasted;
  inspectModel();
 }
});
$("model-search").addEventListener("keydown",event=>{
 if(event.key==="Enter"){
  event.preventDefault();
  const value=$("model-search").value.trim();
  if(/^https:\/\/huggingface\.co\//i.test(value)||/^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$/.test(value))inspectModel();
  else searchModels();
 }
});
$("gguf-files").onchange=showSelectedModel;
$("model-download").onclick=beginModelDownload;
$("model-cancel").onclick=cancelModelDownload;
$("model-library-refresh").onclick=refreshModelFiles;
$("model-inspect").onclick=async()=>{
 const path=$("model-library").value;if(!path){$("model-inspection").textContent="Select a downloaded GGUF first.";return}
 try{
  const result=await api("/api/v1/models/inspect?path="+encodeURIComponent(path));
  $("model-inspection").textContent="Name: "+result.name+"\nArchitecture: "+(result.architecture||"unknown")+"\nGGUF version: "+result.gguf_version+"\nQuantization: "+(result.quantization||"unknown")+"\nFile type: "+result.file_type+"\nTensors: "+result.tensor_count+"\nModel context limit: "+(result.context_length||"not declared")+" tokens\nSize: "+(result.size_bytes/1024/1024/1024).toFixed(2)+" GiB";
 }catch(error){$("model-inspection").textContent="Model inspection failed: "+error.message}
};
$("model-remove").onclick=async()=>{
 const path=$("model-library").value;if(!path){announceStatus("model-selection-status","Select a downloaded model first.");return}
 const confirmation=window.prompt("Type DELETE MODEL "+path+" to remove this inactive GGUF file.");
 if(confirmation!=="DELETE MODEL "+path)return;
 try{await api("/api/v1/models/remove",{method:"POST",body:JSON.stringify({path,confirmation})});announceStatus("model-selection-status","Removed "+path+".");await refreshModelFiles()}
 catch(error){announceStatus("model-selection-status","Model was not removed: "+error.message)}
};
$("model-set-active").onclick=setActiveModel;
$("preset").onchange=()=>{const presets={"Balanced companion":[65,45,55,20,90,35],"Quiet observer":[45,20,30,10,80,15]};const values=presets[$("preset").value];["trait_curiosity","trait_humour","trait_enthusiasm","trait_sarcasm","trait_friendliness","trait_eccentricity"].forEach((id,index)=>$(id).value=values[index])};
$("save-offline-mode").onclick=async()=>{try{const enabled=$("offline-mode").checked;await api("/api/v1/settings",{method:"POST",body:JSON.stringify({offline_mode:enabled})});announceStatus("offline-mode-status",enabled?"ENABLED · all outbound chat suppressed":"Disabled");$("notice").textContent=enabled?"Offline test mode enabled. Test events can now run without sending chat.":"Offline test mode disabled. Normal live safeguards apply.";await refreshRuntime()}catch(e){announceStatus("offline-mode-status","Save failed: "+e.message)}};
$("runtime-start").onclick=async()=>{try{await api("/api/v1/runtime/start",{method:"POST"});await refreshRuntime()}catch(e){$("notice").textContent=e.message}};
$("runtime-stop").onclick=async()=>{try{await api("/api/v1/runtime/stop",{method:"POST"});await refreshRuntime()}catch(e){$("notice").textContent=e.message}};
$("clear-stream-context").onclick=async()=>{try{await api("/api/v1/runtime/stream-context/clear",{method:"POST",body:"{}"});$("notice").textContent="Temporary conversation and stream context cleared.";await refreshRuntime()}catch(e){$("notice").textContent=e.message}};
async function refreshViewers(){try{const {viewers}=await api("/api/v1/viewers");$("viewer-list").textContent=JSON.stringify(viewers,null,2)}catch(e){$("viewer-list").textContent=e.message}}
async function refreshViewerDigests(){
 const root=$("digest-list");root.replaceChildren();announceStatus("digest-status","Loading…");
 try{
  const {digests}=await api("/api/v1/viewer-digests");let count=0;
  Object.keys(digests).sort().forEach(userId=>{
   const card=document.createElement("section");card.className="card";
   const heading=document.createElement("h3");heading.textContent="Twitch user "+userId;card.appendChild(heading);
   digests[userId].forEach((item,index)=>{
    count++;const entry=document.createElement("div");entry.style.cssText="border-top:1px solid #30394a;padding:10px 0";
    const meta=document.createElement("small");meta.textContent=(item.role==="assistant"?"Companion":"Viewer")+" · "+(item.timestamp?new Date(item.timestamp*1000).toLocaleString():"timestamp unavailable")+(item.pinned?" · PINNED":"");entry.appendChild(meta);
    const body=document.createElement("p");body.textContent=item.content;entry.appendChild(body);
    const actions=document.createElement("div");actions.className="row";
    const pin=document.createElement("button");pin.className="secondary";pin.textContent=item.pinned?"Unpin":"Pin";pin.onclick=()=>updateDigestItem(userId,index,item.pinned?"unpin":"pin");
    const edit=document.createElement("button");edit.className="secondary";edit.textContent="Edit excerpt";edit.onclick=()=>{const revised=window.prompt("Edit this saved historical excerpt (max 180 characters):",item.content);if(revised!==null&&revised.trim()!==item.content)updateDigestItem(userId,index,"edit",revised)};
    const remove=document.createElement("button");remove.className="secondary";remove.textContent="Remove excerpt";remove.onclick=async()=>{if(await window.LocalCastUI.confirmAction("Remove this historical excerpt for user "+userId+"?"))updateDigestItem(userId,index,"delete")};
    actions.append(pin,edit,remove);entry.appendChild(actions);card.appendChild(entry);
   });root.appendChild(card);
  });
  announceStatus("digest-status",count+" excerpt(s) across "+Object.keys(digests).length+" viewer(s).");
 }catch(e){announceStatus("digest-status",e.message)}
}
async function updateDigestItem(userId,index,action,content){
 try{const payload={user_id:userId,index,action};if(content!==undefined)payload.content=content;await api("/api/v1/viewer-digests/item",{method:"POST",body:JSON.stringify(payload)});await refreshViewerDigests()}
 catch(e){announceStatus("digest-status",e.message)}
}
$("digest-refresh").onclick=refreshViewerDigests;
async function loadViewerTimeline(){
 const userId=$("timeline-user-id").value.trim();const query=$("timeline-query").value.trim();
 const root=$("timeline-list");root.replaceChildren();$("timeline-preview").textContent="Loading…";
 if(!/^[0-9]{1,32}$/.test(userId)){$("timeline-preview").textContent="Enter a numeric Twitch user ID.";return}
 try{
  const params=new URLSearchParams({user_id:userId});if(query)params.set("q",query);
  const data=await api("/api/v1/viewer-history?"+params.toString());
  $("timeline-preview").textContent=data.context_preview||"No matching older context was selected for this query.";
  const visibleMessages=data.messages.filter(item=>!query||item.content.toLocaleLowerCase().includes(query.toLocaleLowerCase()));
  visibleMessages.forEach(item=>{
   const row=document.createElement("article");row.style.cssText="border-top:1px solid #30394a;padding:10px 0";
   const meta=document.createElement("small");meta.textContent=(item.display|| (item.role==="assistant"?"Companion":"Viewer"))+" · "+new Date(item.timestamp*1000).toLocaleString();row.appendChild(meta);
   const body=document.createElement("p");body.textContent=item.content;row.appendChild(body);root.appendChild(row);
  });
  if(!data.messages.length)root.textContent="No retained recent conversation turns for this viewer.";
  else if(!visibleMessages.length)root.textContent="No timeline turns match that search text.";
 }catch(e){$("timeline-preview").textContent=e.message}
}
$("timeline-load").onclick=loadViewerTimeline;
async function loadViewerFacts(){
 const userId=$("facts-user-id").value.trim();const query=$("facts-query").value.trim();
 const root=$("facts-list");root.replaceChildren();announceStatus("facts-status","Loading…");
 if(!/^[0-9]{1,32}$/.test(userId)){announceStatus("facts-status","Enter a numeric Twitch user ID.");return}
 try{
  const params=new URLSearchParams({user_id:userId});if(query)params.set("q",query);
  const data=await api("/api/v1/viewer-facts?"+params.toString());
  const profile=document.createElement("section");profile.className="card";
  const heading=document.createElement("h3");heading.textContent="Current profile values";profile.appendChild(heading);
  const profileBody=document.createElement("pre");profileBody.textContent=JSON.stringify(data.profile,null,2);profile.appendChild(profileBody);root.appendChild(profile);
  const facts=document.createElement("section");facts.className="card";
  const factsHeading=document.createElement("h3");factsHeading.textContent="Fact provenance ("+data.facts.length+")";facts.appendChild(factsHeading);
  data.facts.forEach(fact=>{
   const entry=document.createElement("article");entry.style.cssText="border-top:1px solid #30394a;padding:10px 0";
   const meta=document.createElement("small");meta.textContent=fact.field+" · "+fact.origin+" · confidence "+Number(fact.confidence).toFixed(2)+" · "+fact.status+" · "+(fact.observed_at?new Date(fact.observed_at*1000).toLocaleString():"date unavailable");entry.appendChild(meta);
   const value=document.createElement("p");value.textContent=fact.value;entry.appendChild(value);
   if(fact.source_message){const source=document.createElement("details");const summary=document.createElement("summary");summary.textContent="View safe source message";source.appendChild(summary);const sourceText=document.createElement("p");sourceText.textContent=fact.source_message;source.appendChild(sourceText);entry.appendChild(source)}
   facts.appendChild(entry);
  });
  if(!data.facts.length){const empty=document.createElement("p");empty.textContent="No provenance records match. Legacy facts may predate provenance tracking.";facts.appendChild(empty)}
  root.appendChild(facts);announceStatus("facts-status","Inspected viewer "+userId+".");
 }catch(e){announceStatus("facts-status",e.message)}
}
$("facts-load").onclick=loadViewerFacts;

async function refreshCharacterContinuity(){try{const {continuity}=await api("/api/v1/character/continuity");$("character-continuity-text").value=continuity.interests.join("\n");announceStatus("continuity-status","Loaded "+continuity.interests.length+" owner-curated interest card(s).")}catch(e){announceStatus("continuity-status",e.message)}}
$("continuity-refresh").onclick=refreshCharacterContinuity;
$("continuity-save").onclick=async()=>{try{const data={interests:$("character-continuity-text").value.split("\n").map(x=>x.trim()).filter(Boolean)};const result=await api("/api/v1/character/continuity",{method:"POST",body:JSON.stringify(data)});$("character-continuity-text").value=result.continuity.interests.join("\n");announceStatus("continuity-status","Saved "+result.continuity.interests.length+" validated card(s).");}catch(e){announceStatus("continuity-status",e.message)}};
$("continuity-reset").onclick=async()=>{if(!await window.LocalCastUI.confirmAction("Remove all persistent curiosity cards?"))return;try{const result=await api("/api/v1/character/continuity/reset",{method:"POST",body:"{}"});$("character-continuity-text").value=result.continuity.interests.join("\n");announceStatus("continuity-status","Curiosity cards reset.");}catch(e){announceStatus("continuity-status",e.message)}};
$("viewer-refresh").onclick=refreshViewers;
$("viewer-save").onclick=async()=>{try{const id=$("viewer-id").value.trim();const record={preferred_name:$("viewer-name").value.trim(),interests:$("viewer-interests").value.split(",").map(x=>x.trim()).filter(Boolean),community_jokes:$("viewer-jokes").value.split(",").map(x=>x.trim()).filter(Boolean),preferences:$("viewer-preferences").value.split(",").map(x=>x.trim()).filter(Boolean),relationship_context:$("viewer-relationship").value.split(",").map(x=>x.trim()).filter(Boolean),shared_moments:$("viewer-moments").value.split(",").map(x=>x.trim()).filter(Boolean)};await api("/api/v1/viewers",{method:"POST",body:JSON.stringify({user_id:id,record})});$("notice").textContent="Viewer notes saved.";await refreshViewers()}catch(e){$("notice").textContent=e.message}};
$("viewer-delete").onclick=async()=>{const id=$("viewer-delete-id").value.trim();if(!id){$("notice").textContent="Enter a Twitch user ID before deleting a viewer record.";return}if(!await window.LocalCastUI.confirmAction("Permanently delete the saved viewer profile and associated retained memory for Twitch user "+id+"? This cannot be undone.",{title:"Delete viewer memory",confirmText:"Delete viewer record",danger:true}))return;try{await api("/api/v1/viewers/"+encodeURIComponent(id),{method:"DELETE"});$("notice").textContent="Viewer record deleted.";await refreshViewers()}catch(e){$("notice").textContent=e.message}};
$("reset-streamerbot-defaults").onclick=async()=>{
 if(!await window.LocalCastUI.confirmAction("Restore ONLY these 10 inference settings to defaults? No connection, personality, memory, event, proactive, or action settings will be changed."))return;
 const defaults={
  inference_timeout:90,
  temperature:0.75,
  top_p:0.9,
  top_k:40,
  repeat_penalty:1.1,
  num_ctx:4096,
  num_predict:180,
  context_messages:20,
  max_pending_replies:25,
  stream_memory_max_topics:12
 };
 try{
  await api("/api/v1/settings",{method:"POST",body:JSON.stringify(defaults)});
  $("inference-timeout").value=defaults.inference_timeout;
  $("temperature").value=defaults.temperature;
  $("top-p").value=defaults.top_p;
  $("top-k").value=defaults.top_k;
  $("repeat-penalty").value=defaults.repeat_penalty;
  $("num-ctx").value=defaults.num_ctx;
  $("num-predict").value=defaults.num_predict;
  $("context-messages").value=defaults.context_messages;
  $("max-pending-replies").value=defaults.max_pending_replies;
  $("stream-memory-max-topics").value=defaults.stream_memory_max_topics;
  $("notice").textContent="Only the 10 selected inference settings were restored. Every other setting was left unchanged.";
 }catch(e){$("notice").textContent="Could not restore selected defaults: "+e.message}
};
$("save-streamerbot-event-settings").onclick=()=> $("save-runtime").click();
$("save-connection-settings").onclick=async()=>{const button=$("save-connection-settings");button.disabled=true;announceStatus("connection-settings-status","Saving Streamer.bot connection settings…");try{await api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes:{bot_login:$("bot-login").value.trim(),stream_url:$("stream-url").value.trim(),send_platform:$("send-platform").value},reset_keys:[]})});announceStatus("connection-settings-status","Streamer.bot connection settings saved. The runtime will use them on its next connection/reconnect.");await refresh()}catch(error){announceStatus("connection-settings-status","Streamer.bot settings were not saved: "+error.message)}finally{button.disabled=false}};
 $("save-runtime").onclick=async()=>{try{const payload={bot_login:$("bot-login").value.trim(),stream_url:$("stream-url").value.trim(),stream_events_json:$("stream-events-json").value,event_response_events_json:$("event-response-events-json").value,event_reaction_guidance_json:$("event-reaction-guidance-json").value,send_platform:$("send-platform").value,inference_timeout:Number($("inference-timeout").value),custom_instructions:$("custom-instructions").value,temperature:Number($("temperature").value),top_p:Number($("top-p").value),top_k:Number($("top-k").value),repeat_penalty:Number($("repeat-penalty").value),num_ctx:Number($("num-ctx").value),num_predict:Number($("num-predict").value),context_messages:Number($("context-messages").value),max_pending_replies:Number($("max-pending-replies").value),deduplicate_events:$("deduplicate-events").checked,event_dedup_window_seconds:Number($("event-dedup-window").value),stream_memory_enabled:$("stream-memory").checked,stream_memory_max_topics:Number($("stream-memory-max-topics").value),viewer_memory_enabled:$("viewer-memory-enabled").checked,viewer_memory_retention_days:Number($("viewer-memory-retention").value),proactive_quiet_period_seconds:Number($("proactive-quiet").value),proactive_cooldown_seconds:Number($("proactive-cooldown").value),proactive_max_per_hour:Number($("proactive-hourly-cap").value),event_reactions_enabled:$("event-reactions-enabled").checked,offline_mode:$("offline-mode").checked,event_reaction_cooldown_seconds:Number($("event-reaction-cooldown").value),event_reaction_max_per_hour:Number($("event-reaction-hourly-cap").value),action_execution_enabled:$("action-execution-enabled").checked,action_allowlist_json:$("action-allowlist-json").value,action_cooldown_seconds:Number($("action-cooldown").value),proactive_enabled:$("proactive-enabled").checked};payload.model=$("model-id").value.trim();await api("/api/v1/settings",{method:"POST",body:JSON.stringify(payload)});$("notice").textContent="Saved. Offline mode applies immediately; other runtime settings take effect on the next chatbot start."}catch(e){$("notice").textContent=e.message}};
$("save").onclick=async()=>{try{await api("/api/v1/settings",{method:"POST",body:JSON.stringify({personality_preset:$("preset").value,personality_state:$("state").value,personality_intensity:Number($("intensity").value),humour_level:Number($("humour").value),response_length:$("response-length").value,trait_curiosity:Number($("trait_curiosity").value),trait_humour:Number($("trait_humour").value),trait_enthusiasm:Number($("trait_enthusiasm").value),trait_sarcasm:Number($("trait_sarcasm").value),trait_friendliness:Number($("trait_friendliness").value),trait_eccentricity:Number($("trait_eccentricity").value)})});$("notice").textContent="Saved. Settings are persisted in the Docker data volume."}catch(e){$("notice").textContent=e.message}};
$("preview").onclick=async()=>{try{await api("/api/v1/settings",{method:"POST",body:JSON.stringify({personality_preset:$("preset").value,personality_state:$("state").value,personality_intensity:Number($("intensity").value),humour_level:Number($("humour").value),response_length:$("response-length").value,trait_curiosity:Number($("trait_curiosity").value),trait_humour:Number($("trait_humour").value),trait_enthusiasm:Number($("trait_enthusiasm").value),trait_sarcasm:Number($("trait_sarcasm").value),trait_friendliness:Number($("trait_friendliness").value),trait_eccentricity:Number($("trait_eccentricity").value)})});const result=await api("/api/v1/personality/preview",{method:"POST",body:JSON.stringify({message:$("preview-message").value})});$("preview-output").textContent=result.preview+"\n\nModel: "+result.model}catch(e){$("preview-output").textContent=e.message}};
let detectedHardware=null;
let advancedSettings=[];
const pendingSettingResets=new Set();
function renderAdvancedSettings(){
 const query=$("advanced-settings-search").value.trim().toLowerCase();
 const root=$("advanced-settings-list");root.replaceChildren();
 const filtered=advancedSettings.filter(item=>(item.key+" "+item.label+" "+item.category+" "+item.description).toLowerCase().includes(query));
 const groups=new Map();
 filtered.forEach(item=>{if(!groups.has(item.category))groups.set(item.category,[]);groups.get(item.category).push(item)});
 groups.forEach((items,category)=>{
  const section=document.createElement("section");section.className="settings-category-section";
  const heading=document.createElement("h3");heading.className="settings-category-heading";heading.textContent=category+" ("+items.length+")";section.appendChild(heading);
  const grid=document.createElement("div");grid.className="settings-category-grid";section.appendChild(grid);
  root.appendChild(section);
  items.forEach(item=>{
   const card=document.createElement("article");card.className="setting-card";
   const label=document.createElement("label");label.htmlFor="advanced-setting-"+item.key;label.textContent=item.label+(item.restart_required?" · restart required":"");card.appendChild(label);
   const desc=document.createElement("p");desc.className="muted";desc.textContent=item.description+" · "+item.key;card.appendChild(desc);
   const apply=document.createElement("p");apply.className="muted";apply.textContent="Apply timing: "+(item.apply_description||"Next runtime operation.");card.appendChild(apply);
   let control;
   if(item.type==="bool"){control=document.createElement("input");control.type="checkbox";control.checked=item.value===true;control.style.width="auto"}
   else if(item.options&&item.options.length){control=document.createElement("select");const empty=document.createElement("option");empty.value="";empty.textContent=item.is_set?"Choose a value":"Use runtime default";control.appendChild(empty);item.options.forEach(value=>{const option=document.createElement("option");option.value=value;option.textContent=value;control.appendChild(option)});control.value=item.is_set?String(item.value):""}
   else if(item.key.endsWith("_json")||item.key==="custom_instructions"){control=document.createElement("textarea");control.rows=4;control.value=item.is_set?String(item.value):""}
   else if(item.type==="int"||item.type==="float"||item.type==="number"){control=document.createElement("input");control.type="number";control.step=item.type==="int"?"1":"0.01";if(item.minimum!==null)control.min=item.minimum;if(item.maximum!==null)control.max=item.maximum;control.value=item.is_set?String(item.value):""}
   else{control=document.createElement("input");control.type="text";control.value=item.is_set?String(item.value):""}
   control.id="advanced-setting-"+item.key;control.dataset.key=item.key;control.dataset.type=item.type;control.dataset.isSet=String(item.is_set);control.disabled=!!item.read_only;control.addEventListener("input",renderConfigurationOverview);control.addEventListener("change",renderConfigurationOverview);card.appendChild(control);
   const controlHelp=document.createElement("small");controlHelp.className="muted";controlHelp.id="advanced-setting-help-"+item.key;const updateControlHelp=()=>{const resetPending=pendingSettingResets.has(item.key);control.disabled=!!item.read_only||resetPending;controlHelp.hidden=!item.read_only&&!resetPending;controlHelp.textContent=item.read_only?"Read-only here. Manage this setting in the Streamer.bot tab.":resetPending?"This setting will use its runtime default when the pending changes are saved.":"";if(controlHelp.hidden)control.removeAttribute("aria-describedby");else control.setAttribute("aria-describedby",controlHelp.id)};updateControlHelp();card.appendChild(controlHelp);
   if(item.read_only){const open=document.createElement("button");open.type="button";open.className="secondary";open.textContent="Manage in Streamer.bot tab";open.onclick=()=>activateTab("streamerbot");card.appendChild(open)}
   const reset=document.createElement("button");reset.type="button";reset.className="secondary";reset.disabled=!!item.read_only;reset.textContent=pendingSettingResets.has(item.key)?"Will use runtime default":"Use runtime default";reset.onclick=()=>{if(pendingSettingResets.has(item.key))pendingSettingResets.delete(item.key);else pendingSettingResets.add(item.key);reset.textContent=pendingSettingResets.has(item.key)?"Will use runtime default":"Use runtime default";updateControlHelp();renderConfigurationOverview()};
   card.appendChild(reset);grid.appendChild(card);
  });
 });
 announceStatus("advanced-settings-status",filtered.length+" of "+advancedSettings.length+" supported settings shown.");renderConfigurationOverview();
}

function pendingAdvancedSettingChanges(){
 const changed=new Set(pendingSettingResets);
 for(const item of advancedSettings){
  if(item.read_only||pendingSettingResets.has(item.key))continue;
  const control=$("advanced-setting-"+item.key);if(!control)continue;
  let value;
  if(item.type==="bool")value=control.checked;
  else if(item.type==="int"||item.type==="float"){if(control.value==="")continue;value=Number(control.value)}
  else{value=control.value;if(!item.is_set&&value==="")continue}
  if(value!==item.value)changed.add(item.key);
 }
 return Array.from(changed).sort();
}
function renderConfigurationOverview(){
 const root=$("configuration-overview");
 if(!root)return;
 if(!configurationOverview){root.textContent="Refresh the overview to load your saved configuration.";return}
 const data=configurationOverview,hardware=data.hardware||{},desired=hardware.desired&&typeof hardware.desired==="object"?hardware.desired:null,applied=hardware.applied&&typeof hardware.applied==="object"?hardware.applied:null,unsaved=pendingAdvancedSettingChanges(),restartKeys=Array.isArray(data.restart_dependent_settings)?data.restart_dependent_settings:[],overrides=data.model_effective_overrides||{},model=data.selected_model||null;
 const el=(tag,cls,value)=>{const node=document.createElement(tag);if(cls)node.className=cls;if(value!==undefined)node.textContent=String(value);return node};
 const keyName=key=>String(key).replace(/_json$/,"").replace(/_/g," ").replace(/\b\w/g,c=>c.toUpperCase());
 const valueText=value=>value===null||value===undefined?"Not reported":typeof value==="boolean"?(value?"Enabled":"Disabled"):typeof value==="number"?value.toLocaleString():String(value);
 const metric=(parent,label,value,detail)=>{const box=el("div","configuration-overview-metric");box.append(el("span","configuration-overview-metric-label",label),el("strong","configuration-overview-metric-value",value));if(detail)box.append(el("small","configuration-overview-metric-detail",detail));parent.append(box)};
 const card=(eyebrow,title,description,target)=>{const box=el("section","configuration-overview-card"),head=el("div","configuration-overview-card-head");head.append(el("span","configuration-overview-eyebrow",eyebrow),el("h3","",title));box.append(head,el("p","configuration-overview-description",description));const button=el("button","configuration-overview-link","Open "+title.toLowerCase());button.type="button";button.onclick=()=>activateWorkspacePanel(target);box.append(button);return box};
 const list=(parent,items,empty)=>{const ul=el("ul","configuration-overview-list");(items.length?items:[empty]).forEach(item=>ul.append(el("li",items.length?"":"configuration-overview-list-empty",item)));parent.append(ul)};
 root.replaceChildren();
 const intro=el("div","configuration-overview-intro");intro.append(el("div","configuration-overview-eyebrow","CONFIGURATION AT A GLANCE"),el("h3","","Your current setup"),el("p","","A read-only snapshot of what is saved, what model is selected and what needs attention. Make changes in the dedicated workspaces below."));root.append(intro);
 const grid=el("div","configuration-overview-grid");
 const profile=card("PROFILE","Active configuration","The saved profile currently associated with this setup.","system-configuration-profiles");metric(profile,"Configuration",data.active_configuration||"Custom saved settings");metric(profile,"Saved settings",valueText(data.saved_settings_count),"Supported application settings stored by the companion.");grid.append(profile);
 const inference=card("INFERENCE","Model & inference","Selected model, effective context and model-specific parameter overrides.","system-hardware-and-inference-settings");metric(inference,"Selected model",model?.name||"No model metadata available");metric(inference,"Effective context",valueText(model?.effective_context),model?.context_length?"GGUF context limit: "+Number(model.context_length).toLocaleString():"Context limit not reported");
 const overrideEntries=Object.entries(overrides),overrideBox=el("div","configuration-overview-subsection");overrideBox.append(el("strong","","Model-specific overrides"));if(overrideEntries.length){const rows=el("div","configuration-overview-override-list");overrideEntries.forEach(([key,value])=>{const row=el("div","configuration-overview-override");row.append(el("span","",keyName(key)),el("span","","Global "+valueText(value?.global)+" → Effective "+valueText(value?.effective)));rows.append(row)});overrideBox.append(rows)}else overrideBox.append(el("p","configuration-overview-muted","No model-specific overrides are active; global inference settings apply."));inference.append(overrideBox);grid.append(inference);
 const hardwareCard=card("HARDWARE","Hardware allocation","Hardware tuning is optional. Desired and applied values are shown separately; nothing is applied from this page.","system-hardware-and-inference-settings");
 const hwRows=[["backend_mode","Inference mode"],["tuning_mode","Tuning policy"],["cpu_threads","CPU threads"],["gpu_layers","GPU layers"],["context_size","Context size"],["parallel","Parallel slots"]];
 if(desired){const values=el("div","configuration-overview-hardware-grid");hwRows.filter(([key])=>desired[key]!==undefined&&desired[key]!==null).forEach(([key,label])=>metric(values,label,valueText(desired[key])));hardwareCard.append(values)}else hardwareCard.append(el("p","configuration-overview-muted","Desired hardware settings are not available."));
 const state=el("div","configuration-overview-state"),appliedAvailable=!!applied&&Object.keys(applied).length>0;
 if(hardware.available===false){state.append(el("strong","configuration-overview-state-label","Hardware status unavailable"),el("p","configuration-overview-muted","The backend could not read the hardware configuration."))}
 else if(!appliedAvailable){state.append(el("strong","configuration-overview-state-label","Applied state not reported"),el("p","configuration-overview-muted","There is no confirmed applied-state snapshot, so pending-apply status cannot be determined."))}
 else if(hardware.restart_required===true){state.append(el("strong","configuration-overview-state-label is-warning","Desired settings differ from applied settings"),el("p","configuration-overview-muted","A hardware apply is pending. Review the hardware workspace before applying."))}
 else if(hardware.restart_required===false){state.append(el("strong","configuration-overview-state-label is-ok","Applied configuration is up to date"),el("p","configuration-overview-muted","The reported applied configuration matches the desired settings."))}
 else{state.append(el("strong","configuration-overview-state-label","Apply status not reported"),el("p","configuration-overview-muted","The backend did not provide a reliable comparison."))}
 hardwareCard.append(state);
 if(appliedAvailable){const appliedBox=el("div","configuration-overview-applied");appliedBox.append(el("strong","","Last applied"));hwRows.filter(([key])=>applied[key]!==undefined&&applied[key]!==null).forEach(([key,label])=>appliedBox.append(el("span","",label+": "+valueText(applied[key]))));hardwareCard.append(appliedBox)}
 grid.append(hardwareCard);
 const changes=card("CHANGES","Configuration changes","Browser edits are not saved until explicitly saved. Reload-dependent settings are listed separately.","system-complete-supported-settings-inventory"),unsavedBox=el("div","configuration-overview-subsection");unsavedBox.append(el("strong","","Unsaved edits in this browser"));metric(unsavedBox,"Pending edits",String(unsaved.length));list(unsavedBox,unsaved.map(keyName),"No unsaved edits detected.");changes.append(unsavedBox);
 const restartBox=el("div","configuration-overview-subsection");restartBox.append(el("strong","","Settings requiring a manual reload"));metric(restartBox,"Reload-dependent settings",String(restartKeys.length));list(restartBox,restartKeys.map(keyName),"No reload-dependent settings are currently saved.");changes.append(restartBox);grid.append(changes);
 const workspaces=card("WORKSPACES","Where to make changes","This overview is intentionally read-only. Edit settings, hardware, profiles and transfers in their own workspaces.","system-complete-supported-settings-inventory"),links=el("div","configuration-overview-workspace-links");
 [["All settings","system-complete-supported-settings-inventory"],["Hardware & inference","system-hardware-and-inference-settings"],["Profiles","system-configuration-profiles"],["Import & export","system-configuration-import-and-export"]].forEach(([label,target])=>{const button=el("button","configuration-overview-link",label);button.type="button";button.onclick=()=>activateWorkspacePanel(target);links.append(button)});workspaces.append(links);grid.append(workspaces);root.append(grid);
}
async function refreshConfigurationOverview(){
 try{
  configurationOverview=await api("/api/v1/configuration/overview");
  renderConfigurationOverview();
  announceStatus("configuration-overview-status","Overview refreshed.");
 }catch(error){announceStatus("configuration-overview-status","Could not load configuration overview: "+error.message)}
}
$("configuration-overview-refresh").onclick=refreshConfigurationOverview;
async function refreshAdvancedSettings(){
 try{const [result,compatibility]=await Promise.all([api("/api/v1/settings/inventory"),api("/api/v1/settings/compatibility")]);advancedSettings=result.settings||[];pendingSettingResets.clear();renderAdvancedSettings();const warnings=compatibility.warnings||[];$("settings-compatibility").textContent=warnings.length?warnings.map(item=>(item.severity==="info"?"INFO: ":"CHECK: ")+item.message).join("\\n"):"No cross-setting compatibility warnings detected."}
 catch(error){announceStatus("advanced-settings-status","Settings inventory unavailable: "+error.message);$("settings-compatibility").textContent="Compatibility checks unavailable: "+error.message}
}
$("advanced-settings-refresh").onclick=refreshAdvancedSettings;
$("advanced-settings-search").oninput=renderAdvancedSettings;
$("advanced-settings-save").onclick=async()=>{
 const changes={};
 for(const item of advancedSettings){
  if(pendingSettingResets.has(item.key)||item.read_only)continue;
  const control=$("advanced-setting-"+item.key);if(!control)continue;
  let value;
  if(item.type==="bool")value=control.checked;
  else if(item.type==="int"||item.type==="float"){if(control.value==="")continue;value=Number(control.value)}
  else{value=control.value;if(!item.is_set&&value==="")continue}
  if(value!==item.value)changes[item.key]=value;
 }
 const reset_keys=Array.from(pendingSettingResets);
 if(!Object.keys(changes).length&&!reset_keys.length){announceStatus("advanced-settings-status","No changes to save.");return}
 try{
  const result=await api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes,reset_keys})});
  announceStatus("advanced-settings-status","Saved "+result.changed_keys.length+" setting(s), reset "+result.reset_keys.length+". Restart required: "+(result.restart_required.join(", ")||"none")+". Apply timing is listed beside each setting.");
  await refreshAdvancedSettings();await refreshPermissions();await refreshProfiles();await refreshHardware();await refreshConfigurationOverview();
 }catch(error){announceStatus("advanced-settings-status","Settings were not saved: "+error.message)}
};
async function refreshObsConfig(){
 try{
  const result=await api("/api/v1/obs/status");
  $("obs-websocket-host").value=result.host||"";
  $("obs-websocket-port").value=String(result.port||4455);
  $("obs-websocket-password").value="";
  announceStatus("obs-config-status","Saved OBS settings loaded · "+(result.password_source==="dashboard"&&result.password_configured?"dashboard password stored securely":result.password_source==="environment"?"environment password fallback configured":"no password stored")+". Source: "+result.source+".");
 }catch(error){announceStatus("obs-config-status","OBS settings unavailable: "+error.message)}
}
$("obs-config-refresh").onclick=refreshObsConfig;
$("obs-config-save").onclick=async()=>{
 const host=$("obs-websocket-host").value.trim();
 const port=Number($("obs-websocket-port").value);
 if(!Number.isInteger(port)||port<1||port>65535){announceStatus("obs-config-status","OBS port must be a whole number from 1 to 65535.");return}
 const password=$("obs-websocket-password").value;
 try{
  await api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes:{obs_websocket_host:host,obs_websocket_port:port},reset_keys:[]})});
  let credentialMessage="Existing saved password was kept.";
  if(password!==""){
   const result=await api("/api/v1/obs/credentials",{method:"POST",body:JSON.stringify({password})});
   credentialMessage=result.password_configured?"Password stored securely.":"No password stored.";
   $("obs-websocket-password").value="";
  }
  const reconciliation=await api("/api/v1/obs/reconcile",{method:"POST",body:JSON.stringify({})});
  announceStatus("obs-config-status","OBS host and port saved. "+credentialMessage+" "+reconciliation.detail);
  await refreshObsConfig();await refreshAdvancedSettings();
 }catch(error){announceStatus("obs-config-status","OBS settings were not fully saved: "+error.message)}
};
$("obs-config-clear").onclick=async()=>{
 if(!await window.LocalCastUI.confirmAction("Clear the saved OBS WebSocket password? OBS authentication may then fail if a password is required."))return;
 try{await api("/api/v1/obs/credentials",{method:"POST",body:JSON.stringify({clear:true})});await api("/api/v1/obs/reconcile",{method:"POST",body:JSON.stringify({})});$("obs-websocket-password").value="";announceStatus("obs-config-status","Saved OBS password cleared. The deployment environment password, if configured, may still be used as fallback.");await refreshObsConfig()}
 catch(error){announceStatus("obs-config-status","Could not clear OBS password: "+error.message)}
};
$("obs-config-test").onclick=async()=>{
 const host=$("obs-websocket-host").value.trim(),port=Number($("obs-websocket-port").value),password=$("obs-websocket-password").value;
 if(!host){announceStatus("obs-config-status","Enter the OBS host or IP address before testing.");return}
 if(!Number.isInteger(port)||port<1||port>65535){announceStatus("obs-config-status","OBS port must be a whole number from 1 to 65535.");return}
 announceStatus("obs-config-status","Connecting to OBS WebSocket and requesting stream status…");
 try{
  const payload={host,port};if(password!=="")payload.password=password;
  const result=await api("/api/v1/obs/test",{method:"POST",body:JSON.stringify(payload)});
  announceStatus("obs-config-status","OBS WebSocket connected successfully · stream is "+result.stream_state+". The test did not change OBS or stream state.");
 }catch(error){announceStatus("obs-config-status","OBS connection failed: "+error.message)}
};
async function previewConfigImport(){
 const packageData=JSON.parse($("config-transfer-json").value);
 const preview=await api("/api/v1/config/import",{method:"POST",body:JSON.stringify({action:"preview",package:packageData})});
 $("config-transfer-summary").textContent="Changed settings: "+(preview.summary.changed_settings.join(", ")||"none")+"\nChanged hardware: "+(preview.summary.changed_hardware.join(", ")||"none")+"\nRestart required: "+(preview.summary.requires_runtime_restart?"YES":"No")+"\nRestart keys: "+(preview.summary.restart_required.join(", ")||"none")+"\nSecret fields excluded: "+preview.secret_fields_excluded;
 return {packageData,summary:preview.summary};
}
$("config-export").onclick=async()=>{
 try{const result=await api("/api/v1/config/export");$("config-transfer-json").value=JSON.stringify(result,null,2);announceStatus("config-transfer-status","Secret-filtered configuration export ready.")}
 catch(error){announceStatus("config-transfer-status","Export failed: "+error.message)}
};
$("config-copy").onclick=async()=>{
 try{await navigator.clipboard.writeText($("config-transfer-json").value);announceStatus("config-transfer-status","Configuration JSON copied.")}
 catch(error){announceStatus("config-transfer-status","Clipboard unavailable; select and copy the JSON manually.")}
};
$("config-preview").onclick=async()=>{
 try{await previewConfigImport();announceStatus("config-transfer-status","Import validated. No settings have changed.")}
 catch(error){announceStatus("config-transfer-status","Import preview failed: "+error.message)}
};
$("config-apply").onclick=async()=>{
 try{
  const preview=await previewConfigImport();
  if(!await window.LocalCastUI.confirmAction("Apply this configuration? Changed settings: "+preview.summary.changed_settings.length+"; hardware changes: "+preview.summary.changed_hardware.length+". A verified safety backup will be created first. No service will restart."))return;
  const confirmation=window.prompt("Type IMPORT CONFIGURATION to confirm.");
  if(confirmation!=="IMPORT CONFIGURATION")return;
  const result=await api("/api/v1/config/import",{method:"POST",body:JSON.stringify({action:"apply",package:preview.packageData,confirmation})});
  announceStatus("config-transfer-status","Configuration imported. Safety backup: "+result.safety_checkpoint);
  $("config-transfer-summary").textContent=JSON.stringify(result.summary,null,2)+"\nRestart required: "+result.restart_required;
  await refreshHardware();await refreshPermissions();await refreshProfiles();await refreshCharacterProfile();
 }catch(error){announceStatus("config-transfer-status","Import failed: "+error.message)}
};
async function refreshGpuTelemetry(){
 if(!hasDashboardSession()||$("dashboard").classList.contains("hidden"))return;
 const root=$("hardware-gpu-telemetry");
 try{
  const result=await api("/api/v1/hardware/telemetry");
  root.replaceChildren();
  const selected=new Set((detectedHardware&&detectedHardware.desired&&detectedHardware.desired.inference_gpu_uuids)||[]);
  const gpus=Array.isArray(result.gpus)?result.gpus:[];
  if(!gpus.length){
   const empty=document.createElement("p");empty.className="muted";
   empty.textContent="No NVIDIA GPUs are present in the host inventory. Refresh host GPU discovery if this is unexpected.";
   root.appendChild(empty);
  }
  gpus.forEach(gpu=>{
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("strong");title.textContent=gpu.name||gpu.uuid;card.appendChild(title);
   const usage=document.createElement("p");usage.className="muted";
   usage.textContent="GPU utilisation: "+(gpu.utilization_gpu_pct===null?"N/A":gpu.utilization_gpu_pct.toFixed(0)+"%")+
    " · VRAM: "+(gpu.memory_used_mb===null?"N/A":gpu.memory_used_mb.toFixed(0)+" / "+(gpu.memory_total_mb===null?"N/A":gpu.memory_total_mb.toFixed(0))+" MiB");
   card.appendChild(usage);
   const thermal=document.createElement("p");thermal.className="muted";
   thermal.textContent="Temperature: "+(gpu.temperature_c===null?"N/A":gpu.temperature_c.toFixed(0)+" °C")+
    " · Power: "+(gpu.power_draw_w===null?"N/A":gpu.power_draw_w.toFixed(1)+" W")+
    (gpu.power_limit_w===null?"":" / "+gpu.power_limit_w.toFixed(1)+" W");
   card.appendChild(thermal);
   const status=document.createElement("p");status.className="muted";
   status.textContent="Telemetry: "+(gpu.telemetry_status||result.status||"unavailable");
   card.appendChild(status);
   const allocation=document.createElement("p");allocation.className="muted";
   allocation.textContent=selected.has(gpu.uuid)?"Selected for llama.cpp inference":"Not selected for inference · monitor only";
   card.appendChild(allocation);
   const uuid=document.createElement("p");uuid.className="muted";uuid.textContent=gpu.uuid;card.appendChild(uuid);
   root.appendChild(card);
  });
  announceStatus("hardware-gpu-telemetry-status","Telemetry "+(result.status||"unavailable")+
   (result.age_seconds===null||result.age_seconds===undefined?"":" · sample "+result.age_seconds+"s ago")+
   " · polling every 1s"+(result.error?" · "+result.error:""));
 }catch(error){
  announceStatus("hardware-gpu-telemetry-status","GPU telemetry unavailable: "+error.message);
 }
}
async function refreshHardware(){
 try{
  const result=await api("/api/v1/hardware",{timeoutMs:60000});
  const h=result.hardware;
  if(!h||!h.cpu||!h.memory||!h.gpu||!h.recommendations||!result.desired){throw new Error("Hardware API returned an incomplete detection snapshot.");}
  const gpuList=$("hardware-gpu-list");gpuList.replaceChildren();
  (h.gpus||[]).forEach(gpu=>{
   const label=document.createElement("label");label.className="hardware-gpu-option";
   const check=document.createElement("input");check.type="checkbox";check.value=gpu.uuid;check.checked=(result.desired.inference_gpu_uuids||[]).includes(gpu.uuid);
   const detail=document.createElement("span");detail.textContent=gpu.name+" · "+Math.round(gpu.memory_mb)+" MiB VRAM · "+Math.round(gpu.memory_free_mb)+" MiB free · "+gpu.uuid;
   label.append(check,detail);gpuList.appendChild(label);
  });
  if(!(h.gpus||[]).length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No host GPU inventory found. Run bash docker-detect-gpus.sh on the host, then refresh detection.";gpuList.appendChild(empty);}

  detectedHardware={...h,desired:result.desired,applied:result.applied,restart_required:result.restart_required,apply_command:result.apply_command,selected_model:result.selected_model,warnings:result.warnings||[]};
  $("hardware-detection").textContent=[
   "CPU: "+h.cpu.model+" · "+h.cpu.logical_cores+" logical cores",
   "Memory visible to backend: "+(h.memory.total_bytes?Math.round(h.memory.total_bytes/1024/1024)+" MiB":"unavailable"),
   "Container memory limit: "+(h.memory.container_limit_bytes?Math.round(h.memory.container_limit_bytes/1024/1024)+" MiB":"unavailable"),
   "Detected host GPUs: "+(h.gpus||[]).length,
   "GPU source: "+h.gpu.source,
   result.selected_model?"Selected GGUF: "+result.selected_model.name+" · "+(result.selected_model.architecture||"unknown")+" · "+(result.selected_model.quantization||"unknown")+" · context "+(result.selected_model.context_length||"unknown"):"No selected GGUF metadata available.",
   "",
   "Recommendation: "+h.recommendations.backend_mode+" · "+h.recommendations.cpu_threads+" CPU threads · "+h.recommendations.gpu_layers+" GPU layers · context "+h.recommendations.context_size+" · parallel "+h.recommendations.parallel,
   h.recommendations.reason,
   ...(result.warnings||[]).map(item=>"WARNING: "+item)
  ].join("\n");
  $("hardware-tuning").value=result.desired.tuning_mode||"automatic";
  $("hardware-mode").value=result.desired.backend_mode;
  $("hardware-threads").value=result.desired.cpu_threads;
  $("hardware-gpu-layers").value=result.desired.gpu_layers;
  $("hardware-context").value=result.desired.context_size;$("hardware-parallel").value=result.desired.parallel;
  const cudaOption=$("hardware-mode").querySelector('option[value="cuda"]');cudaOption.disabled=!h.gpu.available;cudaOption.textContent=h.gpu.available?"CUDA GPU offload":"CUDA GPU offload (no supported GPU detected)";
  applyHardwareTuningMode();
  announceStatus("hardware-apply-status","Desired: "+JSON.stringify(result.desired)+"\nApplied: "+JSON.stringify(result.applied)+"\nRestart required: "+(result.restart_required?"YES":"No")+(result.restart_required?"\nApply with the button below.":""));window.hardwareApplyPending=result.restart_required===true;$("hardware-apply-now").disabled=!window.hardwareApplyPending;
  announceStatus("hardware-status","Hardware profile loaded.");
 }catch(error){announceStatus("hardware-status","Hardware detection failed: "+error.message);$("hardware-detection").textContent="Configuration unavailable. GPU telemetry remains separate. Retry detection after checking backend logs."}
}
$("hardware-refresh").onclick=refreshHardware;
$("hardware-recommend").onclick=()=>{
 if(!detectedHardware)return;
 $("hardware-tuning").value="automatic";
 const r=detectedHardware.recommendations;
 $("hardware-mode").value=r.backend_mode;$("hardware-threads").value=r.cpu_threads;
 $("hardware-gpu-layers").value=r.gpu_layers;$("hardware-context").value=r.context_size;$("hardware-parallel").value=r.parallel;
 applyHardwareTuningMode();
};
function applyHardwareTuningMode(){
 const automatic=$("hardware-tuning").value==="automatic";
 const modeHelp=$("hardware-mode-help");
 if(modeHelp){const gpuAvailable=detectedHardware?.gpu?.available===true;modeHelp.textContent=!detectedHardware?"Refresh hardware detection to check CUDA availability.":!gpuAvailable?"CUDA is unavailable because no supported NVIDIA GPU is currently detected. CPU-only and automatic modes remain available.":automatic?"Automatic tuning selects the inference mode and locks manual controls. Choose Manual to edit these settings.":"Manual tuning is active. CUDA GPU offload is available because a supported NVIDIA GPU was detected."}
 for(const id of ["hardware-mode","hardware-threads","hardware-gpu-layers","hardware-context","hardware-parallel"])$(id).disabled=automatic;
 if(automatic&&detectedHardware){
  const r=detectedHardware.recommendations;
  const selected=[...$("hardware-gpu-list").querySelectorAll("input[type=checkbox]:checked")];
  $("hardware-mode").value=selected.length?"cuda":"cpu";$("hardware-threads").value=r.cpu_threads;
  $("hardware-gpu-layers").value=selected.length?(Number(r.gpu_layers)>0?r.gpu_layers:99):0;$("hardware-context").value=r.context_size;
  $("hardware-parallel").value=r.parallel;
 }
}
$("hardware-gpu-list").addEventListener("change",()=>{
 if($("hardware-tuning").value==="automatic")applyHardwareTuningMode();
});
$("hardware-tuning").onchange=applyHardwareTuningMode;
$("hardware-mode").onchange=()=>{
 if($("hardware-mode").value==="cpu")$("hardware-gpu-layers").value=0;
 else if($("hardware-mode").value==="cuda"&&Number($("hardware-gpu-layers").value)===0)$("hardware-gpu-layers").value=99;
};
$("hardware-save").onclick=async()=>{
 const payload={tuning_mode:$("hardware-tuning").value,backend_mode:$("hardware-mode").value,inference_gpu_uuids:[...$("hardware-gpu-list").querySelectorAll("input[type=checkbox]:checked")].map(item=>item.value),cpu_threads:Number($("hardware-threads").value),gpu_layers:Number($("hardware-gpu-layers").value),context_size:Number($("hardware-context").value),parallel:Number($("hardware-parallel").value)};
 try{const result=await api("/api/v1/hardware",{method:"POST",body:JSON.stringify(payload)});announceStatus("hardware-status","Settings saved. Use Apply inference settings to restart llama.cpp with confirmation.");window.hardwareApplyPending=result.restart_required===true;announceStatus("hardware-apply-status","Desired: "+JSON.stringify(result.desired)+"\nApplied: "+JSON.stringify(result.applied)+"\nRestart required: "+(result.restart_required?"YES":"No")+"\n"+(result.restart_required?"Apply with the button below.":"No apply is needed."));$("hardware-apply-now").disabled=!window.hardwareApplyPending;await refreshConfigurationOverview()}
 catch(error){announceStatus("hardware-status","Could not save hardware settings: "+error.message)}
};
$("hardware-apply-now").onclick=async()=>{
 if(!window.confirm("Apply the saved inference settings now? Only the llama.cpp container will be recreated. The chatbot may be unable to generate replies while it restarts."))return;
 const button=$("hardware-apply-now");button.disabled=true;button.textContent="Applying…";
 announceStatus("hardware-status","Applying inference settings on the host. This may take several minutes.");
 try{
  const result=await api("/api/v1/hardware/apply",{timeoutMs:930000,method:"POST",body:JSON.stringify({confirmation:"APPLY INFERENCE SETTINGS"})});
  announceStatus("hardware-status","Inference settings applied. llama.cpp is healthy.");
  announceStatus("hardware-apply-status","Applied configuration: "+JSON.stringify(result.applied)+"\nDesired configuration: "+JSON.stringify(result.desired)+"\nRestart required: "+(result.restart_required?"YES":"No")+(result.output?"\n\n"+result.output:""));
  await refreshHardware();await refreshConfigurationOverview();
 }catch(error){announceStatus("hardware-status","Inference apply failed: "+error.message);await refreshHardware()}
 finally{button.textContent="Apply inference settings…";button.disabled=!window.hardwareApplyPending}
};
// The former copy-host-command control was removed when inference apply became
// an in-dashboard, confirmed operation. Do not bind a handler to that retired ID.

async function refreshProfileTemplates(){
 try{const result=await api("/api/v1/profiles/templates");const select=$("profile-template");select.replaceChildren();const empty=document.createElement("option");empty.value="";empty.textContent="Choose a starting profile";select.appendChild(empty);(result.templates||[]).forEach(item=>{const option=document.createElement("option");option.value=item.name;option.textContent=item.name+" — "+item.description;select.appendChild(option)})}
 catch(error){announceStatus("profiles-status","Could not load profile templates: "+error.message)}
}
$("profile-create-template").onclick=async()=>{
 const name=$("profile-template").value;if(!name){announceStatus("profiles-status","Choose a built-in template first.");return}
 try{const result=await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"template",name})});$("profile-select").value=result.profile.id;$("profile-name").value=result.profile.name;announceStatus("profiles-status","Created "+name+" profile. Review it before applying.");await refreshProfiles();await loadSelectedProfile()}
 catch(error){announceStatus("profiles-status","Could not create template: "+error.message)}
};
let setupOverview=null;
function characterListValue(id){return $(id).value.split("\n").map(item=>item.trim()).filter(Boolean)}
function characterExamplesValue(){
 return $("character-examples").value.split(/\n---+\n/).map(block=>block.trim()).filter(Boolean).map(block=>{
  const lines=block.split("\n");const user=lines.find(line=>line.startsWith("User:"));const character=lines.find(line=>line.startsWith("Companion:"));
  if(!user||!character)throw new Error("Each example block must contain one User: line and one Companion: line.");
  return {user:user.slice(5).trim(),character:character.slice(9).trim()};
 });
}
function renderCharacterExamples(examples){
 $("character-examples").value=(examples||[]).map(item=>"User: "+item.user+"\nCompanion: "+item.character).join("\n---\n");
}
function characterProfileValue(){return {name:$("character-name").value,short_description:$("character-short").value,description:$("character-description").value,backstory:$("character-backstory").value,voice_style:$("character-voice").value,vocabulary:$("character-vocabulary").value,catchphrases:characterListValue("character-catchphrases"),avoid_phrases:characterListValue("character-avoid"),likes:characterListValue("character-likes"),dislikes:characterListValue("character-dislikes"),interests:characterListValue("character-interests"),boundaries:characterListValue("character-boundaries"),examples:characterExamplesValue()};}
async function refreshNamedCharacters(preferredId){try{const result=await api("/api/v1/character/profiles");const select=$("character-library-select");const previous=preferredId||select.value;select.replaceChildren();const empty=document.createElement("option");empty.value="";empty.textContent="Choose a saved character";select.appendChild(empty);(result.characters||[]).forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.name+(item.description?" · "+item.description:"");select.appendChild(option)});if((result.characters||[]).some(item=>item.id===previous))select.value=previous;announceStatus("character-library-status",(result.characters||[]).length+" saved character(s) in your library.")}catch(error){announceStatus("character-library-status","Saved character library unavailable: "+error.message)}}
async function refreshCharacterProfile(){try{const result=await api("/api/v1/character/profile");const p=result.profile;$("character-name").value=p.name;$("character-short").value=p.short_description;$("character-description").value=p.description;$("character-backstory").value=p.backstory;$("character-voice").value=p.voice_style;$("character-vocabulary").value=p.vocabulary;$("character-catchphrases").value=p.catchphrases.join("\n");$("character-avoid").value=p.avoid_phrases.join("\n");$("character-likes").value=p.likes.join("\n");$("character-dislikes").value=p.dislikes.join("\n");$("character-interests").value=p.interests.join("\n");$("character-boundaries").value=p.boundaries.join("\n");renderCharacterExamples(p.examples);const select=$("character-profile-versions");const previous=select.value;select.replaceChildren();const empty=document.createElement("option");empty.value="";empty.textContent="Previous versions";select.appendChild(empty);(result.versions||[]).forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.created_at+" · "+item.name;select.appendChild(option)});if((result.versions||[]).some(item=>item.id===previous))select.value=previous;announceStatus("character-profile-status","Active character loaded · "+(result.versions||[]).length+" previous version(s).");await refreshNamedCharacters()}catch(error){announceStatus("character-profile-status","Character profile unavailable: "+error.message)}}
$("character-profile-refresh").onclick=refreshCharacterProfile;
$("character-profile-save").onclick=async()=>{try{const profile=characterProfileValue();const result=await api("/api/v1/character/profile",{method:"POST",body:JSON.stringify(profile)});const selected=$("character-library-select").value;if(selected){await api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"save",character_id:selected,profile})});await refreshNamedCharacters(selected)}announceStatus("character-profile-status","Active character profile saved. Previous versions retained: "+result.versions.length+".")}catch(error){announceStatus("character-profile-status","Character profile was not saved: "+error.message)}};
$("character-library-create").onclick=async()=>{try{const profile=characterProfileValue();const result=await api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"create",profile})});await refreshNamedCharacters(result.id);announceStatus("character-library-status","Saved new character: "+profile.name+".")}catch(error){announceStatus("character-library-status","Could not create character: "+error.message)}};
$("character-library-save").onclick=async()=>{const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to update.");return}try{await api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"save",character_id:id,profile:characterProfileValue()})});await refreshNamedCharacters(id);announceStatus("character-library-status","Saved character updated.")}catch(error){announceStatus("character-library-status","Could not update character: "+error.message)}};
$("character-library-load").onclick=async()=>{const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to load.");return}try{const result=await api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"load",character_id:id})});await refreshCharacterProfile();$("character-library-select").value=id;announceStatus("character-library-status","Loaded "+result.profile.name+" as active. Previous active profile retained in version history.")}catch(error){announceStatus("character-library-status","Could not load character: "+error.message)}};
$("character-library-delete").onclick=async()=>{const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to delete.");return}const name=$("character-library-select").selectedOptions[0]?.textContent||"this character";if(!await window.LocalCastUI.confirmAction("Delete "+name+" from the saved character library? The active profile and version history are not changed."))return;try{await api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"delete",character_id:id})});await refreshNamedCharacters();announceStatus("character-library-status","Saved character deleted. The active profile was not changed.")}catch(error){announceStatus("character-library-status","Could not delete character: "+error.message)}};
$("character-library-export").onclick=async()=>{const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to export.");return}try{const exportDocument=await api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"export",character_id:id})});const blob=new Blob([JSON.stringify(exportDocument,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download=(exportDocument.profile.name||"character").trim().replace(/[^a-z0-9._-]+/gi,"-").replace(/^-+|-+$/g,"").toLowerCase()+"-character.json";link.click();URL.revokeObjectURL(url);announceStatus("character-library-status","Character exported as a portable JSON file.")}catch(error){announceStatus("character-library-status","Could not export character: "+error.message)}};
$("character-library-import").onclick=()=> $("character-library-import-file").click();
$("character-library-import-file").onchange=async event=>{const file=event.target.files&&event.target.files[0];if(!file)return;try{if(file.size>262144)throw new Error("Character import files must be 256 KB or smaller.");const importedDocument=JSON.parse(await file.text());const result=await api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"import",document:importedDocument})});await refreshNamedCharacters(result.id);announceStatus("character-library-status","Imported "+(importedDocument.profile&&importedDocument.profile.name||"character")+" as a new saved character. The active character was not changed.")}catch(error){announceStatus("character-library-status","Could not import character: "+error.message)}finally{event.target.value=""}};
$("character-profile-reset").onclick=async()=>{if(!await window.LocalCastUI.confirmAction("Restore the default companion character profile? The current profile will be saved as a previous version."))return;const profile={name:"Companion",short_description:"",description:"",backstory:"",voice_style:"",vocabulary:"",catchphrases:[],avoid_phrases:[],likes:[],dislikes:[],interests:[],boundaries:[],examples:[]};try{await api("/api/v1/character/profile",{method:"POST",body:JSON.stringify(profile)});await refreshCharacterProfile();announceStatus("character-profile-status","Default character profile restored; previous version retained.")}catch(error){announceStatus("character-profile-status","Could not restore defaults: "+error.message)}};
$("character-profile-restore").onclick=async()=>{const id=$("character-profile-versions").value;if(!id){announceStatus("character-profile-status","Select a previous version first.");return}const confirmation=window.prompt("Type RESTORE CHARACTER VERSION "+id+" to restore this version.");if(confirmation!=="RESTORE CHARACTER VERSION "+id)return;try{await api("/api/v1/character/profile/restore",{method:"POST",body:JSON.stringify({version_id:id,confirmation})});await refreshCharacterProfile();announceStatus("character-profile-status","Previous character profile restored.")}catch(error){announceStatus("character-profile-status","Restore failed: "+error.message)}};
async function refreshPromptDrafts(){
 try{const result=await api("/api/v1/prompt-drafts");const select=$("prompt-draft-select");const previous=select.value;select.replaceChildren();const empty=document.createElement("option");empty.value="";empty.textContent="Choose a draft";select.appendChild(empty);(result.drafts||[]).forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.name+" · v"+(item.version||1);select.appendChild(option)});if((result.drafts||[]).some(item=>item.id===previous))select.value=previous;announceStatus("prompt-status",(result.drafts||[]).length+" saved prompt draft(s).")}
 catch(error){announceStatus("prompt-status","Could not load prompt drafts: "+error.message)}
}
function promptLabOverrides(instructions){
 return {
  custom_instructions:instructions,
  personality_state:$("state").value,
  personality_preset:$("preset").value,
  personality_intensity:Number($("intensity").value),
  humour_level:Number($("humour").value),
  trait_curiosity:Number($("trait_curiosity").value),
  trait_humour:Number($("trait_humour").value),
  trait_enthusiasm:Number($("trait_enthusiasm").value),
  trait_sarcasm:Number($("trait_sarcasm").value),
  trait_friendliness:Number($("trait_friendliness").value),
  trait_eccentricity:Number($("trait_eccentricity").value),
  response_length:$("response-length").value,
  temperature:Number($("temperature").value),
  top_p:Number($("top-p").value),
  top_k:Number($("top-k").value),
  repeat_penalty:Number($("repeat-penalty").value),
  num_predict:Number($("num-predict").value),
  context_messages:Number($("context-messages").value),
  inference_timeout:Number($("inference-timeout").value),
  model:$("model-id").value.trim()
 };
}
async function runPromptPreview(candidate){
 const instructions=$("prompt-"+candidate.toLowerCase()).value;
 const result=await api("/api/v1/personality/preview",{method:"POST",body:JSON.stringify({message:$("prompt-lab-message").value,overrides:promptLabOverrides(instructions)})});
 $("prompt-output-"+candidate.toLowerCase()).textContent=result.preview+"\n\nModel: "+result.model+"\nEffective settings: "+JSON.stringify(result.effective_settings);
 $("prompt-effective-"+candidate.toLowerCase()).textContent=result.effective_prompt;
 return result;
}
$("prompt-preview-a").onclick=async()=>{try{announceStatus("prompt-status","Generating candidate A locally…");await runPromptPreview("A");announceStatus("prompt-status","Candidate A preview ready; nothing was sent to chat.")}catch(error){announceStatus("prompt-status","Candidate A failed: "+error.message)}};
$("prompt-preview-b").onclick=async()=>{try{announceStatus("prompt-status","Generating candidate B locally…");await runPromptPreview("B");announceStatus("prompt-status","Candidate B preview ready; nothing was sent to chat.")}catch(error){announceStatus("prompt-status","Candidate B failed: "+error.message)}};
$("prompt-compare").onclick=async()=>{
 try{announceStatus("prompt-status","Comparing both candidates locally…");const first=await runPromptPreview("A");const second=await runPromptPreview("B");announceStatus("prompt-status","Both previews generated sequentially with model "+first.model+"; neither was sent to chat.")}
 catch(error){announceStatus("prompt-status","Prompt comparison failed: "+error.message)}
};
$("prompt-save").onclick=async()=>{
 try{const overrides=promptLabOverrides($("prompt-a").value);const result=await api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"create",name:$("prompt-draft-name").value,overrides})});$("prompt-draft-select").value=result.draft.id;announceStatus("prompt-status","Prompt draft saved.");await refreshPromptDrafts()}
 catch(error){announceStatus("prompt-status","Could not save prompt draft: "+error.message)}
};
$("prompt-load").onclick=async()=>{
 const id=$("prompt-draft-select").value;if(!id){announceStatus("prompt-status","Select a prompt draft first.");return}
 try{const result=await api("/api/v1/prompt-drafts/"+encodeURIComponent(id));const d=result.draft;$("prompt-draft-name").value=d.name;$("prompt-a").value=d.overrides.custom_instructions||"";const versions=$("prompt-version-select");versions.replaceChildren();(d.history||[]).slice().reverse().forEach(item=>{const option=document.createElement("option");option.value=String(item.version);option.textContent="Version "+item.version+" · "+new Date(item.updated_at).toLocaleString();versions.appendChild(option)});if(!(d.history||[]).length){const option=document.createElement("option");option.value="";option.textContent="No previous versions";versions.appendChild(option)}for(const [key,value] of Object.entries(d.overrides)){const target={personality_state:"state",personality_preset:"preset",personality_intensity:"intensity",humour_level:"humour",trait_curiosity:"trait_curiosity",trait_humour:"trait_humour",trait_enthusiasm:"trait_enthusiasm",trait_sarcasm:"trait_sarcasm",trait_friendliness:"trait_friendliness",trait_eccentricity:"trait_eccentricity",response_length:"response-length",temperature:"temperature",top_p:"top-p",top_k:"top-k",repeat_penalty:"repeat-penalty",num_predict:"num-predict",context_messages:"context-messages",inference_timeout:"inference-timeout",model:"model-id"}[key];if(target&&$(target))$(target).value=value}
 announceStatus("prompt-status","Draft loaded into the laboratory controls; it has not been applied to live settings.")}
 catch(error){announceStatus("prompt-status","Could not load prompt draft: "+error.message)}
};
$("prompt-use-a").onclick=()=>{$("custom-instructions").value=$("prompt-a").value;announceStatus("prompt-status","Candidate A copied into Personality settings. Save personality to persist it.")};
$("prompt-update").onclick=async()=>{
 const id=$("prompt-draft-select").value;if(!id){announceStatus("prompt-status","Select a prompt draft first.");return}
 try{
  const overrides=promptLabOverrides($("prompt-a").value);
  const result=await api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"update",draft_id:id,name:$("prompt-draft-name").value,overrides})});
  announceStatus("prompt-status","Draft updated to version "+result.draft.version+"; previous version retained.");
  await refreshPromptDrafts();await $("prompt-load").onclick();
 }catch(error){announceStatus("prompt-status","Could not update prompt draft: "+error.message)}
};
$("prompt-restore-version").onclick=async()=>{
 const id=$("prompt-draft-select").value;const version=Number($("prompt-version-select").value);
 if(!id||!version){announceStatus("prompt-status","Select a draft and one of its previous versions first.");return}
 const confirmation=window.prompt("Type RESTORE PROMPT "+id+" VERSION "+version+" to restore this version as a new current version.");
 if(confirmation!=="RESTORE PROMPT "+id+" VERSION "+version)return;
 try{
  const result=await api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"restore",draft_id:id,version,confirmation})});
  announceStatus("prompt-status","Restored draft content as version "+result.draft.version+".");
  await refreshPromptDrafts();await $("prompt-load").onclick();
 }catch(error){announceStatus("prompt-status","Could not restore prompt version: "+error.message)}
};
$("prompt-delete").onclick=async()=>{
 const id=$("prompt-draft-select").value;if(!id){announceStatus("prompt-status","Select a prompt draft first.");return}
 const confirmation=window.prompt("Type DELETE PROMPT "+id+" to delete this draft.");
 if(confirmation!=="DELETE PROMPT "+id)return;
 try{await api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"delete",draft_id:id,confirmation})});$("prompt-draft-select").value="";await refreshPromptDrafts();announceStatus("prompt-status","Prompt draft deleted.")}
 catch(error){announceStatus("prompt-status","Could not delete prompt draft: "+error.message)}
};
async function refreshSetup(){
 announceStatus("setup-status","Checking setup…");
 try{
  const result=await api("/api/v1/setup");setupOverview=result.setup;
  const root=$("setup-steps");root.replaceChildren();
  setupOverview.steps.forEach(step=>{
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("strong");title.textContent=step.title+" · "+step.state.toUpperCase();card.appendChild(title);
   const detail=document.createElement("p");detail.className="muted";detail.textContent=step.detail;card.appendChild(detail);
   const open=document.createElement("button");open.className="secondary";open.textContent="Open section";open.onclick=()=>activateTab(step.tab);card.appendChild(open);
   root.appendChild(card);
  });
  $("setup-warnings").textContent=(setupOverview.existing_installation?"Existing installation detected. Current settings and data will not be overwritten.\n":"New installation detected.\n")+
   (setupOverview.completed?"Setup was marked complete "+(setupOverview.completed_at||"")+".\n":"Setup is not marked complete.\n")+
   (setupOverview.warnings.length?setupOverview.warnings.map(item=>"- "+item).join("\n"):"All required setup steps are ready.")+
   "\n\n"+setupOverview.note;
  $("setup-complete").disabled=!setupOverview.required_ready||setupOverview.completed;
  $("setup-reopen").disabled=!setupOverview.completed;
  announceStatus("setup-status",setupOverview.completed?"Setup complete":setupOverview.required_ready?"Required steps ready · optional steps may be skipped":"Some required steps need attention");
 }catch(error){announceStatus("setup-status","Setup preflight failed: "+error.message)}
}
$("setup-refresh").onclick=refreshSetup;
$("setup-inference-test").onclick=async()=>{
 $("setup-inference-result").textContent="Generating a local-only preview; nothing will be sent to chat…";
 try{const result=await api("/api/v1/personality/preview",{method:"POST",body:JSON.stringify({message:"For the setup check, introduce yourself in one short, friendly sentence."})});$("setup-inference-result").textContent=result.preview+"\n\nModel: "+result.model}
 catch(error){$("setup-inference-result").textContent="Local inference preview failed: "+error.message}
};
$("setup-offline-test").onclick=()=>activateTab("system");
$("setup-event-preview").onclick=async()=>{
 $("setup-event-preview-result").textContent="Generating a synthetic OBS scene-change reaction locally; no event will be sent to Streamer.bot…";
 try{
  const result=await api("/api/v1/setup",{method:"POST",body:JSON.stringify({action:"offline_event_preview"})});
  $("setup-event-preview-result").textContent=result.preview+"\\n\\nEvent: "+result.event_type+" · Scene: "+result.scene_name+"\\nNo public output, Streamer.bot action, viewer-history write or live stream-state change occurred.";
 }catch(error){$("setup-event-preview-result").textContent="Offline event-reaction preview failed: "+error.message}
};

$("setup-complete").onclick=async()=>{
 if(!setupOverview||!setupOverview.required_ready)return;
 const confirmation=window.prompt("Type COMPLETE SETUP to mark this installation configured.");
 if(confirmation!=="COMPLETE SETUP")return;
 try{await api("/api/v1/setup",{method:"POST",body:JSON.stringify({action:"complete",confirmation})});await refreshSetup()}
 catch(error){announceStatus("setup-status","Could not complete setup: "+error.message)}
};
$("setup-reopen").onclick=async()=>{
 const confirmation=window.prompt("Type REOPEN SETUP to resume the wizard.");
 if(confirmation!=="REOPEN SETUP")return;
 try{await api("/api/v1/setup",{method:"POST",body:JSON.stringify({action:"reopen",confirmation})});await refreshSetup()}
 catch(error){announceStatus("setup-status","Could not reopen setup: "+error.message)}
};
async function refreshProfiles(){
 try{
  const result=await api("/api/v1/profiles");const select=$("profile-select");const previous=select.value;
  select.replaceChildren();const empty=document.createElement("option");empty.value="";empty.textContent="Choose a profile";select.appendChild(empty);
  (result.profiles||[]).forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.name+(item.active?" · active":"");select.appendChild(option)});
  if((result.profiles||[]).some(item=>item.id===previous))select.value=previous;
  announceStatus("profiles-status",(result.profiles||[]).length+" profile(s) available.");
  if(select.value)await loadSelectedProfile();
 }catch(error){announceStatus("profiles-status","Could not load profiles: "+error.message)}
}
async function loadSelectedProfile(){
 const id=$("profile-select").value;if(!id)return;
 try{const result=await api("/api/v1/profiles/"+encodeURIComponent(id));const p=result.profile;$("profile-name").value=p.name;$("profile-json").value=JSON.stringify({name:p.name,settings:p.settings,hardware:p.hardware||{},character_profile:p.character_profile||{},model_parameters:p.model_parameters||{}},null,2)}
 catch(error){announceStatus("profiles-status","Could not load profile: "+error.message)}
}
$("profiles-refresh").onclick=refreshProfiles;
$("profile-select").onchange=loadSelectedProfile;
$("profile-create").onclick=async()=>{
 try{const result=await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"create",name:$("profile-name").value})});$("profile-select").value=result.profile.id;announceStatus("profiles-status","Profile saved.");await refreshProfiles();await loadSelectedProfile()}
 catch(error){announceStatus("profiles-status","Could not save profile: "+error.message)}
};
$("profile-update").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 try{await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"update",profile_id:id,name:$("profile-name").value})});announceStatus("profiles-status","Selected profile updated from current settings.");await refreshProfiles()}
 catch(error){announceStatus("profiles-status","Could not update profile: "+error.message)}
};
$("profile-duplicate").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 try{const result=await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"duplicate",profile_id:id,name:$("profile-name").value})});$("profile-select").value=result.profile.id;announceStatus("profiles-status","Profile duplicated.");await refreshProfiles()}
 catch(error){announceStatus("profiles-status","Could not duplicate profile: "+error.message)}
};
$("profile-apply").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 try{
  const preview=await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"preview",profile_id:id})});
  const summary=preview.summary;
  $("profile-summary").textContent="Profile: "+preview.profile.name+"\nChanged settings: "+(summary.changed_keys.join(", ")||"none")+"\nHardware changes: "+((summary.hardware_changed_keys||[]).join(", ")||"none")+"\nRestart-required: "+(summary.restart_required_keys.join(", ")||"none")+"\nEffect: "+summary.takes_effect;
  if(!await window.LocalCastUI.confirmAction("Apply profile "+preview.profile.name+"?\nChanged: "+(summary.changed_keys.join(", ")||"none")+"\nHardware: "+((summary.hardware_changed_keys||[]).join(", ")||"none")+"\nRestart required for: "+(summary.restart_required_keys.join(", ")||"none")+". No services will be restarted automatically."))return;
  const confirmation=window.prompt("Type APPLY PROFILE "+id+" to confirm.");
  if(confirmation!=="APPLY PROFILE "+id){announceStatus("profiles-status","Profile apply cancelled.");return}
  const applied=await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"apply",profile_id:id,confirmation})});
  announceStatus("profiles-status","Profile applied. Review the summary; restart only the affected runtime when ready.");
  $("profile-summary").textContent=JSON.stringify(applied.summary,null,2);await refreshProfiles();await refreshConfigurationOverview();
 }catch(error){announceStatus("profiles-status","Could not apply profile: "+error.message)}
};
$("profile-delete").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 const confirmation=window.prompt("Type DELETE PROFILE "+id+" to permanently delete this profile.");
 if(confirmation!=="DELETE PROFILE "+id){announceStatus("profiles-status","Profile deletion cancelled.");return}
 try{await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"delete",profile_id:id,confirmation})});announceStatus("profiles-status","Profile deleted.");$("profile-select").value="";$("profile-json").value="";await refreshProfiles()}
 catch(error){announceStatus("profiles-status","Could not delete profile: "+error.message)}
};
$("profile-export").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 try{const result=await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"export",profile_id:id})});$("profile-json").value=JSON.stringify(result.profile,null,2);announceStatus("profiles-status","Secret-free profile export ready to copy.")}
 catch(error){announceStatus("profiles-status","Could not export profile: "+error.message)}
};
$("profile-import").onclick=async()=>{
 try{const profile=JSON.parse($("profile-json").value);const result=await api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"import",profile})});$("profile-select").value=result.profile.id;announceStatus("profiles-status","Profile imported.");await refreshProfiles();await loadSelectedProfile()}
 catch(error){announceStatus("profiles-status","Import failed: "+error.message)}
};
async function refreshCapabilities(){
 try{
  const result=await api("/api/v1/capabilities");const root=$("capabilities-list");root.replaceChildren();
  (result.capabilities||[]).forEach(item=>{
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("strong");title.textContent=item.title+" · "+item.state.toUpperCase()+" · v"+(item.capability_version||"unknown");card.appendChild(title);
   const detail=document.createElement("p");detail.className="muted";detail.textContent=item.description;card.appendChild(detail);
   if(item.blocked_reason){const reason=document.createElement("p");reason.className="muted";reason.textContent="Blocked: "+item.blocked_reason;card.appendChild(reason)}
   const deps=document.createElement("p");deps.className="muted";deps.textContent="Dependencies: "+(item.dependencies.length?item.dependencies.join(", "):"none");card.appendChild(deps);
   const scope=document.createElement("p");scope.className="muted";scope.textContent="Permission scope: "+(item.permission_scope||"not specified");card.appendChild(scope);
   const support=document.createElement("p");support.className="muted";support.textContent="Supported: "+(item.supported?"Yes":"No")+(item.implementation_evidence&&item.implementation_evidence.module?" · Implementation: "+item.implementation_evidence.module+" · Regression coverage: "+item.implementation_evidence.tests:"");card.appendChild(support);
   const manifest=document.createElement("p");manifest.className="muted";manifest.textContent="Capability type: "+(item.capability_type||"unknown")+" · required permissions: "+((item.required_permissions||[]).join(", ")||"none");card.appendChild(manifest);
   const compatibility=document.createElement("p");compatibility.className="muted";compatibility.textContent="Compatible app versions: "+((item.compatibility&&item.compatibility.minimum_app_version)||"unknown")+" – "+((item.compatibility&&item.compatibility.maximum_app_version)||"unknown");card.appendChild(compatibility);
   const health=document.createElement("p");health.className="muted";health.textContent="Health: "+(item.health||"unknown")+" · "+(item.configured?"configured":"not configured");card.appendChild(health);
   if(item.last_successful_operation){const last=document.createElement("p");last.className="muted";last.textContent="Last successful operation: "+item.last_successful_operation;card.appendChild(last)}
   const action=document.createElement("button");action.className="secondary";action.textContent="Open "+item.control;action.onclick=()=>activateTab(item.control==="Models"?"models":item.control==="Streamer.bot"?"streamerbot":"system");card.appendChild(action);
   root.appendChild(card);
  });
  $("capabilities-discovered").textContent="Streamer.bot discovery: "+result.discovery_status+"\nDiscovered capability names: "+(result.discovered_capability_names||[]).join(", ");
  announceStatus("capabilities-status",(result.capabilities||[]).length+" capabilities inspected.");
 }catch(error){announceStatus("capabilities-status","Capability inspection failed: "+error.message)}
}
$("capabilities-refresh").onclick=refreshCapabilities;
$("capabilities-check").onclick=async()=>{
 announceStatus("capabilities-status","Checking local inference and Streamer.bot reachability…");
 try{const result=await api("/api/v1/diagnostics");await refreshCapabilities();announceStatus("capabilities-status","Safe checks completed: "+result.overall+". No messages or actions were sent.")}
 catch(error){announceStatus("capabilities-status","Safe connection checks failed: "+error.message)}
};
async function refreshPermissions(){
 try{
  const result=await api("/api/v1/permissions");const p=result.permissions;
  $("permission-chat-output").checked=p.chat_output.enabled!==false;
  $("permission-event-reactions").checked=p.event_reactions.enabled===true;
  $("permission-actions").checked=p.streamerbot_actions.enabled===true;
  $("permission-proactive").checked=p.proactive_messages.enabled===true;
  $("permission-viewer-memory").checked=p.viewer_memory_writes.enabled===true;
  $("permission-stream-memory").checked=p.stream_memory.enabled===true;
  $("permissions-summary").textContent=[
   "Chat output: "+(p.chat_output.enabled?"enabled":"disabled")+" ("+p.chat_output.platform+")",
   "Event reactions: "+(p.event_reactions.enabled?"enabled":"disabled")+" · "+p.event_reactions.selected_event_count+" selected response event(s)",
   "Streamer.bot actions: "+(p.streamerbot_actions.enabled?"enabled":"disabled")+" · "+p.streamerbot_actions.allowlisted_action_count+" allowlisted action(s) · confirmation required",
   "Proactive messages: "+(p.proactive_messages.enabled?"enabled":"disabled"),
   "Viewer memory writes: "+(p.viewer_memory_writes.enabled?"enabled":"disabled")+" · retention "+p.viewer_memory_writes.retention_days+" day(s)",
   "Temporary stream memory: "+(p.stream_memory.enabled?"enabled":"disabled"),
   "Offline test mode: "+(p.offline_test_mode.enabled?"enabled":"disabled"),
   "Emergency stop: "+(p.emergency_stop.enabled?"ACTIVE":"inactive")
  ].join("\n");
  announceStatus("permissions-status","Permissions loaded.");
 }catch(error){announceStatus("permissions-status","Could not load permissions: "+error.message)}
}
$("permissions-refresh").onclick=refreshPermissions;
$("permissions-save").onclick=async()=>{
 const payload={
  chat_output_enabled:$("permission-chat-output").checked,
  event_reactions_enabled:$("permission-event-reactions").checked,
  action_execution_enabled:$("permission-actions").checked,
  proactive_enabled:$("permission-proactive").checked,
  viewer_memory_enabled:$("permission-viewer-memory").checked,
  stream_memory_enabled:$("permission-stream-memory").checked
 };
 try{await api("/api/v1/settings",{method:"POST",body:JSON.stringify(payload)});announceStatus("permissions-status","Permission settings saved.");await refreshPermissions()}
 catch(error){announceStatus("permissions-status","Save failed: "+error.message)}
};
let emergencyStopEnabled=false;
async function refreshEmergencyStop(){
 try{
  const state=await api("/api/v1/emergency-stop");
  emergencyStopEnabled=state.enabled===true;
  announceStatus("emergency-stop-status",emergencyStopEnabled?"ACTIVE — outbound effects blocked":"Inactive — normal permissions apply");
  $("emergency-stop-banner").hidden=!emergencyStopEnabled;
  $("emergency-stop-status").className=emergencyStopEnabled?"bad":"ok";
  $("emergency-stop-toggle").textContent=emergencyStopEnabled?"Clear emergency stop…":"Activate emergency stop…";
  $("emergency-stop-help").textContent=emergencyStopEnabled?"The stop is persisted in the application data volume and survives reconnects, runtime restarts and configuration changes.":"Emergency stop is not active.";
 }catch(error){announceStatus("emergency-stop-status","Status unavailable: "+error.message)}
}
$("emergency-stop-refresh").onclick=refreshEmergencyStop;
$("emergency-stop-open").onclick=()=>activateTab("system");
$("emergency-stop-toggle").onclick=async()=>{
 const enabled=!emergencyStopEnabled;
 const phrase=enabled?"ENABLE EMERGENCY STOP":"CLEAR EMERGENCY STOP";
 if(!await window.LocalCastUI.confirmAction(enabled?"Immediately block all outbound messages and external actions?":"Clearing the stop re-enables normal outbound permissions for future events. Continue?"))return;
 const typed=window.prompt("Type "+phrase+" to confirm.");
 if(typed!==phrase){$("emergency-stop-help").textContent="No change made; confirmation did not match.";return}
 const button=$("emergency-stop-toggle");button.disabled=true;
 try{
  await api("/api/v1/emergency-stop",{method:"POST",body:JSON.stringify({enabled,confirmation:phrase})});
  await refreshEmergencyStop();
  $("emergency-stop-help").textContent=enabled?"Emergency stop is active. Queued work was discarded; pending external effects are blocked.":"Emergency stop cleared. No queued messages were replayed.";
 }catch(error){$("emergency-stop-help").textContent="Could not change emergency stop: "+error.message}
 finally{button.disabled=false}
};
async function refreshDiagnostics(){
 announceStatus("diagnostics-status","Checking…");
 try{
  const report=await api("/api/v1/diagnostics");
  const lines=[
   "Overall: "+report.overall,
   "",
   ...Object.entries(report.components).map(([name,value])=>name+": "+value.state+(value.last_error_type?" ("+value.last_error_type+")":"")),
   "",
   "Detected hardware and inference allocation:",
   JSON.stringify(report.hardware||{},null,2),
   "",
   "Resources:",
   JSON.stringify(report.resources,null,2),
   "",
   "Inference metrics (aggregate):",
   JSON.stringify(report.inference_metrics||{},null,2),
   ...(report.bottlenecks||[]).map(item=>"Bottleneck: "+item),
   "",
   "Recent errors (sanitized):",
   ...(report.recent_errors||[]).map(item=>(item.observed_at||"time unavailable")+" · "+item.severity+" · "+item.component+" · "+item.error_type+" · "+item.remediation),
   "",
   "Recent safe events:",
   ...(report.recent_events||[]).map(event=>(event.timestamp?event.timestamp+" ":"")+event.event),
   "",
   "Warnings:",
   ...(report.warnings||[]).map(item=>"- "+item),
  ];
  $("diagnostics-output").textContent=lines.join("\n");
  announceStatus("diagnostics-status","Updated "+new Date(report.generated_at).toLocaleTimeString()+" · "+report.overall);
 }catch(error){announceStatus("diagnostics-status","Diagnostic check failed: "+error.message)}
}
$("diagnostics-refresh").onclick=refreshDiagnostics;
$("diagnostics-copy").onclick=async()=>{
 try{await navigator.clipboard.writeText($("diagnostics-output").textContent);announceStatus("diagnostics-status","Diagnostic report copied.")}
 catch(error){announceStatus("diagnostics-status","Clipboard unavailable; select and copy the report manually.")}
};
async function refreshBackups(){
 const root=$("backup-list");root.replaceChildren();announceStatus("backup-status","Loading…");
 try{
  const data=await api("/api/v1/backups");
  if(!data.backups.length){announceStatus("backup-status","No backups yet.");return}
  data.backups.forEach(item=>{
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("strong");title.textContent=item.filename;card.appendChild(title);
   const detail=document.createElement("p");detail.className="muted";
   detail.textContent=(item.created_at?new Date(item.created_at).toLocaleString():"Date unavailable")+" · "+item.file_count+" files · "+(item.size_bytes/1024/1024).toFixed(2)+" MB · application data only · models excluded";
   card.appendChild(detail);
   const actions=document.createElement("div");actions.className="row";
   const inspect=document.createElement("button");inspect.className="secondary";inspect.textContent="Inspect";
   inspect.onclick=async()=>{try{const info=await api("/api/v1/backups/inspect?filename="+encodeURIComponent(item.filename));const b=info.backup;const lines=b.files.map(file=>file.path+" ("+file.size_bytes+" bytes)").join("\n");announceStatus("backup-status","Verified "+b.file_count+" files in "+b.filename+".\n"+lines)}catch(error){announceStatus("backup-status","Inspection failed: "+error.message)}};
   const restore=document.createElement("button");restore.className="secondary";restore.textContent="Restore…";
   restore.onclick=async()=>{
    try{
     const info=await api("/api/v1/backups/inspect?filename="+encodeURIComponent(item.filename));
     const b=info.backup;
     if(!await window.LocalCastUI.confirmAction("Restore "+b.filename+"? This replaces application settings, memory and continuity data with this "+b.file_count+"-file snapshot. A safety checkpoint will be created first. Models and existing backups are preserved."))return;
     const runtime=await api("/api/v1/runtime");
     if(runtime.runtime&&runtime.runtime.running){announceStatus("backup-status","Stop the companion runtime before restoring. The dashboard/backend will remain available.");return}
     const typed=window.prompt("Type RESTORE BACKUP "+item.filename+" to confirm. No service will be restarted automatically.");
     if(typed!=="RESTORE BACKUP "+item.filename){announceStatus("backup-status","Restore cancelled.");return}
     restore.disabled=true;announceStatus("backup-status","Creating safety checkpoint and restoring…");
     const result=await api("/api/v1/backups/restore",{method:"POST",body:JSON.stringify({filename:item.filename,confirmation:typed})});
     announceStatus("backup-status","Restored "+result.restore.file_count+" files. Safety checkpoint: "+result.restore.safety_checkpoint+". Review settings, then start the chatbot runtime when ready.");
     await refreshBackups();
    }catch(error){announceStatus("backup-status","Restore failed: "+error.message)}
    finally{restore.disabled=false}
   };
   actions.append(inspect,restore);card.appendChild(actions);root.appendChild(card);
  });
  announceStatus("backup-status",data.backups.length+" verified backup(s).");
 }catch(error){announceStatus("backup-status",error.message)}
}
async function refreshBackupSchedule(){
 try{
  const result=await api("/api/v1/backups/schedule");const s=result.schedule;
  $("backup-schedule-enabled").checked=s.enabled===true;
  $("backup-schedule-interval").value=String(s.interval_hours);
  $("backup-schedule-retention").value=String(s.retention_count);
  announceStatus("backup-schedule-status",s.enabled
   ?"Enabled · every "+s.interval_hours+" hours · last run: "+(s.last_run_at?new Date(s.last_run_at).toLocaleString():"not yet")
   :"Disabled · no automatic backups will run");
 }catch(error){announceStatus("backup-schedule-status","Schedule unavailable: "+error.message)}
}
$("backup-schedule-refresh").onclick=refreshBackupSchedule;
$("backup-schedule-save").onclick=async()=>{
 const payload={
  enabled:$("backup-schedule-enabled").checked,
  interval_hours:Number($("backup-schedule-interval").value),
  retention_count:Number($("backup-schedule-retention").value)
 };
 try{
  const result=await api("/api/v1/backups/schedule",{method:"POST",body:JSON.stringify(payload)});
  announceStatus("backup-schedule-status",result.schedule.enabled
   ?"Saved · first automatic backup in "+result.schedule.interval_hours+" hours"
   :"Saved · automatic backups disabled");
  await refreshBackups();
 }catch(error){announceStatus("backup-schedule-status","Could not save schedule: "+error.message)}
};
$("backup-refresh").onclick=refreshBackups;
$("backup-create").onclick=async()=>{
 const button=$("backup-create");button.disabled=true;announceStatus("backup-status","Creating and verifying backup…");
 try{
  const result=await api("/api/v1/backups",{method:"POST",body:"{}"});
  announceStatus("backup-status","Backup created: "+result.backup.filename);
  await refreshBackups();
 }catch(error){announceStatus("backup-status","Backup failed: "+error.message)}
 finally{button.disabled=false}
};
async function initialiseDashboardAccess(){
 const login=$("login");
 try{
  const response=await fetch("/api/v1/access",{cache:"no-store",headers:{"Accept":"application/json"}});
  if(!response.ok)throw new Error("Could not determine dashboard access mode (HTTP "+response.status+").");
  const access=await response.json();
  const securityStatus=$("security-access-status");
  if(securityStatus)securityStatus.textContent=access.mode==="lan"
   ?"Current access mode: LAN — private-network clients matching the optional CIDR allowlist do not need a bearer token. Keep port 8000 off the public internet."
   :"Current access mode: token — dashboard API requests require the bearer token. Change WEB_AUTH_MODE only in the private deployment environment.";
  if(access.mode==="lan"){
   lanAccess=true;
   $("token").hidden=true;
   login.querySelector('label[for="token"]').hidden=true;
   $("unlock").hidden=true;
   login.querySelector("h2").textContent="Connecting to LocalCast AI…";
   login.querySelector("p").textContent="Connecting through private-network access. No token is required.";
   await unlockDashboard();
   if(!$("dashboard").classList.contains("hidden"))$("lan-access-warning").hidden=false;
   return;
  }
  if(access.mode==="token"){
   login.querySelector("h2").textContent="Dashboard access";
   login.querySelector("p").textContent="Enter the dashboard token to connect.";
   $("token").hidden=false;
   login.querySelector('label[for="token"]').hidden=false;
   $("unlock").hidden=false;
   const remembered=localStorage.getItem("nr5-token")||"";
   if(remembered){$("token").value=remembered;await unlockDashboard();}
   else login.classList.remove("hidden");
   return;
  }
  throw new Error("The backend returned an unsupported dashboard access mode.");
 }catch(error){
  $("dashboard").classList.add("hidden");
  login.classList.remove("hidden");
  login.querySelector("h2").textContent="Dashboard connection failed";
  $("login-error").textContent=error.message||"Could not initialise dashboard access.";
 }
}
void initialiseDashboardAccess();
