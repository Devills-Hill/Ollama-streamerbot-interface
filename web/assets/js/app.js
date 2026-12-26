
let accessToken="";let lanAccess=false;const hasDashboardSession=()=>Boolean(accessToken)||lanAccess;let configurationOverview=null;let configurationOverviewRefreshRequest=0;let configurationOverviewRefreshInFlight=false;let lastAnalyticsReport=null;let runtimePoll=null;let gpuTelemetryPoll=null;let gpuTelemetryRefreshInFlight=false;let dashboardRefreshInFlight=false;let lastCapabilityStatus="";
const $=id=>document.getElementById(id);
const CONFIGURATION_MODE_KEY="localcast-config-mode";
let configurationModeObserver=null;
function syncConfigurationModeControls(root=document){
 const advanced=document.documentElement.dataset.configurationMode==="advanced";
 const controls=[];
 if(root?.nodeType===1)controls.push(root);
 root?.querySelectorAll?.("[data-config-mode-hidden], [data-config-advanced=\"true\"]").forEach(node=>controls.push(node));
 for(const node of controls){
  if(node.matches('[data-config-advanced="true"]')){
   if(advanced){
    if(Object.prototype.hasOwnProperty.call(node.dataset,"configModeHidden")){
     node.hidden=node.dataset.configModeHidden!=="true";
     delete node.dataset.configModeHidden;
    }
   }else{
    if(!Object.prototype.hasOwnProperty.call(node.dataset,"configModeHidden"))node.dataset.configModeHidden=node.hidden?"false":"true";
    node.hidden=true;
   }
  }else if(Object.prototype.hasOwnProperty.call(node.dataset,"configModeHidden")){
   node.hidden=node.dataset.configModeHidden!=="true";
   delete node.dataset.configModeHidden;
  }
 }
}
function observeConfigurationModeControls(){
 if(configurationModeObserver||!document.documentElement)return;
 configurationModeObserver=new MutationObserver(records=>{
  for(const record of records){
   if(record.type==="attributes"){
    syncConfigurationModeControls(record.target);
    continue;
   }
   for(const node of record.addedNodes){
    if(node.nodeType===1||node.nodeType===11)syncConfigurationModeControls(node);
   }
  }
 });
 configurationModeObserver.observe(document.documentElement,{
  childList:true,subtree:true,attributes:true,attributeFilter:["data-config-advanced"]
 });
}
function currentWorkspacePanel(){
 const aliases={personality:"companion",memory:"companion",streamerbot:"stream"};
 const storedTab=sessionStorage.getItem("nr5-active-tab")||"dashboard";
 const requestedTab=aliases[storedTab]||storedTab;
 const allowed=["dashboard","companion","stream","actions","models","safety","system"];
 const activeTab=allowed.includes(requestedTab)?requestedTab:"dashboard";
 const savedIds=[sessionStorage.getItem("nr5-active-workspace-panel-"+storedTab),sessionStorage.getItem("nr5-active-workspace-panel-"+activeTab)];
 for(const savedId of new Set(savedIds.filter(Boolean))){
  const savedPanel=$(savedId);
  if(savedPanel?.hasAttribute("data-workspace-panel")&&savedPanel.dataset.tabSection===activeTab)return savedPanel;
 }
 return document.querySelector('[data-tab-section="'+activeTab+'"][data-workspace-panel]:not([hidden])');
}
function applyConfigurationMode(mode,{persist=true}={}){
 const selected=mode==="advanced"?"advanced":"basic";
 const activePanel=currentWorkspacePanel();
 if(persist&&selected==="basic"&&activePanel&&typeof pendingConfigurationEditorEdits==="function"){
  const pending=pendingConfigurationEditorEdits();
  const advancedOnlyDrafts={
   "personality-controls":["Personality and response defaults"],
   "character-identity":["Character profile"],
   "streamerbot-event-settings":["Stream safeguards and proactive behaviour"],
   "system-hardware-and-inference-settings":["Hardware and inference allocation"],
   "system-backup-centre":["Automatic backup schedule"],
   "viewer-profile-editor":["Viewer deletion target (Advanced privacy operation)"],
   "model-library-workspace":[],
  };
  const hidesEntireWorkspace=activePanel.dataset.configAdvanced==="true";
  const hiddenDraftLabels=hidesEntireWorkspace?pending:pending.filter(item=>(advancedOnlyDrafts[activePanel.id]||[]).includes(item));
  const relevantDrafts=hiddenDraftLabels.filter(item=>activePanel.id==="prompt-laboratory"||item!=="Prompt laboratory");
  const hasAdvancedControls=hidesEntireWorkspace||Boolean(advancedOnlyDrafts[activePanel.id]);
  const inProgress=hasAdvancedControls&&pending.some(item=>item.startsWith("An editor save, refresh, preview, import or system operation"));
  if(inProgress){window.alert("Wait for the current save, refresh, preview, import or system operation in this Advanced workspace to finish before switching to Basic mode.");return false}
  const signature=relevantDrafts.join("|");
  if(relevantDrafts.length&&signature!==acknowledgedNavigationDraftSignature){
   const scope=hidesEntireWorkspace?"hide this Advanced workspace":"hide Advanced-only controls in this workspace";
   if(!window.confirm("You have unsaved changes in: "+relevantDrafts.join(", ")+". Switching to Basic mode will "+scope+"; drafts remain in memory but will not be saved. Continue?"))return false;
   acknowledgedNavigationDraftSignature=signature;
  }
 }
 if(persist){try{localStorage.setItem(CONFIGURATION_MODE_KEY,selected)}catch{}}
 document.documentElement.dataset.configurationMode=selected;
 const advanced=selected==="advanced";
 const visibleActivePanel=activePanel;
 const basicButton=$("configuration-mode-basic"),advancedButton=$("configuration-mode-advanced");
 if(basicButton)basicButton.setAttribute("aria-pressed",String(!advanced));
 if(advancedButton)advancedButton.setAttribute("aria-pressed",String(advanced));
 syncConfigurationModeControls();
 if(!advanced&&visibleActivePanel?.dataset.configAdvanced==="true")activateWorkspacePanel("system-configuration-overview");
}
function initialiseConfigurationMode(){
 observeConfigurationModeControls();
 let mode="advanced";
 try{
  const savedMode=localStorage.getItem(CONFIGURATION_MODE_KEY);
  if(savedMode==="basic"||savedMode==="advanced")mode=savedMode;
 }catch{}
 applyConfigurationMode(mode,{persist:false});
 $("configuration-mode-basic")?.addEventListener("click",()=>applyConfigurationMode("basic"));
 $("configuration-mode-advanced")?.addEventListener("click",()=>applyConfigurationMode("advanced"));
 document.addEventListener("localcast:reveal-advanced-settings",()=>applyConfigurationMode("advanced"));
}

function settingApplyLabel(key){
 const labels={
  model_parameters:"Model-specific inference overrides",
  character_profile:"Character profile",
  character_continuity:"Character continuity",
  viewer_memory:"Viewer memory",
  network_allowlist:"Network allowlist",
  inference_hardware:"Inference hardware",
  obs_websocket_host:"OBS WebSocket host",
  obs_websocket_port:"OBS WebSocket port",
  bot_login:"Streamer.bot login",
  stream_url:"Streamer.bot WebSocket URL",
  send_platform:"Outgoing chat platform",
  stream_events_json:"Streamer.bot event subscriptions",
  usage_analytics_enabled:"Usage analytics",
  offline_mode:"Offline Test Mode",
  action_allowlist_json:"Guarded Actions allowlist",
  action_cooldown_seconds:"Guarded Actions cooldown",
  num_ctx:"Legacy context target",
  num_predict:"Maximum response tokens",
  context_messages:"Conversation context messages",
  inference_timeout:"Inference timeout"
 };
 if(labels[key])return labels[key];
 const acronyms={api:"API",cpu:"CPU",gpu:"GPU",gguf:"GGUF",http:"HTTP",https:"HTTPS",id:"ID",ip:"IP",obs:"OBS",ram:"RAM",url:"URL",vram:"VRAM",websocket:"WebSocket"};
 return String(key).split("_").filter(Boolean).map((part,index)=>{
  const normalized=part.toLowerCase();
  return acronyms[normalized]||((index===0)?normalized.charAt(0).toUpperCase()+normalized.slice(1):normalized);
 }).join(" ");
}

let mutationFeedbackSequence=0;
async function api(path,options={}){
 const {timeoutMs=15000,feedback=true,...requestOptions}=options;const mutationMethod=String(requestOptions.method||"GET").toUpperCase();const isMutation=["POST","PUT","PATCH","DELETE"].includes(mutationMethod);const trackMutationFeedback=isMutation&&feedback!==false;const feedbackSequence=trackMutationFeedback?++mutationFeedbackSequence:0;const feedbackNode=trackMutationFeedback?$("setting-apply-feedback"):null;if(feedbackNode){feedbackNode.textContent="Submitting change… Waiting for the backend to confirm the result.";feedbackNode.hidden=false}const controller=new AbortController();const timeout=window.setTimeout(()=>controller.abort(),timeoutMs);let requestSubmitted=false;
 try{
  const pendingRequest=fetch(path,{...requestOptions,signal:controller.signal,headers:{...(accessToken?{"Authorization":"Bearer "+accessToken}:{}),"Content-Type":"application/json",...(options.headers||{})}});
  requestSubmitted=true;
  const response=await pendingRequest;
  let data={};try{data=await response.json()}catch{if(!response.ok){const error=new Error("Server returned HTTP "+response.status+" without a readable error response.");error.status=response.status;throw error}throw new Error("Server returned an invalid response. Check the backend container logs.")}
  if(!response.ok){const error=new Error(data.error||("HTTP "+response.status+" "+response.statusText));error.status=response.status;error.responseData=data;throw error}
  if(trackMutationFeedback&&feedbackNode&&feedbackSequence===mutationFeedbackSequence){
   const applyInfoPresent=Object.prototype.hasOwnProperty.call(data,"apply_info");
   const applyInfoValid=data.apply_info!==null&&typeof data.apply_info==="object"&&!Array.isArray(data.apply_info);
   if(applyInfoPresent&&applyInfoValid){
    const feedback=feedbackNode;
    const rawApplyEntries=Object.entries(data.apply_info);
    const invalidApplyKeys=rawApplyEntries.filter(([key,info])=>typeof key!=="string"||!key.trim()||key!==key.trim()||!info||typeof info!=="object"||Array.isArray(info)||typeof info.mode!=="string"||!info.mode.trim()||info.mode!==info.mode.trim()||typeof info.description!=="string"||!info.description.trim()||info.description!==info.description.trim()).map(([key])=>String(key));
    const entries=rawApplyEntries.filter(([key,info])=>typeof key==="string"&&key.trim()&&key===key.trim()&&info&&typeof info==="object"&&!Array.isArray(info)&&typeof info.mode==="string"&&info.mode.trim()&&info.mode===info.mode.trim()&&typeof info.description==="string"&&info.description.trim()&&info.description===info.description.trim());
    const serviceMapPresent=Object.prototype.hasOwnProperty.call(data,"restart_dependency_services");
    const serviceMapValid=data.restart_dependency_services!==null&&typeof data.restart_dependency_services==="object"&&!Array.isArray(data.restart_dependency_services);
    const rawServices=serviceMapValid?Object.entries(data.restart_dependency_services):[];
    const invalidServiceEntries=rawServices.filter(([key,service])=>typeof key!=="string"||!key.trim()||key!==key.trim()||typeof service!=="string"||!service.trim()||service!==service.trim());
    const invalidServiceMap=!serviceMapPresent||!serviceMapValid;
    const serviceEntries=rawServices.filter(([key,service])=>typeof key==="string"&&key.trim()&&key===key.trim()&&typeof service==="string"&&service.trim()&&service===service.trim());
    const restart=serviceEntries.map(([key,service])=>key+" → "+service);
    const restartRequirementPresent=Object.prototype.hasOwnProperty.call(data,"restart_required");
    const rawRestartRequired=data.restart_required;
    const invalidRestartRequired=Array.isArray(rawRestartRequired)?rawRestartRequired.filter(key=>typeof key!=="string"||!key.trim()||key!==key.trim()):[];
    const invalidRestartRequirementType=restartRequirementPresent&&!Array.isArray(rawRestartRequired);
    const validRestartRequired=Array.isArray(rawRestartRequired)&&invalidRestartRequired.length===0?rawRestartRequired:null;
    const duplicateRestartKeys=validRestartRequired&&new Set(validRestartRequired).size!==validRestartRequired.length;
    const restartRequired=validRestartRequired?[...new Set(validRestartRequired)]:null;
    const mappedKeys=new Set(serviceEntries.map(([key])=>key));
    const missingServices=restartRequired?restartRequired.filter(key=>!mappedKeys.has(key)):[];
    const unexpectedServices=restartRequired?serviceEntries.map(([key])=>key).filter(key=>!restartRequired.includes(key)):[];
    const applyInfoKeys=new Set(entries.map(([key])=>key));
    const missingRestartApplyInfo=restartRequired?restartRequired.filter(key=>!applyInfoKeys.has(key)):[];
    const inconsistentRestartMetadata=invalidServiceMap||invalidServiceEntries.length>0||invalidRestartRequirementType||invalidRestartRequired.length>0||duplicateRestartKeys||missingServices.length>0||unexpectedServices.length>0||missingRestartApplyInfo.length>0;
    const restartMessage=inconsistentRestartMetadata
     ?" Restart metadata is incomplete or inconsistent. Required settings: "+((restartRequired&&restartRequired.join(", "))||"none")+". Known affected services: "+(restart.join("; ")||"none")+". Invalid service map: "+(invalidServiceMap?"yes":"no")+". Invalid restart requirement type: "+(invalidRestartRequirementType?"yes":"no")+". Missing service mappings: "+(missingServices.join(", ")||"none")+". Unexpected service mappings: "+(unexpectedServices.join(", ")||"none")+". Missing apply metadata: "+(missingRestartApplyInfo.join(", ")||"none")+". Check the owning editor's guidance before taking action."
     :restartRequired===null
      ?" The response did not include an explicit restart requirement list; check the owning editor's guidance before assuming no service action is needed."
      :restartRequired.length
       ?" Affected service restart/recreation required: "+restart.join("; ")+"."
       :" No service restart or recreation is declared for these changes; follow the consumption timing above.";
    const applySummary=entries.length?entries.map(([key,info])=>settingApplyLabel(key)+": "+info.description).join(" "):"Settings saved.";
    const incompleteApplyMessage=rawApplyEntries.length===0?" Apply/consumption guidance is incomplete: the response contained an empty apply_info map. The save response was successful, but refresh the owning editor and review its apply guidance before assuming all changes are active.":invalidApplyKeys.length?" Apply/consumption guidance is incomplete for response entries: "+invalidApplyKeys.join(", ")+". The save response was successful, but refresh the owning editor and review its apply guidance before assuming all changes are active.":"";
    feedback.textContent=applySummary+incompleteApplyMessage+restartMessage;
    feedback.hidden=false;
   }else if(applyInfoPresent&&!applyInfoValid){
    feedbackNode.textContent="Request completed, but the server returned malformed apply/consumption guidance. Refresh the owning workspace and verify saved values and any required service action before assuming the change is active.";
    feedbackNode.hidden=false;
   }else{
    feedbackNode.textContent="Request completed. Check the owning workspace for the operation result and any follow-up action.";
    feedbackNode.hidden=false;
   }
  }
  return data;
 }catch(error){
  let reportedError=error;
  if(error.name==="AbortError")reportedError=new Error("The backend did not respond within "+Math.round(timeoutMs/1000)+" seconds. Check: sudo docker compose logs --tail=100 backend");
  else if(error instanceof TypeError)reportedError=new Error("Cannot reach the dashboard backend. Check that the backend container is healthy and port 8000 is reachable.");
  if(trackMutationFeedback&&feedbackNode&&feedbackSequence===mutationFeedbackSequence){
   const feedback=feedbackNode;
   if(feedback){
    const status=Number.isInteger(error.status)?error.status:null;
    const detail=reportedError.message||"The request failed.";
    feedback.textContent=!requestSubmitted
     ?"Not submitted — "+detail+" No change was submitted by this request."
     :status===409
      ?"Conflict — the server rejected the submitted change. "+detail+" Refresh the canonical state and review your draft before retrying."
      :status!==null&&status>=400&&status<500
       ?"Request rejected — the server did not accept the submitted change. "+detail
       :"Request outcome unconfirmed — the server may have applied the change before the response failed. Refresh canonical state before retrying; do not assume the previously active runtime state changed. "+detail;
    feedback.hidden=false;
   }
  }
  reportedError.requestSubmitted=requestSubmitted;
  throw reportedError;
 }finally{window.clearTimeout(timeout)}
}

window.LocalCastModelManager.configure({api,getElement:$,announceStatus});
window.LocalCastEventSubscriptions.configure({getElement:$,announceStatus,announceStatusNode});

let canonicalSettingGuidancePromise=null,canonicalSettingGuidanceLoaded=false;
async function loadCanonicalSettingGuidance(){
 if(canonicalSettingGuidanceLoaded||!hasDashboardSession())return false;
 if(canonicalSettingGuidancePromise)return canonicalSettingGuidancePromise;
 canonicalSettingGuidancePromise=(async()=>{
  const result=await api("/api/v1/settings/inventory");
  if(!result||!Array.isArray(result.settings))throw new Error("The settings guidance inventory is unavailable.");
  const groups=new Map();
  result.settings.forEach(item=>{
   if(!item||typeof item.dedicated_tab!=="string"||!item.dedicated_tab||typeof item.dedicated_label!=="string")return;
   if(!groups.has(item.dedicated_tab))groups.set(item.dedicated_tab,[]);
   groups.get(item.dedicated_tab).push(item);
  });
  let rendered=0;
  groups.forEach((items,tabId)=>{
   const panel=$(tabId);
   if(!panel||!panel.hasAttribute("data-workspace-panel")||panel.querySelector("[data-canonical-setting-guidance='true']"))return;
   const details=document.createElement("details");
   details.id="canonical-setting-guidance-"+tabId;
   details.dataset.canonicalSettingGuidance="true";
   details.className="canonical-setting-guidance";
   const summary=document.createElement("summary");
   summary.textContent="Setting guidance and suggested starting points ("+items.length+")";
   details.appendChild(summary);
   const intro=document.createElement("p");
   intro.className="muted";
   intro.textContent="Reference for the settings owned by this workspace. Suggestions are workload-dependent, do not change values, and are not applied automatically.";
   details.appendChild(intro);
   const grid=document.createElement("div");
   grid.className="canonical-setting-guidance-grid";
   items.forEach(item=>{
    const card=document.createElement("article");
    card.className="canonical-setting-guidance-item";
    const heading=document.createElement("h4");
    heading.textContent=item.dedicated_label||item.label||item.key;
    card.appendChild(heading);
    const addLine=(label,value)=>{
     if(typeof value!=="string"||!value.trim())return;
     const line=document.createElement("p");
     const strong=document.createElement("strong");
     strong.textContent=label+": ";
     line.append(strong,document.createTextNode(value));
     card.appendChild(line);
    };
    if(item.label&&item.label!==item.dedicated_label)addLine("Setting",item.label);
    addLine("Purpose",item.description);
    addLine("Impact",item.impact);
    addLine("When to change",item.example);
    addLine("Suggested starting point",item.recommendation);
    const defaultValue=item.default===null||item.default===undefined?"Not defined":item.default===true?"Enabled":item.default===false?"Disabled":String(item.default)===""?"Empty":String(item.default);
    addLine("Runtime default",defaultValue);
    addLine("Apply timing",item.apply_description);
    if(item.restart_required&&item.restart_service)addLine("Manual follow-up","A change may require recreating "+item.restart_service+". Saving does not restart it automatically.");
    grid.appendChild(card);
   });
   details.appendChild(grid);
   const introNode=panel.querySelector(":scope > p.muted");
   if(introNode)introNode.insertAdjacentElement("afterend",details);
   else panel.appendChild(details);
   rendered+=items.length;
  });
  canonicalSettingGuidanceLoaded=true;
  return rendered>0;
 })().catch(error=>{
  console.warn("Canonical setting guidance could not be loaded:",error.message);
  return false;
 }).finally(()=>{canonicalSettingGuidancePromise=null});
 return canonicalSettingGuidancePromise;
}
function showWorkspacePanel(target){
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
  void loadCanonicalSettingGuidance();
}
function focusWorkspaceHeading(target){
  if(!target||target.hidden)return;
  const heading=target.dataset.tabSection==="system"
    ?document.querySelector("#system-page-intro h2")
    :(target.querySelector(":scope > h2")||target.querySelector("h2"));
  if(!heading)return;
  if(!heading.hasAttribute("tabindex"))heading.setAttribute("tabindex","-1");
  heading.focus({preventScroll:true});
  target.scrollIntoView({block:"start",behavior:"auto"});
}
function activateWorkspacePanel(id){
  const target=document.getElementById(id);
  if(!target||!target.hasAttribute("data-workspace-panel"))return;
  const activated=activateTab(target.dataset.tabSection,id);
  if(activated!==false)focusWorkspaceHeading(target);
  return activated;
}
let acknowledgedNavigationDraftSignature="";
document.addEventListener("input",()=>{acknowledgedNavigationDraftSignature=""});
document.addEventListener("change",()=>{acknowledgedNavigationDraftSignature=""});
function activateTab(name,targetId){
  const aliases={personality:"companion",memory:"companion",streamerbot:"stream"};
  const requested=aliases[name]||name;
  const allowed=["dashboard","companion","stream","actions","models","safety","system"];
  const active=allowed.includes(requested)?requested:"dashboard";
  const currentTab=sessionStorage.getItem("nr5-active-tab")||"dashboard";
  const currentPanel=currentWorkspacePanel();
  const requestedPanel=targetId?document.getElementById(targetId):null;
  const defaults={dashboard:"live-dashboard",companion:"personality-controls",stream:"system-connection-settings",actions:"actions-editor",models:"model-library-workspace",safety:"system-central-permissions-and-outbound-controls",system:"system-configuration-overview"};
  const savedId=sessionStorage.getItem("nr5-active-workspace-panel-"+active);
  const savedPanel=savedId?document.getElementById(savedId):null;
  const nextPanel=requestedPanel&&requestedPanel.hasAttribute("data-workspace-panel")&&requestedPanel.dataset.tabSection===active?requestedPanel:(savedPanel&&savedPanel.hasAttribute("data-workspace-panel")&&savedPanel.dataset.tabSection===active?savedPanel:document.getElementById(defaults[active]));
  if(currentPanel&&nextPanel&&currentPanel!==nextPanel&&typeof pendingConfigurationEditorEdits==="function"){
    const pending=pendingConfigurationEditorEdits().filter(item=>currentPanel.id==="prompt-laboratory"||item!=="Prompt laboratory");
    const inProgress=pending.filter(item=>item.startsWith("An editor save, refresh, preview, import or system operation"));
    if(inProgress.length){window.alert("Wait for the current save, refresh, preview, import or system operation to finish before changing pages.");return false}
    const signature=pending.join("|");
    if(pending.length&&signature!==acknowledgedNavigationDraftSignature){
      if(!window.confirm("You have unsaved changes in: "+pending.join(", ")+". Leaving this page will keep those drafts in memory, but they will not be saved. Continue?"))return false;
      acknowledgedNavigationDraftSignature=signature;
    }
  }
  document.querySelectorAll("[data-tab-section]").forEach(section=>{section.hidden=section.dataset.tabSection!==active});
  const dashboard=document.getElementById("dashboard");
  if(dashboard)dashboard.classList.toggle("system-nav-active",active==="system");
  document.querySelectorAll("[data-workspace-subnav]").forEach(nav=>{nav.hidden=nav.dataset.workspaceSubnav!==active});
  document.querySelectorAll("[data-tab-button]").forEach(button=>{
   const selected=button.dataset.tabButton===active;
   button.classList.toggle("active",selected);
   button.setAttribute("aria-pressed",String(selected));
  });
  const restored=nextPanel?nextPanel.id:defaults[active];
  showWorkspacePanel(document.getElementById(restored));
  sessionStorage.setItem("nr5-active-tab",active);
  return true;
}
window.LocalCastSettingsSearch.init({activateTab,activateWorkspacePanel});
document.addEventListener("click",event=>{
 const panelLink=event.target.closest("[data-workspace-panel-link]");
 if(panelLink){
  event.preventDefault();
  activateWorkspacePanel(panelLink.dataset.workspacePanelLink);
  return;
 }
 const tabButton=event.target.closest("[data-tab-button]");
 if(tabButton){
  event.preventDefault();
  const activated=activateTab(tabButton.dataset.tabButton);
  if(activated!==false){
   const activeTab=tabButton.dataset.tabButton;
   const panelId=sessionStorage.getItem("nr5-active-workspace-panel-"+activeTab);
   focusWorkspaceHeading(document.getElementById(panelId));
  }
 }
});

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
 $("models").textContent=lines.join("
")||"Waiting for model status…";
}
async function refresh(){try{const data=await api("/api/v1/health");renderLlamaStatus(data.llama);status("sb-status",data.streamerbot.connected);$("sb-target").textContent=data.streamerbot.target;await refreshRuntime()}catch(e){$("notice").textContent=e.message}}
function renderModelDownload(download){return window.LocalCastModelManager.renderDownload(download)}
function renderEventCategoryVisibility(){return window.LocalCastEventSubscriptions.renderCategoryVisibility()}
function renderEventSubscriptions(){return window.LocalCastEventSubscriptions.renderSubscriptions()}
let networkAllowlistBaseline=null,networkAllowlistSaveBusy=false,networkAllowlistRefreshBusy=false,networkAllowlistConfirmingRefresh=false,networkAllowlistSaveError="";
function readNetworkAllowlistEditor(){return $("network-allowlist").value.split("
").map(item=>item.trim()).filter(Boolean)}
function renderNetworkAllowlistState(message){
 const dirty=networkAllowlistBaseline!==null&&JSON.stringify(readNetworkAllowlistEditor())!==JSON.stringify(networkAllowlistBaseline);
 const busy=networkAllowlistSaveBusy||networkAllowlistRefreshBusy||networkAllowlistConfirmingRefresh;
 $("network-allowlist").disabled=busy;
 $("network-allowlist-save").disabled=busy||!dirty;
 $("network-allowlist-refresh").disabled=busy;
 $("network-allowlist-refresh").textContent=dirty?"Discard edits & refresh":"Refresh saved allowlist";
 $("system-security-and-deployment")?.setAttribute("aria-busy",String(busy));
 if(message)announceStatus("network-allowlist-status",message);
 else if(networkAllowlistSaveError)announceStatus("network-allowlist-status",networkAllowlistSaveError);
 else if(busy)announceStatus("network-allowlist-status",networkAllowlistSaveBusy?"Applying network allowlist…":"Loading saved network allowlist…");
 else if(dirty)announceStatus("network-allowlist-status","Unsaved network allowlist edits. Refresh will ask before discarding them.");
 return dirty;
}
$("network-allowlist").addEventListener("input",()=>{networkAllowlistSaveError="";renderNetworkAllowlistState()});
async function readNetworkAllowlistSnapshot(){
 const result=await api("/api/v1/security/network-allowlist");
 if(!result||!Array.isArray(result.networks)||result.networks.some(value=>typeof value!=="string")||typeof result.client_ip!=="string")throw new Error("The network allowlist response has an invalid shape.");
 return {networks:result.networks.slice(),client_ip:result.client_ip};
}
async function refreshNetworkAllowlist({discard=false}={}){
 if(networkAllowlistSaveBusy||networkAllowlistRefreshBusy||networkAllowlistConfirmingRefresh)return false;
 const dirty=renderNetworkAllowlistState();
 const requestedEditorSnapshot=$("network-allowlist").value;
 const requestedBaselineSnapshot=networkAllowlistBaseline===null?null:networkAllowlistBaseline.slice();
 const unverifiedDraft=networkAllowlistBaseline===null&&Boolean(requestedEditorSnapshot.trim());
 if((dirty||unverifiedDraft)&&!discard){
  networkAllowlistConfirmingRefresh=true;renderNetworkAllowlistState("Waiting for confirmation to discard network allowlist edits…");
  let confirmed=false,confirmationError=null;
  try{confirmed=await window.LocalCastUI.confirmAction("Discard unsaved or unverified network allowlist edits and reload the saved allowlist?")}
  catch(error){confirmationError=error}
  finally{networkAllowlistConfirmingRefresh=false;renderNetworkAllowlistState()}
  if(confirmationError){renderNetworkAllowlistState("Network allowlist refresh confirmation failed: "+confirmationError.message+" Your current entries were preserved; retry refresh when ready.");return false}
  if(!confirmed)return false;
  const currentBaselineSnapshot=networkAllowlistBaseline===null?null:networkAllowlistBaseline.slice();
  if($("network-allowlist").value!==requestedEditorSnapshot||JSON.stringify(currentBaselineSnapshot)!==JSON.stringify(requestedBaselineSnapshot)){
   renderNetworkAllowlistState("Network allowlist refresh cancelled because the editor or saved baseline changed while discard confirmation was open. Your current entries were preserved.");
   return false;
  }
 }
 networkAllowlistRefreshBusy=true;renderNetworkAllowlistState();
 try{
  const snapshot=await readNetworkAllowlistSnapshot();
  networkAllowlistBaseline=snapshot.networks.slice();
  $("network-allowlist").value=snapshot.networks.join("
");
  networkAllowlistSaveError="";
  renderNetworkAllowlistState("Current client IP: "+snapshot.client_ip+" · "+(snapshot.networks.length?"Restricted by "+snapshot.networks.length+" network(s).":"No app-level network restriction."));
  return true;
 }catch(error){announceStatus("network-allowlist-status","Network allowlist unavailable: "+error.message+" The previous allowlist editor contents were retained.");return false}
 finally{networkAllowlistRefreshBusy=false;renderNetworkAllowlistState()}
}
$("network-allowlist-refresh").onclick=()=>refreshNetworkAllowlist();
$("network-allowlist-save").onclick=async()=>{
 if(networkAllowlistSaveBusy||networkAllowlistRefreshBusy)return;
 const networks=readNetworkAllowlistEditor();
 if(networkAllowlistBaseline!==null&&JSON.stringify(networks)===JSON.stringify(networkAllowlistBaseline))return;
 networkAllowlistSaveBusy=true;networkAllowlistSaveError="";renderNetworkAllowlistState();
 let saveRequestSubmitted=false;
 try{
  const confirmation=window.prompt("Type APPLY NETWORK ALLOWLIST to apply these "+networks.length+" network entries. Your current client IP must be included.");
  if(confirmation!=="APPLY NETWORK ALLOWLIST")return;
  
  const savePromise=api("/api/v1/security/network-allowlist",{method:"POST",body:JSON.stringify({networks,expected_networks:networkAllowlistBaseline===null?null:networkAllowlistBaseline.slice(),confirmation})});
  saveRequestSubmitted=true;
  const result=await savePromise;
  if(!result||!Array.isArray(result.networks)||result.networks.some(value=>typeof value!=="string")||typeof result.client_ip!=="string")throw new Error("The server response could not confirm the applied allowlist. Refresh before retrying.");
  networkAllowlistBaseline=result.networks.slice();
  const newerEdits=JSON.stringify(readNetworkAllowlistEditor())!==JSON.stringify(networks);
  if(!newerEdits)$("network-allowlist").value=result.networks.join("
");
  networkAllowlistSaveError="";
  renderNetworkAllowlistState("Saved "+result.networks.length+" network entry(s); current client "+result.client_ip+" remains allowed."+(newerEdits?" Newer editor changes remain unsaved.":""));
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(error.status===409){
   try{
    const snapshot=await readNetworkAllowlistSnapshot();
    networkAllowlistBaseline=snapshot.networks.slice();
    networkAllowlistSaveError="Save rejected because another administrator changed the saved network allowlist. Your editor contents were preserved. Review the refreshed saved list and current client IP ("+snapshot.client_ip+"), then deliberately reapply if still appropriate.";
   }catch(readError){
    networkAllowlistBaseline=null;
    networkAllowlistSaveError="Save rejected because the saved network allowlist changed concurrently, but the latest list could not be loaded: "+readError.message+" Your editor contents were retained and saving is locked until Refresh saved allowlist succeeds.";
   }
  }else if(saveRequestSubmitted){
   try{
    const snapshot=await readNetworkAllowlistSnapshot();
    networkAllowlistBaseline=snapshot.networks.slice();
    const matchesSubmitted=JSON.stringify(snapshot.networks)===JSON.stringify(networks);
    networkAllowlistSaveError=matchesSubmitted
     ?"Save response was uncertain, but canonical read-back matches the submitted network list. Current editor contents were preserved; current client IP: "+snapshot.client_ip+"."
     :"Save response was uncertain and canonical read-back differs from the submitted network list. Current editor contents were preserved; review the saved list before retrying. Current client IP: "+snapshot.client_ip+".";
   }catch(readError){
    networkAllowlistBaseline=null;
    networkAllowlistSaveError="Network allowlist save outcome is unknown: "+error.message+" Canonical read-back also failed: "+readError.message+" Your editor contents were retained, and saving is locked until Refresh saved allowlist succeeds.";
   }
  }else networkAllowlistSaveError="Network allowlist save was not submitted: "+error.message+" Your editor contents were retained; correct the issue before retrying.";
  announceStatus("network-allowlist-status",networkAllowlistSaveError);
 }finally{networkAllowlistSaveBusy=false;renderNetworkAllowlistState()}
};
let dashboardTokenRotationBusy=false;
function renderDashboardTokenRotationState(){
 $("dashboard-token-rotate").disabled=dashboardTokenRotationBusy;
 $("dashboard-token-copy").disabled=dashboardTokenRotationBusy||!$("dashboard-token-new").value;
 $("system-security-and-deployment")?.setAttribute("aria-busy",String(dashboardTokenRotationBusy));
}
$("dashboard-token-rotate").onclick=async()=>{
 if(dashboardTokenRotationBusy)return;
 const confirmation=window.prompt("Type ROTATE DASHBOARD TOKEN to invalidate the current dashboard token.");
 if(confirmation!=="ROTATE DASHBOARD TOKEN")return;
 dashboardTokenRotationBusy=true;renderDashboardTokenRotationState();
 announceStatus("dashboard-token-status","Rotating dashboard token… Keep this page open until the new token is displayed.");
 let rotationRequestSubmitted=false;
 try{
  
  const rotationPromise=api("/api/v1/security/token/rotate",{method:"POST",body:JSON.stringify({confirmation})});
  rotationRequestSubmitted=true;
  const result=await rotationPromise;
  if(!result||result.rotated!==true||typeof result.token!=="string"||result.token.length<32)throw new Error("The server response did not contain a valid replacement token.");
  accessToken=result.token;
  $("token").value=result.token;
  $("dashboard-token-new").value=result.token;
  let stored=false;
  try{localStorage.setItem("nr5-token",result.token);stored=true}catch(error){}
  announceStatus("dashboard-token-status",stored
   ?"Token rotated. The previous token is invalid. The new token is displayed once; copy and store it securely. Other dashboard sessions using the old token must authenticate again."
   :"Token rotated, but browser storage could not be updated. Copy the displayed new token now and update the dashboard token field/storage before reloading. The previous token is invalid.");
 }catch(error){
   rotationRequestSubmitted=rotationRequestSubmitted||error.requestSubmitted===true;
  announceStatus("dashboard-token-status",rotationRequestSubmitted
   ?"Token rotation outcome is unknown: "+error.message+" The server may already have invalidated the previous token. No replacement token was received, so do not assume the current token works. Recover access using the deployment's token configuration before retrying."
   :"Token rotation was not submitted: "+error.message+" The existing token has not been changed by this dashboard request.");
 }
 finally{dashboardTokenRotationBusy=false;renderDashboardTokenRotationState()}
};
$("dashboard-token-copy").onclick=async()=>{
 if(dashboardTokenRotationBusy)return;
 const token=$("dashboard-token-new").value;
 if(!token){announceStatus("dashboard-token-status","Rotate the token first; no new token is available to copy.");return}
 try{await navigator.clipboard.writeText(token);announceStatus("dashboard-token-status","New token copied to clipboard. Store it securely.")}
 catch(error){announceStatus("dashboard-token-status","Clipboard unavailable; select and copy the displayed token manually.")}
};
let migrationStatusKnown=false,migrationStatusRefreshBusy=false,migrationApplyBusy=false,pendingMigrationCount=0;
function renderMigrationApplyState(){
 const button=$("migration-apply"),help=$("migration-apply-help");
 const canApply=migrationStatusKnown&&pendingMigrationCount>0&&!migrationApplyBusy;
 if(button)button.disabled=!canApply;
 if(help)help.textContent=migrationApplyBusy
  ?"A migration request is in progress; wait for its confirmed result and refreshed status."
  :!migrationStatusKnown
   ?"Pending migrations are unknown. Refresh update status before applying anything."
   :pendingMigrationCount===0
    ?"No pending data migrations are reported. No migration action is needed."
    :pendingMigrationCount+" pending data migration(s) are available. Create or verify a recent backup before applying them.";
}
async function refreshUpdateStatus(){
 if(migrationStatusRefreshBusy){announceStatus("update-status","An update-status refresh is already in progress.");return false}
 migrationStatusRefreshBusy=true;
 migrationStatusKnown=false;
 renderMigrationApplyState();
 try{
  const result=await api("/api/v1/update/status");
  if(!result||typeof result!=="object")throw new Error("The update-status response has an invalid shape.");
  const requiredUpdateStrings=["version","branch","commit","release_check","release_source_note","update_method","deployment_boundary","recovery_method","release_notes"];
  if(requiredUpdateStrings.some(key=>typeof result[key]!=="string"))throw new Error("The update-status response is missing required text fields.");
  if(typeof result.automatic_deployment!=="boolean"||!(typeof result.configuration_schema==="string"||typeof result.configuration_schema==="number"))throw new Error("The update-status response has invalid deployment or schema metadata.");
  if(!result.migrations||!Array.isArray(result.migrations.pending)||!Number.isSafeInteger(result.migrations.target_version)||result.migrations.pending.some(item=>!item||typeof item.title!=="string"||!item.title.trim()||typeof item.description!=="string"||!item.description.trim()||!Number.isSafeInteger(item.version)||item.version<1||item.version>result.migrations.target_version)||new Set(result.migrations.pending.map(item=>item.version)).size!==result.migrations.pending.length||result.migrations.pending.some((item,index,items)=>index>0&&item.version<=items[index-1].version))throw new Error("The update-status response has invalid migration data.");
  const backup=result.last_backup;
  if(backup!==null&&backup!==undefined&&(!backup||typeof backup.filename!=="string"||!/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(backup.filename)||typeof backup.created_at!=="string"||!Number.isFinite(Date.parse(backup.created_at))||!/(?:Z|\+00:00)$/.test(backup.created_at)||!Number.isSafeInteger(backup.file_count)||backup.file_count<0||!Number.isSafeInteger(backup.size_bytes)||backup.size_bytes<0||backup.scope!=="application-data-only"||backup.includes_models!==false))throw new Error("The update-status response has an invalid backup record.");
  pendingMigrationCount=result.migrations.pending.length;migrationStatusKnown=true;renderMigrationApplyState();
  const backupSummary=backup?backup.filename+" · "+backup.file_count+" files":"No verified application-data backup is recorded.";
  const migrationSummary=result.migrations.pending.length?result.migrations.pending.map(item=>"v"+item.version+" · "+item.title+" — "+item.description).join("
"):"No pending data migrations are reported.";
  const releaseNotesSummary=result.release_notes.trim()?result.release_notes:"No release notes are bundled with the installed build.";
  const maintenanceGuidance=[];
  if(!backup)maintenanceGuidance.push("No verified application-data backup is recorded. Create a pre-update backup before applying migrations or other recovery-sensitive changes; model files are stored separately.");
  if(!result.migrations.pending.length)maintenanceGuidance.push("No pending data migrations are reported for this installation. No migration action is needed.");
  if(!result.release_notes.trim())maintenanceGuidance.push("No release notes are bundled with the installed build. This does not indicate an update failure; review the project changelog when release details are needed.");
  const report="Version: "+result.version+"
Branch: "+result.branch+"
Commit: "+result.commit+"
Configuration schema: "+result.configuration_schema+"
Release check: "+result.release_check+"
"+result.release_source_note+"

Last verified backup: "+backupSummary+"

Update method: "+result.update_method+"
Automatic deployment: "+result.automatic_deployment+"
"+result.deployment_boundary+"
Recovery if interrupted: "+result.recovery_method+"

Pending migrations: "+migrationSummary+" (target schema "+result.migrations.target_version+")."+(maintenanceGuidance.length?"

Maintenance guidance:
"+maintenanceGuidance.map(item=>"• "+item).join("
"):"");
  const versionLabel=$("sidebar-app-version");if(versionLabel)versionLabel.textContent="Version "+result.version; $("update-details").textContent=report;
  const migrationEmpty=$("maintenance-migration-empty-state");
  if(migrationEmpty){
   migrationEmpty.hidden=result.migrations.pending.length>0;
   migrationEmpty.replaceChildren();
   if(!result.migrations.pending.length){
    const heading=document.createElement("h3");heading.textContent="No pending data migrations";
    const explanation=document.createElement("p");explanation.className="muted";explanation.textContent="The installed application-data schema is current according to this status check. No migration action is required. Refresh update status after installing a different build.";
    migrationEmpty.append(heading,explanation);
   }
  }
  const releaseNotesContent=$("maintenance-release-notes-content");
  const releaseNotesText=$("maintenance-release-notes-text");
  if(releaseNotesContent&&releaseNotesText){
   const hasReleaseNotes=Boolean(result.release_notes.trim());
   releaseNotesContent.hidden=!hasReleaseNotes;
   releaseNotesText.textContent=hasReleaseNotes?result.release_notes:"";
  }
  const releaseNotesEmpty=$("maintenance-release-notes-empty-state");
  if(releaseNotesEmpty){
   releaseNotesEmpty.hidden=Boolean(result.release_notes.trim());
   releaseNotesEmpty.replaceChildren();
   if(!result.release_notes.trim()){
    const heading=document.createElement("h3");heading.textContent="No installed release notes";
    const explanation=document.createElement("p");explanation.className="muted";explanation.textContent="The installed build does not include bundled release notes. This is not an update failure; consult the project changelog when you need the changes associated with a release.";
    releaseNotesEmpty.append(heading,explanation);
   }
  }
   const recoveryEmpty=$("maintenance-empty-state");
   if(recoveryEmpty){
    recoveryEmpty.hidden=Boolean(backup);
    recoveryEmpty.replaceChildren();
    if(!backup){
     const heading=document.createElement("h3");
     heading.textContent="No verified recovery point";
     const explanation=document.createElement("p");
     explanation.className="muted";
     explanation.id="maintenance-empty-state-copy";
     explanation.textContent="This installation has no verified application-data backup recorded. Create and verify a pre-update backup before applying migrations or other recovery-sensitive changes. Model files are stored separately and are not included.";
     const action=document.createElement("button");
     action.type="button";action.className="secondary";action.textContent="Create verified pre-update backup";
     action.setAttribute("aria-describedby","maintenance-empty-state-copy update-status");
     action.addEventListener("click",()=> $("update-backup")?.click());
     recoveryEmpty.append(heading,explanation,action);
    }
   }
  announceStatus("update-status",backup?"Installed build information loaded. A verified recovery point is recorded.":"Installed build information loaded. No verified recovery point is recorded; create and verify a pre-update backup before applying migrations or other recovery-sensitive changes.");
  return true;
 }catch(error){const versionLabel=$("sidebar-app-version");if(versionLabel){versionLabel.textContent="Version unavailable";versionLabel.title="Could not load installed version: "+error.message}announceStatus("update-status","Update status unavailable: "+error.message+" The previous update report remains displayed.");return false}
 finally{migrationStatusRefreshBusy=false}
}
$("update-refresh").onclick=refreshUpdateStatus;
$("migration-apply").onclick=async()=>{
 if(!migrationStatusKnown||pendingMigrationCount<1||migrationApplyBusy){announceStatus("update-status","Migration action is unavailable because no pending migration has been confirmed or another migration is in progress. Refresh update status before trying again.");return;}
 const confirmation=window.prompt("Type APPLY DATA MIGRATIONS to create a safety checkpoint and apply pending additive data migrations.");
 if(confirmation!=="APPLY DATA MIGRATIONS")return;
 migrationApplyBusy=true;renderMigrationApplyState();
 let requestSubmitted=false;
 let migrationConfirmed=false;
 try{
  
  const migrationPromise=api("/api/v1/migrations/apply",{method:"POST",body:JSON.stringify({confirmation})});
   requestSubmitted=true;
   const result=await migrationPromise;
  if(!result||!Array.isArray(result.applied)||result.applied.some(item=>typeof item!=="string"||!["initial-data-layout"].includes(item))||new Set(result.applied).size!==result.applied.length||!(result.safety_checkpoint===null||typeof result.safety_checkpoint==="string"&&/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(result.safety_checkpoint))||!result.status||!Number.isSafeInteger(result.status.current_version)||!Number.isSafeInteger(result.status.target_version)||!Array.isArray(result.status.pending)||result.status.pending.length!==0||result.status.current_version!==result.status.target_version)throw new Error("The server did not return a complete, confirmed migration result.");
  migrationConfirmed=true;
  const refreshed=await refreshUpdateStatus();
  announceStatus("update-status","Applied "+result.applied.length+" migration(s). Safety checkpoint: "+(result.safety_checkpoint||"not required")+(refreshed?" Installed migration status refreshed.":" Migration is confirmed, but the follow-up status refresh failed; refresh status and inspect the pending list before another migration."));
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(requestSubmitted&&!migrationConfirmed){
   const refreshed=await refreshUpdateStatus();
   announceStatus("update-status","Migration outcome is unconfirmed: "+error.message+" The request was submitted, so the server may have applied migrations. "+(refreshed?"Installed status was refreshed; inspect the pending-migration list and last verified backup before retrying.":"The status refresh also failed; the outcome remains unknown. Restore status access and inspect the pending-migration list and last verified backup before retrying.")+" A successful migration creates a safety checkpoint before applying the additive data-layout change.");
  }else if(!requestSubmitted)announceStatus("update-status","Migration request was not submitted: "+error.message+" No migration was requested.");
  else announceStatus("update-status","Migration was confirmed, but a follow-up operation failed: "+error.message+" Refresh update status and inspect the pending list before another migration.");
 }finally{
  migrationApplyBusy=false;renderMigrationApplyState();
 }
};
$("update-backup").onclick=async()=>{
 const confirmation=window.prompt("Type CREATE PRE-UPDATE BACKUP to create and verify a pre-update checkpoint.");
 if(confirmation!=="CREATE PRE-UPDATE BACKUP")return;
 let requestSubmitted=false;
 try{
  
  const backupPromise=api("/api/v1/update/prepare",{method:"POST",body:JSON.stringify({confirmation})});
   requestSubmitted=true;
   const result=await backupPromise;
  const checkpoint=result?.checkpoint;
  if(!checkpoint||typeof checkpoint.filename!=="string"||!/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(checkpoint.filename)||typeof checkpoint.created_at!=="string"||!Number.isFinite(Date.parse(checkpoint.created_at))||!/(?:Z|\+00:00)$/.test(checkpoint.created_at)||!Number.isSafeInteger(checkpoint.file_count)||checkpoint.file_count<0||!Number.isSafeInteger(checkpoint.size_bytes)||checkpoint.size_bytes<0||checkpoint.scope!=="application-data-only"||checkpoint.includes_models!==false)throw new Error("The server did not return complete, verified pre-update checkpoint inventory metadata.");
  announceStatus("update-status","Verified pre-update backup created: "+result.checkpoint.filename);
  await refreshUpdateStatus();await refreshBackups();
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(requestSubmitted){
   await refreshUpdateStatus();await refreshBackups({afterMutation:true});
   announceStatus("update-status","Pre-update backup outcome is unconfirmed: "+error.message+" The server may have created and verified the checkpoint before the response failed. Update status and backup inventory have been refreshed, but inspect the listed backup and its contents before relying on it or retrying.");
  }else announceStatus("update-status","Pre-update backup was not submitted: "+error.message+" No checkpoint creation was requested.");
 }
};
let savedAnalyticsEnabled=null,analyticsLoading=false,analyticsSaving=false,analyticsDeleting=false;
function renderAnalyticsControlState(){
 const locked=analyticsLoading||analyticsSaving||analyticsDeleting;
 const enabledControl=$("analytics-enabled"),periodControl=$("analytics-period"),refreshButton=$("analytics-refresh"),deleteButton=$("analytics-delete");
 if(enabledControl)enabledControl.disabled=locked||savedAnalyticsEnabled===null;
 [periodControl,refreshButton,deleteButton].forEach(control=>{if(control)control.disabled=locked});
 $("system-usage-and-performance-analytics")?.setAttribute("aria-busy",String(locked));
}
async function refreshAnalytics(){
 if(analyticsSaving||analyticsDeleting||analyticsLoading)return false;
 const panel=$("system-usage-and-performance-analytics"),periodControl=$("analytics-period"),refreshButton=$("analytics-refresh"),enabledControl=$("analytics-enabled"),deleteButton=$("analytics-delete");
 analyticsLoading=true;renderAnalyticsControlState();
 panel?.setAttribute("aria-busy","true");if(periodControl)periodControl.disabled=true;if(refreshButton)refreshButton.disabled=true;if(deleteButton)deleteButton.disabled=true;
 announceStatus("analytics-status","Loading aggregate analytics…");
 try{
  const period=Number(periodControl?.value||14);const result=await api("/api/v1/analytics?days="+period);
  const dailyFields=["inference_requests","inference_successes","inference_failures","generated_responses","delivered_messages","delivery_failures","suppressed_messages","resource_samples","load_average_1m_milli_total","load_average_1m_reports","load_average_1m_milli_max","container_memory_current_bytes_max","container_memory_percent_milli_total","container_memory_percent_reports","container_memory_percent_milli_max","prompt_tokens","completion_tokens","token_reports","inference_ms_total","inference_ms_max","prompt_speed_milli_total","prompt_speed_reports","completion_speed_milli_total","completion_speed_reports","chat_messages_received","chat_messages_sent","event_reactions_sent","proactive_messages_sent","suppressed_outputs","actions_executed","offline_previews","chat_inferences","event_inferences","proactive_inferences","preview_inferences"];
  const derivedFields=["load_average_1m_average","container_memory_percent_average","container_memory_percent_max","inference_ms_average","token_count","prompt_tokens_per_second","completion_tokens_per_second"];
  const validDayDate=value=>typeof value==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(value)&&(()=>{const date=new Date(value+"T00:00:00Z");return Number.isFinite(date.getTime())&&date.toISOString().slice(0,10)===value})();
  const validCounter=value=>Number.isSafeInteger(value)&&value>=0;
  if(!result||typeof result.enabled!=="boolean"||!Number.isSafeInteger(result.period_days)||result.period_days!==period||!Number.isSafeInteger(result.retention_days)||result.retention_days<1||!result.totals||typeof result.totals!=="object"||Array.isArray(result.totals)||!Array.isArray(result.daily)||result.daily.length>period||result.daily.some((day,index)=>!day||typeof day!=="object"||Array.isArray(day)||!validDayDate(day.date)||(index>0&&result.daily[index-1].date>=day.date)||dailyFields.some(key=>!validCounter(day[key])||day.container_memory_percent_milli_max>100000))||dailyFields.some(key=>!validCounter(result.totals[key]))||derivedFields.some(key=>result.totals[key]!==null&&(!Number.isFinite(result.totals[key])||result.totals[key]<0))||result.totals.container_memory_percent_average>100||result.totals.container_memory_percent_max>100||result.totals.token_count!==result.totals.prompt_tokens+result.totals.completion_tokens||!Number.isSafeInteger(result.totals.token_count))throw new Error("The analytics response contains malformed dates, counters, period metadata or derived metrics; the previous report has been preserved.");
  const t=result.totals;const root=$("analytics-totals"),fragment=document.createDocumentFragment();
  const activityKeys=["inference_requests","generated_responses","delivered_messages","suppressed_messages","delivery_failures","inference_failures","token_count","chat_messages_received","chat_messages_sent","suppressed_outputs","event_reactions_sent","proactive_messages_sent","actions_executed","offline_previews"];
  const hasUsageActivity=activityKeys.some(key=>Number(t[key]||0)>0);
  const hasSystemTelemetry=["load_average_1m_average","container_memory_percent_max"].some(key=>typeof t[key]==="number"&&Number.isFinite(t[key]));
  const hasActivity=hasUsageActivity||hasSystemTelemetry;
  const emptyState=$("analytics-empty-state");
  if(emptyState){
   emptyState.hidden=hasActivity;
   emptyState.replaceChildren();
   if(!hasActivity){
    const heading=document.createElement("h3");
    heading.textContent="No aggregate activity yet";
    const explanation=document.createElement("p");
    explanation.className="muted";
    explanation.id="analytics-empty-state-copy";
    explanation.textContent=result.enabled
     ?"No activity has been recorded in this reporting window yet. Metrics will appear after the companion processes chat, inference or stream events."
     :"No activity is available because aggregate analytics are disabled. Enable analytics to begin collecting privacy-safe totals; existing chat text and viewer identities are not collected.";
    emptyState.append(heading,explanation);
    if(!result.enabled){
     const enable=document.createElement("button");
     enable.type="button";enable.className="secondary";enable.textContent="Enable aggregate analytics";
     enable.setAttribute("aria-describedby","analytics-empty-state-copy analytics-status");
     enable.addEventListener("click",()=>{
      const control=$("analytics-enabled");
      if(!control||control.disabled||analyticsSaving||analyticsLoading||analyticsDeleting)return;
      control.checked=true;
      control.dispatchEvent(new Event("change",{bubbles:true}));
     });
     emptyState.appendChild(enable);
    }
   }
  }
  const metrics=[
   ["Inference requests",t.inference_requests],["Generated responses",t.generated_responses],["Delivered messages",t.delivered_messages],["Suppressed messages",t.suppressed_messages],["Delivery failures",t.delivery_failures],["Inference failures",t.inference_failures],
   ["Tokens",t.token_count],["Prompt throughput",t.prompt_tokens_per_second===null?"Not reported":t.prompt_tokens_per_second+" tokens/s"],["Generation throughput",t.completion_tokens_per_second===null?"Not reported":t.completion_tokens_per_second+" tokens/s"],["Average latency",t.inference_ms_average+" ms"],["Maximum latency",t.inference_ms_max+" ms"],["System load average",t.load_average_1m_average===null?"Not reported":t.load_average_1m_average],["Container memory (max)",t.container_memory_percent_max===null?"Not reported":t.container_memory_percent_max+"%"],
   ["Chat messages received",t.chat_messages_received],["Chat messages sent",t.chat_messages_sent],["Suppressed outputs",t.suppressed_outputs],["Event reactions",t.event_reactions_sent],
   ["Proactive messages",t.proactive_messages_sent],["Actions executed",t.actions_executed],["Offline previews",t.offline_previews]
  ];
  metrics.forEach(([name,value])=>{const card=document.createElement("article");card.className="card";const title=document.createElement("strong");title.textContent=String(value);card.appendChild(title);const label=document.createElement("p");label.className="muted";label.textContent=name;card.appendChild(label);fragment.appendChild(card)});
  const dailyActivityKeys=["resource_samples","inference_requests","inference_successes","inference_failures","generated_responses","delivered_messages","delivery_failures","suppressed_messages","load_average_1m_reports","container_memory_percent_reports","prompt_tokens","completion_tokens","chat_messages_received","chat_messages_sent","suppressed_outputs","event_reactions_sent","proactive_messages_sent","actions_executed","offline_previews"];
  const dailyHasActivity=(result.daily||[]).some(day=>dailyActivityKeys.some(key=>Number(day[key]||0)>0));
  const dailyOutput=$("analytics-daily");
  const dailyText=dailyHasActivity?(result.daily||[]).map(day=>day.date+" · "+day.generated_responses+" generated · "+day.delivered_messages+" delivered · "+day.suppressed_messages+" suppressed · "+day.delivery_failures+" delivery failures · "+day.inference_failures+" inference failures · "+(day.load_average_1m_reports?((day.load_average_1m_milli_total/day.load_average_1m_reports/1000).toFixed(2)+" load avg"):"load unavailable")+" · "+(day.container_memory_percent_reports?((day.container_memory_percent_milli_max/1000).toFixed(1)+"% max memory"):"memory utilisation unavailable")+" · "+(day.prompt_tokens+day.completion_tokens)+" tokens · "+(day.inference_requests?Math.round(day.inference_ms_total/day.inference_requests):0)+" ms avg · "+day.chat_messages_sent+" chat messages").join("
"):"No daily activity is recorded in this reporting window. Keep aggregate analytics enabled and allow the companion to process chat, inference or stream events; choose a longer reporting window if activity may fall outside this period.";
  dailyOutput.className=dailyHasActivity?"muted":"empty-state";
  dailyOutput.textContent=dailyText;$("analytics-enabled").checked=result.enabled===true;savedAnalyticsEnabled=enabledControl.checked;
  lastAnalyticsReport=result;
  announceStatus("analytics-status","Loaded "+result.period_days+"-day aggregate report · "+result.retention_days+"-day retention.");
  return true;
 }catch(error){
  if(lastAnalyticsReport&&[7,14,30].includes(Number(lastAnalyticsReport.period_days))&&periodControl){
   // Keep the period selector aligned with the report still visible/exportable.
   periodControl.value=String(lastAnalyticsReport.period_days);
  }
  announceStatus("analytics-status",lastAnalyticsReport
   ?"Refresh failed: "+error.message+" The previous successful "+lastAnalyticsReport.period_days+"-day report remains displayed and selected; export still uses that report."
   :"Analytics unavailable: "+error.message);
  return false;
 }finally{
  analyticsLoading=false;renderAnalyticsControlState();
 }
}
$("analytics-refresh").onclick=refreshAnalytics;
$("analytics-period").onchange=refreshAnalytics;
$("analytics-export").onclick=()=>{
 if(!lastAnalyticsReport){announceStatus("analytics-status","Load analytics before exporting.");return}
 const columns=["date","inference_requests","inference_successes","inference_failures","generated_responses","delivered_messages","delivery_failures","suppressed_messages","resource_samples","load_average_1m_milli_total","load_average_1m_reports","load_average_1m_milli_max","container_memory_current_bytes_max","container_memory_percent_milli_total","container_memory_percent_reports","container_memory_percent_milli_max","prompt_tokens","completion_tokens","inference_ms_total","inference_ms_max","chat_messages_received","chat_messages_sent","suppressed_outputs","event_reactions_sent","proactive_messages_sent","actions_executed","offline_previews"];
 const rows=[columns,...(lastAnalyticsReport.daily||[]).map(day=>columns.map(key=>day[key]??0))];
 const csv=rows.map(row=>row.map(value=>'"'+String(value).replace(/"/g,'""')+'"').join(",")).join("\r
");
 const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));const link=document.createElement("a");link.href=url;link.download="localcast-ai-usage-analytics-"+lastAnalyticsReport.period_days+"d.csv";document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);
 announceStatus("analytics-status","Privacy-safe aggregate CSV export created; no viewer or chat content is included.");
};
$("analytics-enabled").onchange=async()=>{
 const control=$("analytics-enabled"),submitted=control.checked;
 if(analyticsSaving||analyticsLoading||analyticsDeleting){if(savedAnalyticsEnabled!==null)control.checked=savedAnalyticsEnabled;return}
 let saveRequestSubmitted=false,needsReadBack=false;
 analyticsSaving=true;control.dataset.saving="true";renderAnalyticsControlState();
 try{
  if(savedAnalyticsEnabled===null){throw new Error("The saved analytics preference baseline is unavailable. Refresh analytics before changing this setting.");}
  const request=api("/api/v1/settings",{method:"POST",body:JSON.stringify({usage_analytics_enabled:submitted,expected_values:{usage_analytics_enabled:savedAnalyticsEnabled}})});
   saveRequestSubmitted=true;
   const result=await request;
  if(!result||result.saved!==true||!result.settings||result.settings.usage_analytics_enabled!==submitted||!validateSingleSettingApplyAcknowledgement(result,"usage_analytics_enabled","next_analytics_sample","Controls collection at the next analytics/inference sample; it does not change existing records."))throw new Error("The server did not confirm the requested analytics preference and its exact apply metadata.");
  savedAnalyticsEnabled=submitted;
  announceStatus("analytics-status","Analytics preference saved. New metrics collection is "+(submitted?"enabled":"disabled")+". The setting is consumed at the next analytics/inference sample; existing records are unchanged.");
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted&&error.status===409){
   savedAnalyticsEnabled=null;needsReadBack=true;
   announceStatus("analytics-status","The analytics preference changed in another editor. This stale save was rejected; refreshing the canonical preference before you try again.");
  }else if(saveRequestSubmitted){
   savedAnalyticsEnabled=null;control.checked=submitted;needsReadBack=true;
   announceStatus("analytics-status","Analytics preference acknowledgement is uncertain: "+error.message+" Reading the canonical analytics preference before advising whether to retry.");
  }else{
   if(savedAnalyticsEnabled!==null)control.checked=savedAnalyticsEnabled;
   announceStatus("analytics-status","Analytics preference save was not submitted: "+error.message+" The previous saved value is retained.");
  }
 }finally{
  analyticsSaving=false;control.dataset.saving="false";renderAnalyticsControlState();
 }
 if(needsReadBack){
  const refreshed=await refreshAnalytics();
  if(refreshed){
   const matches=savedAnalyticsEnabled===submitted;
   announceStatus("analytics-status",matches
    ?"Analytics preference reconciled: the canonical saved value matches the submitted "+(submitted?"enabled":"disabled")+" choice. The report and saved baseline have been refreshed."
    :"Analytics preference reconciled: the canonical saved value differs from the submitted choice. The checkbox now shows the saved server value; review it before making another change.");
  }else{
   savedAnalyticsEnabled=null;
   announceStatus("analytics-status","Analytics preference outcome remains unknown because canonical read-back failed. The checkbox is not a verified saved value; refresh analytics successfully before changing the preference or retrying.");
  }
 }
};
$("analytics-delete").onclick=async()=>{
 if(analyticsDeleting||analyticsLoading||analyticsSaving)return;
 const confirmation=window.prompt("Type DELETE ANALYTICS to permanently delete the stored aggregate history.");
 if(confirmation!=="DELETE ANALYTICS")return;
 analyticsDeleting=true;
 const panel=$("system-usage-and-performance-analytics");
 renderAnalyticsControlState();
 announceStatus("analytics-status","Deleting aggregate analytics history…");
 let requestSubmitted=false,deleted=false,deleteOutcomeUnknown=false,deleteError="";
 try{
  
  const deletePromise=api("/api/v1/analytics",{method:"POST",body:JSON.stringify({action:"delete",confirmation})});
  requestSubmitted=true;
  const result=await deletePromise;
  if(result?.deleted!==true)throw new Error("The server did not confirm analytics history deletion.");
  deleted=true;
  announceStatus("analytics-status","Analytics history deletion confirmed. Refreshing the report…");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  deleteError=error.message;
  deleteOutcomeUnknown=requestSubmitted;
  announceStatus("analytics-status",requestSubmitted?"Analytics history deletion is unconfirmed: "+error.message+" The server may have completed deletion before the response failed. Refreshing the report to inspect the current state…":"Analytics history deletion was not submitted: "+error.message+" No deletion request was sent.");
 }
 finally{
  analyticsDeleting=false;renderAnalyticsControlState();
 }
 if(deleted||deleteOutcomeUnknown){
   // A confirmed or uncertain deletion invalidates the previous report and its export source.
  // If the request reached the server, the old report may no longer represent retained history.
  lastAnalyticsReport=null;
  $("analytics-totals")?.replaceChildren();
  const daily=$("analytics-daily");if(daily){daily.textContent=deleted?"Analytics history was deleted. Refresh to load the current report.":"Analytics deletion outcome is unconfirmed. Refresh to load the current report; the previous report is no longer available for export.";daily.className="empty-state"}
  const emptyState=$("analytics-empty-state");if(emptyState){emptyState.hidden=true;emptyState.replaceChildren()}
  const refreshed=await refreshAnalytics();
  if(deleted)announceStatus("analytics-status",refreshed?"Analytics history deletion confirmed. The report has been refreshed; review the current totals and enabled preference.":"Analytics history deletion confirmed by the server, but the follow-up report could not be loaded. The deletion remains confirmed; refresh analytics to inspect the current totals and enabled preference.");
  else announceStatus("analytics-status",refreshed?"Deletion response was lost or invalid ("+deleteError+"). The analytics report has been refreshed; inspect its current totals and enabled state before retrying.":"Deletion response was lost or invalid ("+deleteError+"), and the follow-up report could not be loaded. The deletion outcome remains unknown; refresh analytics before retrying.");
 }
};

function formatDiscoveredEntries(result,field,label){if(!result||result.status!=="ok")return label+" unavailable. "+(result?.error||"Connect to Streamer.bot and refresh capabilities.");const entries=Array.isArray(result[field])?result[field]:[];if(!entries.length)return "0 "+label.toLowerCase()+" discovered.";const heading=entries.length+" "+label.toLowerCase()+" discovered.";return heading+"\
\
"+entries.map((item,index)=>{const title=item.name||item.eventName||item.id||("Entry "+(index+1));return title+"\
"+JSON.stringify(item,null,2)}).join("\
\
").slice(0,60000)}
let streamerBotCapabilityRefreshBusy=false;
function renderStreamerBotCapabilityRefreshState(){const button=$('capability-refresh');if(button)button.disabled=streamerBotCapabilityRefreshBusy}
async function refreshStreamerBotCapabilities({afterRequest=false}={}){
 if(streamerBotCapabilityRefreshBusy&&!afterRequest)return false;
 if(!afterRequest)streamerBotCapabilityRefreshBusy=true;
 renderStreamerBotCapabilityRefreshState();
 try{
  let result=await api("/api/v1/streamerbot/capabilities");
  let polls=0;
  while(result&&result.status==="refreshing"&&polls<40){
   polls++;announceStatus("capability-status","Refreshing… ("+polls+"/40)");
   await new Promise(resolve=>window.setTimeout(resolve,1500));
   result=await api("/api/v1/streamerbot/capabilities");
  }
  if(!result||typeof result.status!=="string"||!result.capabilities||typeof result.capabilities!=="object"||Array.isArray(result.capabilities))throw new Error("The Streamer.bot capability response has an invalid shape.");
  const caps=result.capabilities,commandText=formatDiscoveredEntries(caps.GetCommands,"commands","Commands"),triggerText=formatDiscoveredEntries(caps.GetCodeTriggers,"triggers","Code triggers");
  const actionsDiscovery=caps.GetActions;let actionFragment=null;
  if(actionsDiscovery&&actionsDiscovery.actions!==undefined){
   if(!Array.isArray(actionsDiscovery.actions)||actionsDiscovery.actions.some(item=>!item||typeof item.id!=="string"||!item.id))throw new Error("The discovered action list is malformed.");
   actionFragment=document.createDocumentFragment();
   actionsDiscovery.actions.forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=(item.name||item.id)+" ("+item.id+")";option.disabled=item.enabled===false;if(item.enabled===false){option.textContent+=" (disabled in Streamer.bot)";option.title="This action is disabled in Streamer.bot. Enable it there before using it."}actionFragment.appendChild(option)});
   if(!actionsDiscovery.actions.length){const option=document.createElement("option");option.value="";option.textContent="No discovered actions";actionFragment.appendChild(option)}
  }
  const eventDiscovery=caps.GetEvents,eventCatalogReady=eventDiscovery?.status==="ok"&&eventDiscovery.events&&typeof eventDiscovery.events==="object"&&!Array.isArray(eventDiscovery.events);
  $("capability-details").textContent=JSON.stringify(caps,null,2);
  $("command-discovery").textContent=commandText;$("trigger-discovery").textContent=triggerText;
  if(eventCatalogReady){window.LocalCastEventSubscriptions.setCatalog(eventDiscovery.events)}
  else{announceStatus("event-subscription-status","Streamer.bot event discovery is unavailable; the last successfully discovered event catalog remains displayed. Refresh capabilities after the connection recovers.")}
  if(actionFragment){$("action-select").replaceChildren(actionFragment);updateActionExecuteState()}
  announceStatus("capability-status",result.status==="refreshing"
   ?"Discovery is taking longer than expected. Check the Streamer.bot connection and refresh again."
   :(result.status||"unknown"));
  return true;
 }catch(error){announceStatus("capability-status","Capability discovery failed: "+error.message+" The previous successful capability details and action options remain displayed.");return false}
 finally{if(!afterRequest)streamerBotCapabilityRefreshBusy=false;renderStreamerBotCapabilityRefreshState()}
}
async function requestCapabilityRefresh(){if(streamerBotCapabilityRefreshBusy)return false;streamerBotCapabilityRefreshBusy=true;renderStreamerBotCapabilityRefreshState();try{await api("/api/v1/streamerbot/capabilities/refresh",{method:"POST",body:"{}"});announceStatus("capability-status","Refreshing…");return await refreshStreamerBotCapabilities({afterRequest:true})}catch(e){announceStatus("capability-status","Capability refresh failed: "+e.message);return false}finally{streamerBotCapabilityRefreshBusy=false;renderStreamerBotCapabilityRefreshState()}}
function searchModels(){return window.LocalCastModelManager.searchModels()}
function startDirectUrlDownload(url){return window.LocalCastModelManager.startDirectUrlDownload(url)}
function inspectModel(){return window.LocalCastModelManager.inspectModel()}
function showSelectedModel(){return window.LocalCastModelManager.showSelectedModel()}
function beginModelDownload(){return window.LocalCastModelManager.beginModelDownload()}
function cancelModelDownload(){return window.LocalCastModelManager.cancelModelDownload()}
function refreshModelParameters(options){return window.LocalCastModelManager.refreshModelParameters(options)}
function refreshModelFiles(){return window.LocalCastModelManager.refreshModelFiles()}
function refreshPartialDownloads(){return window.LocalCastModelManager.refreshPartialDownloads()}
function setActiveModel(){return window.LocalCastModelManager.setActiveModel()}
function renderOutputDiagnostics(runtime){
 const target=$("runtime-output-diagnostics");if(!target)return;
 const entries=Array.isArray(runtime?.output_diagnostics)?runtime.output_diagnostics.slice(-50):[];
 if(!entries.length){target.textContent="No outbound provider results recorded in this runtime session.";return}
 target.textContent=entries.map(item=>{
  const timestamp=typeof item?.timestamp==="string"?item.timestamp:"time unavailable";
  const kind=typeof item?.kind==="string"?item.kind:"unknown operation";
  const platform=typeof item?.platform==="string"?item.platform:"unknown platform";
  const status=typeof item?.status==="string"?item.status:"unknown";
  const reason=typeof item?.reason==="string"?item.reason:"unknown";
  return timestamp+" · "+kind+" · "+platform+" · "+status+" · "+reason;
 }).join("
");
}
function renderProviderRegistryHealth(runtime){
 const target=$("provider-registry-health");if(!target)return;
 const providers=Array.isArray(runtime.provider_registry)?runtime.provider_registry:[];
 if(!providers.length){target.textContent="No native provider adapters are currently registered.";return}
 target.textContent=providers.slice(0,128).map(item=>{
  const identity=[item.provider,item.platform,item.account_id].filter(value=>typeof value==="string"&&value).join(" / ")||"Unknown provider";
  const state=typeof item.state==="string"?item.state:"unknown";
  const operation=typeof item.last_operation==="string"?item.last_operation:"none";
  const error=typeof item.last_error==="string"&&item.last_error?" · last error: "+item.last_error:"";
  const detail=item.last_error_detail&&typeof item.last_error_detail==="object"?item.last_error_detail:null;
  const structuredError=detail?[
   typeof detail.category==="string"?detail.category:null,
   typeof detail.code==="string"?detail.code:null,
   typeof detail.message==="string"?detail.message:null,
   typeof detail.retryable==="boolean"?(detail.retryable?"retryable":"not retryable"):null
  ].filter(Boolean).join(" / "):"";
  const diagnostic=structuredError?"
  Failure detail: "+structuredError:"";
  return identity+" · "+state+" · last operation: "+operation+error+diagnostic;
 }).join("
");
}
function renderProviderCapabilities(runtime){
 const target=$("provider-capability-inventory");if(!target)return;
 if(!runtime||!Array.isArray(runtime.provider_capabilities)){
  target.textContent="Capability inventory is not available in this runtime snapshot.";return;
 }
 const providers=runtime.provider_capabilities.slice(0,128);
 if(!providers.length){target.textContent="No native provider capability inventories are currently registered.";return}
 target.textContent=providers.map(item=>{
  const identity=[item.provider,item.platform,item.account_id].filter(value=>typeof value==="string"&&value).join(" / ")||"Unknown provider";
  if(item.status!=="available")return identity+"
  Inventory unavailable ("+(typeof item.error==="string"&&item.error?item.error:"provider error") +").";
  const capabilities=Array.isArray(item.capabilities)?item.capabilities.slice(0,128):[];
  if(!capabilities.length)return identity+"
  No capabilities reported.";
  return identity+"
"+capabilities.map(capability=>{
   const name=typeof capability?.name==="string"?capability.name:"Unnamed capability";
   const state=typeof capability?.state==="string"?capability.state:"unknown";
   const reason=typeof capability?.reason==="string"&&capability.reason?" — "+capability.reason:"";
   return "  • "+name+" · "+state+reason;
  }).join("
");
 }).join("

");
}
function renderNativeTwitchEventSub(runtime){
 const state=$("twitch-eventsub-state"),root=$("twitch-eventsub-subscriptions"),diagnostics=$("twitch-eventsub-diagnostics"),retryAll=$("twitch-eventsub-retry-all"),updated=$("twitch-eventsub-updated"),requiredBadge=$("twitch-eventsub-required-chat"),retryRequired=$("twitch-eventsub-retry-required"),recoverySummary=$("twitch-eventsub-recovery-summary");
 if(updated)updated.textContent="Last runtime snapshot received "+new Date().toLocaleTimeString()+" · updates arrive over the live runtime event stream.";
 if(!state||!root||!diagnostics)return;
 const data=runtime&&runtime.native_twitch_eventsub;
 if(!data||typeof data!=="object"){
  state.textContent="Not available";state.className="status";root.textContent="Native Twitch EventSub diagnostics are not available. Start the native Twitch runtime.";retryAll.disabled=true;diagnostics.textContent="No EventSub diagnostics available.";return;
 }
 state.textContent=(data.state||"unknown")+" · "+(data.worker_alive?"worker active":"worker inactive");
 const required=data.required_subscription_status&&typeof data.required_subscription_status==="object"?data.required_subscription_status:{};
 if(requiredBadge){requiredBadge.textContent="Required chat: "+(required.status||"unknown")+(required.reason?" · "+required.reason:"");requiredBadge.className="status "+(required.status==="enabled"?"ok":required.status==="unavailable"?"bad":"loading")}
 if(retryRequired)retryRequired.disabled=required.status!=="unavailable"||data.state!=="connected";
 state.className="status "+(data.state==="connected"?"ok":(["authorization_error","authorization_revoked","stopped"].includes(data.state)?"bad":"loading"));
 const families=data.optional_subscription_status&&typeof data.optional_subscription_status==="object"?data.optional_subscription_status:{};
 const retryDetails=data.optional_subscription_retry_details&&typeof data.optional_subscription_retry_details==="object"?data.optional_subscription_retry_details:{};
 const sessionRecoveryHistory=Array.isArray(data.optional_recovery_history)?data.optional_recovery_history.slice(-32):[];
 const lifetimeRecoveryHistory=Array.isArray(data.optional_recovery_history_archive)?data.optional_recovery_history_archive.slice(-128):sessionRecoveryHistory;
 const historyScope=$("twitch-eventsub-history-scope");
 const liveRecoveryHistory=historyScope&&historyScope.value==="all"?lifetimeRecoveryHistory:sessionRecoveryHistory;
 const importedHistoryStorageKey="streamerbot-ai.eventsub-recovery-import.v1";
 if(!Array.isArray(window._eventSubImportedRecoveryHistory)){
  try{
   const stored=JSON.parse(window.localStorage.getItem(importedHistoryStorageKey)||"[]");
   window._eventSubImportedRecoveryHistory=Array.isArray(stored)?stored.filter(record=>record&&typeof record==="object"&&(record.result==="recovered"||record.result==="failed")&&typeof record.family==="string"&&typeof record.event_type==="string"&&(Number(record.recorded_at)>0||Number(record.at)>0)).slice(-128):[];
  }catch(_error){window._eventSubImportedRecoveryHistory=[];}
 }
 const importedRecoveryHistory=window._eventSubImportedRecoveryHistory;
 const recoveryHistory=liveRecoveryHistory.map(item=>({...item,_history_source:"live"})).concat(importedRecoveryHistory.map(item=>({...item,_history_source:"imported"}))).sort((a,b)=>{const time=item=>Number(item?.recorded_at)>0?Number(item.recorded_at):Number(item?.at)>0?Number(item.at):0;return time(a)-time(b);}).slice(-128);
 const recoveryStreakTrend=entries=>{
  if(!entries.length)return null;
  const currentResult=entries[0].result;
  let current=0;while(current<entries.length&&entries[current].result===currentResult)current++;
  if(current>=entries.length)return {result:currentResult,current,previous:null,delta:null};
  const previousResult=entries[current].result;
  let previous=0;while(current+previous<entries.length&&entries[current+previous].result===previousResult)previous++;
  return {result:currentResult,current,previous,previousResult,delta:current-previous};
 };
 const latestRecovery=new Map(),recoveryPerformance=new Map(),familyRecoveryPerformance=new Map();
 recoveryHistory.forEach(entry=>{
  if(!entry||typeof entry!=="object"||typeof entry.family!=="string"||!entry.family||typeof entry.event_type!=="string"||!entry.event_type||(entry.result!=="recovered"&&entry.result!=="failed"))return;
  const key=entry.family+":"+entry.event_type;
  latestRecovery.set(key,entry);
  if(!recoveryPerformance.has(key))recoveryPerformance.set(key,{attempts:0,recovered:0,failed:0,durations:[],latest:entry});
  const metrics=recoveryPerformance.get(key);metrics.attempts++;
  if(entry.result==="recovered")metrics.recovered++;else metrics.failed++;
  const duration=Number(entry.duration_ms);if(Number.isFinite(duration)&&duration>=0)metrics.durations.push(duration);
  metrics.latest=entry;
  if(!familyRecoveryPerformance.has(entry.family))familyRecoveryPerformance.set(entry.family,{attempts:0,recovered:0,failed:0,durations:[],latest:entry});
  const familyMetrics=familyRecoveryPerformance.get(entry.family);familyMetrics.attempts++;
  if(entry.result==="recovered")familyMetrics.recovered++;else familyMetrics.failed++;
  if(Number.isFinite(duration)&&duration>=0)familyMetrics.durations.push(duration);
  familyMetrics.latest=entry;
 });
 if(recoverySummary){
  const totals={attempts:0,recovered:0,failed:0,durations:[]};
  recoveryHistory.forEach(entry=>{
   if(!entry||typeof entry!=="object"||(entry.result!=="recovered"&&entry.result!=="failed"))return;
   totals.attempts++;
   if(entry.result==="recovered")totals.recovered++;else totals.failed++;
   const duration=Number(entry.duration_ms);
   if(Number.isFinite(duration)&&duration>=0)totals.durations.push(duration);
  });
  const average=totals.durations.length?totals.durations.reduce((sum,value)=>sum+value,0)/totals.durations.length:null;
  const format=value=>value===null?"—":value>=1000?(value/1000).toFixed(2)+"s":Math.round(value)+"ms";
  const recentOutcomes=recoveryHistory.slice().reverse().filter(entry=>entry&&typeof entry==="object"&&(entry.result==="recovered"||entry.result==="failed"));
  const overallTrend=recoveryStreakTrend(recentOutcomes);
  const latestOutcome=overallTrend?.result||null;
  const streakCount=overallTrend?.current||0;
  const trendLabel=overallTrend&&overallTrend.previous!==null?" · "+(overallTrend.delta>0?"↑":overallTrend.delta<0?"↓":"→")+Math.abs(overallTrend.delta)+" vs previous "+overallTrend.previousResult+" run ("+overallTrend.previous+")":"";
  const streakLabel=streakCount?" · streak "+streakCount+" "+latestOutcome+trendLabel:"";
  recoverySummary.textContent=totals.attempts
   ?"Optional recovery · "+totals.attempts+" attempts · "+(totals.recovered/totals.attempts*100).toFixed(1)+"% success · avg "+format(average)+streakLabel
   :"Optional recovery · no attempts recorded";
  recoverySummary.title=totals.attempts?totals.recovered+" recovered · "+totals.failed+" failed · "+totals.durations.length+" duration samples"+(streakCount?" · latest "+streakCount+" consecutive "+latestOutcome+" outcomes"+(overallTrend.previous!==null?" · previous "+overallTrend.previousResult+" run: "+overallTrend.previous:""):""):"No optional subscription recovery attempts in this scope.";
 }
 const fragments=document.createDocumentFragment();let unavailable=0;
 Object.keys(families).sort().slice(0,32).forEach(family=>{
  const item=families[family];if(!item||typeof item!=="object")return;
  const card=document.createElement("article");card.className="configuration-overview-card";
  const heading=document.createElement("div");heading.className="configuration-overview-card-head";
  const title=document.createElement("h3");title.textContent=family;heading.appendChild(title);
  const badge=document.createElement("span");badge.className="status "+(item.status==="enabled"?"ok":item.status==="unavailable"?"bad":"loading");badge.textContent=item.status||"unknown";heading.appendChild(badge);card.appendChild(heading);
  const familyMetrics=familyRecoveryPerformance.get(family);
  if(familyMetrics){
   const average=familyMetrics.durations.length?familyMetrics.durations.reduce((total,value)=>total+value,0)/familyMetrics.durations.length:null;
   const latestDuration=Number(familyMetrics.latest.duration_ms);
   const format=value=>value===null?"—":value>=1000?(value/1000).toFixed(2)+"s":Math.round(value)+"ms";
   const familyOutcomes=recoveryHistory.slice().reverse().filter(entry=>entry&&typeof entry==="object"&&entry.family===family&&(entry.result==="recovered"||entry.result==="failed"));
   const familyTrend=recoveryStreakTrend(familyOutcomes);
   const latestFamilyOutcome=familyTrend?.result||null;
   const familyStreakCount=familyTrend?.current||0;
   const familyTrendLabel=familyTrend&&familyTrend.previous!==null?" · "+(familyTrend.delta>0?"↑":familyTrend.delta<0?"↓":"→")+Math.abs(familyTrend.delta)+" vs previous "+familyTrend.previousResult+" run ("+familyTrend.previous+")":"";
   const familyStreakLabel=familyStreakCount?" · streak "+familyStreakCount+" "+latestFamilyOutcome+familyTrendLabel:"";
   const summary=document.createElement("p");summary.className="muted";summary.textContent="Family recovery · "+familyMetrics.attempts+" attempts · "+familyMetrics.recovered+" recovered · "+familyMetrics.failed+" failed · "+(familyMetrics.recovered/familyMetrics.attempts*100).toFixed(1)+"% success · avg "+format(average)+" · latest "+familyMetrics.latest.result+(Number.isInteger(Number(familyMetrics.latest.attempt))?" #"+Number(familyMetrics.latest.attempt):"")+(Number.isFinite(latestDuration)&&latestDuration>=0?" · "+format(latestDuration):"")+familyStreakLabel;
   if(familyStreakCount)summary.title=familyStreakCount+" consecutive "+latestFamilyOutcome+" outcomes for this family in the selected history scope.";
   card.appendChild(summary);
  }
  const events=item.events&&typeof item.events==="object"?item.events:{};
  Object.keys(events).sort().slice(0,64).forEach(type=>{
   const event=events[type];if(!event||typeof event!=="object")return;
   const retryInfo=retryDetails[family+":"+type]&&typeof retryDetails[family+":"+type]==="object"?retryDetails[family+":"+type]:null;
   const row=document.createElement("div");row.className="row";row.style.justifyContent="space-between";row.style.marginTop="8px";
   const recoveryKey=family+":"+type,lastRecovery=latestRecovery.get(recoveryKey),performance=recoveryPerformance.get(recoveryKey);
   const eventOutcomes=recoveryHistory.slice().reverse().filter(entry=>entry&&typeof entry==="object"&&entry.family===family&&entry.event_type===type&&(entry.result==="recovered"||entry.result==="failed"));
   const eventTrend=recoveryStreakTrend(eventOutcomes);
   const latestEventOutcome=eventTrend?.result||null;
   const eventStreakCount=eventTrend?.current||0;
   const eventTrendLabel=eventTrend&&eventTrend.previous!==null?" · "+(eventTrend.delta>0?"↑":eventTrend.delta<0?"↓":"→")+Math.abs(eventTrend.delta)+" vs previous "+eventTrend.previousResult+" run ("+eventTrend.previous+")":"";
   const eventStreakLabel=eventStreakCount?" · streak "+eventStreakCount+" "+latestEventOutcome+eventTrendLabel:"";
   const detail=document.createElement("span");detail.className="muted";detail.textContent=type+" · "+(event.status||"unknown")+(event.reason?" · "+event.reason:"")+(lastRecovery?" · last recovery "+lastRecovery.result+" (attempt "+(Number(lastRecovery.attempt)||0)+")":"")+eventStreakLabel+(retryInfo?" · retry "+(retryInfo.status||"scheduled")+" · attempt "+(Number(retryInfo.attempts)||0):"");
   if(eventStreakCount)detail.title=eventStreakCount+" consecutive "+latestEventOutcome+" outcomes for this event type in the selected history scope.";
   row.appendChild(detail);
   if(performance){
    const average=performance.durations.length?performance.durations.reduce((total,value)=>total+value,0)/performance.durations.length:null;
    const latestDuration=Number(performance.latest.duration_ms);
    const format=value=>value===null?"—":value>=1000?(value/1000).toFixed(2)+"s":Math.round(value)+"ms";
    const metrics=document.createElement("small");metrics.className="muted";metrics.textContent="Recovery · "+performance.attempts+" attempts · "+performance.recovered+" recovered · "+performance.failed+" failed · "+(performance.recovered/performance.attempts*100).toFixed(1)+"% success · avg "+format(average)+" · latest "+performance.latest.result+(Number.isInteger(Number(performance.latest.attempt))?" #"+Number(performance.latest.attempt):"")+(Number.isFinite(latestDuration)&&latestDuration>=0?" · "+format(latestDuration):"");
    metrics.style.display="block";metrics.style.flexBasis="100%";row.appendChild(metrics);
   }
   if(retryInfo){const countdown=document.createElement("span");countdown.className="muted";countdown.dataset.eventsubDeadline=String(Date.now()+Math.max(0,Number(retryInfo.next_retry_in)||0)*1000);countdown.textContent=(Number(retryInfo.next_retry_in)||0).toFixed(1)+"s";row.appendChild(countdown);}
   if(event.status==="unavailable"){
    unavailable++;
    const button=document.createElement("button");button.type="button";button.className="secondary";button.textContent="Retry";button.dataset.eventsubRetry="event";button.dataset.family=family;button.dataset.eventType=type;button.disabled=data.state!=="connected";button.title="Schedule an immediate retry for "+type+" without disconnecting Twitch.";row.appendChild(button);
   }
   card.appendChild(row);
  });
  if(item.status!=="enabled"){
   const button=document.createElement("button");button.type="button";button.className="secondary";button.textContent="Retry unavailable in family";button.dataset.eventsubRetry="family";button.dataset.family=family;button.disabled=data.state!=="connected";button.style.marginTop="10px";card.appendChild(button);
  }
  fragments.appendChild(card);
 });
 if(!fragments.childNodes.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No optional subscription families have been reported for this session.";fragments.appendChild(empty)}
 root.replaceChildren(fragments);retryAll.disabled=unavailable===0||data.state!=="connected";
 if(!window._eventSubRetryCountdownTimer)window._eventSubRetryCountdownTimer=setInterval(()=>document.querySelectorAll("[data-eventsub-deadline]").forEach(node=>{const left=Math.max(0,(Number(node.dataset.eventsubDeadline)||Date.now())-Date.now())/1000;node.textContent=left.toFixed(1)+"s";}),250);
 const historyRoot=$("twitch-eventsub-history"),historyFilter=$("twitch-eventsub-history-filter");
 if(historyRoot){
  const filter=historyFilter&&["all","recovered","failed"].includes(historyFilter.value)?historyFilter.value:"all";
  const rangeValue=["all","24h","7d","30d"].includes(window._eventSubHistoryRange)?window._eventSubHistoryRange:"all";
  const rangeMs=rangeValue==="24h"?86400000:rangeValue==="7d"?7*86400000:rangeValue==="30d"?30*86400000:null;
  const rangeCutoff=rangeMs===null?null:Date.now()-rangeMs;
  const sourceValue=["all","live","imported"].includes(window._eventSubHistorySource)?window._eventSubHistorySource:"all";
  const sourceHistory=recoveryHistory.filter(item=>sourceValue==="all"||(item._history_source||"live")===sourceValue);
  const allOutcomes=sourceHistory.filter(item=>item&&typeof item==="object"&&(item.result==="recovered"||item.result==="failed"));
  const validOutcomes=rangeCutoff===null?allOutcomes:allOutcomes.filter(item=>{const timestamp=Number(item.recorded_at)>0?Number(item.recorded_at)*1000:Number(item.at)>0?Number(item.at)*1000:null;return timestamp!==null&&timestamp>=rangeCutoff;});
  const recoveredCount=validOutcomes.filter(item=>item.result==="recovered").length;
  const failedCount=validOutcomes.length-recoveredCount;
  const durations=validOutcomes.map(item=>Number(item.duration_ms)).filter(value=>Number.isFinite(value)&&value>=0);
  const averageDuration=durations.length?durations.reduce((total,value)=>total+value,0)/durations.length:null;
  const formatDuration=value=>value===null?"—":value>=1000?(value/1000).toFixed(2)+"s":Math.round(value)+"ms";
  const summary=document.createElement("p");summary.className="muted";
  summary.textContent="Summary · "+validOutcomes.length+" attempts · "+recoveredCount+" recovered · "+failedCount+" failed · success rate "+(validOutcomes.length?(recoveredCount/validOutcomes.length*100).toFixed(1)+"%":"—")+" · average duration "+formatDuration(averageDuration)+" (records with duration)";
  const periodComparison=document.createElement("p");periodComparison.className="muted";
  if(rangeMs!==null){
   const now=Date.now(),periodStart=now-rangeMs,previousStart=periodStart-rangeMs;
   const timestampOf=item=>Number(item.recorded_at)>0?Number(item.recorded_at)*1000:Number(item.at)>0?Number(item.at)*1000:null;
   const currentPeriod=allOutcomes.filter(item=>{const t=timestampOf(item);return t!==null&&t>=periodStart&&t<=now;});
   const previousPeriod=allOutcomes.filter(item=>{const t=timestampOf(item);return t!==null&&t>=previousStart&&t<periodStart;});
   const periodRate=items=>items.length?items.filter(item=>item.result==="recovered").length/items.length*100:null;
   const periodDuration=items=>{const values=items.map(item=>Number(item.duration_ms)).filter(value=>Number.isFinite(value)&&value>=0);return values.length?values.reduce((sum,value)=>sum+value,0)/values.length:null};
   const currentRate=periodRate(currentPeriod),previousRate=periodRate(previousPeriod);
   const currentDuration=periodDuration(currentPeriod),previousDuration=periodDuration(previousPeriod);
   const signed=value=>(value>0?"+":"")+value.toFixed(1);
   if(previousPeriod.length){
    const rateChange=currentRate===null||previousRate===null?null:currentRate-previousRate;
    const durationChange=currentDuration===null||previousDuration===null?null:currentDuration-previousDuration;
    periodComparison.textContent="Period comparison · "+currentPeriod.length+" vs "+previousPeriod.length+" attempts · success rate "+(rateChange===null?"—":signed(rateChange)+" percentage points")+(durationChange===null?"":" · average duration "+signed(durationChange)+"ms")+".";
   }else{
    periodComparison.textContent="Period comparison · previous "+rangeValue+" period has no recorded outcomes yet.";
   }
  }else{
   periodComparison.textContent="Period comparison · choose a bounded date range to compare consecutive periods.";
  }
  const trend=document.createElement("p");trend.className="muted";
  const historyStreakTrend=recoveryStreakTrend(validOutcomes.slice().reverse());
  const streakTrend=document.createElement("p");streakTrend.className="muted";
  if(historyStreakTrend){
   const previousRun=historyStreakTrend.previous===null?"no previous opposite-result run":historyStreakTrend.previous+" "+historyStreakTrend.previousResult+" outcomes";
   const movement=historyStreakTrend.previous===null?"":" · "+(historyStreakTrend.delta>0?"↑":historyStreakTrend.delta<0?"↓":"→")+Math.abs(historyStreakTrend.delta)+" vs previous run";
   streakTrend.textContent="Streak trend · "+historyStreakTrend.current+" consecutive "+historyStreakTrend.result+" outcomes · "+previousRun+movement;
  }else{
   streakTrend.textContent="Streak trend · no valid recovery outcomes yet.";
  }
  const recentWindow=validOutcomes.slice(-10),previousWindow=validOutcomes.slice(-20,-10);
  if(previousWindow.length){
   const rate=items=>items.length?items.filter(item=>item.result==="recovered").length/items.length*100:null;
   const durationAverage=items=>{const values=items.map(item=>Number(item.duration_ms)).filter(value=>Number.isFinite(value)&&value>=0);return values.length?values.reduce((total,value)=>total+value,0)/values.length:null};
   const recentRate=rate(recentWindow),previousRate=rate(previousWindow);
   const rateDelta=recentRate-previousRate;
   const recentDuration=durationAverage(recentWindow),previousDuration=durationAverage(previousWindow);
   const durationDelta=recentDuration!==null&&previousDuration!==null?recentDuration-previousDuration:null;
   const signed=value=>(value>0?"+":"")+value.toFixed(1);
   trend.textContent="Trend · latest "+recentWindow.length+" vs previous "+previousWindow.length+" attempts · success rate "+signed(rateDelta)+" percentage points"+(durationDelta===null?"":" · average duration "+signed(durationDelta)+"ms");
  }else{
   trend.textContent="Trend · comparison available after more than 10 recovery outcomes.";
  }
  const historyQuery=typeof window._eventSubHistoryQuery==="string"?window._eventSubHistoryQuery.trim().toLocaleLowerCase():"";
  const selectedFamily=typeof window._eventSubHistoryFamily==="string"?window._eventSubHistoryFamily:"all";
  const selectedEvent=typeof window._eventSubHistoryEvent==="string"?window._eventSubHistoryEvent:"all";
  const historySort=typeof window._eventSubHistorySort==="string"?window._eventSubHistorySort:"newest";
  const entries=(rangeCutoff===null?sourceHistory:sourceHistory.filter(item=>{const timestamp=Number(item?.recorded_at)>0?Number(item.recorded_at)*1000:Number(item?.at)>0?Number(item.at)*1000:null;return timestamp!==null&&timestamp>=rangeCutoff;})).filter(item=>(selectedFamily==="all"||item?.family===selectedFamily)&&(selectedEvent==="all"||item?.event_type===selectedEvent)&&(filter==="all"||item?.result===filter)&&(!historyQuery||[item.family,item.event_type,item.reason,item.result,item._history_source==="imported"?"imported":"live"].some(value=>String(value??"").toLocaleLowerCase().includes(historyQuery))));
  const historyTimestamp=item=>Number(item?.recorded_at)>0?Number(item.recorded_at):Number(item?.at)>0?Number(item.at):0;
  const historyNumber=value=>Number.isFinite(Number(value))?Number(value):null;
  entries.sort((a,b)=>{
   if(historySort==="oldest")return historyTimestamp(a)-historyTimestamp(b);
   if(historySort==="duration-desc"||historySort==="duration-asc"){
    const av=historyNumber(a?.duration_ms),bv=historyNumber(b?.duration_ms);
    if(av===null)return bv===null?historyTimestamp(b)-historyTimestamp(a):1;
    if(bv===null)return -1;
    return (historySort==="duration-desc"?bv-av:av-bv)||historyTimestamp(b)-historyTimestamp(a);
   }
   if(historySort==="attempt-desc"||historySort==="attempt-asc"){
    const av=historyNumber(a?.attempt),bv=historyNumber(b?.attempt);
    if(av===null)return bv===null?historyTimestamp(b)-historyTimestamp(a):1;
    if(bv===null)return -1;
    return (historySort==="attempt-desc"?bv-av:av-bv)||historyTimestamp(b)-historyTimestamp(a);
   }
   return historyTimestamp(b)-historyTimestamp(a);
  });
  const individualPreviousPeriods=new Map();
  if(rangeMs!==null){
   const periodStart=Date.now()-rangeMs,previousStart=periodStart-rangeMs;
   allOutcomes.forEach(item=>{
    const timestamp=Number(item.recorded_at)>0?Number(item.recorded_at)*1000:Number(item.at)>0?Number(item.at)*1000:null;
    if(timestamp===null||timestamp<previousStart||timestamp>=periodStart||typeof item.family!=="string"||typeof item.event_type!=="string")return;
    const key=item.family+" / "+item.event_type;
    if(!individualPreviousPeriods.has(key))individualPreviousPeriods.set(key,[]);
    individualPreviousPeriods.get(key).push(item);
   });
  }
  const familyHistory=new Map(),eventHistory=new Map();
  validOutcomes.forEach(item=>{
   if(typeof item.family!=="string"||!item.family||typeof item.event_type!=="string"||!item.event_type)return;
   if(!familyHistory.has(item.family))familyHistory.set(item.family,[]);
   familyHistory.get(item.family).push(item);
   const key=item.family+" / "+item.event_type;
   if(!eventHistory.has(key))eventHistory.set(key,[]);
   eventHistory.get(key).push(item);
  });
  const appendStreakBreakdown=(headingText,groups)=>{
   const section=document.createElement("section");section.className="eventsub-streak-breakdown";
   const heading=document.createElement("h4");heading.textContent=headingText;section.appendChild(heading);
   if(!groups.size){const empty=document.createElement("p");empty.className="muted";empty.textContent="No grouped recovery outcomes.";section.appendChild(empty);content.appendChild(section);return;}
   const comparisonNow=Date.now(),comparisonStart=rangeMs===null?null:comparisonNow-rangeMs,comparisonPreviousStart=rangeMs===null?null:comparisonStart-rangeMs;
   const timestampOf=item=>Number(item.recorded_at)>0?Number(item.recorded_at)*1000:Number(item.at)>0?Number(item.at)*1000:null;
   const groupKey=item=>headingText==="Family streaks"?item.family:item.family+" / "+item.event_type;
   const previousGroups=new Map();
   if(rangeMs!==null)allOutcomes.forEach(item=>{const timestamp=timestampOf(item);if(timestamp===null||timestamp<comparisonPreviousStart||timestamp>=comparisonStart)return;const key=groupKey(item);if(!previousGroups.has(key))previousGroups.set(key,[]);previousGroups.get(key).push(item);});
   const records=[...groups.entries()].map(([name,items])=>{const previous=previousGroups.get(name)||[];const durationsOf=values=>values.map(item=>Number(item.duration_ms)).filter(value=>Number.isFinite(value)&&value>=0).sort((a,b)=>a-b);const durationAverage=values=>{const durations=durationsOf(values);return durations.length?durations.reduce((sum,value)=>sum+value,0)/durations.length:null};const durationMedian=values=>{const durations=durationsOf(values);return durations.length?(durations.length%2?durations[(durations.length-1)/2]:(durations[durations.length/2-1]+durations[durations.length/2])/2):null};const recovered=items.filter(item=>item.result==="recovered").length,failed=items.filter(item=>item.result==="failed").length,durations=durationsOf(items);return {name,trend:recoveryStreakTrend(items.slice().reverse()),attempts:items.length,successes:recovered,failures:failed,successRate:items.length?recovered/items.length*100:null,previousAttempts:previous.length,previousSuccessRate:previous.length?previous.filter(item=>item.result==="recovered").length/previous.length*100:null,averageDuration:durationAverage(items),medianDuration:durationMedian(items),minDuration:durations.length?durations[0]:null,maxDuration:durations.length?durations[durations.length-1]:null,previousAverageDuration:durationAverage(previous)};});
   const controls=document.createElement("div");controls.className="row";controls.style.gap="8px";controls.style.flexWrap="wrap";
   const search=document.createElement("input");search.type="search";search.placeholder="Filter "+headingText.toLowerCase();search.setAttribute("aria-label","Filter "+headingText.toLowerCase());search.style.maxWidth="240px";
   const outcome=document.createElement("select");outcome.setAttribute("aria-label","Filter streak outcome");
   [["all","All outcomes"],["recovered","Recovered"],["failed","Failed"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=value;option.textContent=label;outcome.appendChild(option)});
   const sort=document.createElement("select");sort.setAttribute("aria-label","Sort "+headingText.toLowerCase());
   [["attempts","Most attempts"],["streak","Longest streak"],["name","Name A–Z"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=value;option.textContent=label;sort.appendChild(option)});
   const pageSize=document.createElement("select");pageSize.setAttribute("aria-label","Groups per page for "+headingText.toLowerCase());
   [[10,"10 per page"],[25,"25 per page"],[50,"50 per page"],[0,"Show all"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=String(value);option.textContent=label;pageSize.appendChild(option)});
   const pageKey=headingText==="Family streaks"?"family":"event";
   const savedPageSize=Number(window["_eventSubStreakPageSize_"+pageKey]);
   pageSize.value=String([10,25,50,0].includes(savedPageSize)?savedPageSize:10);
   const previous=document.createElement("button");previous.type="button";previous.textContent="Previous";
   const next=document.createElement("button");next.type="button";next.textContent="Next";
   const exportCsv=document.createElement("button");exportCsv.type="button";exportCsv.textContent="Export CSV";
   const exportJson=document.createElement("button");exportJson.type="button";exportJson.textContent="Export JSON";
   const exportGroups=()=>{
    const query=search.value.trim().toLocaleLowerCase();
    const filtered=records.filter(group=>(!query||group.name.toLocaleLowerCase().includes(query))&&(outcome.value==="all"||group.trend?.result===outcome.value));
    filtered.sort((a,b)=>sort.value==="name"?a.name.localeCompare(b.name):sort.value==="streak"?(b.trend?.current||0)-(a.trend?.current||0)||b.attempts-a.attempts:b.attempts-a.attempts||a.name.localeCompare(b.name));
    return filtered.map(group=>({name:group.name,attempts:group.attempts,successes:group.successes,failures:group.failures,successRatePercent:group.successRate,currentStreak:group.trend?.current??null,currentResult:group.trend?.result??null,previousStreak:group.trend?.previous??null,previousResult:group.trend?.previousResult??null,streakDelta:group.trend?.delta??null,averageDurationMs:group.averageDuration,medianDurationMs:group.medianDuration,minDurationMs:group.minDuration,maxDurationMs:group.maxDuration,previousSuccessRatePercent:group.previousSuccessRate,previousAverageDurationMs:group.previousAverageDuration,previousPeriodAttempts:group.previousAttempts}));
   };
   const download=(payload,type,extension)=>{
    const blob=new Blob([payload],{type});const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download="eventsub-recovery-"+pageKey+"-streaks-"+new Date().toISOString().slice(0,10)+"."+extension;document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
   };
   exportCsv.addEventListener("click",()=>{const rows=exportGroups(),columns=["name","attempts","successes","failures","successRatePercent","currentStreak","currentResult","previousStreak","previousResult","streakDelta","averageDurationMs","medianDurationMs","minDurationMs","maxDurationMs","previousSuccessRatePercent","previousAverageDurationMs","previousPeriodAttempts"];const csv=[columns,...rows.map(row=>columns.map(key=>row[key]??""))].map(row=>row.map(value=>'"'+String(value).replace(/"/g,'""')+'"').join(",")).join("\r\n");download(csv,"text/csv;charset=utf-8","csv")});
   exportJson.addEventListener("click",()=>download(JSON.stringify({type:pageKey+"-streak-breakdown",generatedAt:new Date().toISOString(),filters:{query:search.value.trim(),outcome:outcome.value,sort:sort.value},groups:exportGroups()},null,2),"application/json;charset=utf-8","json"));
   controls.append(search,outcome,sort,pageSize,previous,next,exportCsv,exportJson);section.appendChild(controls);
   const count=document.createElement("p");count.className="muted";count.setAttribute("role","status");section.appendChild(count);
   const list=document.createElement("ul");section.appendChild(list);
   const render=()=>{
    const query=search.value.trim().toLocaleLowerCase();
    const filtered=records.filter(group=>(!query||group.name.toLocaleLowerCase().includes(query))&&(outcome.value==="all"||group.trend?.result===outcome.value));
    filtered.sort((a,b)=>sort.value==="name"?a.name.localeCompare(b.name):sort.value==="streak"?(b.trend?.current||0)-(a.trend?.current||0)||b.attempts-a.attempts:b.attempts-a.attempts||a.name.localeCompare(b.name));
    const size=Number(pageSize.value),pages=size===0?1:Math.max(1,Math.ceil(filtered.length/size));
    const pageKeyName="_eventSubStreakPage_"+pageKey;
    let page=Math.max(1,Number.parseInt(window[pageKeyName],10)||1);page=Math.min(page,pages);window[pageKeyName]=page;
    const start=size===0?0:(page-1)*size,visible=size===0?filtered:filtered.slice(start,start+size);
    window["_eventSubStreakPageSize_"+pageKey]=size;
    previous.disabled=page<=1;next.disabled=page>=pages;
    count.textContent=filtered.length?"Showing "+(start+1)+"–"+(start+visible.length)+" of "+filtered.length+" groups · Page "+page+" of "+pages:"Showing 0 of 0 groups";
    const fragment=document.createDocumentFragment();
    visible.forEach(group=>{
     const line=document.createElement("li");
     if(!group.trend){line.textContent=group.name+" · no streak data";fragment.appendChild(line);return;}
     const previous=group.trend.previous===null?"no previous run":group.trend.previous+" "+group.trend.previousResult;
     const movement=group.trend.previous===null?"":" · "+(group.trend.delta>0?"↑":group.trend.delta<0?"↓":"→")+Math.abs(group.trend.delta);
     const periodDelta=group.previousAttempts?" · period "+group.attempts+" vs "+group.previousAttempts+" attempts · success "+(group.successRate-group.previousSuccessRate>0?"+":"")+(group.successRate-group.previousSuccessRate).toFixed(1)+"pp"+(group.averageDuration!==null&&group.previousAverageDuration!==null?" · duration "+(group.averageDuration-group.previousAverageDuration>0?"+":"")+(group.averageDuration-group.previousAverageDuration).toFixed(1)+"ms":""):rangeMs!==null?" · no previous-period data":"";
     line.textContent=group.name+" · "+group.attempts+" attempts · streak "+group.trend.current+" "+group.trend.result+" · previous "+previous+movement+periodDelta;
     const details=document.createElement("small");details.className="muted";details.style.display="block";details.textContent=group.successes+" recovered · "+group.failures+" failed · success rate "+group.successRate.toFixed(1)+"% · duration avg "+(group.averageDuration===null?"n/a":Math.round(group.averageDuration)+"ms")+", median "+(group.medianDuration===null?"n/a":Math.round(group.medianDuration)+"ms")+", range "+(group.minDuration===null?"n/a":Math.round(group.minDuration)+"–"+Math.round(group.maxDuration)+"ms");line.appendChild(details);
     fragment.appendChild(line);
    });
    if(!visible.length){const empty=document.createElement("li");empty.className="muted";empty.textContent="No groups match these filters.";fragment.appendChild(empty);}
    list.replaceChildren(fragment);
   };
   const resetPage=()=>{window["_eventSubStreakPage_"+pageKey]=1;render()};
   search.addEventListener("input",resetPage);outcome.addEventListener("change",resetPage);sort.addEventListener("change",resetPage);pageSize.addEventListener("change",()=>{window["_eventSubStreakPageSize_"+pageKey]=Number(pageSize.value);window["_eventSubStreakPage_"+pageKey]=1;render()});
   previous.addEventListener("click",()=>{window["_eventSubStreakPage_"+pageKey]=Math.max(1,(Number(window["_eventSubStreakPage_"+pageKey])||1)-1);render()});
   next.addEventListener("click",()=>{window["_eventSubStreakPage_"+pageKey]=(Number(window["_eventSubStreakPage_"+pageKey])||1)+1;render()});
   render();content.appendChild(section);
  };
  const content=document.createDocumentFragment();
  const rangeControls=document.createElement("div");rangeControls.className="row";rangeControls.style.gap="8px";rangeControls.style.flexWrap="wrap";
  const rangeLabel=document.createElement("label");rangeLabel.textContent="Date range ";
  const rangeSelect=document.createElement("select");rangeSelect.setAttribute("aria-label","EventSub recovery history date range");
  [["all","All available"],["24h","Last 24 hours"],["7d","Last 7 days"],["30d","Last 30 days"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=value;option.textContent=label;rangeSelect.appendChild(option)});
  rangeSelect.value=rangeValue;rangeSelect.addEventListener("change",()=>{window._eventSubHistoryRange=rangeSelect.value;renderNativeTwitchEventSub(runtime)});
  rangeLabel.appendChild(rangeSelect);rangeControls.appendChild(rangeLabel);
  const trendFigure=document.createElement("figure");trendFigure.className="eventsub-recovery-trend";trendFigure.style.margin="12px 0";trendFigure.style.padding="12px";trendFigure.style.border="1px solid var(--border, #777)";trendFigure.style.borderRadius="8px";
  const trendCaption=document.createElement("figcaption");trendCaption.textContent="Recovery trend";trendCaption.style.fontWeight="600";trendFigure.appendChild(trendCaption);
  const metricLabel=document.createElement("label");metricLabel.textContent="Metric ";
  const metricSelect=document.createElement("select");metricSelect.setAttribute("aria-label","EventSub recovery trend metric");
  [["success","Success rate"],["failure","Failure rate"],["duration","Average recovery duration"]].forEach(([value,label])=>metricSelect.appendChild(new Option(label,value)));
  const trendMetric=["success","failure","duration"].includes(window._eventSubRecoveryTrendMetric)?window._eventSubRecoveryTrendMetric:"success";metricSelect.value=trendMetric;
  metricSelect.addEventListener("change",()=>{window._eventSubRecoveryTrendMetric=metricSelect.value;renderNativeTwitchEventSub(runtime)});
  metricLabel.appendChild(metricSelect);trendFigure.appendChild(metricLabel);
  const granularityLabel=document.createElement("label");granularityLabel.textContent="Granularity ";
  const granularitySelect=document.createElement("select");granularitySelect.setAttribute("aria-label","EventSub recovery trend granularity");
  [["hour","Hourly"],["day","Daily"],["week","Weekly"]].forEach(([value,label])=>granularitySelect.appendChild(new Option(label,value)));
  const trendGranularity=["hour","day","week"].includes(window._eventSubRecoveryTrendGranularity)?window._eventSubRecoveryTrendGranularity:"day";granularitySelect.value=trendGranularity;
  granularitySelect.addEventListener("change",()=>{window._eventSubRecoveryTrendGranularity=granularitySelect.value;renderNativeTwitchEventSub(runtime)});
  granularityLabel.appendChild(granularitySelect);trendFigure.appendChild(granularityLabel);
  const trendSvg=document.createElementNS("http://www.w3.org/2000/svg","svg");trendSvg.setAttribute("viewBox","0 0 640 190");trendSvg.setAttribute("role","img");trendSvg.setAttribute("aria-label",trendMetric==="duration"?"Average recovery duration line and attempt volume bars over time":(trendMetric==="failure"?"Recovery failure rate line and attempt volume bars over time":"Recovery success rate line and attempt volume bars over time"));trendSvg.style.width="100%";trendSvg.style.maxWidth="760px";trendSvg.style.height="auto";trendSvg.style.display="block";
  const svgNode=(tag,attrs,textValue)=>{const node=document.createElementNS("http://www.w3.org/2000/svg",tag);Object.entries(attrs||{}).forEach(([key,value])=>node.setAttribute(key,String(value)));if(textValue!==undefined)node.textContent=textValue;trendSvg.appendChild(node);return node};
  const dated=validOutcomes.map(item=>({item,time:Number(item.recorded_at)>0?Number(item.recorded_at)*1000:Number(item.at)>0?Number(item.at)*1000:null})).filter(entry=>entry.time!==null&&Number.isFinite(entry.time));
  if(dated.length){
   const end=rangeMs===null?Math.max(Date.now(),...dated.map(entry=>entry.time)):Date.now(),start=rangeMs===null?Math.min(...dated.map(entry=>entry.time),end-14*86400000):end-rangeMs;
   const span=Math.max(1,end-start),granularityMs={hour:3600000,day:86400000,week:604800000}[trendGranularity],bucketCount=Math.max(1,Math.min(60,Math.ceil(span/granularityMs))),bucketWidth=span/bucketCount,buckets=Array.from({length:bucketCount},(_,index)=>({start:start+bucketWidth*index,end:start+bucketWidth*(index+1),attempts:0,recovered:0,durationTotal:0,durationCount:0}));
   dated.forEach(({item,time})=>{const index=Math.min(bucketCount-1,Math.max(0,Math.floor((time-start)/span*bucketCount)));buckets[index].attempts++;if(item.result==="recovered")buckets[index].recovered++;const duration=Number(item.duration_ms);if(Number.isFinite(duration)&&duration>=0){buckets[index].durationTotal+=duration;buckets[index].durationCount++;}});
   const metricValue=bucket=>trendMetric==="duration"?(bucket.durationCount?bucket.durationTotal/bucket.durationCount:null):bucket.attempts?(trendMetric==="failure"?(bucket.attempts-bucket.recovered)/bucket.attempts*100:bucket.recovered/bucket.attempts*100):null;
   const durationMax=Math.max(1,...buckets.map(bucket=>metricValue(bucket)??0));
   const maxAttempts=Math.max(1,...buckets.map(bucket=>bucket.attempts)),plotWidth=594,step=plotWidth/Math.max(1,bucketCount-1),x=index=>38+index*step,y=value=>145-(trendMetric==="duration"?value/durationMax*100:value)*1.15;
   const tooltip=document.createElement("p");tooltip.className="muted";tooltip.setAttribute("role","status");tooltip.setAttribute("aria-live","polite");tooltip.textContent="Select or hover a chart bucket for exact recovery details.";trendFigure.appendChild(tooltip);
   const bucketDetails=(bucket)=>{const success=bucket.attempts?bucket.recovered/bucket.attempts*100:null,failed=bucket.attempts?100-success:null,average=bucket.durationCount?bucket.durationTotal/bucket.durationCount:null;return new Date(bucket.start).toLocaleString()+" – "+new Date(bucket.end).toLocaleString()+" · "+bucket.attempts+" attempts · "+bucket.recovered+" recovered · "+(bucket.attempts-bucket.recovered)+" failed · success "+(success===null?"n/a":success.toFixed(1)+"%")+" · failure "+(failed===null?"n/a":failed.toFixed(1)+"%")+" · average duration "+(average===null?"n/a":average.toFixed(1)+"ms")+" ("+bucket.durationCount+" samples)";};
   const bindBucketTooltip=(node,bucket)=>{const details=bucketDetails(bucket);node.setAttribute("tabindex","0");node.setAttribute("role","img");node.setAttribute("aria-label",details);svgNode("title",{},details);node.addEventListener("mouseenter",()=>{tooltip.textContent=details});node.addEventListener("focus",()=>{tooltip.textContent=details});node.addEventListener("click",()=>{tooltip.textContent=details});};
   svgNode("line",{x1:38,y1:145,x2:632,y2:145,stroke:"currentColor","stroke-opacity":".35"});
   svgNode("line",{x1:38,y1:28,x2:38,y2:145,stroke:"currentColor","stroke-opacity":".35"});
   const axisValues=trendMetric==="duration"?[0,durationMax/2,durationMax]:[0,50,100];
   axisValues.forEach(value=>{const yy=y(value);svgNode("line",{x1:38,y1:yy,x2:632,y2:yy,stroke:"currentColor","stroke-opacity":".12"});svgNode("text",{x:32,y:yy+4,"text-anchor":"end","font-size":10,fill:"currentColor"},trendMetric==="duration"?Math.round(value)+"ms":value+"%")});
   buckets.forEach((bucket,index)=>{const height=bucket.attempts/maxAttempts*46,barWidth=Math.max(2,Math.min(20,step*.6)),bar=svgNode("rect",{x:x(index)-barWidth/2,y:145-height,width:barWidth,height:Math.max(1,height),rx:2,fill:"currentColor","fill-opacity":".18"});bindBucketTooltip(bar,bucket);});
   const points=buckets.map((bucket,index)=>{const value=metricValue(bucket);return value===null?null:x(index)+","+y(value)}).filter(Boolean).join(" ");
   if(points)svgNode("polyline",{points,fill:"none",stroke:"currentColor","stroke-width":2.5,"stroke-linejoin":"round","stroke-linecap":"round"});
   buckets.forEach((bucket,index)=>{const value=metricValue(bucket);if(value===null)return;const point=svgNode("circle",{cx:x(index),cy:y(value),r:4.5,fill:"currentColor",stroke:"currentColor","stroke-width":1});bindBucketTooltip(point,bucket);});
   svgNode("text",{x:38,y:166,"font-size":10,fill:"currentColor"},new Date(start).toLocaleDateString());
   svgNode("text",{x:632,y:166,"text-anchor":"end","font-size":10,fill:"currentColor"},new Date(end).toLocaleDateString());
   const legend=document.createElement("p");legend.className="muted";legend.textContent="Granularity: "+({hour:"hourly",day:"daily",week:"weekly"}[trendGranularity])+" (up to 60 buckets). Line: "+(trendMetric==="duration"?"average recovery duration (ms; valid non-negative samples only)":trendMetric==="failure"?"failure rate (0–100%)":"success rate (0–100%)")+". Bars: attempt volume (relative scale). Intervals without valid metric samples are omitted from the line.";trendFigure.appendChild(trendSvg);trendFigure.appendChild(legend);
  }else{
   const empty=document.createElement("p");empty.className="muted";empty.textContent="A trend chart will appear when timestamped recovery outcomes are available.";trendFigure.appendChild(empty);
  }
  const sourceLabel=document.createElement("label");sourceLabel.textContent="Source ";
  const sourceSelect=document.createElement("select");sourceSelect.setAttribute("aria-label","EventSub recovery history source");
  [["all","Live + imported"],["live","Live server"],["imported","Imported only"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=value;option.textContent=label;sourceSelect.appendChild(option)});
  sourceSelect.value=sourceValue;sourceSelect.addEventListener("change",()=>{window._eventSubHistorySource=sourceSelect.value;renderNativeTwitchEventSub(runtime)});
  sourceLabel.appendChild(sourceSelect);rangeControls.appendChild(sourceLabel);
  const familyLabel=document.createElement("label");familyLabel.textContent="Family ";
  const familySelect=document.createElement("select");familySelect.setAttribute("aria-label","EventSub recovery history family");
  familySelect.appendChild(new Option("All families","all"));
  [...new Set(sourceHistory.map(item=>String(item?.family||"").trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b)).forEach(value=>familySelect.appendChild(new Option(value,value)));
  familySelect.value=[...familySelect.options].some(option=>option.value===selectedFamily)?selectedFamily:"all";
  familySelect.addEventListener("change",()=>{window._eventSubHistoryFamily=familySelect.value;window._eventSubHistoryEvent="all";renderNativeTwitchEventSub(runtime)});
  familyLabel.appendChild(familySelect);rangeControls.appendChild(familyLabel);
  const eventLabel=document.createElement("label");eventLabel.textContent="Event type ";
  const eventSelect=document.createElement("select");eventSelect.setAttribute("aria-label","EventSub recovery history event type");
  eventSelect.appendChild(new Option("All events","all"));
  [...new Set(sourceHistory.filter(item=>selectedFamily==="all"||item?.family===selectedFamily).map(item=>String(item?.event_type||"").trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b)).forEach(value=>eventSelect.appendChild(new Option(value,value)));
  eventSelect.value=[...eventSelect.options].some(option=>option.value===selectedEvent)?selectedEvent:"all";
  eventSelect.addEventListener("change",()=>{window._eventSubHistoryEvent=eventSelect.value;renderNativeTwitchEventSub(runtime)});
  eventLabel.appendChild(eventSelect);rangeControls.appendChild(eventLabel);
  const sortLabel=document.createElement("label");sortLabel.textContent="Sort history ";
  const sortSelect=document.createElement("select");sortSelect.setAttribute("aria-label","Sort EventSub recovery history");
  [["newest","Newest first"],["oldest","Oldest first"],["duration-desc","Longest duration"],["duration-asc","Shortest duration"],["attempt-desc","Highest attempt"],["attempt-asc","Lowest attempt"]].forEach(([value,label])=>sortSelect.appendChild(new Option(label,value)));
  sortSelect.value=historySort;sortSelect.addEventListener("change",()=>{window._eventSubHistorySort=sortSelect.value;renderNativeTwitchEventSub(runtime)});
  sortLabel.appendChild(sortSelect);rangeControls.appendChild(sortLabel);
  const searchLabel=document.createElement("label");searchLabel.textContent="Search history ";
  const searchInput=document.createElement("input");searchInput.type="search";searchInput.placeholder="Family, event, reason, outcome…";searchInput.setAttribute("aria-label","Search EventSub recovery history");searchInput.value=typeof window._eventSubHistoryQuery==="string"?window._eventSubHistoryQuery:"";searchInput.style.maxWidth="260px";
  searchInput.addEventListener("input",()=>{window._eventSubHistoryQuery=searchInput.value;const cursor=searchInput.selectionStart;renderNativeTwitchEventSub(runtime);const replacementInput=document.querySelector('[aria-label="Search EventSub recovery history"]');if(replacementInput){replacementInput.focus();try{replacementInput.setSelectionRange(cursor,cursor);}catch(_error){}}});
  searchLabel.appendChild(searchInput);rangeControls.appendChild(searchLabel);
  const provenanceSummary=document.createElement("p");provenanceSummary.className="muted";
  const liveCount=recoveryHistory.filter(item=>item._history_source==="live").length,importedCount=recoveryHistory.filter(item=>item._history_source==="imported").length;
  provenanceSummary.textContent="Available records · live "+liveCount+" · imported "+importedCount+" · showing "+sourceValue+" · sorted "+historySort;
  content.append(rangeControls,trendFigure,provenanceSummary,summary,periodComparison,trend,streakTrend);
  appendStreakBreakdown("Family streaks",familyHistory);
  appendStreakBreakdown("Event streaks",eventHistory);
  const exportControls=document.createElement("div");exportControls.className="row";exportControls.style.gap="8px";exportControls.style.flexWrap="wrap";
  const exportScope=historyScope&&historyScope.value==="all"?"lifetime":"session";
  const exportSource=sourceValue==="all"?"live-imported":sourceValue;
  const exportDate=new Date().toISOString().slice(0,10);
  const exportFamily=selectedFamily==="all"?"all-families":selectedFamily.replace(/[^a-z0-9_-]+/gi,"-");
  const exportEvent=selectedEvent==="all"?"all-events":selectedEvent.replace(/[^a-z0-9_-]+/gi,"-");
  const exportFilename="eventsub-recovery-"+exportScope+"-"+exportSource+"-"+exportFamily+"-"+exportEvent+"-"+rangeValue+"-"+filter+(historyQuery?"-search":"")+"-"+exportDate;
  const exportNotice=document.createElement("p");exportNotice.className="muted";exportNotice.setAttribute("role","status");exportNotice.setAttribute("aria-live","polite");
  exportNotice.textContent="Export selection · "+entries.length+" matching records · "+exportScope+" · "+exportSource+" · "+rangeValue+" · "+filter+(historyQuery?" · search: "+historyQuery:"");
  const reportExport=(format)=>{exportNotice.textContent="Prepared "+format.toUpperCase()+" export of "+entries.length+" recovery "+(entries.length===1?"record":"records")+". Filename: "+exportFilename+"."+format+".";};
  const jsonExportButton=document.createElement("button");jsonExportButton.type="button";jsonExportButton.textContent="Export recovery history JSON";
  jsonExportButton.addEventListener("click",()=>{
   const payload={schema:"streamerbot-ai.eventsub-recovery-history",version:1,exported_at:new Date().toISOString(),scope:exportScope,source:exportSource,date_range:rangeValue,outcome_filter:filter,family_filter:selectedFamily,event_type_filter:selectedEvent,sort_order:historySort,page_size:pageSize,search_query:historyQuery,records:entries.slice()};
   const blob=new Blob([JSON.stringify(payload,null,2)],{type:"application/json;charset=utf-8"});
   const url=URL.createObjectURL(blob),link=document.createElement("a");
   link.href=url;link.download=exportFilename+".json";
   document.body.appendChild(link);link.click();link.remove();window.setTimeout(()=>URL.revokeObjectURL(url),1000);reportExport("json");
  });
  jsonExportButton.disabled=!entries.length;
  const importMode=document.createElement("select");importMode.setAttribute("aria-label","Recovery history import mode");
  [["merge","Merge and skip duplicates"],["replace","Replace imported history"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=value;option.textContent=label;importMode.appendChild(option)});
  const importInput=document.createElement("input");importInput.type="file";importInput.accept=".json,application/json";importInput.setAttribute("aria-label","Import EventSub recovery history JSON");importInput.style.maxWidth="230px";
  importInput.addEventListener("change",async()=>{
   const file=importInput.files&&importInput.files[0];if(!file)return;
   try{
    if(file.size>1024*1024)throw new Error("File exceeds the 1 MB import limit.");
    const parsed=JSON.parse(await file.text());
    if(!parsed||parsed.schema!=="streamerbot-ai.eventsub-recovery-history"||parsed.version!==1||!Array.isArray(parsed.records))throw new Error("Unsupported recovery history file format.");
    if(parsed.records.length>128)throw new Error("Import contains more than 128 records.");
    const clean=parsed.records.map((record,index)=>{
     if(!record||typeof record!=="object"||Array.isArray(record)||(record.result!=="recovered"&&record.result!=="failed")||typeof record.family!=="string"||!record.family.trim()||record.family.length>100||typeof record.event_type!=="string"||!record.event_type.trim()||record.event_type.length>160)throw new Error("Invalid recovery record at row "+(index+1)+".");
     const timestamp=Number(record.recorded_at)>0?Number(record.recorded_at):Number(record.at)>0?Number(record.at):null;
     if(timestamp===null||!Number.isFinite(timestamp))throw new Error("Recovery record "+(index+1)+" has no valid timestamp.");
     const number=(value,min,max)=>Number.isFinite(Number(value))&&Number(value)>=min&&Number(value)<=max?Number(value):null;
     return {recorded_at:number(record.recorded_at,0,4102444800),at:number(record.at,0,1e12),result:record.result,family:record.family.trim(),event_type:record.event_type.trim(),attempt:number(record.attempt,0,1e6),session_generation:number(record.session_generation,0,1e6),duration_ms:number(record.duration_ms,0,86400000),reason:typeof record.reason==="string"?record.reason.slice(0,500):""};
    });
    const familyOptions=[...new Set(clean.map(record=>record.family))].sort();
    const eventOptions=[...new Set(clean.map(record=>record.event_type))].sort();
    const outcomeOptions=["recovered","failed"].filter(result=>clean.some(record=>record.result===result));
    const selectImportScope=()=>{
     return new Promise(resolve=>{
      const dialog=document.createElement("dialog");dialog.className="eventsub-import-dialog eventsub-import-scope-dialog";dialog.setAttribute("aria-labelledby","eventsub-import-scope-title");dialog.setAttribute("aria-describedby","eventsub-import-scope-help");
      const form=document.createElement("form");form.method="dialog";form.className="stack eventsub-import-dialog__panel";
      const heading=document.createElement("h3");heading.id="eventsub-import-scope-title";heading.textContent="Choose recovery records to import";form.appendChild(heading);
      const help=document.createElement("p");help.id="eventsub-import-scope-help";help.className="muted";help.textContent="Select one or more values in each group. All values are selected by default.";form.appendChild(help);
      const groups=[];
      const addGroup=(title,values)=>{
       const fieldset=document.createElement("fieldset");fieldset.className="eventsub-import-scope-group";const legend=document.createElement("legend");legend.textContent=title;fieldset.appendChild(legend);
       const inputs=[];
       values.forEach(value=>{
        const label=document.createElement("label");label.className="checkbox-row";
        const input=document.createElement("input");input.type="checkbox";input.value=value;input.checked=true;
        const text=document.createElement("span");text.textContent=value;
        label.append(input,text);fieldset.appendChild(label);inputs.push(input);
       });
       const actions=document.createElement("div");actions.className="row eventsub-import-dialog__actions";
       [["Select all",true],["Clear",false]].forEach(([caption,checked])=>{const button=document.createElement("button");button.type="button";button.textContent=caption;button.addEventListener("click",()=>inputs.forEach(input=>input.checked=checked));actions.appendChild(button);});
       fieldset.appendChild(actions);form.appendChild(fieldset);groups.push(()=>new Set(inputs.filter(input=>input.checked).map(input=>input.value)));
      };
      addGroup("EventSub families",familyOptions);addGroup("Event types",eventOptions);addGroup("Outcomes",outcomeOptions);
      const buttons=document.createElement("div");buttons.className="row eventsub-import-dialog__actions";
      const cancel=document.createElement("button");cancel.type="button";cancel.className="secondary";cancel.textContent="Cancel";
      const apply=document.createElement("button");apply.type="submit";apply.className="primary";apply.textContent="Review selected records";apply.disabled=false;
      cancel.addEventListener("click",()=>dialog.close("cancel"));
      form.addEventListener("submit",event=>{event.preventDefault();const selections=groups.map(read=>read());if(selections.some(selection=>!selection.size)){const emptyGroup=groups.findIndex(read=>!read().size);const fieldsets=form.querySelectorAll("fieldset");const target=fieldsets[emptyGroup];target?.querySelector("input")?.focus();const notice=form.querySelector("[data-import-validation]");if(notice)notice.textContent="Select at least one value in each group before continuing.";return;}dialog.close("apply");});
      const validation=document.createElement("p");validation.className="muted";validation.dataset.importValidation="true";validation.setAttribute("role","status");validation.setAttribute("aria-live","polite");form.appendChild(validation);
      buttons.append(cancel,apply);form.appendChild(buttons);dialog.appendChild(form);document.body.appendChild(dialog);
      dialog.addEventListener("cancel",event=>{event.preventDefault();dialog.close("cancel");});
      dialog.addEventListener("close",()=>{const result=dialog.returnValue==="apply"?groups.map(read=>read()):null;dialog.remove();resolve(result);},{once:true});
      if(typeof dialog.showModal==="function")dialog.showModal();else{dialog.setAttribute("open","");dialog.setAttribute("role","dialog");dialog.setAttribute("aria-modal","true");}
      apply.focus();
     });
    };
    const selections=await selectImportScope();if(!selections)return;
    const [selectedFamilies,selectedEvents,selectedOutcomes]=selections;
    const selectedRecords=clean.filter(record=>selectedFamilies.has(record.family)&&selectedEvents.has(record.event_type)&&selectedOutcomes.has(record.result));
    if(!selectedRecords.length)throw new Error("The selected family, event type and outcome filters match no records.");
    const fingerprint=record=>[Number(record.recorded_at)||Number(record.at)||0,record.result,record.family,record.event_type,Number(record.attempt)||0,Number(record.session_generation)||0].join("|");
    const existing=Array.isArray(window._eventSubImportedRecoveryHistory)?window._eventSubImportedRecoveryHistory:[];
    const mergeMode=importMode.value==="merge";
    const seen=new Set(mergeMode?existing.map(fingerprint):[]);
    const unique=[];
    let duplicates=0;
    selectedRecords.forEach(record=>{const key=fingerprint(record);if(seen.has(key)){duplicates++;return;}seen.add(key);unique.push(record);});
    const combined=(mergeMode?existing.concat(unique):unique).sort((a,b)=>{const time=item=>Number(item.recorded_at)>0?Number(item.recorded_at):Number(item.at)||0;return time(a)-time(b);});
    const dropped=Math.max(0,combined.length-128);
    const timestamps=selectedRecords.map(record=>Number(record.recorded_at)>0?Number(record.recorded_at)*1000:Number(record.at)*1000).filter(Number.isFinite);
    const firstDate=timestamps.length?new Date(Math.min(...timestamps)).toLocaleString():"Unknown";
    const lastDate=timestamps.length?new Date(Math.max(...timestamps)).toLocaleString():"Unknown";
    const recovered=selectedRecords.filter(record=>record.result==="recovered").length;
    const failed=selectedRecords.length-recovered;
    const families=[...new Set(selectedRecords.map(record=>record.family))].sort();
    const confirmed=await new Promise(resolve=>{
     const dialog=document.createElement("dialog");dialog.className="eventsub-import-dialog";dialog.setAttribute("aria-labelledby","eventsub-import-preview-title");dialog.setAttribute("aria-describedby","eventsub-import-preview-description");
     const panel=document.createElement("section");panel.className="stack eventsub-import-dialog__panel";
     const title=document.createElement("h3");title.id="eventsub-import-preview-title";title.textContent="Review EventSub recovery import";panel.appendChild(title);
     const subtitle=document.createElement("p");subtitle.id="eventsub-import-preview-description";subtitle.className="muted";subtitle.textContent=(mergeMode?"Merge and skip duplicates":"Replace imported history")+" · "+file.name;panel.appendChild(subtitle);
     const metrics=document.createElement("dl");metrics.className="eventsub-import-preview";
     const metric=(label,value)=>{const term=document.createElement("dt");term.textContent=label;const detail=document.createElement("dd");detail.textContent=String(value);metrics.append(term,detail);};
     metric("Records in file",clean.length);metric("Records selected",selectedRecords.length);
     metric("Recovered / failed",recovered+" / "+failed);metric("Date range",firstDate+" — "+lastDate);
     metric("Families",families.join(", ")||"None");
     metric("Event types",[...new Set(selectedRecords.map(record=>record.event_type))].sort().join(", "));
     metric("Outcomes",[...selectedOutcomes].join(", "));
     metric("Duplicates to skip",duplicates);metric("New records",unique.length);
     metric("Final imported records",Math.min(128,combined.length));metric("Oldest records trimmed",dropped);
     panel.appendChild(metrics);
     const warning=document.createElement("p");warning.className="muted";warning.textContent="Imported records remain browser-local. Live server history will not be changed.";panel.appendChild(warning);
     const actions=document.createElement("div");actions.className="row";
     const cancel=document.createElement("button");cancel.type="button";cancel.textContent="Cancel";
     const apply=document.createElement("button");apply.type="button";apply.textContent="Import "+unique.length+" records";apply.disabled=unique.length===0&&!(!mergeMode&&selectedRecords.length===0);
     cancel.className="secondary";apply.className="primary";
     cancel.addEventListener("click",()=>dialog.close("cancel"));
     apply.addEventListener("click",()=>dialog.close("apply"));
     dialog.addEventListener("cancel",event=>{event.preventDefault();dialog.close("cancel");});
     actions.append(cancel,apply);panel.appendChild(actions);dialog.appendChild(panel);document.body.appendChild(dialog);
     dialog.addEventListener("close",()=>{const accepted=dialog.returnValue==="apply";dialog.remove();resolve(accepted);},{once:true});
     if(typeof dialog.showModal==="function")dialog.showModal();else{dialog.setAttribute("open","");}
    });
    if(!confirmed)return;
    window._eventSubImportedRecoveryHistory=combined.slice(-128);
    window._eventSubRecoveryImportNotice=(mergeMode?"Merged ":"Replaced with ")+unique.length+" new records; skipped "+duplicates+" duplicates"+(dropped?" and trimmed "+dropped+" oldest records":"")+". Live server history was not changed.";
    window._eventSubRecoveryImportNoticeType="success";
    try{window.localStorage.setItem(importedHistoryStorageKey,JSON.stringify(window._eventSubImportedRecoveryHistory));}
    catch(_error){window._eventSubRecoveryImportNotice+=" Browser storage is unavailable or full; this import will last only until the page closes.";window._eventSubRecoveryImportNoticeType="warning";}
    renderNativeTwitchEventSub(runtime);
   }catch(error){
    window._eventSubRecoveryImportNotice="Could not import recovery history: "+(error&&error.message?error.message:"Invalid file.");
    window._eventSubRecoveryImportNoticeType="error";
    renderNativeTwitchEventSub(runtime);
   }
   finally{importInput.value="";}
  });
  const importLabel=document.createElement("label");importLabel.textContent="Import JSON ";importLabel.append(importMode,importInput);
  const exportButton=document.createElement("button");exportButton.type="button";exportButton.textContent="Export recovery history CSV";
  exportButton.addEventListener("click",()=>{
   const columns=["recorded_at","result","family","event_type","attempt","session_generation","duration_ms","reason"];
   const cell=value=>{const textValue=value===null||value===undefined?"":String(value);return '"'+textValue.replace(/"/g,'""')+'"';};
   const rows=[columns.map(cell).join(",")];
   entries.slice().reverse().forEach(item=>rows.push(columns.map(column=>cell(item[column])).join(",")));
   const blob=new Blob(["\\uFEFF"+rows.join("\\r\\n")],{type:"text/csv;charset=utf-8"});
   const url=URL.createObjectURL(blob),link=document.createElement("a");
   const date=new Date().toISOString().slice(0,10);
   link.href=url;link.download=exportFilename+".csv";
   document.body.appendChild(link);link.click();link.remove();
   window.setTimeout(()=>URL.revokeObjectURL(url),1000);reportExport("csv");
  });
  exportButton.disabled=!entries.length;
  exportButton.title="Exports the currently selected session/lifetime scope, date range and outcome filter.";
  const clearImportButton=document.createElement("button");clearImportButton.type="button";clearImportButton.textContent="Clear imported history";clearImportButton.disabled=!importedRecoveryHistory.length;
  clearImportButton.addEventListener("click",()=>{
   if(!window.confirm("Clear all "+importedRecoveryHistory.length+" browser-imported EventSub recovery records? Live server history will not be changed."))return;
   const clearedCount=importedRecoveryHistory.length;
   window._eventSubImportedRecoveryHistory=[];
   window._eventSubRecoveryImportNotice="Cleared "+clearedCount+" imported recovery "+(clearedCount===1?"record":"records")+" from this browser. Live server history was not changed.";
   window._eventSubRecoveryImportNoticeType="success";
   try{window.localStorage.removeItem(importedHistoryStorageKey);}
   catch(error){
    window._eventSubRecoveryImportNotice+=" Browser storage could not be cleared"+(error&&error.message?": "+error.message:".")+" The records may reappear after reloading.";
    window._eventSubRecoveryImportNoticeType="warning";
   }
   renderNativeTwitchEventSub(runtime);
  });
  exportControls.append(jsonExportButton,exportButton,importLabel,clearImportButton);content.append(exportControls,exportNotice);
  if(window._eventSubRecoveryImportNotice){
   const importedNotice=document.createElement("p");
   importedNotice.className="eventsub-import-notice eventsub-import-notice--"+(window._eventSubRecoveryImportNoticeType||"info");
   importedNotice.setAttribute("role",window._eventSubRecoveryImportNoticeType==="error"?"alert":"status");
   importedNotice.setAttribute("aria-live",window._eventSubRecoveryImportNoticeType==="error"?"assertive":"polite");
   importedNotice.textContent=window._eventSubRecoveryImportNotice;
   content.appendChild(importedNotice);
  }else if(importedRecoveryHistory.length){
   const importedNotice=document.createElement("p");importedNotice.className="muted";
   importedNotice.textContent="Showing "+importedRecoveryHistory.length+" imported records alongside live history; imported data is local to this browser view.";
   content.appendChild(importedNotice);
  }
  const requestedPageSize=Number(window._eventSubHistoryPageSize);
  const pageSize=[10,25,50,100].includes(requestedPageSize)?requestedPageSize:25;
  window._eventSubHistoryPageSize=pageSize;
  const pageCount=Math.max(1,Math.ceil(entries.length/pageSize));
  const page=Math.min(pageCount,Math.max(1,Number.parseInt(window._eventSubHistoryPage,10)||1));
  window._eventSubHistoryPage=page;
  const pageStart=(page-1)*pageSize,pageEntries=entries.slice(pageStart,pageStart+pageSize);
  const pagination=document.createElement("div");pagination.className="row";pagination.style.gap="8px";pagination.style.flexWrap="wrap";pagination.style.alignItems="center";
  const pageSizeLabel=document.createElement("label");pageSizeLabel.textContent="Records per page ";
  const pageSizeSelect=document.createElement("select");pageSizeSelect.setAttribute("aria-label","EventSub recovery history page size");
  [[10,"10"],[25,"25"],[50,"50"],[100,"100"]].forEach(([value,label])=>pageSizeSelect.appendChild(new Option(label,value)));
  pageSizeSelect.value=String(pageSize);
  pageSizeSelect.addEventListener("change",()=>{window._eventSubHistoryPageSize=Number(pageSizeSelect.value);window._eventSubHistoryPage=1;renderNativeTwitchEventSub(runtime)});
  pageSizeLabel.appendChild(pageSizeSelect);
  const previousButton=document.createElement("button");previousButton.type="button";previousButton.textContent="Previous";previousButton.disabled=page<=1;
  previousButton.addEventListener("click",()=>{window._eventSubHistoryPage=page-1;renderNativeTwitchEventSub(runtime)});
  const nextButton=document.createElement("button");nextButton.type="button";nextButton.textContent="Next";nextButton.disabled=page>=pageCount;
  nextButton.addEventListener("click",()=>{window._eventSubHistoryPage=page+1;renderNativeTwitchEventSub(runtime)});
  const pageStatus=document.createElement("span");pageStatus.className="muted";pageStatus.setAttribute("role","status");
  pageStatus.textContent=entries.length?"Showing "+(pageStart+1)+"–"+Math.min(pageStart+pageSize,entries.length)+" of "+entries.length+" records · Page "+page+" of "+pageCount:"Showing 0 of 0 records";
  pagination.append(pageSizeLabel,previousButton,pageStatus,nextButton);content.appendChild(pagination);
  if(!entries.length){
   const empty=document.createElement("p");empty.className="muted";
   empty.textContent=historyQuery?"No recovery records match “"+historyQuery+"” with the selected filters.":filter==="all"?"No recovery attempts recorded.":"No "+filter+" subscription recoveries recorded.";
   content.appendChild(empty);
  }else{
   const list=document.createElement("ul");
   pageEntries.forEach(item=>{
    const line=document.createElement("li");
    const recordedAt=Number(item.recorded_at);const timestamp=recordedAt>0?new Date(recordedAt*1000).toLocaleString():(Number(item.at)>0?new Date(Number(item.at)*1000).toLocaleTimeString():"time unavailable");
    const duration=Number(item.duration_ms);
    const eventKey=(item.family||"unknown")+" / "+(item.event_type||"unknown");
    const previousEvents=individualPreviousPeriods.get(eventKey)||[];
    const previousRate=previousEvents.length?previousEvents.filter(entry=>entry.result==="recovered").length/previousEvents.length*100:null;
    const currentEvents=validOutcomes.filter(entry=>entry.family===item.family&&entry.event_type===item.event_type);
    const currentRate=currentEvents.length?currentEvents.filter(entry=>entry.result==="recovered").length/currentEvents.length*100:null;
    const rateContext=rangeMs!==null?(previousEvents.length?" · period "+currentEvents.length+" vs "+previousEvents.length+" attempts · success "+(currentRate-previousRate>0?"+":"")+(currentRate-previousRate).toFixed(1)+"pp":" · no previous-period event data"):"";
    const previousDurations=previousEvents.map(entry=>Number(entry.duration_ms)).filter(value=>Number.isFinite(value)&&value>=0);
    const currentDurations=currentEvents.map(entry=>Number(entry.duration_ms)).filter(value=>Number.isFinite(value)&&value>=0);
    const durationContext=previousDurations.length&&currentDurations.length?" · avg duration "+formatDuration(currentDurations.reduce((sum,value)=>sum+value,0)/currentDurations.length)+" vs "+formatDuration(previousDurations.reduce((sum,value)=>sum+value,0)/previousDurations.length):"";
    const provenance=item._history_source==="imported"?"Imported":"Live server";
    line.textContent="["+provenance+"] "+eventKey+" · "+(item.result||"unknown")+" · attempt "+(Number(item.attempt)||0)+(Number(item.session_generation)>0?" · session #"+Number(item.session_generation):"")+(Number.isFinite(duration)&&duration>=0?" · "+formatDuration(duration):"")+" · "+timestamp+rateContext+durationContext+(item.reason?" · "+item.reason:"");
    list.appendChild(line);
   });
   content.appendChild(list);
  }
  historyRoot.replaceChildren(content);
 }
 const retryState=data.optional_subscription_retry_state&&typeof data.optional_subscription_retry_state==="object"?data.optional_subscription_retry_state:{};
 const retryLines=Object.entries(retryState).slice(0,128).map(([key,value])=>key+" · "+(value.status||"unknown")+" · attempts "+(Number.isInteger(value.attempts)?value.attempts:0));
 diagnostics.textContent=[
  "Transport: "+(data.transport||"unknown"),"State: "+(data.state||"unknown"),
  "Worker alive: "+(data.worker_alive?"yes":"no"),"Handoff failures: "+(data.handoff_failure_count||0),
  "Last handoff error: "+(data.last_handoff_error||"none"),
  "Broadcaster subscriptions: "+(data.broadcaster_subscriptions_status||"unknown"),
  "Broadcaster detail: "+(data.broadcaster_subscriptions_error||"none"),
  "Required chat subscription: "+((data.required_subscription_status&&data.required_subscription_status.status)||"unknown")+" · "+((data.required_subscription_status&&data.required_subscription_status.reason)||"none"),
  "Required chat retry: "+((data.required_chat_retry_state&&data.required_chat_retry_state.status)||"unknown")+" · attempts "+((data.required_chat_retry_state&&Number.isInteger(data.required_chat_retry_state.attempts))?data.required_chat_retry_state.attempts:0),
  "Recovery queues: required "+((data.retry_scheduler&&data.retry_scheduler.required_queued)||0)+" · optional "+((data.retry_scheduler&&data.retry_scheduler.optional_queued)||0),
  "Next retry in: required "+(data.retry_scheduler&&data.retry_scheduler.required_next_retry_in!=null?Number(data.retry_scheduler.required_next_retry_in).toFixed(1)+"s":"—")+" · optional "+(data.retry_scheduler&&data.retry_scheduler.optional_next_retry_in!=null?Number(data.retry_scheduler.optional_next_retry_in).toFixed(1)+"s":"—"),
  "Scheduler fairness: required "+((data.retry_scheduler&&data.retry_scheduler.metrics&&data.retry_scheduler.metrics.required_runs)||0)+" runs · optional "+((data.retry_scheduler&&data.retry_scheduler.metrics&&data.retry_scheduler.metrics.optional_runs)||0)+" runs · alternations "+((data.retry_scheduler&&data.retry_scheduler.metrics&&data.retry_scheduler.metrics.alternations)||0)+" · last "+((data.retry_scheduler&&data.retry_scheduler.metrics&&data.retry_scheduler.metrics.last_queue)||"none"),
  "Recent revocations:",
  ...((Array.isArray(data.subscription_revocations)?data.subscription_revocations:[]).slice(-12).map(item=>(item.type||"unknown")+" · "+(item.status||"unknown")+" · "+(item.family||"required"))),
  "Recent optional recovery:",
  ...((Array.isArray(data.optional_recovery_history)?data.optional_recovery_history:[]).slice(-12).map(item=>(item.event_type||"unknown")+" · "+(item.result||"unknown")+" · attempt "+(Number(item.attempt)||0)+(item.reason?" · "+item.reason:""))),
  "Socket close failures: "+(data.socket_close_error_count||0),
  "Optional retry state:",...(retryLines.length?retryLines:["  none"])
 ].join("\n");
}
async function scheduleNativeEventSubRetry(family,eventType,requiredChat=false){
 const status=$("twitch-eventsub-retry-status");if(status)status.textContent="Scheduling retry…";
 try{
  const body={};if(family)body.family=family;if(eventType)body.event_type=eventType;if(requiredChat)body.required_chat=true;
  const result=await api("/api/v1/twitch/eventsub/retry",{method:"POST",body:JSON.stringify(body)});
  const retry=result&&result.retry;
  if(!retry||typeof retry.scheduled!=="number")throw new Error("The server returned an invalid retry result.");
  if(status)status.textContent=retry.scheduled?(requiredChat?"Scheduled required chat subscription recovery.":"Scheduled "+retry.scheduled+" optional subscription retry/ies."):(retry.reason||"No unavailable subscriptions matched.");
  await refreshRuntime();
 }catch(error){if(status)status.textContent="Retry could not be scheduled: "+error.message}
}
function renderRuntime(runtime){renderNativeTwitchEventSub(runtime);renderOutputDiagnostics(runtime);renderProviderRegistryHealth(runtime);renderProviderCapabilities(runtime);const connected=runtime.connected;const running=runtime.running;lastRuntimeRunning=running;const streamState=runtime.stream_state||"unknown";const offlineMode=runtime.offline_mode===true||(runtime.offline_mode===undefined&&$("offline-mode").checked);announceStatus("offline-mode-status",offlineMode?"ENABLED · all outbound chat suppressed":"Disabled");$("offline-output").textContent=(runtime.offline_outputs||[]).length?(runtime.offline_outputs||[]).join("

"):"No offline test output yet.";if(runtime.capability_status&&runtime.capability_status!==lastCapabilityStatus){lastCapabilityStatus=runtime.capability_status;if(runtime.capability_status==="ready"||runtime.capability_status==="partial"||runtime.capability_status==="failed")void refreshStreamerBotCapabilities()}const nativeTwitch=runtime.runtime_start_settings?.provider_mode==="native_twitch";const providerLabel=nativeTwitch?"Native Twitch":"Compatibility provider";const streamSource=runtime.stream_state_source||"unknown";const streamChecked=runtime.stream_state_checked_at?new Date(runtime.stream_state_checked_at).toLocaleString():"not yet checked";const streamDetail=nativeTwitch?`${providerLabel} · transport ${runtime.native_twitch_state||"unknown"} · ${streamState} · source ${streamSource} · checked ${streamChecked}${runtime.stream_state_detail?" · "+runtime.stream_state_detail:""}`:runtime.stream_state_detail||"Stream state unavailable";announceStatus("runtime-status",offlineMode?(connected?providerLabel+" connected · OFFLINE TEST MODE":running?"OFFLINE TEST MODE · waiting for "+providerLabel:"Stopped · OFFLINE TEST MODE enabled"):(connected?(streamState==="live"?providerLabel+" connected · stream live":streamState==="offline"?providerLabel+" connected · stream offline":providerLabel+" connected · "+streamDetail):(running?"Starting / reconnecting":"Chatbot stopped")));$("runtime-status").className="status "+(connected?"ok":"");$("runtime-details").textContent=`${nativeTwitch?streamDetail+" · ":""}${runtime.generation_active?"Generating for "+runtime.current_viewer+" · ":""}Chat messages ${runtime.chat_messages_seen||0} · Events ${runtime.handled_events||0} · Replies ${runtime.replies_sent||0} · Context ${runtime.conversation_context_messages||0} · Stream topics ${runtime.stream_memory_topics||0} · Proactive ${runtime.proactive_messages_sent||0} · Event reactions ${runtime.event_reactions_sent||0} · Queue ${runtime.event_queue_depth??0}/${runtime.event_queue_capacity??"—"} (primary ${runtime.event_queue_primary_depth??0}/${runtime.event_queue_primary_capacity??"—"}, overflow ${runtime.event_queue_overflow_depth??0}/${runtime.event_queue_overflow_capacity??"—"}) · Overflow admitted ${runtime.overflow_admitted_events||0} · Overflow dropped ${runtime.overflow_dropped_events||0} · Total dropped ${runtime.dropped_events||0} · Stale callbacks ${runtime.stale_connection_events||0} · Event handler errors ${runtime.event_consumer_errors||0}${runtime.last_error?" · "+runtime.last_error:""}`;const dashboardAppDetail=$("dashboard-app-detail");if(dashboardAppDetail)dashboardAppDetail.textContent="Generation "+(runtime.generation??"—")+" · handled "+(runtime.handled_events??0)+" events · replies "+(runtime.replies_sent??0);setDashboardUptime(runtime);const recentLogs=Array.isArray(runtime.recent_logs)?runtime.recent_logs:[];let latestConnection=-1;recentLogs.forEach((entry,index)=>{if(/Connected to Streamer\.bot/i.test(entry))latestConnection=index});const visibleLogs=connected&&latestConnection>=0?recentLogs.slice(latestConnection):recentLogs.slice(-12);$("runtime-log-label").textContent=connected&&latestConnection>=0?"Current connection activity":"Recent runtime activity (last 12 entries)";$("runtime-logs").textContent=visibleLogs.join("
")||"No runtime activity recorded yet.";renderRuntimeControlState();$("runtime-start-help").textContent=running?"Unavailable while the chatbot runtime is already running.":"Start the chatbot after llama.cpp and Streamer.bot are ready."; $("runtime-stop-help").textContent=running?"Stops the chatbot runtime only; it does not stop llama.cpp or Streamer.bot.":"Unavailable because the chatbot runtime is already stopped."}
let runtimeStatusRefreshInFlight=false;
let modelDownloadStatusRefreshInFlight=false;
async function refreshRuntime(){
 let runtimeRefreshed=false;
 if(!runtimeStatusRefreshInFlight){
  runtimeStatusRefreshInFlight=true;
  try{
   const result=await api("/api/v1/runtime"),runtime=result&&result.runtime;
   if(!runtime||typeof runtime.running!=="boolean"||typeof runtime.connected!=="boolean")throw new Error("The runtime status response has an invalid shape.");
   renderRuntime(runtime);runtimeRefreshed=true;
  }catch(error){announceStatus("runtime-status","Runtime status unavailable: "+error.message+" The previous runtime snapshot remains displayed.")}
  finally{runtimeStatusRefreshInFlight=false}
 }
 if(!modelDownloadStatusRefreshInFlight){
  modelDownloadStatusRefreshInFlight=true;
  try{
   const result=await api("/api/v1/models/download");
   if(!result||!result.download||typeof result.download!=="object")throw new Error("The model-download status response has an invalid shape.");
   renderModelDownload(result.download);
  }catch(error){announceStatus("model-download-status","Download status unavailable: "+error.message+" Runtime status remains available.")}
  finally{modelDownloadStatusRefreshInFlight=false}
 }
 return runtimeRefreshed;
}
let dashboardUptimeBase=null;
function formatUptimeSeconds(seconds){
 const total=Math.max(0,Math.floor(seconds)),days=Math.floor(total/86400),hours=Math.floor((total%86400)/3600),minutes=Math.floor((total%3600)/60),remaining=total%60;
 const parts=[];if(days)parts.push(days+"d");if(hours||days)parts.push(hours+"h");if(minutes||hours||days)parts.push(minutes+"m");if(!days&&!hours&&!minutes||remaining)parts.push(remaining+"s");
 return "Uptime "+parts.join(" ");
}
function renderDashboardUptime(){
 const target=$("dashboard-app-uptime");if(!target)return;
 if(!dashboardUptimeBase){target.textContent="Uptime —";return}
 const elapsed=Math.max(0,(Date.now()-dashboardUptimeBase.receivedAt)/1000);
 target.textContent=formatUptimeSeconds(dashboardUptimeBase.seconds+elapsed);
}
function setDashboardUptime(runtime){
 if(runtime.running!==true||!Number.isFinite(runtime.uptime_seconds)||runtime.uptime_seconds<0)dashboardUptimeBase=null;
 else dashboardUptimeBase={seconds:runtime.uptime_seconds,receivedAt:Date.now()};
 renderDashboardUptime();
}
window.setInterval(renderDashboardUptime,1000);
function dashboardStatus(id,connected,label){const node=$(id);announceStatus(id,label);node.className="status "+(connected?"ok":"bad")}
function dashboardStatusUnknown(id,label){const node=$(id);announceStatus(id,label);node.className="status"}
function dashboardEventLabel(event){const labels={runtime_started:"Bot runtime started",runtime_stopped:"Bot runtime stopped",settings_updated:"Settings updated",hardware_settings_saved:"Inference hardware settings saved",action_execution_requested:"Streamer.bot action requested",action_execution_completed:"Streamer.bot action completed",action_execution_failed:"Streamer.bot action failed",emergency_stop_enabled:"Emergency stop enabled",emergency_stop_cleared:"Emergency stop cleared",application_backup_created:"Backup created",application_backup_restored:"Backup restored",configuration_profile_applied:"Configuration profile applied",configuration_imported:"Configuration imported",setup_completed:"Setup marked complete",setup_reopened:"Setup reopened",model_removed:"Model removed",model_parameters_updated:"Model inference settings updated",character_loaded:"Character loaded",character_saved:"Character saved",character_created:"Character created",character_deleted:"Character deleted",viewer_memory_saved:"Viewer memory updated",viewer_memory_deleted:"Viewer memory deleted"};return labels[event]||String(event||"Activity").replace(/_/g," ").replace(/\b\w/g,c=>c.toUpperCase())}
function renderDashboardGpuTelemetry(telemetry,selectedUuids=[]){
 window.LocalCastDashboardLive.renderGpuTelemetry(telemetry,selectedUuids,$,announceStatus);
}
function renderDashboardAttention(runtime,llama,streamerbot,telemetry,selectedGpuUuids=[]){
 const items=[];
 const add=(level,title,detail,target,label)=>{
  items.push({level,title,detail,target,label});
 };
 if(runtime.running!==true){
  add("info","Companion runtime is stopped","The web interface is available, but chat and event reactions are not being processed.","system-connection-settings","Open Stream connections");
 }else if(runtime.connected!==true){
  add("warning","Streamer.bot is not connected",streamerbot.connected===true?"The endpoint is reachable, but the companion WebSocket is disconnected.":"The configured Streamer.bot endpoint is not reachable.", "system-connection-settings","Check Streamer.bot connection");
 }
 if(llama.state!=="ready"){
  add("warning","Inference service is not ready",llama.detail||"The model service is not reporting ready; replies may not be generated.","model-library-workspace","Open model library");
 }
 if(typeof runtime.last_error==="string"&&runtime.last_error.trim()){
  add("warning","Recent runtime error",runtime.last_error.trim().slice(0,320),"system-connection-settings","Inspect runtime");
 }
 const metrics=telemetry&&telemetry.system&&telemetry.system.metrics;
 for(const [key,label] of [["cpu","Host CPU"],["memory","Host memory"]]){
  const metric=metrics&&metrics[key];
  if(metric&&["stale","unavailable"].includes(metric.status)){
   add(metric.status==="stale"?"warning":"info",label+" telemetry "+metric.status,
    metric.status==="stale"?"The last valid reading is being retained; check host telemetry freshness.":"No valid host reading is currently available.",
    "system-hardware-and-inference-settings","Open hardware settings");
  }
 }
 const gpuInventory=Array.isArray(telemetry?.gpus)?telemetry.gpus:[];
 const gpuById=new Map(gpuInventory.filter(gpu=>gpu&&typeof gpu.uuid==="string").map(gpu=>[gpu.uuid,gpu]));
 const selectedIds=Array.isArray(selectedGpuUuids)?selectedGpuUuids.filter(id=>typeof id==="string"):[];
 if(selectedIds.length&&!gpuInventory.length){
  add("warning","Assigned inference GPU inventory unavailable","The saved inference configuration selects GPU(s), but the dashboard has no host GPU inventory to confirm their presence or telemetry.","system-hardware-and-inference-settings","Inspect GPU settings");
 }else{
  selectedIds.forEach(id=>{
   if(!gpuById.has(id))add("warning","Selected inference GPU not detected","A GPU selected for llama.cpp ("+id+") is absent from the current host inventory. Check device visibility and the inference GPU assignment.","system-hardware-and-inference-settings","Inspect GPU settings");
  });
 }
 gpuInventory.forEach(gpu=>{
  const status=String(gpu.telemetry_status||telemetry?.status||"").toLowerCase();
  if(status==="stale"||status==="unavailable"||status==="error"){
   const selected=selectedIds.includes(gpu.uuid);
   add(status==="stale"||selected?"warning":"info",(selected?"Inference GPU":"Host GPU")+" telemetry "+status,
    status==="stale"?"The last GPU reading is retained and may no longer reflect current utilisation, temperature or VRAM.":selected?"The selected inference GPU has no current telemetry reading.":"This GPU has no current telemetry reading.",
    "system-hardware-and-inference-settings","Inspect GPU telemetry");
  }
 });
 const root=$("dashboard-attention-list"),count=$("dashboard-attention-count");
 if(!root||!count)return;
 count.textContent=items.length?items.length+" item"+(items.length===1?"":"s"):"All clear";
 root.replaceChildren();
 if(!items.length){
  const empty=document.createElement("p");empty.className="configuration-overview-muted";empty.textContent="No current service or telemetry issues detected.";root.appendChild(empty);return;
 }
 items.forEach(item=>{
  const row=document.createElement("div");row.className="live-dashboard-attention-item is-"+item.level;
  const copy=document.createElement("div");
  const title=document.createElement("strong");title.textContent=item.title;
  const detail=document.createElement("p");detail.className="configuration-overview-muted";detail.textContent=item.detail;
  copy.append(title,detail);
  const action=document.createElement("button");action.type="button";action.className="secondary";action.textContent=item.label;action.title=item.label+": "+item.title;action.setAttribute("aria-label",item.label+": "+item.title);
  action.addEventListener("click",()=>activateWorkspacePanel(item.target));
  row.append(copy,action);root.appendChild(row);
 });
}
let dashboardRequestSequence=0;let dashboardLastCapturedAt=0;
function renderDashboardActivity(data){
 const runtime=data.runtime||{};const llama=data.llama||{};const streamerbot=data.streamerbot||{};window.dashboardInferenceGpuUuids=data.inference_gpu_uuids||[];
 const running=runtime.running===true;dashboardStatus("dashboard-app-status",running,running?"Running":"Stopped");
 $("dashboard-app-detail").textContent=runtime.last_error?"Last error: "+runtime.last_error:"Generation "+(runtime.generation??"—")+" · handled "+(runtime.handled_events??0)+" events · replies "+(runtime.replies_sent??0);setDashboardUptime(runtime);
 const llamaReady=llama.state==="ready";dashboardStatus("dashboard-llama-status",llamaReady,llama.state==="ready"?"Ready":llama.state||"Unavailable");
 const inference=data.inference_hardware||{},backendLabel=inference.backend_mode==="cuda"?"CUDA":inference.backend_mode==="cpu"?"CPU-only":inference.backend_mode==="auto"?"Automatic backend":"Backend unknown",tuningLabel=inference.tuning_mode==="manual"?"Manual tuning":inference.tuning_mode==="automatic"?"Automatic tuning":"Tuning unknown";
 const gpuNames=new Map((data.gpu_telemetry?.gpus||[]).map(gpu=>[gpu.uuid,gpu.name||gpu.uuid]));
 const selectedGpuNames=(data.inference_gpu_uuids||[]).map(id=>gpuNames.get(id)||id);
 const modelLabel=(llama.models||[]).join(", ")||llama.detail||"No loaded model reported";
 const lastResponseAt=typeof runtime.last_response_at==="string"&&runtime.last_response_at?runtime.last_response_at:"";const lastResponseLatency=Number.isFinite(runtime.last_response_latency_ms)&&runtime.last_response_latency_ms>=0?runtime.last_response_latency_ms:null;const responseSummary=lastResponseAt?"Last model response "+lastResponseAt+(lastResponseLatency===null?"":" · inference "+(lastResponseLatency>=1000?(lastResponseLatency/1000).toFixed(2)+" s":Math.round(lastResponseLatency)+" ms")):"No successful model response recorded this runtime";$("dashboard-llama-detail").textContent=[modelLabel,backendLabel,tuningLabel,selectedGpuNames.length?"Assigned GPU(s): "+selectedGpuNames.join(", "):"No inference GPU assigned",responseSummary].join(" · ");
 const sbConnected=runtime.connected===true;const sbReachable=streamerbot.connected===true;dashboardStatus("dashboard-streamerbot-status",sbConnected,sbConnected?"WebSocket connected":sbReachable?"Reachable · runtime disconnected":"Unavailable");const sbLastConnected=typeof runtime.streamerbot_last_connected_at==="string"&&runtime.streamerbot_last_connected_at?runtime.streamerbot_last_connected_at:"";const sbLastDisconnected=typeof runtime.streamerbot_last_disconnected_at==="string"&&runtime.streamerbot_last_disconnected_at?runtime.streamerbot_last_disconnected_at:"";const sbConnectionHistory=sbConnected?(sbLastConnected?" · Connected since "+sbLastConnected:""):(sbLastConnected?" · Last connected "+sbLastConnected:" · No successful connection recorded");const sbDisconnectDetail=!sbConnected&&sbLastDisconnected?" · Last disconnect "+sbLastDisconnected:"";$("dashboard-streamerbot-detail").textContent=(streamerbot.target||"Configured Streamer.bot endpoint")+(sbReachable&&!sbConnected?" · TCP reachable":"")+sbConnectionHistory+sbDisconnectDetail;
 const obsVerified=runtime.stream_state_source==="obs_websocket";
 if(obsVerified)dashboardStatus("dashboard-obs-status",true,"Last OBS check succeeded");
 else dashboardStatusUnknown("dashboard-obs-status",runtime.stream_state_source==="streamerbot_event"?"Not verified by OBS":"Not checked");
 const obsDetail=typeof runtime.stream_state_detail==="string"?runtime.stream_state_detail:"";const obsChecked=runtime.stream_state_checked_at?" · Last check "+runtime.stream_state_checked_at:"";$("dashboard-obs-detail").textContent=obsVerified?(obsDetail||"OBS supplied the current stream state.")+obsChecked:(runtime.stream_state_source==="streamerbot_event"?"Stream state is currently sourced from Streamer.bot events. Configure and test OBS WebSocket in Stream → Connections to verify OBS directly."+(obsChecked):(obsDetail||"No successful OBS WebSocket stream-state check has been reported. Configure and test it in Stream → Connections.")+obsChecked);
 const streamLive=runtime.stream_live===true;const streamState=runtime.stream_state||"unknown";dashboardStatus("dashboard-stream-status",streamLive,streamLive?"Live":streamState==="offline"?"Offline":running?(runtime.stream_state_detail||"Waiting for stream status"):"Not running");const streamSource=runtime.stream_state_source==="obs_websocket"?"OBS WebSocket":runtime.stream_state_source==="streamerbot_event"?"Streamer.bot event":"";$("dashboard-stream-detail").textContent=[streamSource,runtime.stream_state_checked_at?"Checked "+runtime.stream_state_checked_at:""].filter(Boolean).join(" · ")||"Stream state is not yet confirmed.";
 renderDashboardGpuTelemetry(data.gpu_telemetry,data.inference_gpu_uuids||[]);
 renderDashboardAttention(runtime,llama,streamerbot,data.gpu_telemetry,data.inference_gpu_uuids||[]);
 const logs=Array.isArray(runtime.recent_logs)?runtime.recent_logs:[];$("dashboard-runtime-log").textContent=logs.slice(-60).join("
")||"No runtime activity recorded yet.";
 const activityRoot=$("dashboard-bot-activity");activityRoot.replaceChildren();const activity=Array.isArray(runtime.recent_activity)?runtime.recent_activity:[];
 activity.slice(-80).reverse().forEach(item=>{const row=document.createElement("div");row.className="live-dashboard-audit-item";const category=document.createElement("span");category.className="live-dashboard-audit-category";category.textContent=({event:"Event",chat:"Chat",bot:"Bot"})[item.category]||"Activity";const label=document.createElement("strong");label.textContent=item.message;const time=document.createElement("time");const parsed=Date.parse(item.timestamp||"");time.textContent=Number.isFinite(parsed)?new Date(parsed).toLocaleString():"Time unavailable";row.append(category,label,time);activityRoot.appendChild(row)});
 if(!activity.length){const empty=document.createElement("p");empty.className="configuration-overview-muted";empty.textContent="No bot activity yet. Incoming events and chatter interactions will appear here.";activityRoot.appendChild(empty)}
 const capturedAt=Date.parse(data.captured_at);const ageMs=Math.max(0,Date.now()-capturedAt);const ageLabel=ageMs<1000?"just now":Math.round(ageMs/1000)+"s ago";$("dashboard-updated").textContent=(ageMs>60000?"STALE · ":"Updated ")+new Date(capturedAt).toLocaleTimeString()+" · snapshot "+ageLabel;
}
const parseStrictDashboardTimestamp=value=>{if(typeof value!=="string")return null;const match=value.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/);if(!match)return null;const [year,month,day,hour,minute,second]=match.slice(1,7).map(Number);const leapYear=year%4===0&&(year%100!==0||year%400===0);const daysInMonth=[31,leapYear?29:28,31,30,31,30,31,31,30,31,30,31][month-1];if(month<1||month>12||day<1||day>daysInMonth||hour>23||minute>59||second>59||(match[8]&&(Number(match[9])>14||(Number(match[9])===14&&Number(match[10])!==0)||Number(match[10])>59)))return null;const timestamp=Date.parse(value);return Number.isFinite(timestamp)?timestamp:null;};
const validDashboardActivity=item=>!!item&&typeof item==="object"&&!Array.isArray(item)&&typeof item.message==="string"&&item.message.length<=240&&typeof item.category==="string"&&item.category.length<=24&&parseStrictDashboardTimestamp(item.timestamp)!==null;
async function refreshLiveDashboard(){if(!hasDashboardSession()||dashboardRefreshInFlight)return;dashboardRefreshInFlight=true;const requestSequence=++dashboardRequestSequence;try{const data=await api("/api/v1/dashboard");if(requestSequence!==dashboardRequestSequence)return;if(!data||!data.runtime||typeof data.runtime!=="object"||typeof data.runtime.running!=="boolean"||typeof data.runtime.connected!=="boolean"||typeof data.runtime.stream_live!=="boolean"||(data.runtime.uptime_seconds!==undefined&&(!Number.isFinite(data.runtime.uptime_seconds)||data.runtime.uptime_seconds<0))||!Array.isArray(data.runtime.recent_logs)||data.runtime.recent_logs.some(line=>typeof line!=="string")||(data.runtime.recent_activity!==undefined&&(!Array.isArray(data.runtime.recent_activity)||data.runtime.recent_activity.length>80||data.runtime.recent_activity.some(item=>!validDashboardActivity(item))))||!data.llama||typeof data.llama!=="object"||typeof data.llama.state!=="string"||!Array.isArray(data.llama.models)||data.llama.models.some(model=>typeof model!=="string")||!data.streamerbot||typeof data.streamerbot!=="object"||typeof data.streamerbot.connected!=="boolean"||!data.gpu_telemetry||typeof data.gpu_telemetry!=="object"||!Array.isArray(data.gpu_telemetry.gpus)||!Array.isArray(data.inference_gpu_uuids)||data.inference_gpu_uuids.some(id=>typeof id!=="string")||!data.inference_hardware||typeof data.inference_hardware.backend_mode!=="string"||typeof data.inference_hardware.tuning_mode!=="string")throw new Error("The live dashboard response has an invalid shape.");const capturedAt=parseStrictDashboardTimestamp(data.captured_at);if(capturedAt===null||capturedAt>Date.now()+60000)throw new Error("The live dashboard response has a missing or invalid server capture time.");if(capturedAt<dashboardLastCapturedAt)return;dashboardLastCapturedAt=capturedAt;renderDashboardActivity(data)}catch(error){if(requestSequence!==dashboardRequestSequence)return;const previous=$("dashboard-updated").textContent;const previousLabel=dashboardLastCapturedAt?" Last successful snapshot: "+new Date(dashboardLastCapturedAt).toLocaleTimeString()+".":"";$("dashboard-updated").textContent="Refresh failed: "+error.message+" Previous snapshot retained."+previousLabel;}finally{dashboardRefreshInFlight=false}}
$("dashboard-refresh").onclick=refreshLiveDashboard;
async function connectRuntimeEvents(){while(hasDashboardSession()){try{const response=await fetch("/api/v1/events",{headers:accessToken?{"Authorization":"Bearer "+accessToken}:{}});if(!response.ok||!response.body)throw new Error("Runtime event stream unavailable");const reader=response.body.getReader();const decoder=new TextDecoder();let buffer="";while(hasDashboardSession()){const {value,done}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});const frames=buffer.split("

");buffer=frames.pop()||"";for(const frame of frames){const line=frame.split("
").find(item=>item.startsWith("data: "));if(line){const payload=JSON.parse(line.slice(6));if(payload.runtime)renderRuntime(payload.runtime);if(payload.download)renderModelDownload(payload.download);if(Array.isArray(payload.inference_gpu_uuids))window.dashboardInferenceGpuUuids=payload.inference_gpu_uuids;if(payload.gpu_telemetry)renderDashboardGpuTelemetry(payload.gpu_telemetry,window.dashboardInferenceGpuUuids||[])}}}}catch(e){if(!hasDashboardSession())return;await new Promise(resolve=>window.setTimeout(resolve,3000))}}}
async function loadSettings(){const {settings}=await api("/api/v1/settings");nativeTwitchLookupExpected={is_set:Object.prototype.hasOwnProperty.call(settings,"native_twitch_viewer_lookup_enabled"),value:Object.prototype.hasOwnProperty.call(settings,"native_twitch_viewer_lookup_enabled")?settings.native_twitch_viewer_lookup_enabled:null};$("native-twitch-viewer-lookup-enabled").checked=settings.native_twitch_viewer_lookup_enabled===true;updateNativeTwitchLookupStatus();const eventKeys=["stream_events_json","event_response_events_json","event_reaction_guidance_json","event_reaction_cooldowns_json"];const behaviourKeys=["deduplicate_events","event_dedup_window_seconds","stream_memory_max_topics","proactive_quiet_period_seconds","proactive_cooldown_seconds","proactive_max_per_hour"];const connectionKeys=["bot_login","stream_url","send_platform","provider_mode","twitch_broadcaster_user_id"];savedStreamerBotConnectionExpectedValues=Object.fromEntries(connectionKeys.map(key=>[key,{is_set:Object.prototype.hasOwnProperty.call(settings,key),value:Object.prototype.hasOwnProperty.call(settings,key)?settings[key]:null}]));savedStreamEventExpectedValues=Object.fromEntries(eventKeys.map(key=>[key,{is_set:Object.prototype.hasOwnProperty.call(settings,key),value:Object.prototype.hasOwnProperty.call(settings,key)?settings[key]:null}]));savedStreamBehaviourExpectedValues=Object.fromEntries(behaviourKeys.map(key=>[key,{is_set:Object.prototype.hasOwnProperty.call(settings,key),value:Object.prototype.hasOwnProperty.call(settings,key)?settings[key]:null}]));$("offline-mode").checked=settings.offline_mode??false;acceptOfflineModeState();$("consent-prompts-enabled").checked=settings.consent_prompts_enabled===true;$("preset").value=settings.personality_preset||"Balanced companion";$("state").value=settings.personality_state||"auto";$("intensity").value=settings.personality_intensity??75;$("humour").value=settings.humour_level??60;$("response-length").value=settings.response_length||"concise";for(const key of ["trait_curiosity","trait_humour","trait_enthusiasm","trait_sarcasm","trait_friendliness","trait_eccentricity"])$(key).value=settings[key]??({trait_curiosity:85,trait_humour:65,trait_enthusiasm:80,trait_sarcasm:30,trait_friendliness:90,trait_eccentricity:60}[key]);$("bot-login").value=settings.bot_login||"";$("model-id").value=settings.model||"";$("custom-instructions").value=settings.custom_instructions||"";$("action-allowlist-json").value=settings.action_allowlist_json||"[]";renderActionAllowlist();$("action-cooldown").value=settings.action_cooldown_seconds??60;acceptActionSettings();updateActionSettingsSaveState();$("stream-url").value=settings.stream_url||"ws://host.docker.internal:8080/";$("send-platform").value=settings.send_platform||"twitch";$("provider-mode").value=settings.provider_mode||"compatibility";$("twitch-broadcaster-user-id").value=settings.twitch_broadcaster_user_id||"";$("inference-timeout").value=settings.inference_timeout??90;$("stream-events-json").value=settings.stream_events_json||'{"Twitch":["ChatMessage","StreamOnline","StreamOffline"]}';$("event-response-events-json").value=settings.event_response_events_json||"{}";$("event-reaction-guidance-json").value=settings.event_reaction_guidance_json||"{}";$("event-reaction-cooldowns-json").value=settings.event_reaction_cooldowns_json||"{}";renderEventSubscriptions();$("temperature").value=settings.temperature??0.75;$("top-p").value=settings.top_p??0.9;$("top-k").value=settings.top_k??40;$("repeat-penalty").value=settings.repeat_penalty??1.1;$("num-ctx").value=settings.num_ctx??4096;$("num-predict").value=settings.num_predict??180;$("context-messages").value=settings.context_messages??20;$("max-pending-replies").value=settings.max_pending_replies??25;$("deduplicate-events").checked=settings.deduplicate_events??true;$("event-dedup-window").value=settings.event_dedup_window_seconds??10;$("stream-memory-max-topics").value=settings.stream_memory_max_topics??12;$("viewer-memory-retention").value=settings.viewer_memory_retention_days??0;savedCharacterGuidanceIsSet=Object.prototype.hasOwnProperty.call(settings,"custom_instructions");savedViewerRetentionIsSet=Object.prototype.hasOwnProperty.call(settings,"viewer_memory_retention_days");savedCharacterGuidance=$("custom-instructions").value;savedViewerRetention=Number($("viewer-memory-retention").value);updateCharacterGuidanceSaveState();updateViewerRetentionSaveState();$("proactive-quiet").value=settings.proactive_quiet_period_seconds??300;$("proactive-cooldown").value=settings.proactive_cooldown_seconds??900;$("proactive-hourly-cap").value=settings.proactive_max_per_hour??2;acceptStreamerBotConnectionState();acceptStreamEventSettings();acceptStreamBehaviourSettings();updateStreamEventSaveState();updateStreamBehaviourSaveState();acceptPersonalityEditorState();acceptLegacyModelControls();}

let nativeTwitchLookupExpected={is_set:false,value:null};
let twitchCredentialRevision="none";
function updateNativeTwitchLookupStatus(message){
 const status=$("native-twitch-viewer-lookup-status");
 if(!status)return;
 if(message){status.textContent=message;return}
 status.textContent=$("native-twitch-viewer-lookup-enabled").checked
  ?"Native Twitch Helix lookup selected. Application credentials are required."
  :"Compatibility-provider viewer lookup selected.";
}
async function saveNativeTwitchLookupSource(){
 const checkbox=$("native-twitch-viewer-lookup-enabled"),button=$("native-twitch-viewer-lookup-save");
 button.disabled=true;updateNativeTwitchLookupStatus("Saving viewer lookup source…");
 try{
  const value=checkbox.checked;
  await api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({
   changes:{native_twitch_viewer_lookup_enabled:value},
   reset_keys:[],
   expected_values:{native_twitch_viewer_lookup_enabled:nativeTwitchLookupExpected}
  })});
  nativeTwitchLookupExpected={is_set:true,value};
  updateNativeTwitchLookupStatus(value
   ?"Saved: native Twitch Helix lookup. Confirm application credentials are configured before using viewer-dependent commands."
   :"Saved: compatibility-provider lookup.");
 }catch(error){updateNativeTwitchLookupStatus("Could not save lookup source: "+error.message)}
 finally{button.disabled=false}
}
$("native-twitch-viewer-lookup-enabled")?.addEventListener("change",()=>updateNativeTwitchLookupStatus("Unsaved selection. Save to apply it."));
$("native-twitch-viewer-lookup-save")?.addEventListener("click",saveNativeTwitchLookupSource);
async function refreshTwitchCredentialStatus(){
 const status=$("twitch-credentials-status");
 if(!status)return;
 status.textContent="Checking saved application credentials…";
 try{
  const result=await api("/api/v1/twitch/credentials/status",{feedback:false});
  if(typeof result.configured!=="boolean"||typeof result.source!=="string"||typeof result.credential_revision!=="string")throw new Error("The credential status response is invalid.");
  twitchCredentialRevision=result.credential_revision;
  status.textContent=result.configured?"Application credentials configured ("+result.source+"). The secret is never displayed.":"No application credentials configured.";
 }catch(error){status.textContent="Could not load credential status: "+error.message}
}
async function refreshTwitchOAuthStatus(){
 const status=$("twitch-oauth-status");if(!status)return;
 status.textContent="Checking Twitch bot account authorization…";
 try{
  const result=await api("/api/v1/twitch/oauth/status",{feedback:false});
  if(typeof result.connected!=="boolean"||typeof result.configured!=="boolean")throw new Error("The account status response is invalid.");
  status.textContent=result.connected
   ?"Connected as "+result.login+" (ID "+result.user_id+"). "+(result.missing_required_scopes?.length?"Missing permissions: "+result.missing_required_scopes.join(", ")+". Reauthorize to add them.":"Required permissions granted. Scopes: "+(Array.isArray(result.scopes)?result.scopes.join(", "):"unavailable")+".")
   :(result.configured?"Application credentials ready; no bot account connected.":"Configure Twitch application credentials first.");
  $("twitch-oauth-connect").disabled=!result.configured||(result.connected&&!(result.missing_required_scopes?.length));
  $("twitch-oauth-disconnect").disabled=!result.connected;
 }catch(error){status.textContent="Could not load Twitch account status: "+error.message}
}
async function connectTwitchOAuth(){
 const button=$("twitch-oauth-connect"),status=$("twitch-oauth-status");
 button.disabled=true;status.textContent="Starting Twitch authorization…";
 try{
  const result=await api("/api/v1/twitch/oauth/connect",{method:"POST",body:"{}"});
  if(typeof result.authorization_url!=="string"||!result.authorization_url.startsWith("https://id.twitch.tv/oauth2/authorize?"))throw new Error("The authorization URL was invalid.");
  window.location.assign(result.authorization_url);
 }catch(error){status.textContent="Could not start Twitch authorization: "+error.message;button.disabled=false}
}
async function disconnectTwitchOAuth(){
 if(!window.confirm("Revoke the Twitch bot account authorization and disconnect it?"))return;
 const button=$("twitch-oauth-disconnect"),status=$("twitch-oauth-status");button.disabled=true;
 try{
  await api("/api/v1/twitch/oauth/disconnect",{method:"POST",body:"{}"});
  status.textContent="Twitch bot account disconnected and authorization revoked.";
  await refreshTwitchOAuthStatus();
 }catch(error){status.textContent="Could not disconnect Twitch account: "+error.message;button.disabled=false}
}
$("twitch-oauth-connect")?.addEventListener("click",connectTwitchOAuth);
$("twitch-oauth-refresh")?.addEventListener("click",refreshTwitchOAuthStatus);
$("twitch-oauth-disconnect")?.addEventListener("click",disconnectTwitchOAuth);
async function saveTwitchCredentials(){
 const clientId=$("twitch-client-id").value.trim(),clientSecret=$("twitch-client-secret").value;
 const status=$("twitch-credentials-status");
 if(!clientId||!clientSecret){status.textContent="Enter both the Client ID and Client Secret.";return}
 const button=$("twitch-credentials-save");button.disabled=true;
 try{
  const result=await api("/api/v1/twitch/credentials",{method:"POST",body:JSON.stringify({client_id:clientId,client_secret:clientSecret,expected_revision:twitchCredentialRevision})});
  twitchCredentialRevision=result.credential_revision;
  $("twitch-client-secret").value="";
  status.textContent="Application credentials saved securely. Secret cleared from this form.";
 }catch(error){status.textContent="Credential save failed: "+error.message}
 finally{button.disabled=false}
}
async function clearTwitchCredentials(){
 const status=$("twitch-credentials-status");
 if(!window.confirm("Clear the dashboard-stored Twitch application credentials? Environment-provided credentials, if present, will remain available."))return;
 const button=$("twitch-credentials-clear");button.disabled=true;
 try{
  const result=await api("/api/v1/twitch/credentials",{method:"POST",body:JSON.stringify({clear:true,expected_revision:twitchCredentialRevision})});
  twitchCredentialRevision=result.credential_revision;
  $("twitch-client-id").value="";$("twitch-client-secret").value="";
  status.textContent=result.configured?"Dashboard credentials cleared; environment credentials remain active.":"Dashboard credentials cleared.";
 }catch(error){status.textContent="Credential clear failed: "+error.message}
 finally{button.disabled=false}
}
$("twitch-credentials-save")?.addEventListener("click",saveTwitchCredentials);
$("twitch-credentials-clear")?.addEventListener("click",clearTwitchCredentials);
$("twitch-credentials-refresh")?.addEventListener("click",refreshTwitchCredentialStatus);


let savedModelIdentifier=null,modelIdentifierSaving=false,modelIdentifierSaveError="";
let savedInferenceTimeout=null,inferenceTimeoutSaving=false,inferenceTimeoutSaveError="";
function acceptLegacyModelControls(){
 savedModelIdentifier=$("model-id").value.trim();
 savedInferenceTimeout=Number($("inference-timeout").value);
 updateModelIdentifierState();
 updateInferenceTimeoutState();
}
function updateModelIdentifierState(message){
 const button=$("model-id-save"),status=$("model-id-status");if(!button||!status)return;
 const value=$("model-id").value.trim(),dirty=savedModelIdentifier!==null&&value!==savedModelIdentifier;
 button.disabled=modelIdentifierSaving||!dirty;
 status.textContent=message||modelIdentifierSaveError||(modelIdentifierSaving?"Saving model identifier…":dirty?"Unsaved model identifier change.":"Model identifier saved.");
}
function updateInferenceTimeoutState(message){
 const button=$("inference-timeout-save"),status=$("inference-timeout-status");if(!button||!status)return;
 const value=Number($("inference-timeout").value),dirty=savedInferenceTimeout!==null&&value!==savedInferenceTimeout;
 button.disabled=inferenceTimeoutSaving||!dirty;
 status.textContent=message||inferenceTimeoutSaveError||(inferenceTimeoutSaving?"Saving inference timeout…":dirty?"Unsaved inference timeout change.":"Inference timeout saved.");
}
$("model-id").addEventListener("input",()=>{modelIdentifierSaveError="";updateModelIdentifierState()});
$("model-id-save").onclick=async()=>{
 if(modelIdentifierSaving)return;
 const submitted=$("model-id").value.trim();
 if(submitted.length>200){updateModelIdentifierState("Model identifier must be 200 characters or fewer.");return}
 if(savedModelIdentifier===null){updateModelIdentifierState("Saved model baseline is unavailable. Refresh settings before saving.");return}
 modelIdentifierSaveError="";modelIdentifierSaving=true;updateModelIdentifierState();
 let saveRequestSubmitted=false;
 try{
  const request=api("/api/v1/settings",{method:"POST",body:JSON.stringify({model:submitted,expected_values:{model:savedModelIdentifier}})});
   saveRequestSubmitted=true;
   const result=await request;
  if(!result||result.saved!==true||!result.settings||result.settings.model!==submitted||!validateSingleSettingApplyAcknowledgement(result,"model","model_reload","Load/select the model through Model Manager and confirm model readiness; saving this preference does not load a model."))throw new Error("The server did not confirm the requested model identifier and its exact apply/restart metadata.");
  savedModelIdentifier=submitted;
  updateModelIdentifierState($("model-id").value.trim()===submitted?"Saved model identifier. The selected GGUF remains managed above.":"Saved the submitted identifier; newer edits remain unsaved.");
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(error.status===409){
   try{
    savedModelIdentifier=await readBackSavedSetting("model",value=>typeof value==="string");
    modelIdentifierSaveError="Save rejected because the model identifier changed in another editor. Your draft was preserved; review the refreshed saved value before deliberately reapplying.";
   }catch(readError){savedModelIdentifier=null;modelIdentifierSaveError="Save rejected because the model identifier changed concurrently, but the latest saved value could not be loaded: "+readError.message+" Your draft was retained; refresh settings before retrying."}
  }else if(saveRequestSubmitted){
   try{
    const canonical=await readBackSavedSetting("model",value=>typeof value==="string");
    savedModelIdentifier=canonical;
    if(canonical===submitted)modelIdentifierSaveError=$("model-id").value.trim()===submitted?"Save response was lost; settings read-back confirms the model identifier is saved.":"Submitted model identifier is saved; newer editor changes remain unsaved.";
    else modelIdentifierSaveError="Model identifier save response was unconfirmed, and settings read-back shows a different saved value. Your editor draft was preserved; review before retrying.";
   }catch(readError){savedModelIdentifier=null;modelIdentifierSaveError="Model identifier save outcome is unknown: "+error.message+" Settings read-back also failed: "+readError.message+" Your edit was retained; refresh saved settings before retrying."}
  }
  else modelIdentifierSaveError="Model identifier save was not submitted: "+error.message+" Your edit and previously verified saved value were retained.";
 }
 finally{modelIdentifierSaving=false;updateModelIdentifierState()}
};
$("inference-timeout").addEventListener("input",()=>{inferenceTimeoutSaveError="";updateInferenceTimeoutState()});
$("inference-timeout-save").onclick=async()=>{
 if(inferenceTimeoutSaving)return;
 const submitted=Number($("inference-timeout").value);
 if(!Number.isInteger(submitted)||submitted<5||submitted>120){updateInferenceTimeoutState("Inference timeout must be a whole number from 5 to 120 seconds.");return}
 if(savedInferenceTimeout===null){updateInferenceTimeoutState("Saved inference-timeout baseline is unavailable. Refresh settings before saving.");return}
 inferenceTimeoutSaveError="";inferenceTimeoutSaving=true;updateInferenceTimeoutState();
 let saveRequestSubmitted=false;
 try{
  const savePromise=api("/api/v1/settings",{method:"POST",body:JSON.stringify({inference_timeout:submitted,expected_values:{inference_timeout:savedInferenceTimeout}})});
  saveRequestSubmitted=true;
  const result=await savePromise;
  if(!result||result.saved!==true||!result.settings||result.settings.inference_timeout!==submitted||!validateSingleSettingApplyAcknowledgement(result,"inference_timeout","next_inference","Takes effect on the next model inference request."))throw new Error("The server did not confirm the requested inference timeout and its exact apply/restart metadata.");
  savedInferenceTimeout=submitted;
  updateInferenceTimeoutState(Number($("inference-timeout").value)===submitted?"Saved. The new timeout applies to subsequent inference requests; no service restart is required.":"Saved the submitted timeout; newer edits remain unsaved.");
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(error.status===409){
   try{
    savedInferenceTimeout=await readBackSavedSetting("inference_timeout",value=>Number.isInteger(value)&&value>=5&&value<=120);
    inferenceTimeoutSaveError="Save rejected because the inference timeout changed in another editor. Your draft was preserved; review the refreshed saved value before deliberately reapplying.";
   }catch(readError){savedInferenceTimeout=null;inferenceTimeoutSaveError="Save rejected because the inference timeout changed concurrently, but the latest saved value could not be loaded: "+readError.message+" Your draft was retained; refresh settings before retrying."}
  }else if(saveRequestSubmitted){
   try{
    const canonical=await readBackSavedSetting("inference_timeout",value=>Number.isInteger(value)&&value>=5&&value<=120);
    savedInferenceTimeout=canonical;
    if(canonical===submitted)inferenceTimeoutSaveError=Number($("inference-timeout").value)===submitted?"Save response was lost; settings read-back confirms the inference timeout is saved.":"Submitted inference timeout is saved; newer editor changes remain unsaved.";
    else inferenceTimeoutSaveError="Inference timeout save response was unconfirmed, and settings read-back shows a different saved value. Your editor draft was preserved; review before retrying.";
   }catch(readError){savedInferenceTimeout=null;inferenceTimeoutSaveError="Inference timeout save outcome is unknown: "+error.message+" Settings read-back also failed: "+readError.message+" Your edit was retained; refresh saved settings before retrying."}
  }
  else inferenceTimeoutSaveError="Inference timeout save was not submitted: "+error.message+" Your edit and previously verified saved value were retained.";
 }
 finally{inferenceTimeoutSaving=false;updateInferenceTimeoutState()}
};

let savedCharacterGuidance=null;
let savedViewerRetention=null;
let savedCharacterGuidanceIsSet=false;
let savedViewerRetentionIsSet=false;
let characterGuidanceSaveError="";
let viewerRetentionSaveError="";
function updateCharacterGuidanceSaveState(){
 const button=$("save-character-guidance");if(!button)return;
 const dirty=savedCharacterGuidance!==null&&$("custom-instructions").value!==savedCharacterGuidance;
 button.disabled=!dirty||button.dataset.saving==="true";
 $("character-guidance-status").textContent=characterGuidanceSaveError||(dirty?"Unsaved character guidance changes.":"Character guidance saved.");
}
function updateViewerRetentionSaveState(){
 const button=$("save-viewer-retention");if(!button)return;
 const value=Number($("viewer-memory-retention").value);
 const dirty=savedViewerRetention!==null&&value!==savedViewerRetention;
 button.disabled=!dirty||button.dataset.saving==="true";
 $("viewer-retention-status").textContent=viewerRetentionSaveError||(dirty?"Unsaved retention policy changes.":"Viewer retention policy saved.");
}
$("custom-instructions").addEventListener("input",()=>{characterGuidanceSaveError="";updateCharacterGuidanceSaveState()});
$("custom-instructions").addEventListener("change",()=>{characterGuidanceSaveError="";updateCharacterGuidanceSaveState()});
$("viewer-memory-retention").addEventListener("input",()=>{viewerRetentionSaveError="";updateViewerRetentionSaveState()});
$("viewer-memory-retention").addEventListener("change",()=>{viewerRetentionSaveError="";updateViewerRetentionSaveState()});
async function readBackSavedSetting(key,validateValue){
 const response=await api("/api/v1/settings");
 if(!response||!response.settings||!Object.prototype.hasOwnProperty.call(response.settings,key)||!validateValue(response.settings[key]))throw new Error("The settings read-back did not return a valid saved value for "+key+".");
 return response.settings[key];
}
function validateSingleSettingApplyAcknowledgement(result,key,mode,description){
 const applyInfo=result?.apply_info;
 const entry=applyInfo&&typeof applyInfo==="object"&&!Array.isArray(applyInfo)&&Object.keys(applyInfo).length===1?applyInfo[key]:null;
 const entryValid=!!entry&&typeof entry==="object"&&!Array.isArray(entry)&&Object.keys(entry).sort().join(",")==="description,mode"&&entry.mode===mode&&entry.description===description;
 const services=result?.restart_dependency_services;
 return entryValid&&Array.isArray(result?.restart_required)&&result.restart_required.length===0&&!!services&&typeof services==="object"&&!Array.isArray(services)&&Object.keys(services).length===0;
}
function validateSettingsApplyAcknowledgement(result,expectedModes){
 const keys=Object.keys(expectedModes).sort(),applyInfo=result?.apply_info;
 if(!applyInfo||typeof applyInfo!=="object"||Array.isArray(applyInfo)||JSON.stringify(Object.keys(applyInfo).sort())!==JSON.stringify(keys))return false;
 const descriptions={
  runtime_restart:"Reconnect/restart the chatbot runtime to apply the WebSocket URL or subscription changes.",
  model_reload:"Load/select the model through Model Manager and confirm model readiness; saving this preference does not load a model.",
  next_obs_reconciliation:"After saving OBS host/port or credentials in Stream → Connections, the editor requests a one-time OBS stream-state reconciliation when the chatbot runtime is connected. If it is disconnected, no query is scheduled; the saved settings are read on the next Streamer.bot connection or reconnection.",
  next_event:"Takes effect when the next matching Streamer.bot event or queue operation is processed.",
  next_message:"Takes effect on the next outbound message; Offline Test Mode continues to suppress public output.",
  next_action:"Takes effect before the next allowlisted action is considered or executed.",
  next_proactive_check:"Takes effect on the next proactive-message eligibility check.",
  next_memory_operation:"Takes effect on the next memory read, write or retention operation.",
  next_analytics_sample:"Controls collection at the next analytics/inference sample; it does not change existing records.",
  next_inference:"Takes effect on the next model inference request.",
  model_suitability:"Used as the legacy global context target for model search/suitability and compatibility checks. The actual llama.cpp server context is controlled separately in System → Hardware & inference settings."
 };
 if(!keys.every(key=>{const entry=applyInfo[key];return !!entry&&typeof entry==="object"&&!Array.isArray(entry)&&Object.keys(entry).sort().join(",")==="description,mode"&&entry.mode===expectedModes[key]&&entry.description===descriptions[entry.mode]}))return false;
 const restartKeys=keys.filter(key=>expectedModes[key]==="runtime_restart").sort();
 const expectedServices=Object.fromEntries(restartKeys.map(key=>[key,"chatbot runtime"]));
 const services=result?.restart_dependency_services;
 return exactStringList(result?.restart_required,restartKeys)&&!!services&&typeof services==="object"&&!Array.isArray(services)&&JSON.stringify(Object.keys(services).sort())===JSON.stringify(restartKeys)&&restartKeys.every(key=>services[key]===expectedServices[key]);
}
$("save-character-guidance").onclick=async()=>{
 const button=$("save-character-guidance");if(button.dataset.saving==="true")return;const submitted=$("custom-instructions").value;
 characterGuidanceSaveError="";button.dataset.saving="true";updateCharacterGuidanceSaveState();
 let requestSubmitted=false;
 try{
  if(savedCharacterGuidance===null)throw new Error("The saved character-guidance baseline is unavailable. Refresh settings before saving.");
  const request=api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes:{custom_instructions:submitted},reset_keys:[],expected_values:{custom_instructions:{is_set:savedCharacterGuidanceIsSet,value:savedCharacterGuidanceIsSet?savedCharacterGuidance:null}}})});
  requestSubmitted=true;
  const result=await request;
  if(!result||result.saved!==true||!Array.isArray(result.changed_keys)||JSON.stringify([...result.changed_keys].sort())!==JSON.stringify(["custom_instructions"])||!validateSingleSettingApplyAcknowledgement(result,"custom_instructions","next_inference","Takes effect on the next model inference request."))throw new Error("The server did not confirm that only the submitted character-guidance setting was saved, including its exact apply metadata.");
  savedCharacterGuidance=submitted;savedCharacterGuidanceIsSet=true;
  $("character-guidance-status").textContent=$("custom-instructions").value===submitted?"Character guidance saved.":"Submitted guidance saved; newer edits remain unsaved.";
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(error.status===409){
   try{
    const response=await api("/api/v1/settings"),settings=response&&response.settings;
    if(!settings||typeof settings!=="object"||Array.isArray(settings))throw new Error("Settings read-back was invalid.");
    savedCharacterGuidanceIsSet=Object.prototype.hasOwnProperty.call(settings,"custom_instructions");
savedCharacterGuidance=savedCharacterGuidanceIsSet?settings.custom_instructions:"";
    if(typeof savedCharacterGuidance!=="string")throw new Error("Character guidance baseline was invalid.");
    characterGuidanceSaveError="Character guidance changed in another editor. The latest saved baseline was refreshed; your draft was preserved. Review before saving again.";
   }catch(readError){savedCharacterGuidance=null;characterGuidanceSaveError="Character guidance changed in another editor, but the latest saved baseline could not be loaded. Your draft was preserved; refresh settings before saving."}
  }else if(requestSubmitted){
   try{
    const canonical=await readBackSavedSetting("custom_instructions",value=>typeof value==="string");
    savedCharacterGuidance=canonical;savedCharacterGuidanceIsSet=true;
    if(canonical===submitted)$("character-guidance-status").textContent=$("custom-instructions").value===submitted?"Character guidance save confirmed by settings read-back.":"Submitted guidance is saved; newer editor changes remain unsaved.";
    else characterGuidanceSaveError="The save response was not confirmed, and read-back shows a different saved value. Your editor draft was preserved; the saved value was reconciled. Review before retrying.";
   }catch(readError){savedCharacterGuidance=null;characterGuidanceSaveError="Character guidance save outcome is unknown: "+error.message+" A settings read-back also failed: "+readError.message+" Your draft was preserved; refresh saved settings before retrying."}
  }else characterGuidanceSaveError="Character guidance was not saved; no request was submitted: "+error.message;
 }
 finally{button.dataset.saving="false";updateCharacterGuidanceSaveState()}
};
$("save-viewer-retention").onclick=async()=>{
 const button=$("save-viewer-retention");if(button.dataset.saving==="true")return;const submitted=Number($("viewer-memory-retention").value);
 if(!Number.isInteger(submitted)||submitted<0||submitted>3650){$("viewer-retention-status").textContent="Enter a whole number from 0 to 3650.";return}
 viewerRetentionSaveError="";button.dataset.saving="true";updateViewerRetentionSaveState();
 let requestSubmitted=false;
 try{
  if(savedViewerRetention===null)throw new Error("The saved viewer-retention baseline is unavailable. Refresh settings before saving.");
  const request=api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes:{viewer_memory_retention_days:submitted},reset_keys:[],expected_values:{viewer_memory_retention_days:{is_set:savedViewerRetentionIsSet,value:savedViewerRetentionIsSet?savedViewerRetention:null}}})});
  requestSubmitted=true;
  const result=await request;
  if(!result||result.saved!==true||!Array.isArray(result.changed_keys)||JSON.stringify([...result.changed_keys].sort())!==JSON.stringify(["viewer_memory_retention_days"])||!validateSingleSettingApplyAcknowledgement(result,"viewer_memory_retention_days","next_memory_operation","Takes effect on the next memory read, write or retention operation."))throw new Error("The server did not confirm that only the submitted viewer-retention setting was saved, including its exact apply metadata.");
  savedViewerRetention=submitted;savedViewerRetentionIsSet=true;
  $("viewer-retention-status").textContent=Number($("viewer-memory-retention").value)===submitted?"Viewer retention policy saved.":"Submitted policy saved; newer edits remain unsaved.";
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(error.status===409){
   try{
    const response=await api("/api/v1/settings"),settings=response&&response.settings;
    if(!settings||typeof settings!=="object"||Array.isArray(settings))throw new Error("Settings read-back was invalid.");
    savedViewerRetentionIsSet=Object.prototype.hasOwnProperty.call(settings,"viewer_memory_retention_days");
    savedViewerRetention=savedViewerRetentionIsSet?settings.viewer_memory_retention_days:0;
    if(!Number.isInteger(savedViewerRetention)||savedViewerRetention<0||savedViewerRetention>3650)throw new Error("Viewer retention baseline was invalid.");
    viewerRetentionSaveError="Viewer retention changed in another editor. The latest saved baseline was refreshed; your draft was preserved. Review before saving again.";
   }catch(readError){savedViewerRetention=null;viewerRetentionSaveError="Viewer retention changed in another editor, but the latest saved baseline could not be loaded. Your draft was preserved; refresh settings before saving."}
  }else if(requestSubmitted){
   try{
    const canonical=await readBackSavedSetting("viewer_memory_retention_days",value=>Number.isInteger(value)&&value>=0&&value<=3650);
    savedViewerRetention=canonical;savedViewerRetentionIsSet=true;
    if(canonical===submitted)$("viewer-retention-status").textContent=Number($("viewer-memory-retention").value)===submitted?"Viewer retention save confirmed by settings read-back.":"Submitted retention policy is saved; newer editor changes remain unsaved.";
    else viewerRetentionSaveError="The save response was not confirmed, and read-back shows a different saved retention value. Your editor draft was preserved; the saved value was reconciled. Review before retrying.";
   }catch(readError){savedViewerRetention=null;viewerRetentionSaveError="Viewer retention save outcome is unknown: "+error.message+" A settings read-back also failed: "+readError.message+" Your draft was preserved; refresh saved settings before retrying."}
  }else viewerRetentionSaveError="Viewer retention was not saved; no request was submitted: "+error.message;
 }
 finally{button.dataset.saving="false";updateViewerRetentionSaveState()}
};
const streamerBotConnectionFieldIds=["bot-login","stream-url","send-platform","provider-mode","twitch-broadcaster-user-id"];
let savedStreamerBotConnectionState=null,savedStreamerBotConnectionExpectedValues=null,streamerBotConnectionSaveError="";
function currentStreamerBotConnectionState(){
 return JSON.stringify({
  bot_login:$("bot-login").value.trim(),
  stream_url:$("stream-url").value.trim(),
  send_platform:$("send-platform").value,
  provider_mode:$("provider-mode").value,
  twitch_broadcaster_user_id:$("twitch-broadcaster-user-id").value.trim()
 });
}
function updateStreamerBotConnectionEditState(){
 const dirty=savedStreamerBotConnectionState!==null&&currentStreamerBotConnectionState()!==savedStreamerBotConnectionState;
 const button=$("save-connection-settings");
 if(button)button.disabled=!dirty||button.dataset.saving==="true";
 const state=$("connection-settings-edit-state");
 if(state)state.textContent=streamerBotConnectionSaveError||(dirty?"Unsaved changes — save before leaving this page.":"All connection settings saved.");
 return dirty;
}
function acceptStreamerBotConnectionState(state=currentStreamerBotConnectionState()){
 savedStreamerBotConnectionState=state;
 updateStreamerBotConnectionEditState();
}
streamerBotConnectionFieldIds.forEach(id=>{
 $(id).addEventListener("input",()=>{streamerBotConnectionSaveError="";updateStreamerBotConnectionEditState()});
 $(id).addEventListener("change",()=>{streamerBotConnectionSaveError="";updateStreamerBotConnectionEditState()});
});
async function unlockDashboard(){
 const button=$("unlock");const token=$("token").value.trim();
 if(!token&&!lanAccess){$("login-error").textContent="Paste the web UI token first.";return}
 accessToken=token;button.disabled=true;button.textContent="Connecting…";$("login-error").textContent="Checking token with the backend…";
 try{
  await loadSettings();
  void refreshTwitchCredentialStatus();
  void refreshTwitchOAuthStatus();
  void refreshTwitchBroadcasterOAuthStatus();
  void refreshTwitchModerationOAuthStatus();
  $("login").classList.add("hidden");$("dashboard").classList.remove("hidden");
  activateTab(sessionStorage.getItem("nr5-active-tab")||"dashboard");if(accessToken)localStorage.setItem("nr5-token",accessToken);
  $("login-error").textContent="";
  // Start the live dashboard independently: a slow or broken optional overview must not leave it in its initial Checking state.
  void refreshLiveDashboard();
  if(runtimePoll===null){runtimePoll=true;connectRuntimeEvents();window.setInterval(()=>{if(hasDashboardSession()){void refresh();void refreshLiveDashboard()}},5000)}
  try{await refreshConfigurationOverview()}catch(error){console.warn("Configuration overview could not be refreshed:",error)}
  // Authentication is complete. Optional panels must never block dashboard access.
  if(gpuTelemetryPoll===null)gpuTelemetryPoll=window.setInterval(()=>{if(hasDashboardSession())void refreshGpuTelemetry()},1000);
  void refresh();void refreshViewers();void refreshStreamerBotCapabilities();void refreshAnalytics();void refreshUpdateStatus();void refreshNetworkAllowlist();void refreshModelFiles();void refreshPartialDownloads();void refreshModelParameters();void refreshEmergencyStop();void refreshDiagnostics();void refreshBackups();void refreshBackupSchedule();void refreshObsConfig();void refreshPermissions();void refreshProfiles();void refreshProfileTemplates();void refreshSetup();void refreshPromptDrafts();void refreshCharacterProfile();void refreshHardware().then(()=>refreshGpuTelemetry());void refreshAdvancedSettings();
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
function updateActionExecuteState(){const button=$("action-execute"),help=$("action-execute-help");if(!button||!help)return;const id=$("action-select").value;let allowed=[];try{if(savedActionSettings!==null)allowed=JSON.parse(JSON.parse(savedActionSettings).action_allowlist_json||"[]")}catch{}const option=$("action-select").selectedOptions[0];const isEnabled=Boolean(id&&option&&!option.disabled);const isAllowed=Array.isArray(allowed)&&allowed.includes(id);const confirmation=$("action-confirmation").value.trim();const ready=savedActionSettings!==null&&isEnabled&&isAllowed&&confirmation==="RUN "+id;button.disabled=!ready;help.textContent=!id?"Select a discovered Streamer.bot action first.":!isEnabled?"This action is disabled in Streamer.bot; enable it there before use.":savedActionSettings===null?"Refresh saved action settings before executing an action.":!isAllowed?"This exact action ID is not in the saved allowlist. Save the allowlist change before execution.":confirmation!=="RUN "+id?"Type RUN followed by the exact action ID: RUN "+id+".":"Ready to submit. The backend still enforces global permissions, emergency stop and cooldowns."}
function renderActionAllowlist(){
 const root=$("action-allowlist-list");root.replaceChildren();
 let ids=[];try{ids=JSON.parse($("action-allowlist-json").value||"[]")}catch(error){$("action-result").textContent="Saved action allowlist is invalid; correct it through a validated import or reset.";announceStatus("action-status","Saved action allowlist is invalid. Correct it through a validated import or reset.")}
 if(!Array.isArray(ids))ids=[];
 if(!ids.length){const empty=document.createElement("div");empty.className="empty-state";const heading=document.createElement("h4");heading.textContent="No actions are allowlisted";const description=document.createElement("p");description.textContent="Guarded Streamer.bot execution starts with an empty allowlist. Refresh capabilities, review a discovered action, add only an exact ID you trust, then save the settings. The master Actions permission and typed confirmation remain required; adding an ID alone does not enable execution.";empty.append(heading,description);root.appendChild(empty)}
 ids.forEach(id=>{const row=document.createElement("div");row.className="row";const name=document.createElement("code");name.textContent=id;row.appendChild(name);const remove=document.createElement("button");remove.type="button";remove.className="secondary";remove.textContent="Remove";remove.title="Remove "+id+" from the action allowlist";remove.setAttribute("aria-label","Remove Streamer.bot action "+id+" from the allowlist");remove.disabled=actionSettingsSaveBusy;remove.onclick=()=>{if(actionSettingsSaveBusy)return;const next=ids.filter(value=>value!==id);$("action-allowlist-json").value=JSON.stringify(next);renderActionAllowlist();announceStatus("action-status","Removed "+id+" from the local allowlist. Save action safety settings to persist the change.")};row.appendChild(remove);root.appendChild(row)});
 updateActionExecuteState();
 updateActionSettingsSaveState();
}
$("action-select").addEventListener("change",updateActionExecuteState);
$("action-confirmation").addEventListener("input",updateActionExecuteState);
$("action-allow-selected").onclick=()=>{if(actionSettingsSaveBusy)return;try{const id=$("action-select").value;if(!id)throw new Error("Select a discovered action first.");const ids=JSON.parse($("action-allowlist-json").value||"[]");if(!Array.isArray(ids))throw new Error("Allowlist is invalid.");if(!ids.includes(id))ids.push(id);$("action-allowlist-json").value=JSON.stringify(ids);renderActionAllowlist();announceStatus("action-status","Added "+id+" to the local allowlist. Save action safety settings to persist changes.")}catch(e){$("action-result").textContent=e.message;announceStatus("action-status","Could not add action: "+e.message)}};
let savedActionSettings=null;
let actionSettingsSaveBusy=false;
function currentActionSettings(){return JSON.stringify({action_allowlist_json:$("action-allowlist-json").value||"[]",action_cooldown_seconds:Number($("action-cooldown").value)})}
function acceptActionSettings(snapshot=currentActionSettings()){savedActionSettings=snapshot;updateActionExecuteState()}
function updateActionSettingsSaveState(message){
 const dirty=savedActionSettings!==null&&currentActionSettings()!==savedActionSettings;
 const button=$("action-settings-save"),status=$("action-settings-edit-state");
 button.disabled=!dirty||actionSettingsSaveBusy;
 $("action-cooldown").disabled=actionSettingsSaveBusy;
 $("action-select").disabled=actionSettingsSaveBusy;
 $("action-allow-selected").disabled=actionSettingsSaveBusy;
 $("action-allowlist-list").querySelectorAll("button").forEach(control=>{control.disabled=actionSettingsSaveBusy});
 if(status)status.textContent=message||(actionSettingsSaveBusy?"Saving action allowlist and cooldown settings…":dirty?"Unsaved action allowlist or cooldown changes.":savedActionSettings===null?"Action safety settings have not loaded yet.":"Action safety settings saved.");
}
$("action-cooldown").addEventListener("input",()=>updateActionSettingsSaveState());
$("action-cooldown").addEventListener("change",()=>updateActionSettingsSaveState());
async function readBackActionSettings(){
 const result=await api("/api/v1/settings");
 if(!result||!result.settings||typeof result.settings.action_allowlist_json!=="string"||!Number.isInteger(result.settings.action_cooldown_seconds)||result.settings.action_cooldown_seconds<1||result.settings.action_cooldown_seconds>3600)throw new Error("The saved action settings response is incomplete or invalid.");
 let ids;try{ids=JSON.parse(result.settings.action_allowlist_json)}catch(error){throw new Error("The saved action allowlist is not valid JSON.")}
 if(!Array.isArray(ids)||ids.length>100||ids.some(id=>typeof id!=="string"||!id.trim()||id.length>128)||new Set(ids).size!==ids.length)throw new Error("The saved action allowlist contains invalid or duplicate IDs.");
 return JSON.stringify({action_allowlist_json:JSON.stringify(ids),action_cooldown_seconds:result.settings.action_cooldown_seconds});
}
$("action-settings-save").onclick=async()=>{
 if(actionSettingsSaveBusy||savedActionSettings===null||currentActionSettings()===savedActionSettings)return;
 const submitted=currentActionSettings(),snapshot=JSON.parse(submitted);let allowlist=[];
 try{allowlist=JSON.parse(snapshot.action_allowlist_json)}catch(error){updateActionSettingsSaveState("The action allowlist JSON is invalid: "+error.message);return}
 const serializedAllowlist=JSON.stringify(allowlist);
 if(!Array.isArray(allowlist)||allowlist.length>100||serializedAllowlist.length>4000||allowlist.some(id=>typeof id!=="string"||!id||id.length>128)||new Set(allowlist).size!==allowlist.length){updateActionSettingsSaveState("The action allowlist must be a unique list of up to 100 exact, non-empty action IDs (128 characters maximum each; 4000 characters total).");return}
 if(!Number.isInteger(snapshot.action_cooldown_seconds)||snapshot.action_cooldown_seconds<1||snapshot.action_cooldown_seconds>3600){updateActionSettingsSaveState("Action cooldown must be a whole number from 1 to 3600 seconds.");return}
 const submittedSnapshot=JSON.stringify({action_allowlist_json:serializedAllowlist,action_cooldown_seconds:snapshot.action_cooldown_seconds});
 actionSettingsSaveBusy=true;updateActionSettingsSaveState("Saving action allowlist and cooldown settings…");
 let saveError=null,saveRequestSubmitted=false;
 try{
  const changes={action_allowlist_json:JSON.stringify(allowlist),action_cooldown_seconds:snapshot.action_cooldown_seconds};
  const baseline=JSON.parse(savedActionSettings);
  const expected_values={action_allowlist_json:baseline.action_allowlist_json,action_cooldown_seconds:baseline.action_cooldown_seconds};
  const request=api("/api/v1/settings",{method:"POST",body:JSON.stringify({...changes,expected_values})});
  saveRequestSubmitted=true;
  const result=await request;
  if(!result||result.saved!==true||!result.settings||!Object.entries(changes).every(([key,value])=>result.settings[key]===value)||!validateSettingsApplyAcknowledgement(result,{action_allowlist_json:"next_action",action_cooldown_seconds:"next_action"}))throw new Error("The server did not confirm the submitted action allowlist, cooldown values and exact apply metadata.");
  acceptActionSettings(submittedSnapshot);
  $("action-result").textContent="Action allowlist and cooldown settings saved. The global switch remains off unless explicitly enabled.";announceStatus("action-status","Action allowlist and cooldown settings saved. The global switch remains off unless explicitly enabled.");
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(!saveRequestSubmitted){
   saveError="Action safety settings were not submitted: "+error.message;
   $("action-result").textContent=saveError;announceStatus("action-status",saveError);
  }else{
   try{
    const canonical=await readBackActionSettings();savedActionSettings=canonical;
    const matches=canonical===submittedSnapshot;
    saveError=error.status===409?"The action safety settings changed in another editor. This stale save was rejected; canonical settings were refreshed and your current draft was preserved. Review before retrying.":matches?"Save response was uncertain, but canonical read-back confirms the submitted action allowlist and cooldown are saved.": "Save response was uncertain. Canonical read-back found different saved action settings; your current editor draft was preserved. Review before retrying.";
    $("action-result").textContent=saveError;announceStatus("action-status",saveError);
   }catch(readError){
    savedActionSettings=null;
    saveError="Action settings save outcome is unknown: "+error.message+" Canonical read-back failed: "+readError.message+" Refresh saved settings before another save or action execution.";
    $("action-result").textContent=saveError;announceStatus("action-status",saveError);
   }
  }
 }
 finally{actionSettingsSaveBusy=false;updateActionSettingsSaveState(saveError||undefined);updateActionExecuteState()}
};
$("action-execute").onclick=async()=>{if($("action-execute").disabled)return;const button=$("action-execute");button.disabled=true;let requestSubmitted=false;announceStatus("action-status","Submitting the explicitly confirmed Streamer.bot action request…");try{const request=api("/api/v1/actions/execute",{method:"POST",body:JSON.stringify({action_id:$("action-select").value,confirmation:$("action-confirmation").value})});requestSubmitted=true;const result=await request;$("action-result").textContent=JSON.stringify(result,null,2);$("action-confirmation").value="";announceStatus("action-status","Streamer.bot action request completed. Review the returned result below.")}catch(e){requestSubmitted=requestSubmitted||e.requestSubmitted===true;$("action-result").textContent=e.message;if(requestSubmitted)$("action-confirmation").value="";announceStatus("action-status",requestSubmitted?"Streamer.bot action outcome is unconfirmed: "+e.message+" The action may already have executed. Its typed confirmation was cleared to prevent accidental resubmission. Check Streamer.bot’s action history/state before entering a new confirmation.":"Streamer.bot action request was not submitted: "+e.message)}finally{updateActionExecuteState()}};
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
$("model-partials-refresh").onclick=refreshPartialDownloads;
$("model-inspect").onclick=async()=>{
 const path=$("model-library").value;if(!path){$("model-inspection").textContent="Select a downloaded GGUF first.";return}
 try{
  const result=await api("/api/v1/models/inspect?path="+encodeURIComponent(path));
  $("model-inspection").textContent="Name: "+result.name+"
Architecture: "+(result.architecture||"unknown")+"
GGUF version: "+result.gguf_version+"
Quantization: "+(result.quantization||"unknown")+"
File type: "+result.file_type+"
Tensors: "+result.tensor_count+"
Model context limit: "+(result.context_length||"not declared")+" tokens
Size: "+(result.size_bytes/1024/1024/1024).toFixed(2)+" GiB";
 }catch(error){$("model-inspection").textContent="Model inspection failed: "+error.message}
};
$("model-remove").onclick=async()=>{
 const path=$("model-library").value;if(!path){announceStatus("model-selection-status","Select a downloaded model first.");return}
 const confirmation=window.prompt("Type DELETE MODEL "+path+" to remove this inactive GGUF file.");
 if(confirmation!=="DELETE MODEL "+path)return;
 try{await window.LocalCastModelManager.removeModel(path,confirmation)}
 catch(error){announceStatus("model-selection-status","Model was not removed or could not be confirmed: "+error.message+" Refresh the model list before retrying.")}
};
$("model-set-active").onclick=setActiveModel;
$("preset").onchange=()=>{const presets={"Balanced companion":[65,45,55,20,90,35],"Quiet observer":[45,20,30,10,80,15]};const values=presets[$("preset").value];["trait_curiosity","trait_humour","trait_enthusiasm","trait_sarcasm","trait_friendliness","trait_eccentricity"].forEach((id,index)=>$(id).value=values[index])};
let savedOfflineMode=null,offlineModeSaving=false,offlineModeSaveError="";
function acceptOfflineModeState(){savedOfflineMode=$("offline-mode").checked;updateOfflineModeSaveState()}
function updateOfflineModeSaveState(message){
 const button=$("save-offline-mode"),dirty=savedOfflineMode!==null&&$("offline-mode").checked!==savedOfflineMode;
 const operationBusy=offlineModeSaving||runtimeControlBusy;
 $("offline-mode").disabled=operationBusy||savedOfflineMode===null;
 button.disabled=operationBusy||savedOfflineMode===null||!dirty;
 $("system-offline-test-mode")?.setAttribute("aria-busy",String(operationBusy));
 announceStatus("offline-mode-status",message||offlineModeSaveError||(offlineModeSaving?"Saving Offline Test Mode…":dirty?"Unsaved Offline Test Mode change.":"Offline Test Mode setting saved."));
 return dirty;
}
$("offline-mode").addEventListener("change",()=>{offlineModeSaveError="";updateOfflineModeSaveState()});
$("save-offline-mode").onclick=async()=>{
 if(offlineModeSaving)return;
 if(runtimeControlBusy){updateOfflineModeSaveState("Wait for the runtime operation to finish before changing Offline Test Mode.");return}
 if(savedOfflineMode===null){updateOfflineModeSaveState("Load the saved Offline Test Mode setting before saving.");return}
 const button=$("save-offline-mode"),submitted=$("offline-mode").checked;
 let saveRequestSubmitted=false;
 offlineModeSaveError="";offlineModeSaving=true;button.dataset.saving="true";updateOfflineModeSaveState();renderRuntimeControlState();
 try{
  const savePromise=api("/api/v1/offline-mode/save",{method:"POST",body:JSON.stringify({enabled:submitted,expected_enabled:savedOfflineMode})});
  saveRequestSubmitted=true;
  const result=await savePromise;
  const applyInfo=result?.apply_info;
  const applyEntry=applyInfo&&typeof applyInfo==="object"&&!Array.isArray(applyInfo)&&Object.keys(applyInfo).length===1?applyInfo.offline_mode:null;
  const applyInfoValid=!!applyEntry&&typeof applyEntry==="object"&&!Array.isArray(applyEntry)&&Object.keys(applyEntry).sort().join(",")==="description,mode"&&applyEntry.mode==="next_message"&&typeof applyEntry.description==="string"&&applyEntry.description.trim().length>0&&applyEntry.description===applyEntry.description.trim();
  const restartServices=result?.restart_dependency_services;
  const restartServicesValid=!!restartServices&&typeof restartServices==="object"&&!Array.isArray(restartServices)&&Object.keys(restartServices).length===0;
  if(!result||result.saved!==true||!result.settings||result.settings.offline_mode!==submitted||!applyInfoValid||!Array.isArray(result.restart_required)||result.restart_required.length!==0||!restartServicesValid)throw new Error("The server did not confirm the requested Offline Test Mode value and its exact apply/restart metadata.");
  savedOfflineMode=submitted;
  updateOfflineModeSaveState(submitted?"ENABLED · all outbound chat suppressed":"Disabled · normal live safeguards apply");
  $("notice").textContent=submitted?"Offline test mode enabled. Test events can now run without sending chat.":"Offline test mode disabled. Normal live safeguards apply.";
  void refreshRuntime();
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted){
   savedOfflineMode=null;
   offlineModeSaveError="Offline Test Mode save was not confirmed: "+error.message+" The server may have saved the submitted value. The editor is locked until the saved setting is reloaded; do not assume the previous mode is still active.";
   if(error.status===409){
    try{
     const current=await api("/api/v1/settings");
     if(!current?.settings||typeof current.settings.offline_mode!=="boolean")throw new Error("The settings response did not include a valid offline_mode value.");
     savedOfflineMode=current.settings.offline_mode;
     offlineModeSaveError="";
     updateOfflineModeSaveState("Conflict: saved mode is now "+(savedOfflineMode?"ENABLED":"Disabled")+". Your pending choice was kept; review it before saving again.");
    }catch(refreshError){
     offlineModeSaveError="Offline Test Mode save was rejected because another editor changed it. Your pending choice was kept, but the latest saved baseline could not be loaded ("+refreshError.message+"). Refresh before saving again.";
    }
   }else try{
    const current=await api("/api/v1/settings");
    if(!current?.settings||typeof current.settings.offline_mode!=="boolean")throw new Error("The settings response did not include a valid offline_mode value.");
    savedOfflineMode=current.settings.offline_mode;
    offlineModeSaveError="";
    updateOfflineModeSaveState(current.settings.offline_mode===submitted
     ?"Reconciled from saved settings: "+(submitted?"ENABLED · all outbound chat suppressed.":"Disabled · normal live safeguards apply.")
     :"Save outcome is uncertain; canonical settings show "+(savedOfflineMode?"Offline Test Mode ENABLED":"Offline Test Mode disabled")+". Your submitted choice was preserved for review.");
   }catch(refreshError){
    offlineModeSaveError+=" Refresh the saved settings before making another change ("+refreshError.message+").";
   }
  }else offlineModeSaveError="Offline Test Mode save was not submitted: "+error.message+" Your selection was retained; correct the issue before retrying.";
 }
 finally{offlineModeSaving=false;button.dataset.saving="false";updateOfflineModeSaveState();renderRuntimeControlState()}
};
let runtimeControlBusy=false;
let lastRuntimeRunning=null;
function renderRuntimeControlState(message){
 const operationBusy=runtimeControlBusy||offlineModeSaving;
 ["runtime-start","runtime-stop","clear-stream-context"].forEach(id=>{const control=$(id);if(!control)return;const runtimeStateUnavailable=lastRuntimeRunning===null;const stateDisablesControl=id==="runtime-start"?lastRuntimeRunning===true:id==="runtime-stop"?lastRuntimeRunning===false:false;control.disabled=operationBusy||runtimeStateUnavailable&&id!=="clear-stream-context"||stateDisablesControl});
 $("runtime-status")?.closest(".card")?.setAttribute("aria-busy",String(operationBusy));
 if(message)announceStatus("runtime-control-status",message);
}
async function runRuntimeControl(label,operation,{success,refresh=true}={}){
 if(runtimeControlBusy)return false;
 if(offlineModeSaving){renderRuntimeControlState("Wait for the Offline Test Mode save to finish before starting a runtime operation.");return false}
 runtimeControlBusy=true;renderRuntimeControlState(label+"…");
 updateOfflineModeSaveState();
 try{
  const result=await operation();
  if(refresh)await refreshRuntime();
  const successMessage=typeof success==="function"?success(result):success;
  renderRuntimeControlState(successMessage||label+" completed.");
  return result??true;
 }catch(error){
  const submitted=error?.requestSubmitted===true;
  const rejected=submitted&&Number.isInteger(error.status)&&error.status>=400&&error.status<500;
  renderRuntimeControlState(submitted&&!rejected
   ?label+" outcome is unconfirmed: "+error.message+" The backend may have completed the operation before acknowledgement failed. Refresh runtime status and inspect the operation's saved data/logs before retrying; do not assume it failed."
   :label+(rejected?" was rejected: ":" could not be started: ")+error.message);
  return false;
 }finally{runtimeControlBusy=false;renderRuntimeControlState();updateOfflineModeSaveState()}
}
$("runtime-start").onclick=()=>runRuntimeControl("Starting companion runtime",()=>api("/api/v1/runtime/start",{method:"POST"}),{success:"Companion runtime start request completed; check runtime health for its current state."});
$("runtime-stop").onclick=()=>runRuntimeControl("Stopping companion runtime",()=>api("/api/v1/runtime/stop",{method:"POST"}),{success:"Companion runtime stop request completed; check runtime health for its current state."});
$("clear-stream-context").onclick=async()=>{
 let confirmed=false;
 try{confirmed=await window.LocalCastUI.confirmAction("Clear the temporary stream context and permanently remove the saved channel conversation transcript and channel digest? Queued and in-flight replies using the old context will be invalidated. Owner-managed viewer profiles and facts, saved settings and the running/stopped state are not deleted or changed.");}
 catch(error){renderRuntimeControlState("Stream-context clearing was cancelled because confirmation could not be completed: "+error.message+" No clearing request was submitted; runtime and saved conversation data remain unchanged. Retry when confirmation is available.");return}
 if(!confirmed)return;
 return runRuntimeControl("Clearing temporary conversation and stream context",async()=>{
  const result=await api("/api/v1/runtime/stream-context/clear",{method:"POST",body:"{}"});
  if(!result||result.cleared!==true||result.ephemeral_context_cleared!==true||result.queued_replies_invalidated!==true||typeof result.persistent_channel_history_cleared!=="boolean")throw new Error("The server did not return a complete stream-context clearing result.");
  return result;
 },{success:result=>result.persistent_channel_history_cleared
  ?"Temporary context and queued replies were cleared; the saved channel transcript and digest were also removed. Viewer profiles and facts remain unchanged."
  :"Temporary context and queued replies were cleared, but the saved channel transcript or digest could not be fully removed. Check runtime logs before assuming persistent history is gone."});
};
const viewerFieldIds=["viewer-id","viewer-name","viewer-interests","viewer-jokes","viewer-preferences","viewer-relationship","viewer-moments"];
let savedViewerEditorState=JSON.stringify(viewerFieldIds.map(id=>$(id).value));
let savedViewerRecords={};
let viewerListLoadRequest=0;
let viewerSaveBusy=false;
let viewerDeleteBusy=false;
let viewerDiscardConfirming=false;
function currentViewerEditorState(){return JSON.stringify(viewerFieldIds.map(id=>$(id).value))}
function updateViewerEditorState(message){
 const baselineKnown=savedViewerEditorState!==null;
 const dirty=!baselineKnown||currentViewerEditorState()!==savedViewerEditorState;
 $("viewer-save").disabled=viewerSaveBusy||viewerDeleteBusy||viewerDiscardConfirming||!baselineKnown||!dirty;
 $("viewer-refresh").disabled=viewerSaveBusy||viewerDeleteBusy||viewerDiscardConfirming;
 $("viewer-delete").disabled=viewerSaveBusy||viewerDeleteBusy||viewerDiscardConfirming;
 $("viewer-record-select").disabled=viewerSaveBusy||viewerDeleteBusy||viewerDiscardConfirming;
 $("viewer-delete-id").disabled=viewerSaveBusy||viewerDeleteBusy||viewerDiscardConfirming;
 viewerFieldIds.forEach(id=>$(id).disabled=viewerSaveBusy||viewerDeleteBusy||viewerDiscardConfirming);
 $("viewer-edit-state").textContent=message||(viewerDiscardConfirming?"Waiting for confirmation to discard viewer-note edits…":viewerSaveBusy?"Saving viewer notes…":!baselineKnown?"Saved viewer notes must be refreshed before another save.":dirty?"Unsaved viewer-note changes. Loading another profile or refreshing asks before replacing them.":"Viewer-note editor is saved.");
 return dirty;
}
function acceptViewerEditorState(snapshot=currentViewerEditorState()){savedViewerEditorState=snapshot;updateViewerEditorState()}
function clearViewerEditor(){
 viewerFieldIds.forEach(id=>$(id).value="");
 acceptViewerEditorState();
}
function loadViewerRecord(userId){
 const record=savedViewerRecords[userId];
 if(!record)return false;
 $("viewer-id").value=userId;
 $("viewer-name").value=record.preferred_name||"";
 $("viewer-interests").value=Array.isArray(record.interests)?record.interests.join(", "):"";
 $("viewer-jokes").value=Array.isArray(record.community_jokes)?record.community_jokes.join(", "):"";
 $("viewer-preferences").value=Array.isArray(record.preferences)?record.preferences.join(", "):"";
 $("viewer-relationship").value=Array.isArray(record.relationship_context)?record.relationship_context.join(", "):"";
 $("viewer-moments").value=Array.isArray(record.shared_moments)?record.shared_moments.join(", "):"";
 acceptViewerEditorState();
 announceStatus("viewer-editor-status","Loaded saved notes for Twitch user "+userId+". Changes are local until saved.");
 return true;
}
viewerFieldIds.forEach(id=>$(id).addEventListener("input",updateViewerEditorState));
let viewerSelectionRequest=0;
$("viewer-record-select").addEventListener("change",async()=>{
 const selectionRequest=++viewerSelectionRequest;
 const id=$("viewer-record-select").value;if(!id)return;
 const editorSnapshot=currentViewerEditorState(),selectedViewerId=$("viewer-id").value;
 if(viewerDiscardConfirming)return;
 if(updateViewerEditorState()){
  viewerDiscardConfirming=true;updateViewerEditorState();
  let confirmed=false,confirmationError=null;
  try{confirmed=await window.LocalCastUI.confirmAction("Load another viewer profile and discard the unsaved edits?")}
  catch(error){confirmationError=error}
  finally{viewerDiscardConfirming=false;updateViewerEditorState()}
  if(confirmationError){
   if(selectionRequest===viewerSelectionRequest&&$("viewer-record-select").value===id)$("viewer-record-select").value=selectedViewerId;
   announceStatus("viewer-editor-status","Viewer profile switch cancelled because discard confirmation failed: "+confirmationError.message+" Your current entries were preserved; retry when confirmation is available.");
   return;
  }
  if(!confirmed){
   if(selectionRequest===viewerSelectionRequest&&$("viewer-record-select").value===id)$("viewer-record-select").value=selectedViewerId;
   return;
  }
 }
 if(selectionRequest!==viewerSelectionRequest)return;
 if(currentViewerEditorState()!==editorSnapshot||$("viewer-id").value!==selectedViewerId||$("viewer-record-select").value!==id){
  announceStatus("viewer-editor-status","Viewer profile switch cancelled because the editor or selected profile changed while discard confirmation was open. Your current entries were preserved.");
  updateViewerEditorState();
  return;
 }
 loadViewerRecord(id);
});
$("viewer-create-first").onclick=()=>{$("viewer-id").focus();$("viewer-id").scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"center"});};
async function refreshViewers({discard=false,preserveDraft=false,afterDelete=false}={}){
 if(viewerDiscardConfirming){announceStatus("viewer-list-status","Wait for the viewer discard confirmation to finish before refreshing.");return false}
 if(viewerDeleteBusy&&!afterDelete){announceStatus("viewer-list-status","Refresh paused while a viewer record is being deleted.");return false}
 if(viewerSaveBusy&&!preserveDraft){announceStatus("viewer-list-status","Refresh paused while viewer notes are being saved.");return false}
 const output=$("viewer-list"),previous=Boolean(output.textContent.trim());
 const editorSnapshot=currentViewerEditorState(),selectedViewerId=$("viewer-record-select").value;
 if(!preserveDraft&&updateViewerEditorState()&&!discard){
  viewerDiscardConfirming=true;updateViewerEditorState();
  let confirmed=false,confirmationError=null;
  try{confirmed=await window.LocalCastUI.confirmAction("Refresh the saved viewer list and discard unsaved edits in the viewer editor?")}
  catch(error){confirmationError=error}
  finally{viewerDiscardConfirming=false;updateViewerEditorState()}
  if(confirmationError){announceStatus("viewer-list-status","Viewer refresh cancelled because discard confirmation failed: "+confirmationError.message+" Your current editor entries were preserved; retry when confirmation is available.");return false}
  if(!confirmed)return false;
  if(currentViewerEditorState()!==editorSnapshot||$("viewer-record-select").value!==selectedViewerId){
   announceStatus("viewer-editor-status","Viewer refresh cancelled because the editor or selected profile changed while discard confirmation was open. Your current entries were preserved.");
   updateViewerEditorState();
   return false;
  }
 }
 const requestId=++viewerListLoadRequest;
 output.setAttribute("aria-busy","true");$("viewer-refresh").disabled=true;announceStatus("viewer-list-status","Loading viewer notes…");
 try{
  const result=await api("/api/v1/viewers");
  if(requestId!==viewerListLoadRequest)return false;
  if(!result||(!Array.isArray(result.viewers)&&(!result.viewers||typeof result.viewers!=="object")))throw new Error("The viewer-profile response has an invalid shape.");
  const viewers=result.viewers;
  savedViewerRecords=Array.isArray(viewers)?Object.fromEntries(viewers.filter(v=>v&&v.user_id!==undefined).map(v=>[String(v.user_id),v])):viewers;
  const ids=Object.keys(savedViewerRecords).sort(),editorChangedDuringLoad=currentViewerEditorState()!==editorSnapshot;
  const select=$("viewer-record-select"),selectionToPreserve=select.value||selectedViewerId;select.replaceChildren(new Option(ids.length?"Choose a saved viewer profile":"No saved viewer profiles yet — enter a Twitch user ID below", ""));
  ids.forEach(id=>select.add(new Option((savedViewerRecords[id].preferred_name||"Viewer")+" · "+id,id)));
  if(ids.includes(selectionToPreserve))select.value=selectionToPreserve;
  output.classList.toggle("empty-state",!ids.length);output.textContent=ids.length?JSON.stringify(viewers,null,2):"No saved viewer profiles yet. Create the first owner-managed profile using a stable numeric Twitch user ID; add only useful, non-sensitive notes the viewer would reasonably expect the companion to retain.";const createButton=$("viewer-create-first");if(createButton)createButton.hidden=ids.length>0;
  if(editorChangedDuringLoad)announceStatus("viewer-editor-status","Your viewer-note edits made during refresh were preserved. Review the refreshed saved list before loading another profile.");
  else if(!preserveDraft&&$("viewer-id").value&&savedViewerRecords[$("viewer-id").value])loadViewerRecord($("viewer-id").value);
  else if(discard)clearViewerEditor();
  const count=ids.length;announceStatus("viewer-list-status",count?"Loaded "+count+" viewer profile(s). Select a record to edit its owner-only notes."+(editorChangedDuringLoad?" Your newer editor draft was preserved.":""):"No saved viewer profiles yet. Enter a numeric Twitch user ID and save viewer notes to create a profile.");return true;
 }catch(e){if(requestId===viewerListLoadRequest)announceStatus("viewer-list-status","Viewer notes unavailable: "+e.message+(previous?" The previous viewer list remains displayed.":""));return false}
 finally{if(requestId===viewerListLoadRequest){output.setAttribute("aria-busy","false");$("viewer-refresh").disabled=viewerSaveBusy||viewerDeleteBusy}}
}

let viewerDigestLoadRequest=0;
let viewerDigestRefreshInFlight=false;
async function refreshViewerDigests({afterMutation=false}={}){
 if(viewerDigestRefreshInFlight){announceStatus("digest-status","The viewer-digest list is already refreshing. Wait for it to finish before requesting another refresh.");return false}
 if(viewerDigestMutationInFlight&&!afterMutation){announceStatus("digest-status","A viewer-digest change is being saved; refresh will be available when it finishes.");return false}
 viewerDigestRefreshInFlight=true;
 const requestId=++viewerDigestLoadRequest;
 const root=$("digest-list"),fragment=document.createDocumentFragment(),hadPrevious=Boolean(root.childElementCount),openViewers=new Set(Array.from(root.querySelectorAll("details[data-viewer-id][open]"),item=>item.dataset.viewerId));root.setAttribute("aria-busy","true");announceStatus("digest-status","Loading…");
 try{
  const result=await api("/api/v1/viewer-digests");if(requestId!==viewerDigestLoadRequest)return;const digests=result&&result.digests;if(!digests||typeof digests!=="object"||Array.isArray(digests)||Object.entries(digests).some(([userId,items])=>!/^[0-9]{1,32}$/.test(userId)||!Array.isArray(items)||items.length>12||items.some(item=>!item||!["user","assistant"].includes(item.role)||typeof item.content!=="string"||!item.content.trim()||item.content.length>180||typeof item.display!=="string"||item.display.length>100||typeof item.timestamp!=="number"||!Number.isFinite(item.timestamp)||item.timestamp<0||item.timestamp>8640000000000||typeof item.pinned!=="boolean")))throw new Error("The viewer-digest response has an invalid shape.");let count=0;
  const viewerIds=Object.keys(digests).sort();
  if(!viewerIds.length){const empty=document.createElement("p");empty.className="empty-state";empty.textContent="No long-term conversation digests yet. Digests are created automatically when a viewer’s saved conversation history grows beyond 100 turns; older turns are then condensed into a small set of excerpts. Until that threshold is reached, recent turns remain in the viewer timeline rather than this list. The configured viewer-history retention period can also expire both recent history and digests.";fragment.appendChild(empty)}
  viewerIds.forEach(userId=>{
   const card=document.createElement("details");card.className="card viewer-digest-card";card.dataset.viewerId=userId;card.open=openViewers.has(userId);
   const heading=document.createElement("summary");heading.textContent="Twitch user "+userId+" · "+digests[userId].length+" excerpt(s)";card.appendChild(heading);
   digests[userId].forEach((item,index)=>{
    count++;const entry=document.createElement("div");entry.style.cssText="border-top:1px solid #30394a;padding:10px 0";
    const meta=document.createElement("small");meta.textContent=(item.role==="assistant"?"Companion":"Viewer")+" · "+(item.timestamp!==null&&item.timestamp!==undefined?new Date(item.timestamp*1000).toLocaleString():"timestamp unavailable")+(item.pinned?" · PINNED":"");entry.appendChild(meta);
    const body=document.createElement("p");body.textContent=item.content;entry.appendChild(body);
    const actions=document.createElement("div");actions.className="row";
    const pin=document.createElement("button");pin.className="secondary";pin.textContent=item.pinned?"Unpin":"Pin";pin.title=(item.pinned?"Remove pin from":"Pin")+" this excerpt for Twitch user "+userId;pin.setAttribute("aria-label",(item.pinned?"Unpin":"Pin")+" conversation excerpt "+(index+1)+" for Twitch user "+userId);pin.onclick=()=>updateDigestItem(userId,index,item.pinned?"unpin":"pin",undefined,item);
    const edit=document.createElement("button");edit.className="secondary";edit.textContent="Edit excerpt";edit.title="Edit saved conversation excerpt "+(index+1)+" for Twitch user "+userId;edit.setAttribute("aria-label","Edit conversation excerpt "+(index+1)+" for Twitch user "+userId);edit.onclick=()=>{const revised=window.prompt("Edit this saved historical excerpt (1–180 characters):",item.content);if(revised===null)return;const normalized=revised.trim();if(!normalized){announceStatus("digest-status","A conversation excerpt cannot be empty. The saved excerpt was not changed.");return}if(normalized.length>180){announceStatus("digest-status","Conversation excerpts are limited to 180 characters. Shorten the text before saving; the saved excerpt was not changed.");return}if(normalized!==item.content)updateDigestItem(userId,index,"edit",normalized,item)};
    const remove=document.createElement("button");remove.className="secondary";remove.textContent="Remove excerpt";remove.title="Permanently remove saved conversation excerpt "+(index+1)+" for Twitch user "+userId;remove.setAttribute("aria-label","Remove conversation excerpt "+(index+1)+" for Twitch user "+userId);remove.onclick=async()=>{let confirmed=false;try{confirmed=await window.LocalCastUI.confirmAction("Remove this historical excerpt for user "+userId+"?")}catch(error){announceStatus("digest-status","Excerpt removal cancelled because confirmation failed: "+error.message+" No deletion request was submitted; the saved excerpt was preserved. Retry when confirmation is available.");return}if(confirmed)updateDigestItem(userId,index,"delete",undefined,item)};
    actions.append(pin,edit,remove);entry.appendChild(actions);card.appendChild(entry);
   });fragment.appendChild(card);
  });
  root.replaceChildren(fragment);
  announceStatus("digest-status",count+" excerpt(s) across "+Object.keys(digests).length+" viewer(s).");return true;
 }catch(e){if(requestId===viewerDigestLoadRequest)announceStatus("digest-status",e.message+(hadPrevious?" The previous digest list remains displayed.":""));return false}finally{viewerDigestRefreshInFlight=false;root.setAttribute("aria-busy","false")}
}
let viewerDigestMutationInFlight=false;
async function updateDigestItem(userId,index,action,content,expectedItem){
 if(viewerDigestRefreshInFlight){announceStatus("digest-status","The viewer-digest list is refreshing. Wait for it to finish before changing an excerpt.");return}
 if(viewerDigestMutationInFlight){announceStatus("digest-status","A viewer-digest change is already being saved. Wait for it to finish before making another change.");return}
 viewerDigestMutationInFlight=true;
 const root=$("digest-list"),refresh=$("digest-refresh"),refreshWasDisabled=refresh.disabled;
 const previousButtons=Array.from(root.querySelectorAll("button"),button=>({button,disabled:button.disabled}));
 root.setAttribute("aria-busy","true");
 previousButtons.forEach(item=>{item.button.disabled=true});
 refresh.disabled=true;
 let mutationRequestSubmitted=false;
 try{
  if(!expectedItem){announceStatus("digest-status","The selected excerpt has no saved baseline. Refresh the viewer digest before changing it.");return}
  const card=Array.from(root.querySelectorAll("details[data-viewer-id]")).find(item=>item.dataset.viewerId===userId);
  const expectedCount=card?card.children.length-1:-1;
  if(expectedCount<1||index>=expectedCount){announceStatus("digest-status","The selected excerpt is no longer represented in the loaded digest list. Refresh before changing it.");return}
  const payload={user_id:userId,index,action,expected_item:{role:expectedItem.role,display:expectedItem.display,content:expectedItem.content,timestamp:expectedItem.timestamp,pinned:expectedItem.pinned}};if(content!==undefined)payload.content=content;
  
  const mutationRequest=api("/api/v1/viewer-digests/item",{method:"POST",body:JSON.stringify(payload)});
  mutationRequestSubmitted=true;
  const result=await mutationRequest;
  const validItems=items=>Array.isArray(items)&&items.length<=12&&items.every(item=>item&&typeof item==="object"&&!Array.isArray(item)&&Object.keys(item).length===5&&["role","display","content","timestamp","pinned"].every(key=>Object.prototype.hasOwnProperty.call(item,key))&&["user","assistant"].includes(item.role)&&typeof item.display==="string"&&item.display.length<=100&&typeof item.content==="string"&&!!item.content.trim()&&item.content.length<=180&&typeof item.timestamp==="number"&&Number.isFinite(item.timestamp)&&item.timestamp>=0&&item.timestamp<=8640000000000&&typeof item.pinned==="boolean");
  if(!result||!validItems(result.items))throw new Error("The server did not return a valid canonical viewer-digest item list.");
  const returned=result.items;
  if(action==="delete"){
   if(returned.length!==expectedCount-1)throw new Error("The server response did not confirm removal of exactly one digest excerpt.");
  }else{
   if(returned.length!==expectedCount||!returned[index])throw new Error("The server response did not preserve the expected digest excerpt count.");
   const actual=returned[index],expectedPinned=action==="pin"?true:action==="unpin"?false:expectedItem.pinned,expectedContent=action==="edit"?content.trim():expectedItem.content;
   if(actual.role!==expectedItem.role||actual.display!==expectedItem.display||actual.content!==expectedContent||actual.timestamp!==expectedItem.timestamp||actual.pinned!==expectedPinned)throw new Error("The server response did not confirm the requested digest excerpt change.");
  }
  if(await refreshViewerDigests({afterMutation:true}))announceStatus("digest-status","Viewer-digest change was confirmed and the refreshed digest list is current.");
  else announceStatus("digest-status","Viewer-digest change was confirmed by the server, but the digest list could not be refreshed. Refresh the list before making another change.");
 }catch(e){
  mutationRequestSubmitted=mutationRequestSubmitted||e.requestSubmitted===true;
  if(e.status===409){
   const refreshed=await refreshViewerDigests({afterMutation:true});
   announceStatus("digest-status","This excerpt changed after it was loaded. The stale action was rejected; "+(refreshed?"the latest digest is displayed. Review the excerpt before trying again.":"the digest could not be refreshed. Refresh before making another change."));
  }else if(!mutationRequestSubmitted)announceStatus("digest-status","Viewer-digest change was not submitted: "+e.message);
  else{
   const refreshed=await refreshViewerDigests({afterMutation:true});
   announceStatus("digest-status","Viewer-digest change outcome is uncertain: "+e.message+(refreshed?" The digest list was refreshed; inspect the affected viewer’s excerpt before retrying.":" The digest list could not be refreshed; do not assume the change did or did not complete."));
  }
 }
 finally{
  viewerDigestMutationInFlight=false;
  root.removeAttribute("aria-busy");
  previousButtons.forEach(item=>{if(item.button.isConnected)item.button.disabled=item.disabled});
  refresh.disabled=refreshWasDisabled;
 }
}
$("digest-refresh").onclick=refreshViewerDigests;
let viewerTimelineLoadRequest=0,viewerTimelineLoadInFlight=false;
async function loadViewerTimeline(){
 if(viewerTimelineLoadInFlight){announceStatus("timeline-status","The conversation timeline is already loading. Wait for it to finish before requesting another load.");return}
 const requestId=++viewerTimelineLoadRequest;viewerTimelineLoadInFlight=true;
 const userId=$("timeline-user-id").value.trim();const query=$("timeline-query").value.trim();
 const root=$("timeline-list"),fragment=document.createDocumentFragment(),hadPrevious=Boolean(root.childElementCount);root.setAttribute("aria-busy","true");announceStatus("timeline-status","Loading retained conversation turns and context preview…");
 if(!/^[0-9]{1,32}$/.test(userId)){viewerTimelineLoadInFlight=false;announceStatus("timeline-status","Enter a numeric Twitch user ID.");root.setAttribute("aria-busy","false");return}
 try{
  const params=new URLSearchParams({user_id:userId});if(query)params.set("q",query);
  const data=await api("/api/v1/viewer-history?"+params.toString());if(requestId!==viewerTimelineLoadRequest)return;
  if($("timeline-user-id").value.trim()!==userId||$("timeline-query").value.trim()!==query){announceStatus("timeline-status","The viewer or search text changed while this timeline was loading. The previous results remain displayed; load again to inspect the current fields.");return}
  if(!data||!Array.isArray(data.messages)||data.messages.length>100||data.messages.some(item=>!item||!["user","assistant"].includes(item.role)||typeof item.content!=="string"||item.content.length>1000||!Number.isFinite(item.timestamp)||item.timestamp<0||item.timestamp>8640000000000||(item.display!==undefined&&(typeof item.display!=="string"||item.display.length>100)))||(data.context_preview!==undefined&&(typeof data.context_preview!=="string"||data.context_preview.length>3000)))throw new Error("The conversation timeline response has an invalid shape.");
  const visibleMessages=data.messages.filter(item=>!query||item.content.toLocaleLowerCase().includes(query.toLocaleLowerCase()));
  visibleMessages.forEach(item=>{
   const row=document.createElement("article");row.style.cssText="border-top:1px solid #30394a;padding:10px 0";
   const meta=document.createElement("small");meta.textContent=(item.display|| (item.role==="assistant"?"Companion":"Viewer"))+" · "+new Date(item.timestamp*1000).toLocaleString();row.appendChild(meta);
   const body=document.createElement("p");body.textContent=item.content;row.appendChild(body);fragment.appendChild(row);
  });
  if(!data.messages.length){const empty=document.createElement("p");empty.className="empty-state";empty.textContent="No retained recent conversation turns for this viewer.";fragment.appendChild(empty)}
  else if(!visibleMessages.length){const empty=document.createElement("p");empty.className="empty-state";empty.textContent="No timeline turns match that search text.";fragment.appendChild(empty)}
  root.replaceChildren(fragment);$("timeline-preview").textContent=data.context_preview||"No matching older context was selected for this query.";
  announceStatus("timeline-status","Loaded "+visibleMessages.length+" matching turn(s) from "+data.messages.length+" retained turn(s).");
 }catch(e){if(requestId===viewerTimelineLoadRequest)announceStatus("timeline-status","Timeline unavailable: "+e.message+(hadPrevious?" The previous timeline remains displayed.":""))}finally{if(requestId===viewerTimelineLoadRequest){viewerTimelineLoadInFlight=false;root.setAttribute("aria-busy","false")}}
}
$("timeline-load").onclick=loadViewerTimeline;
let viewerFactsLoadRequest=0,viewerFactsLoadInFlight=false;
async function loadViewerFacts(){
 if(viewerFactsLoadInFlight){announceStatus("facts-status","Viewer fact provenance is already loading. Wait for it to finish before requesting another load.");return}
 const requestId=++viewerFactsLoadRequest;viewerFactsLoadInFlight=true;
 const userId=$("facts-user-id").value.trim();const query=$("facts-query").value.trim();
 const root=$("facts-list"),fragment=document.createDocumentFragment(),hadPrevious=Boolean(root.childElementCount);root.setAttribute("aria-busy","true");announceStatus("facts-status","Loading…");
 if(!/^[0-9]{1,32}$/.test(userId)){viewerFactsLoadInFlight=false;announceStatus("facts-status","Enter a numeric Twitch user ID.");root.setAttribute("aria-busy","false");return}
 try{
  const params=new URLSearchParams({user_id:userId});if(query)params.set("q",query);
  const data=await api("/api/v1/viewer-facts?"+params.toString());if(requestId!==viewerFactsLoadRequest)return;
  if($("facts-user-id").value.trim()!==userId||$("facts-query").value.trim()!==query){announceStatus("facts-status","The viewer or search text changed while fact provenance was loading. The previous results remain displayed; load again to inspect the current fields.");return}
  const profileKeys=["preferred_name","interests","preferences","community_jokes","relationship_context","shared_moments"],factKeys=["field","value","origin","source_message","observed_at","confidence","status"];
  const validProfile=profile=>profile&&typeof profile==="object"&&!Array.isArray(profile)&&Object.keys(profile).every(key=>profileKeys.includes(key))&&(!Object.prototype.hasOwnProperty.call(profile,"preferred_name")||(typeof profile.preferred_name==="string"&&profile.preferred_name.length<=40))&&["interests","preferences","community_jokes"].every(key=>!Object.prototype.hasOwnProperty.call(profile,key)||(Array.isArray(profile[key])&&profile[key].length<=20&&profile[key].every(value=>typeof value==="string"&&!!value.trim()&&value.length<=120)))&&["relationship_context","shared_moments"].every(key=>!Object.prototype.hasOwnProperty.call(profile,key)||(Array.isArray(profile[key])&&profile[key].length<=12&&profile[key].every(value=>typeof value==="string"&&!!value.trim()&&value.length<=160)));
  if(!data||data.user_id!==userId||!Array.isArray(data.facts)||data.facts.length>200||!validProfile(data.profile)||data.facts.some(fact=>!fact||typeof fact!=="object"||Array.isArray(fact)||Object.keys(fact).length!==factKeys.length||!factKeys.every(key=>Object.prototype.hasOwnProperty.call(fact,key))||!["preferred_name","interests","preferences","community_jokes"].includes(fact.field)||!["viewer_explicit","owner"].includes(fact.origin)||typeof fact.value!=="string"||!fact.value.trim()||fact.value.length>120||!["active","superseded","retracted"].includes(fact.status)||typeof fact.confidence!=="number"||!Number.isFinite(fact.confidence)||fact.confidence<0||fact.confidence>1||typeof fact.observed_at!=="number"||!Number.isFinite(fact.observed_at)||fact.observed_at<0||fact.observed_at>8640000000000||typeof fact.source_message!=="string"||fact.source_message.length>2000))throw new Error("The viewer-facts response has an invalid shape.");
  const profile=document.createElement("section");profile.className="card";
  const heading=document.createElement("h3");heading.textContent="Current profile values";profile.appendChild(heading);
  const profileBody=document.createElement("pre");profileBody.textContent=JSON.stringify(data.profile,null,2);profile.appendChild(profileBody);fragment.appendChild(profile);
  const facts=document.createElement("section");facts.className="card";
  const factsHeading=document.createElement("h3");factsHeading.textContent="Fact provenance ("+data.facts.length+")";facts.appendChild(factsHeading);
  data.facts.forEach(fact=>{
   const entry=document.createElement("article");entry.style.cssText="border-top:1px solid #30394a;padding:10px 0";
   const meta=document.createElement("small");meta.textContent=fact.field+" · "+fact.origin+" · confidence "+Number(fact.confidence).toFixed(2)+" · "+fact.status+" · "+(fact.observed_at!==null&&fact.observed_at!==undefined?new Date(fact.observed_at*1000).toLocaleString():"date unavailable");entry.appendChild(meta);
   const value=document.createElement("p");value.textContent=fact.value;entry.appendChild(value);
   if(fact.source_message){const source=document.createElement("details");const summary=document.createElement("summary");summary.textContent="View safe source message";source.appendChild(summary);const sourceText=document.createElement("p");sourceText.textContent=fact.source_message;source.appendChild(sourceText);entry.appendChild(source)}
   facts.appendChild(entry);
  });
  if(!data.facts.length){const empty=document.createElement("p");empty.className="empty-state";empty.textContent="No provenance records match. Legacy facts may predate provenance tracking.";facts.appendChild(empty)}
  fragment.appendChild(facts);root.replaceChildren(fragment);announceStatus("facts-status","Inspected viewer "+userId+".");
 }catch(e){if(requestId===viewerFactsLoadRequest)announceStatus("facts-status",e.message+(hadPrevious?" The previous facts remain displayed.":""))}finally{if(requestId===viewerFactsLoadRequest){viewerFactsLoadInFlight=false;root.setAttribute("aria-busy","false")}}
}
$("facts-load").onclick=loadViewerFacts;

const continuityCardsRoot=$("character-continuity-cards");
let savedContinuityState=null,continuitySaveBusy=false,continuityRefreshBusy=false,continuityResetBusy=false,continuityConfirming=false;
function normalizeContinuityCards(value){
 if(!Array.isArray(value)||value.length>20)throw new Error("Saved curiosity cards must be a list of at most 20 cards.");
 const ids=new Set();
 return value.map(card=>{
  if(!card||typeof card!=="object"||Array.isArray(card)||Object.keys(card).sort().join(",")!=="active,id,keywords,notes,topic")throw new Error("A curiosity card has an invalid shape.");
  if(typeof card.id!=="string"||!/^[a-z0-9_-]{1,32}$/.test(card.id)||ids.has(card.id))throw new Error("Curiosity-card IDs must be unique short slugs.");
  ids.add(card.id);
  if(typeof card.topic!=="string"||!card.topic.trim()||card.topic.trim().length>80)throw new Error("Each card needs a topic of 1–80 characters.");
  if(typeof card.notes!=="string"||!card.notes.trim()||card.notes.trim().length>300)throw new Error("Each card needs notes of 1–300 characters.");
  if(!Array.isArray(card.keywords)||card.keywords.length<1||card.keywords.length>15||card.keywords.some(k=>typeof k!=="string"||!k.trim()||k.trim().length>40))throw new Error("Each card needs 1–15 keywords of at most 40 characters.");
  if(typeof card.active!=="boolean")throw new Error("Each card's active state must be boolean.");
  return {id:card.id,topic:card.topic.trim(),notes:card.notes.trim(),keywords:[...new Set(card.keywords.map(k=>k.trim().toLowerCase()))],active:card.active};
 });
}
function currentContinuityState(){
 return JSON.stringify([...continuityCardsRoot.querySelectorAll("[data-continuity-card]")].map(card=>{
  const field=name=>card.querySelector('[data-field="'+name+'"]');
  return {id:card.dataset.cardId,topic:field("topic").value.trim(),notes:field("notes").value.trim(),keywords:field("keywords").value.split(",").map(k=>k.trim()).filter(Boolean),active:field("active").checked};
 }));
}
function renderContinuityCards(cards){
 continuityCardsRoot.replaceChildren();
 if(!cards.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No curiosity cards saved. Add a card to give the companion a durable topic to reconnect with.";continuityCardsRoot.append(empty);return}
 for(const card of cards){
  const fieldset=document.createElement("fieldset");fieldset.className="continuity-card-editor";fieldset.dataset.continuityCard="true";fieldset.dataset.cardId=card.id;
  const legend=document.createElement("legend");legend.textContent=card.topic||"New curiosity card";fieldset.append(legend);
  const addField=(labelText,name,tag,value,maxLength,helpText)=>{
   const label=document.createElement("label");label.textContent=labelText;
   const control=document.createElement(tag);control.dataset.field=name;
   if(tag==="textarea"){control.rows=3;control.maxLength=maxLength}else{control.type="text";control.maxLength=maxLength}
   control.value=value;label.append(control);fieldset.append(label);
   if(helpText){const help=document.createElement("small");help.className="muted";help.textContent=helpText;fieldset.append(help)}
   return control;
  };
  const topic=addField("Topic","topic","input",card.topic,80,"A short subject the companion can recognise.");
  addField("Notes","notes","textarea",card.notes,300,"What should the companion remember about this interest?");
  addField("Keywords (comma-separated)","keywords","input",card.keywords.join(", "),600,"Use 1–15 short words or phrases that may appear in chat.");
  const activeLabel=document.createElement("label");const active=document.createElement("input");active.type="checkbox";active.dataset.field="active";active.checked=card.active;activeLabel.append(active,document.createTextNode(" Active — allow this card to match chat"));fieldset.append(activeLabel);
  const remove=document.createElement("button");remove.type="button";remove.className="secondary";remove.dataset.removeContinuityCard="true";remove.textContent="Remove card";remove.setAttribute("aria-label","Remove curiosity card: "+card.topic);fieldset.append(remove);
  topic.addEventListener("input",()=>{legend.textContent=topic.value.trim()||"New curiosity card"});
  continuityCardsRoot.append(fieldset);
 }
}
function makeContinuityCard(){
 const bytes=new Uint8Array(8);crypto.getRandomValues(bytes);
 return {id:"card-"+Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join(""),topic:"",notes:"",keywords:[""],active:true};
}
function updateContinuityEditState(message){
 const dirty=savedContinuityState!==null&&currentContinuityState()!==savedContinuityState,locked=continuitySaveBusy||continuityRefreshBusy||continuityResetBusy||continuityConfirming;
 continuityCardsRoot.querySelectorAll("input,textarea,button").forEach(control=>control.disabled=locked);
 $("continuity-add").disabled=locked||continuityCardsRoot.querySelectorAll("[data-continuity-card]").length>=20;
 $("continuity-save").disabled=locked||!dirty;
 $("continuity-refresh").disabled=locked;$("continuity-reset").disabled=locked;
 $("continuity-edit-state").textContent=message||(continuityConfirming?"Waiting for confirmation before replacing or resetting saved curiosity cards…":continuitySaveBusy?"Saving the submitted curiosity-card snapshot…":continuityRefreshBusy?"Loading the saved curiosity-card snapshot…":continuityResetBusy?"Resetting saved curiosity cards…":dirty?"Unsaved changes — save or discard before reloading/resetting.":"All changes saved.");
 return dirty;
}
function acceptContinuityState(){savedContinuityState=currentContinuityState();updateContinuityEditState()}
continuityCardsRoot.addEventListener("input",updateContinuityEditState);
continuityCardsRoot.addEventListener("change",updateContinuityEditState);
continuityCardsRoot.addEventListener("click",event=>{
 const button=event.target.closest("[data-remove-continuity-card]");if(!button||continuitySaveBusy||continuityRefreshBusy||continuityResetBusy||continuityConfirming)return;
 button.closest("[data-continuity-card]").remove();
 if(!continuityCardsRoot.querySelector("[data-continuity-card]"))renderContinuityCards([]);
 updateContinuityEditState();
});
$("continuity-add").onclick=()=>{
 if(continuitySaveBusy||continuityRefreshBusy||continuityResetBusy||continuityConfirming)return;
 const existing=[...continuityCardsRoot.querySelectorAll("[data-continuity-card]")];
 if(existing.length>=20){announceStatus("continuity-status","A maximum of 20 curiosity cards can be saved.");return}
 const cards=existing.map(card=>{const field=name=>card.querySelector('[data-field="'+name+'"]');return {id:card.dataset.cardId,topic:field("topic").value,notes:field("notes").value,keywords:field("keywords").value.split(",").map(k=>k.trim()).filter(Boolean),active:field("active").checked}});
 cards.push(makeContinuityCard());renderContinuityCards(cards);updateContinuityEditState();
 const first=continuityCardsRoot.querySelector('[data-continuity-card] [data-field="topic"]');if(first)first.focus();
};
function normalizeContinuityCardsFromEditor(){
 const raw=[...continuityCardsRoot.querySelectorAll("[data-continuity-card]")].map(card=>{
  const field=name=>card.querySelector('[data-field="'+name+'"]');
  return {id:card.dataset.cardId,topic:field("topic").value,notes:field("notes").value,keywords:field("keywords").value.split(",").map(k=>k.trim()).filter(Boolean),active:field("active").checked};
 });
 return normalizeContinuityCards(raw);
}
async function refreshCharacterContinuity({discard=false}={}){
 if(continuitySaveBusy||continuityRefreshBusy||continuityResetBusy||continuityConfirming){updateContinuityEditState("Wait for the current curiosity-card operation to finish before refreshing.");return false}
 const requestedEditorSnapshot=currentContinuityState();
 if(updateContinuityEditState()&&!discard){
  continuityConfirming=true;updateContinuityEditState();let confirmed=false,confirmationError=null;
  try{confirmed=await window.LocalCastUI.confirmAction("Reload saved curiosity cards and discard the unsaved edits in this editor?")}
  catch(error){confirmationError=error}finally{continuityConfirming=false;updateContinuityEditState()}
  if(confirmationError){updateContinuityEditState("Curiosity-card refresh confirmation failed: "+confirmationError.message+" Your current edits were preserved; retry refresh when ready.");return false}
  if(!confirmed)return false;
 }
 if(currentContinuityState()!==requestedEditorSnapshot){updateContinuityEditState("The editor changed while refresh confirmation was open. Your newer edits were preserved; refresh was cancelled.");return false}
 continuityRefreshBusy=true;updateContinuityEditState();
 try{
  const result=await api("/api/v1/character/continuity"),continuity=result&&result.continuity;
  const cards=normalizeContinuityCards(continuity&&continuity.interests);
  const savedText=JSON.stringify(cards);savedContinuityState=savedText;
  if(currentContinuityState()!==requestedEditorSnapshot){updateContinuityEditState("Saved curiosity cards were refreshed. Edits made while loading were preserved and remain unsaved.");return true}
  renderContinuityCards(cards);acceptContinuityState();announceStatus("continuity-status","Loaded "+cards.length+" owner-curated curiosity card(s).");return true;
 }catch(error){announceStatus("continuity-status","Could not refresh curiosity cards: "+error.message+" The previous editor contents remain displayed.");return false}
 finally{continuityRefreshBusy=false;updateContinuityEditState()}
}
$("continuity-refresh").onclick=()=>refreshCharacterContinuity();
async function readBackCharacterContinuity(){
 const result=await api("/api/v1/character/continuity");
 return JSON.stringify(normalizeContinuityCards(result&&result.continuity&&result.continuity.interests));
}
$("continuity-save").onclick=async()=>{
 if(continuitySaveBusy||continuityRefreshBusy||continuityResetBusy||continuityConfirming)return;
 let submittedCards,submittedText;
 try{submittedCards=normalizeContinuityCardsFromEditor();submittedText=JSON.stringify(submittedCards)}
 catch(error){announceStatus("continuity-status","Cannot save curiosity cards: "+error.message);return}
 if(savedContinuityState===null){announceStatus("continuity-status","Refresh saved curiosity cards before saving because the saved baseline is unavailable.");return}
 const submittedEditorSnapshot=currentContinuityState();
 continuitySaveBusy=true;$("continuity-save").dataset.saving="true";updateContinuityEditState();let saveRequestSubmitted=false;
 try{
  const expected_interests=JSON.parse(savedContinuityState);
  const saveRequest=api("/api/v1/character/continuity",{method:"POST",body:JSON.stringify({interests:submittedCards,expected_interests})});
  saveRequestSubmitted=true;const result=await saveRequest;
  if(!result||result.saved!==true)throw new Error("The server did not confirm the submitted curiosity-card snapshot.");
  const canonical=normalizeContinuityCards(result.continuity&&result.continuity.interests),canonicalText=JSON.stringify(canonical);
  if(canonicalText!==submittedText)throw new Error("The server returned a different curiosity-card snapshot.");
  savedContinuityState=canonicalText;
  if(currentContinuityState()===submittedEditorSnapshot){renderContinuityCards(canonical);acceptContinuityState();announceStatus("continuity-status","Saved "+canonical.length+" validated curiosity card(s).")}
  else{updateContinuityEditState();announceStatus("continuity-status","Saved the submitted "+canonical.length+" curiosity card(s). Newer edits made during the save were preserved and remain unsaved.")}
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted){
   try{const canonical=await readBackCharacterContinuity();savedContinuityState=canonical;updateContinuityEditState();announceStatus("continuity-status",error.status===409?"Saved curiosity cards changed in another editor. The latest saved baseline was reloaded; your draft was preserved for review.":"Curiosity-card save response was unconfirmed: "+error.message+" Saved cards were reloaded. "+(canonical===submittedText?"Read-back confirms the submitted cards are saved.":"The saved cards differ from the submitted snapshot; your editor contents were preserved for review."))}
   catch(readError){savedContinuityState=null;updateContinuityEditState("Save outcome unknown — reload saved curiosity cards before editing or retrying.");announceStatus("continuity-status","Curiosity-card save outcome is unknown: "+error.message+" Read-back failed: "+readError.message+" Your editor contents were retained; reload saved cards before retrying.")}
  }else{updateContinuityEditState();announceStatus("continuity-status","Curiosity-card save was not submitted: "+error.message+" The editor contents were retained.")}
 }finally{$("continuity-save").dataset.saving="false";continuitySaveBusy=false;updateContinuityEditState()}
};
$("continuity-reset").onclick=async()=>{
 if(continuitySaveBusy||continuityRefreshBusy||continuityResetBusy||continuityConfirming)return;
 const requestedEditorSnapshot=currentContinuityState();continuityConfirming=true;updateContinuityEditState();let confirmed=false,confirmationError=null;
 try{
  if(updateContinuityEditState()&&!await window.LocalCastUI.confirmAction("Reset saved curiosity cards and discard the unsaved edits in this editor?"))return;
  confirmed=await window.LocalCastUI.confirmAction("Remove all persistent curiosity cards?");
 }catch(error){confirmationError=error}finally{continuityConfirming=false;updateContinuityEditState()}
 if(confirmationError){announceStatus("continuity-status","Curiosity-card reset confirmation failed: "+confirmationError.message+" No reset request was submitted; your saved cards and current editor contents were preserved. Retry when ready.");return}
 if(!confirmed)return;
 if(currentContinuityState()!==requestedEditorSnapshot){updateContinuityEditState("The editor changed while reset confirmation was open. Your newer edits were preserved; reset was cancelled.");return}
 if(savedContinuityState===null){announceStatus("continuity-status","Refresh saved curiosity cards before resetting because the saved baseline is unavailable.");return}
 continuityResetBusy=true;updateContinuityEditState();let resetRequestSubmitted=false;
 try{
  const expected_interests=JSON.parse(savedContinuityState);
  const resetPromise=api("/api/v1/character/continuity/reset",{method:"POST",body:JSON.stringify({expected_interests})});
  resetRequestSubmitted=true;const result=await resetPromise;
  const canonical=normalizeContinuityCards(result&&result.continuity&&result.continuity.interests);
  if(!result||result.reset!==true||canonical.length!==0)throw new Error("The server did not confirm an empty curiosity-card reset.");
  renderContinuityCards([]);acceptContinuityState();announceStatus("continuity-status","Curiosity cards reset.");
 }catch(error){
  resetRequestSubmitted=resetRequestSubmitted||error.requestSubmitted===true;
  if(resetRequestSubmitted){
   try{const canonical=await readBackCharacterContinuity();savedContinuityState=canonical;
    if(canonical==="[]"){if(currentContinuityState()===canonical){renderContinuityCards([]);acceptContinuityState();announceStatus("continuity-status","Reset response was unconfirmed, but saved-card read-back confirms all curiosity cards are cleared.")}else{updateContinuityEditState();announceStatus("continuity-status","Saved-card read-back confirms all curiosity cards are cleared. Your editor contents were preserved and remain unsaved.")}}
    else{updateContinuityEditState();announceStatus("continuity-status",error.status===409?"Saved curiosity cards changed in another editor. The latest baseline was reloaded; no reset was applied. Review the current cards before retrying.":"Reset response was unconfirmed: "+error.message+" Saved-card read-back shows "+JSON.parse(canonical).length+" card(s) remain. The editor contents were preserved; inspect before retrying.")}
   }catch(readError){savedContinuityState=null;updateContinuityEditState("Reset outcome unknown — reload saved curiosity cards before retrying.");announceStatus("continuity-status","Curiosity-card reset outcome is unknown: "+error.message+" Read-back failed: "+readError.message+" Reload saved cards before retrying.")}
  }else{updateContinuityEditState();announceStatus("continuity-status","Curiosity-card reset was not submitted: "+error.message)}
 }finally{continuityResetBusy=false;updateContinuityEditState()}
};

$("viewer-refresh").onclick=refreshViewers;
function viewerRecordEditorSnapshot(id,record){
 if(!record||typeof record!=="object"||Array.isArray(record))throw new Error("The saved viewer record is invalid.");
 const list=key=>{if(!Array.isArray(record[key]??[] )||(record[key]??[]).some(value=>typeof value!=="string"))throw new Error("The saved viewer record contains an invalid "+key+" field.");return (record[key]??[]).join(", ")};
 if(typeof (record.preferred_name??"")!=="string")throw new Error("The saved viewer record contains an invalid preferred name.");
 return JSON.stringify([id,record.preferred_name??"",list("interests"),list("community_jokes"),list("preferences"),list("relationship_context"),list("shared_moments")]);
}
function viewerRecordConflictBaseline(record){
 const source=record&&typeof record==="object"&&!Array.isArray(record)?record:{};
 const baseline={preferred_name:source.preferred_name??"",interests:source.interests??[],community_jokes:source.community_jokes??[],preferences:source.preferences??[],relationship_context:source.relationship_context??[],shared_moments:source.shared_moments??[]};
 if(typeof baseline.preferred_name!=="string"||Object.entries(baseline).some(([key,value])=>key!=="preferred_name"&&(!Array.isArray(value)||value.some(item=>typeof item!=="string"))))throw new Error("The saved viewer baseline is invalid; refresh the viewer list before saving.");
 return baseline;
}
async function readBackViewerRecord(userId){
 const result=await api("/api/v1/viewers"),viewers=result&&result.viewers;
 if(!viewers||typeof viewers!=="object"||Array.isArray(viewers)||!Object.prototype.hasOwnProperty.call(viewers,userId))throw new Error("The saved viewer record was not present in the canonical viewer list.");
 const record=viewers[userId];
 const snapshot=viewerRecordEditorSnapshot(userId,record);
 return {record,snapshot};
}
$("viewer-save").onclick=async()=>{
 if(viewerSaveBusy||viewerDeleteBusy)return;
 const id=$("viewer-id").value.trim();
 if(!/^[0-9]{1,32}$/.test(id)){announceStatus("viewer-editor-status","Enter a numeric Twitch user ID (1–32 digits).");return}
 const split=fieldId=>$(fieldId).value.split(",").map(x=>x.trim()).filter(Boolean);
 const submittedValues=viewerFieldIds.map(fieldId=>$(fieldId).value);
 const submittedState=JSON.stringify(submittedValues);
 const record={preferred_name:$("viewer-name").value.trim(),interests:split("viewer-interests"),community_jokes:split("viewer-jokes"),preferences:split("viewer-preferences"),relationship_context:split("viewer-relationship"),shared_moments:split("viewer-moments")};
 const submittedCanonicalSnapshot=viewerRecordEditorSnapshot(id,record);
 let saveRequestSubmitted=false;
 viewerSaveBusy=true;$("viewer-save").dataset.saving="true";updateViewerEditorState("Saving the submitted viewer-note snapshot… New edits will remain unsaved.");
 try{
  const expected_record=viewerRecordConflictBaseline(savedViewerRecords[id]);
  const saveRequest=api("/api/v1/viewers",{method:"POST",body:JSON.stringify({user_id:id,record,expected_record})});
  saveRequestSubmitted=true;
  const result=await saveRequest;
  if(!result||result.saved!==true||!result.viewers||!Object.prototype.hasOwnProperty.call(result.viewers,id))throw new Error("The server did not confirm the submitted viewer record.");
  const savedRecord=result.viewers[id];
  const canonicalSnapshot=viewerRecordEditorSnapshot(id,savedRecord);
  savedViewerRecords[id]=savedRecord;
  const newerEdits=currentViewerEditorState()!==submittedState;
  savedViewerEditorState=newerEdits?canonicalSnapshot:submittedState;
  announceStatus("viewer-editor-status",newerEdits
   ?"Saved the submitted notes for Twitch user "+id+". Newer editor changes were preserved and remain unsaved."
   :"Saved owner notes for Twitch user "+id+".");
  const viewerListRefreshed=await refreshViewers({preserveDraft:true});
  if(!viewerListRefreshed){
   announceStatus("viewer-editor-status","Saved the submitted notes for Twitch user "+id+"; the canonical save response was confirmed. However, the viewer list could not be refreshed. The editor's saved baseline is current, but the list may be stale; refresh it before selecting or editing another viewer.");
  }
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted){
   try{
    const canonical=await readBackViewerRecord(id);
    savedViewerRecords[id]=canonical.record;
    savedViewerEditorState=canonical.snapshot;
    updateViewerEditorState();
    const matches=canonical.snapshot===submittedCanonicalSnapshot;
    announceStatus("viewer-editor-status",error.status===409?"This viewer's saved notes changed in another editor. The latest canonical record was reloaded; your draft was preserved for review.":"Viewer-note save response was unconfirmed: "+error.message+" Canonical saved notes were reloaded. "+(matches?"The saved record matches the submitted snapshot.":"The saved record differs from the submitted snapshot; your editor draft was preserved for review before retrying."));
    try{
     const viewerListRefreshed=await refreshViewers({preserveDraft:true});
     if(!viewerListRefreshed)announceStatus("viewer-editor-status","Canonical viewer-note read-back completed, but the viewer list could not be refreshed. The saved record was reconciled; refresh the list before selecting or editing another viewer.");
    }catch(refreshError){
     announceStatus("viewer-editor-status","Canonical viewer-note read-back completed, but refreshing the viewer list failed: "+refreshError.message+" The saved record was reconciled; refresh the list before selecting or editing another viewer.");
    }
   }catch(readError){
    savedViewerEditorState=null;
    updateViewerEditorState("Viewer-note save outcome unknown — refresh saved viewer notes before retrying.");
    announceStatus("viewer-editor-status","Viewer-note save outcome is unknown: "+error.message+" Canonical read-back failed: "+readError.message+" Your editor contents were retained; refresh saved notes before retrying.");
   }
  }else{updateViewerEditorState();announceStatus("viewer-editor-status","Viewer-note save was not submitted: "+error.message+" The editor contents were retained; correct the issue before retrying.")}
 }
 finally{$("viewer-save").dataset.saving="false";viewerSaveBusy=false;updateViewerEditorState()}
};
$("viewer-delete").onclick=async()=>{
 if(viewerSaveBusy||viewerDeleteBusy||viewerDiscardConfirming)return;
 const id=$("viewer-delete-id").value.trim();
 if(!/^[0-9]{1,32}$/.test(id)){announceStatus("viewer-list-status","Enter a numeric Twitch user ID before deleting a viewer record.");return}
 if($("viewer-id").value===id&&updateViewerEditorState()){
  announceStatus("viewer-editor-status","Save or explicitly discard this viewer's unsaved notes before deleting the profile; deletion would also clear the matching editor.");
  return;
 }
 const editorSnapshot=currentViewerEditorState(),selectedViewerId=$("viewer-id").value;
 viewerDiscardConfirming=true;updateViewerEditorState();
 let confirmed=false;
 try{confirmed=await window.LocalCastUI.confirmAction("Permanently delete the owner-managed viewer profile and its associated viewer-memory record for Twitch user "+id+"? This cannot be undone. Separate retained conversation timeline and digest history are not the same record and may remain subject to their own retention or removal controls.",{title:"Delete viewer profile and memory",confirmText:"Delete viewer record",danger:true})}
 catch(error){announceStatus("viewer-editor-status","Viewer deletion cancelled because confirmation failed: "+error.message+" No deletion request was submitted; the saved profile and associated viewer memory remain unchanged. Retry when confirmation is available.");return}
 finally{viewerDiscardConfirming=false;updateViewerEditorState()}
 if(!confirmed)return;
 if(currentViewerEditorState()!==editorSnapshot||$("viewer-id").value!==selectedViewerId){
  announceStatus("viewer-editor-status","Viewer deletion cancelled because the editor changed while confirmation was open. Your current entries were preserved; review them before retrying.");
  updateViewerEditorState();
  return;
 }
 if($("viewer-id").value===id&&updateViewerEditorState()){
  announceStatus("viewer-editor-status","Deletion cancelled because this viewer now has unsaved notes. Save or explicitly discard the draft before deleting the profile.");
  return;
 }
 viewerDeleteBusy=true;updateViewerEditorState("Deleting viewer profile and associated viewer memory…");
 let deleteRequestSubmitted=false,deleteConfirmed=false;
 try{
  const expected_record=viewerRecordConflictBaseline(savedViewerRecords[id]);
  const deletePromise=api("/api/v1/viewers/"+encodeURIComponent(id),{method:"DELETE",body:JSON.stringify({expected_record})});
  deleteRequestSubmitted=true;
  const result=await deletePromise;
  if(!result||result.deleted!==true||!result.viewers||typeof result.viewers!=="object"||Array.isArray(result.viewers)||Object.prototype.hasOwnProperty.call(result.viewers,id))throw new Error("The server did not confirm deletion of the exact viewer record.");
  deleteConfirmed=true;
  delete savedViewerRecords[id];
  const selector=$("viewer-record-select");
  Array.from(selector.options).filter(option=>option.value===id).forEach(option=>option.remove());
  if($("viewer-id").value===id)clearViewerEditor();
  $("viewer-delete-id").value="";
  const refreshed=await refreshViewers({discard:true,afterDelete:true});
  announceStatus("viewer-list-status",refreshed?"Deleted the owner-managed viewer profile and associated viewer-memory record for Twitch user "+id+". The viewer list was refreshed. Separate retained conversation timeline and digest history may remain subject to their own retention or removal controls.":"Viewer profile and associated memory deletion were confirmed, but the viewer list could not be refreshed. Refresh the list before further edits. Separate retained conversation timeline and digest history may remain subject to their own retention or removal controls.");
 }catch(error){
  deleteRequestSubmitted=deleteRequestSubmitted||error.requestSubmitted===true;
  if(deleteConfirmed){announceStatus("viewer-list-status","Viewer profile and associated memory deletion were confirmed, but the follow-up viewer-list refresh failed: "+error.message+" Refresh the list before further edits. Separate conversation timeline and digest history may remain subject to their own retention or removal controls.")}
  else if(!deleteRequestSubmitted){announceStatus("viewer-list-status","Viewer record was not deleted; no deletion request was submitted: "+error.message)}
  else{
   const refreshed=await refreshViewers({preserveDraft:true});
   if(error.status===409)announceStatus("viewer-list-status","Deletion was rejected because this viewer's saved notes changed. The latest viewer list was reloaded; no deletion was applied. Review the current profile before trying again.");
   else if(!refreshed)announceStatus("viewer-list-status","Viewer deletion outcome is unknown: "+error.message+" The saved viewer list could not be refreshed. Refresh and inspect it before retrying; associated memory deletion is not independently verified.");
   else if(!Object.prototype.hasOwnProperty.call(savedViewerRecords,id))announceStatus("viewer-list-status","The deletion request was submitted but its response was not confirmed: "+error.message+" Twitch user "+id+" is absent from the refreshed viewer-profile list. This confirms list absence only; associated viewer-memory deletion and separate conversation/digest retention are not independently verified.");
   else announceStatus("viewer-list-status","The deletion request was submitted but its response was not confirmed: "+error.message+" Twitch user "+id+" remains in the refreshed viewer-profile list. Inspect the record and associated memory before retrying.");
  }
 }
 finally{viewerDeleteBusy=false;updateViewerEditorState()}
};

const streamEventSettingIds=["stream-events-json","event-response-events-json","event-reaction-guidance-json","event-reaction-cooldowns-json"];
let savedStreamEventSettings=null,savedStreamEventExpectedValues=null;
let savedStreamBehaviourSettings=null,savedStreamBehaviourExpectedValues=null;
let streamEventSaveBusy=false,streamEventSaveError="";
let streamBehaviourSaveBusy=false,streamBehaviourSaveError="";
function currentStreamEventSettings(){
 const snapshot={};
 for(const id of streamEventSettingIds)snapshot[id]=$(id).value|| (id==="event-reaction-cooldowns-json"?"{}":"{}");
 return JSON.stringify(snapshot);
}
function currentStreamBehaviourSettings(){
 return JSON.stringify({
  deduplicate_events:$("deduplicate-events").checked,
  event_dedup_window_seconds:Number($("event-dedup-window").value),
  stream_memory_max_topics:Number($("stream-memory-max-topics").value),
  proactive_quiet_period_seconds:Number($("proactive-quiet").value),
  proactive_cooldown_seconds:Number($("proactive-cooldown").value),
  proactive_max_per_hour:Number($("proactive-hourly-cap").value)
 });
}
function acceptStreamEventSettings(snapshot=currentStreamEventSettings()){savedStreamEventSettings=snapshot}
function acceptStreamBehaviourSettings(snapshot=currentStreamBehaviourSettings()){savedStreamBehaviourSettings=snapshot}
function updateStreamEventSaveState(message){
 const dirty=savedStreamEventSettings!==null&&currentStreamEventSettings()!==savedStreamEventSettings;
 const button=$("save-streamerbot-event-settings"),status=$("event-settings-save-status");
 button.disabled=!dirty||streamEventSaveBusy;
 if(status)status.textContent=message||streamEventSaveError||(dirty?"Unsaved event subscription or reaction changes.":savedStreamEventSettings===null?"Event settings have not loaded yet.":"Event subscriptions and reactions saved.");
}
function updateStreamBehaviourSaveState(message){
 const dirty=savedStreamBehaviourSettings!==null&&currentStreamBehaviourSettings()!==savedStreamBehaviourSettings;
 const button=$("save-stream-behaviour"),status=$("stream-behaviour-save-status");
 button.disabled=!dirty||streamBehaviourSaveBusy;
 if(status)status.textContent=message||streamBehaviourSaveError||(dirty?"Unsaved stream safeguard or proactive behaviour changes.":savedStreamBehaviourSettings===null?"Stream behaviour settings have not loaded yet.":"Stream safeguards and proactive limits saved.");
}
document.addEventListener("localcast-event-settings-changed",()=>{streamEventSaveError="";updateStreamEventSaveState()});
for(const id of ["deduplicate-events","event-dedup-window","stream-memory-max-topics","proactive-quiet","proactive-cooldown","proactive-hourly-cap"]){
 $(id).addEventListener("input",()=>{streamBehaviourSaveError="";updateStreamBehaviourSaveState()});
 $(id).addEventListener("change",()=>{streamBehaviourSaveError="";updateStreamBehaviourSaveState()});
}
$("save-streamerbot-event-settings").onclick=async()=>{
 if(streamEventSaveBusy)return;
 const button=$("save-streamerbot-event-settings");
 if(savedStreamEventSettings===null||currentStreamEventSettings()===savedStreamEventSettings)return;
 const submitted=currentStreamEventSettings(),snapshot=JSON.parse(submitted),previousSavedSnapshot=savedStreamEventSettings;
 streamEventSaveError="";streamEventSaveBusy=true;updateStreamEventSaveState("Saving event subscriptions and reactions…");
 let saveRequestSubmitted=false;
 try{
  const changes={
   stream_events_json:snapshot["stream-events-json"],
   event_response_events_json:snapshot["event-response-events-json"],
   event_reaction_guidance_json:snapshot["event-reaction-guidance-json"],
   event_reaction_cooldowns_json:snapshot["event-reaction-cooldowns-json"]
  };
  if(!savedStreamEventExpectedValues)throw new Error("The saved event-settings baseline is unavailable. Refresh settings before saving.");
  const saveRequest=api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes,reset_keys:[],expected_values:savedStreamEventExpectedValues})});
  saveRequestSubmitted=true;
  const result=await saveRequest;
  if(!result||result.saved!==true||!Array.isArray(result.changed_keys)||JSON.stringify([...result.changed_keys].sort())!==JSON.stringify(Object.keys(changes).sort())||!validateSettingsApplyAcknowledgement(result,{stream_events_json:"runtime_restart",event_response_events_json:"next_event",event_reaction_guidance_json:"next_event",event_reaction_cooldowns_json:"next_event"}))throw new Error("The server did not confirm the exact event subscription and reaction settings, including their apply/restart metadata.");
  const previousSnapshot=JSON.parse(savedStreamEventSettings);
  const changedEditorKeys=Object.keys(snapshot).filter(key=>snapshot[key]!==previousSnapshot[key]);
  const applyNotes=[];
  if(changedEditorKeys.includes("stream-events-json"))applyNotes.push("Event subscriptions take effect after the Streamer.bot runtime reconnects.");
  if(changedEditorKeys.some(key=>["event-response-events-json","event-reaction-guidance-json","event-reaction-cooldowns-json"].includes(key)))applyNotes.push("Reaction choices, instructions and cooldowns take effect on the next matching event.");
  acceptStreamEventSettings(submitted);
  // Every key in this successful bulk mutation is now explicitly persisted.
  // Advance the concurrency baseline with the exact submitted snapshot so a
  // later save from this editor does not conflict with its own previous save.
  savedStreamEventExpectedValues=Object.fromEntries(Object.entries(changes).map(([key,value])=>[key,{is_set:true,value}]));
  const newerEventEdits=currentStreamEventSettings()!==submitted;
  updateStreamEventSaveState("Event settings saved. "+(applyNotes.length?applyNotes.join(" "):"No apply timing changed.")+(newerEventEdits?" Newer edits remain unsaved; review and save them separately.":""));
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted){
   try{
    const response=await api("/api/v1/settings"),settings=response&&response.settings;
    const keys={"stream-events-json":"stream_events_json","event-response-events-json":"event_response_events_json","event-reaction-guidance-json":"event_reaction_guidance_json","event-reaction-cooldowns-json":"event_reaction_cooldowns_json"};
    const canonical={};
    for(const [id,key] of Object.entries(keys)){if(!settings||typeof settings[key]!=="string")throw new Error("Saved settings did not contain a valid "+key+" value.");canonical[id]=settings[key]}
    savedStreamEventSettings=JSON.stringify(canonical);
    const eventKeys=["stream_events_json","event_response_events_json","event_reaction_guidance_json","event_reaction_cooldowns_json"];savedStreamEventExpectedValues=Object.fromEntries(eventKeys.map(key=>[key,{is_set:Object.prototype.hasOwnProperty.call(settings,key),value:Object.prototype.hasOwnProperty.call(settings,key)?settings[key]:null}]));
    const matches=currentStreamEventSettings()===savedStreamEventSettings;const previous=JSON.parse(previousSavedSnapshot);const changed=Object.keys(canonical).filter(key=>canonical[key]!==previous[key]);const applyNotes=[];if(changed.includes("stream-events-json"))applyNotes.push("Confirmed saved event subscriptions take effect after the Streamer.bot runtime reconnects.");if(changed.some(key=>["event-response-events-json","event-reaction-guidance-json","event-reaction-cooldowns-json"].includes(key)))applyNotes.push("Confirmed saved reaction choices, instructions and cooldowns take effect on the next matching event.");streamEventSaveError=error.status===409?"Event subscriptions or reaction settings changed in another editor. This stale save was rejected; canonical settings were refreshed and your draft was preserved. Review before retrying.":"Event-settings save response was unconfirmed: "+error.message+" Canonical settings were reloaded. "+(matches?"Read-back confirms the submitted values are saved. "+applyNotes.join(" "):"Your editor draft differs from the saved values and was preserved; review before retrying.");
   }catch(readError){savedStreamEventSettings=null;streamEventSaveError="Event-settings save outcome is unknown: "+error.message+" Settings read-back failed: "+readError.message+" Your draft was preserved; refresh saved settings before retrying."}
  }else streamEventSaveError="Event settings were not submitted: "+error.message+" The previous saved baseline and editor draft were retained.";
 }
 finally{streamEventSaveBusy=false;updateStreamEventSaveState()}
};
$("save-stream-behaviour").onclick=async()=>{
 if(streamBehaviourSaveBusy)return;
 if(savedStreamBehaviourSettings===null||currentStreamBehaviourSettings()===savedStreamBehaviourSettings)return;
 const button=$("save-stream-behaviour");
 const submitted=currentStreamBehaviourSettings(),snapshot=JSON.parse(submitted),previousSavedSnapshot=savedStreamBehaviourSettings;
 const bounds=[
  ["event_dedup_window_seconds",1,3600],["stream_memory_max_topics",1,50],
  ["proactive_quiet_period_seconds",60,86400],["proactive_cooldown_seconds",60,86400],
  ["proactive_max_per_hour",0,12]
 ];
 for(const [key,min,max] of bounds){
  if(!Number.isInteger(snapshot[key])||snapshot[key]<min||snapshot[key]>max){
   updateStreamBehaviourSaveState(key.replaceAll("_"," ")+" must be a whole number from "+min+" to "+max+".");return;
  }
 }
 streamBehaviourSaveError="";streamBehaviourSaveBusy=true;updateStreamBehaviourSaveState("Saving stream safeguards and proactive limits…");
 let saveRequestSubmitted=false;
 try{
  if(!savedStreamBehaviourExpectedValues)throw new Error("The saved stream-behaviour baseline is unavailable. Refresh settings before saving.");
  const saveRequest=api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes:snapshot,reset_keys:[],expected_values:savedStreamBehaviourExpectedValues})});
  saveRequestSubmitted=true;
  const result=await saveRequest;
  if(!result||result.saved!==true||!Array.isArray(result.changed_keys)||JSON.stringify([...result.changed_keys].sort())!==JSON.stringify(Object.keys(snapshot).sort())||!validateSettingsApplyAcknowledgement(result,{deduplicate_events:"next_event",event_dedup_window_seconds:"next_event",stream_memory_max_topics:"next_event",proactive_quiet_period_seconds:"next_proactive_check",proactive_cooldown_seconds:"next_proactive_check",proactive_max_per_hour:"next_proactive_check"}))throw new Error("The server did not confirm the exact stream safeguard and proactive settings, including their apply metadata.");
  const previousSnapshot=JSON.parse(savedStreamBehaviourSettings);
  const changedBehaviourKeys=Object.keys(snapshot).filter(key=>snapshot[key]!==previousSnapshot[key]);
  const applyNotes=[];
  if(changedBehaviourKeys.some(key=>["deduplicate_events","event_dedup_window_seconds","stream_memory_max_topics"].includes(key)))applyNotes.push("Event deduplication and temporary topic limits take effect when the next matching event or queue operation is processed.");
  if(changedBehaviourKeys.some(key=>["proactive_quiet_period_seconds","proactive_cooldown_seconds","proactive_max_per_hour"].includes(key)))applyNotes.push("Proactive limits take effect at the next proactive-message eligibility check.");
  acceptStreamBehaviourSettings(submitted);
  // Keep the expected_values snapshot in step with the just-confirmed save.
  savedStreamBehaviourExpectedValues=Object.fromEntries(Object.entries(snapshot).map(([key,value])=>[key,{is_set:true,value}]));
  const newerBehaviourEdits=currentStreamBehaviourSettings()!==submitted;
  updateStreamBehaviourSaveState("Stream safeguards and proactive limits saved. "+(applyNotes.length?applyNotes.join(" "):"No apply timing changed.")+(newerBehaviourEdits?" Newer edits remain unsaved; review and save them separately." : ""));
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted){
   try{
    const response=await api("/api/v1/settings"),settings=response&&response.settings;
    const validators={deduplicate_events:value=>typeof value==="boolean",event_dedup_window_seconds:value=>Number.isInteger(value)&&value>=1&&value<=3600,stream_memory_max_topics:value=>Number.isInteger(value)&&value>=1&&value<=50,proactive_quiet_period_seconds:value=>Number.isInteger(value)&&value>=60&&value<=86400,proactive_cooldown_seconds:value=>Number.isInteger(value)&&value>=60&&value<=86400,proactive_max_per_hour:value=>Number.isInteger(value)&&value>=0&&value<=12};
    const canonical={};
    for(const [key,validate] of Object.entries(validators)){if(!settings||!Object.prototype.hasOwnProperty.call(settings,key)||!validate(settings[key]))throw new Error("Saved settings did not contain a valid "+key+" value.");canonical[key]=settings[key]}
    savedStreamBehaviourSettings=JSON.stringify(canonical);
    const behaviourKeys=Object.keys(validators);savedStreamBehaviourExpectedValues=Object.fromEntries(behaviourKeys.map(key=>[key,{is_set:Object.prototype.hasOwnProperty.call(settings,key),value:Object.prototype.hasOwnProperty.call(settings,key)?settings[key]:null}]));
    const matches=currentStreamBehaviourSettings()===savedStreamBehaviourSettings;const previous=JSON.parse(previousSavedSnapshot);const changed=Object.keys(canonical).filter(key=>canonical[key]!==previous[key]);const applyNotes=[];if(changed.some(key=>["deduplicate_events","event_dedup_window_seconds","stream_memory_max_topics"].includes(key)))applyNotes.push("Confirmed saved event-deduplication and temporary-topic limits take effect when the next matching event or queue operation is processed.");if(changed.some(key=>["proactive_quiet_period_seconds","proactive_cooldown_seconds","proactive_max_per_hour"].includes(key)))applyNotes.push("Confirmed saved proactive limits take effect at the next proactive-message eligibility check.");streamBehaviourSaveError=error.status===409?"Stream safeguards or proactive limits changed in another editor. This stale save was rejected; canonical settings were refreshed and your draft was preserved. Review before retrying.":"Stream-behaviour save response was unconfirmed: "+error.message+" Canonical settings were reloaded. "+(matches?"Read-back confirms the submitted values are saved. "+applyNotes.join(" "):"Your editor draft differs from the saved values and was preserved; review before retrying.");
   }catch(readError){savedStreamBehaviourSettings=null;streamBehaviourSaveError="Stream-behaviour save outcome is unknown: "+error.message+" Settings read-back failed: "+readError.message+" Your draft was preserved; refresh saved settings before retrying."}
  }else streamBehaviourSaveError="Stream behaviour settings were not submitted: "+error.message+" The previous saved baseline and editor draft were retained.";
 }
 finally{streamBehaviourSaveBusy=false;updateStreamBehaviourSaveState()}
};
$("save-connection-settings").onclick=async()=>{
 const button=$("save-connection-settings");
 if(button.dataset.saving==="true")return;
 if(!updateStreamerBotConnectionEditState())return;
 const submittedState=currentStreamerBotConnectionState();
 const changes=JSON.parse(submittedState);
 streamerBotConnectionSaveError="";
 button.dataset.saving="true";button.disabled=true;
 announceStatus("connection-settings-status","Saving provider connection settings…");
 let saveRequestSubmitted=false;
 try{
  if(!savedStreamerBotConnectionExpectedValues)throw new Error("The saved Streamer.bot connection baseline is unavailable. Refresh settings before saving.");
  const saveRequest=api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes,reset_keys:[],expected_values:savedStreamerBotConnectionExpectedValues})});
  saveRequestSubmitted=true;
  const result=await saveRequest;
  const expectedKeys=Object.keys(changes).sort();
  if(!result||result.saved!==true||!Array.isArray(result.changed_keys)||JSON.stringify([...result.changed_keys].sort())!==JSON.stringify(expectedKeys)||!validateSettingsApplyAcknowledgement(result,{bot_login:"next_event",stream_url:"runtime_restart",send_platform:"next_message",provider_mode:"runtime_restart",twitch_broadcaster_user_id:"runtime_restart"}))throw new Error("The server did not confirm the exact Streamer.bot connection settings and apply metadata submitted.");
  const newerEdits=currentStreamerBotConnectionState()!==submittedState;
  acceptStreamerBotConnectionState(submittedState);
  // The next save must compare against this editor's confirmed write, not
  // the page-load snapshot that the server has now correctly rejected.
  savedStreamerBotConnectionExpectedValues=Object.fromEntries(Object.entries(changes).map(([key,value])=>[key,{is_set:true,value}]));
  announceStatus("connection-settings-status","Provider settings saved. Provider selection and broadcaster identity require a runtime restart."+(newerEdits?" Changes made while the save was in progress remain unsaved; review the editor and save again when ready." :""));
  void refresh();
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted){
   try{
    const latest=await api("/api/v1/settings");
    const settings=latest&&latest.settings;
    if(!settings||typeof settings!=="object"||typeof settings.bot_login!=="string"||typeof settings.stream_url!=="string"||typeof settings.send_platform!=="string"||typeof settings.provider_mode!=="string"||typeof settings.twitch_broadcaster_user_id!=="string")throw new Error("The settings response did not contain all provider connection values.");
    const connectionKeys=["bot_login","stream_url","send_platform"];
    savedStreamerBotConnectionExpectedValues=Object.fromEntries(connectionKeys.map(key=>[key,{is_set:Object.prototype.hasOwnProperty.call(settings,key),value:Object.prototype.hasOwnProperty.call(settings,key)?settings[key]:null}]));
    const canonical=JSON.stringify({bot_login:settings.bot_login.trim(),stream_url:settings.stream_url.trim(),send_platform:settings.send_platform});
    savedStreamerBotConnectionState=canonical;
    const submittedMatches=canonical===submittedState;
    const newerEdits=currentStreamerBotConnectionState()!==submittedState;
    streamerBotConnectionSaveError=error.status===409?"Streamer.bot connection settings changed in another editor. This stale save was rejected; the canonical baseline was refreshed and your editor draft was preserved. Review before retrying.":"The save response was not confirmed: "+error.message+" A fresh settings read completed. "+(submittedMatches?"Canonical read-back confirms the submitted connection values are saved."+(newerEdits?" Newer edits made while the save was in progress remain unsaved; review the editor before saving again.":""):"Canonical read-back differs from the submitted connection values; your editor draft was preserved. Review the saved baseline before retrying.");
    announceStatus("connection-settings-status",streamerBotConnectionSaveError);
   }catch(refreshError){
    savedStreamerBotConnectionState=null;savedStreamerBotConnectionExpectedValues=null;
    streamerBotConnectionSaveError="Streamer.bot settings outcome is unknown: "+error.message+" The save request was submitted and the follow-up settings read failed ("+refreshError.message+"). Your editor values were retained; refresh settings before retrying.";
    announceStatus("connection-settings-status",streamerBotConnectionSaveError);
   }
  }else{
   streamerBotConnectionSaveError="Streamer.bot settings were not submitted: "+error.message+" Your editor values and previously verified saved baseline were retained.";
   announceStatus("connection-settings-status",streamerBotConnectionSaveError);
  }
 }finally{
  button.dataset.saving="false";
  updateStreamerBotConnectionEditState();
 }
};
 
const PERSONALITY_EDITOR_FIELDS=["consent-prompts-enabled","preset","state","intensity","humour","response-length","trait_curiosity","trait_humour","trait_enthusiasm","trait_sarcasm","trait_friendliness","trait_eccentricity","temperature","top-p","top-k","repeat-penalty","num-ctx","num-predict","context-messages","max-pending-replies"];
let savedPersonalityEditor=null,personalitySaveBusy=false,personalitySaveError="",personalityPreviewBusy=false;
function readPersonalityEditor(){
 const value={};
 PERSONALITY_EDITOR_FIELDS.forEach(id=>{const el=$(id);value[id]=el.type==="checkbox"?el.checked:el.tagName==="SELECT"?el.value:Number(el.value)});
 return value;
}
function updatePersonalityEditorState(message){
 const button=$("save"),status=$("personality-edit-state");
 if(!button||!status)return;
 const dirty=savedPersonalityEditor!==null&&JSON.stringify(readPersonalityEditor())!==JSON.stringify(savedPersonalityEditor);
 button.disabled=personalitySaveBusy||personalityPreviewBusy||!savedPersonalityEditor||!dirty;
 status.textContent=message||personalitySaveError||(personalitySaveBusy?"Saving personality, response defaults and conversation behaviour…":personalityPreviewBusy?"Generating a preview · saving is temporarily unavailable…":!savedPersonalityEditor?"Load saved settings before editing.":dirty?"Unsaved personality or response-default changes.":"Personality, response defaults and conversation behaviour are saved.");
}
function acceptPersonalityEditorState(){savedPersonalityEditor=readPersonalityEditor();updatePersonalityEditorState();}
PERSONALITY_EDITOR_FIELDS.forEach(id=>{const el=$(id);const changed=()=>{personalitySaveError="";updatePersonalityEditorState()};el.addEventListener("input",changed);el.addEventListener("change",changed)});
$("save").onclick=async()=>{
 if(personalitySaveBusy)return;
 if(personalityPreviewBusy){updatePersonalityEditorState("Wait for the unsaved personality preview to finish before saving.");return}
 const snapshot=readPersonalityEditor();
 const payload={
  consent_prompts_enabled:snapshot["consent-prompts-enabled"],
  personality_preset:snapshot.preset,personality_state:snapshot.state,
  personality_intensity:snapshot.intensity,humour_level:snapshot.humour,
  response_length:snapshot["response-length"],trait_curiosity:snapshot.trait_curiosity,
  trait_humour:snapshot.trait_humour,trait_enthusiasm:snapshot.trait_enthusiasm,
  trait_sarcasm:snapshot.trait_sarcasm,trait_friendliness:snapshot.trait_friendliness,
  trait_eccentricity:snapshot.trait_eccentricity,
  temperature:snapshot.temperature,top_p:snapshot["top-p"],top_k:snapshot["top-k"],
  repeat_penalty:snapshot["repeat-penalty"],num_ctx:snapshot["num-ctx"],num_predict:snapshot["num-predict"],
  context_messages:snapshot["context-messages"],max_pending_replies:snapshot["max-pending-replies"]
 };
 const numeric=[["intensity",0,100],["humour",0,100],["trait_curiosity",0,100],["trait_humour",0,100],["trait_enthusiasm",0,100],["trait_sarcasm",0,100],["trait_friendliness",0,100],["trait_eccentricity",0,100],["temperature",0,2],["top-p",0.000001,1],["top-k",0,1000],["repeat-penalty",0.5,2],["num-ctx",256,131072],["num-predict",1,8192],["context-messages",0,200],["max-pending-replies",1,1000]];
 for(const [id,min,max] of numeric){const value=snapshot[id];if(!Number.isFinite(value)||value<min||value>max){updatePersonalityEditorState("Cannot save: "+id+" must be between "+min+" and "+max+".");$(id).focus();return;}}
 if(!Number.isInteger(snapshot["top-k"])||!Number.isInteger(snapshot["num-ctx"])||!Number.isInteger(snapshot["num-predict"])||!Number.isInteger(snapshot["context-messages"])||!Number.isInteger(snapshot["max-pending-replies"])){updatePersonalityEditorState("Cannot save: Top K, model context target, maximum reply tokens, conversation context and pending-reply limit must be whole numbers.");return;}
 personalitySaveError="";personalitySaveBusy=true;updatePersonalityEditorState();
 let saveRequestSubmitted=false;
 try{
  if(!savedPersonalityEditor)throw new Error("The saved personality settings baseline is unavailable. Refresh settings before saving.");
  const expected_values={
   consent_prompts_enabled:savedPersonalityEditor["consent-prompts-enabled"],
   personality_preset:savedPersonalityEditor.preset,personality_state:savedPersonalityEditor.state,
   personality_intensity:savedPersonalityEditor.intensity,humour_level:savedPersonalityEditor.humour,
   response_length:savedPersonalityEditor["response-length"],trait_curiosity:savedPersonalityEditor.trait_curiosity,
   trait_humour:savedPersonalityEditor.trait_humour,trait_enthusiasm:savedPersonalityEditor.trait_enthusiasm,
   trait_sarcasm:savedPersonalityEditor.trait_sarcasm,trait_friendliness:savedPersonalityEditor.trait_friendliness,
   trait_eccentricity:savedPersonalityEditor.trait_eccentricity,temperature:savedPersonalityEditor.temperature,
   top_p:savedPersonalityEditor["top-p"],top_k:savedPersonalityEditor["top-k"],
   repeat_penalty:savedPersonalityEditor["repeat-penalty"],num_ctx:savedPersonalityEditor["num-ctx"],
   num_predict:savedPersonalityEditor["num-predict"],context_messages:savedPersonalityEditor["context-messages"],
   max_pending_replies:savedPersonalityEditor["max-pending-replies"]
  };
  const savePromise=api("/api/v1/settings",{method:"POST",body:JSON.stringify({...payload,expected_values})});
  saveRequestSubmitted=true;
  const result=await savePromise;
  if(!result||result.saved!==true||!result.settings||!Object.entries(payload).every(([key,value])=>result.settings[key]===value)||!validateSettingsApplyAcknowledgement(result,{consent_prompts_enabled:"next_inference",personality_preset:"next_inference",personality_state:"next_inference",personality_intensity:"next_inference",humour_level:"next_inference",response_length:"next_inference",trait_curiosity:"next_inference",trait_humour:"next_inference",trait_enthusiasm:"next_inference",trait_sarcasm:"next_inference",trait_friendliness:"next_inference",trait_eccentricity:"next_inference",temperature:"next_inference",top_p:"next_inference",top_k:"next_inference",repeat_penalty:"next_inference",num_ctx:"model_suitability",num_predict:"next_inference",context_messages:"next_inference",max_pending_replies:"next_event"}))throw new Error("The server did not confirm every submitted personality and response setting, including exact apply metadata.");
  savedPersonalityEditor=snapshot;
  const newerEdits=JSON.stringify(readPersonalityEditor())!==JSON.stringify(snapshot);
  updatePersonalityEditorState(newerEdits
   ?"Submitted personality and response settings saved. Newer edits made during the save remain unsaved; review the editor and save again when ready. Per-model overrides remain separate."
   :"Saved personality, global response defaults, conversation context and reply queue limits. Per-model overrides remain separate.");
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(!saveRequestSubmitted){
   personalitySaveError="Save was not submitted: "+error.message+" Your edits were retained.";
  }else{
   try{
    const readback=await api("/api/v1/settings");
    const settings=readback&&readback.settings;
    const fields={"consent-prompts-enabled":"consent_prompts_enabled",preset:"personality_preset",state:"personality_state",intensity:"personality_intensity",humour:"humour_level","response-length":"response_length",trait_curiosity:"trait_curiosity",trait_humour:"trait_humour",trait_enthusiasm:"trait_enthusiasm",trait_sarcasm:"trait_sarcasm",trait_friendliness:"trait_friendliness",trait_eccentricity:"trait_eccentricity",temperature:"temperature","top-p":"top_p","top-k":"top_k","repeat-penalty":"repeat_penalty","num-ctx":"num_ctx","num-predict":"num_predict","context-messages":"context_messages","max-pending-replies":"max_pending_replies"};
    const canonical={};
    for(const [field,key] of Object.entries(fields)){
     if(!settings||typeof settings[key]!==typeof payload[key])throw new Error("Canonical settings are missing or have an invalid type for "+key+".");
     canonical[field]=settings[key];
    }
    savedPersonalityEditor=canonical;
    const matches=Object.entries(payload).every(([key,value])=>settings[key]===value);
    const newerEdits=JSON.stringify(readPersonalityEditor())!==JSON.stringify(snapshot);
    personalitySaveError=error.status===409
     ?"Personality or response settings changed in another editor. This stale save was rejected; canonical settings were refreshed and your editor draft was preserved. Review before retrying."
     :matches?"Save response was uncertain, but canonical read-back confirms the submitted personality and response settings are saved."+(newerEdits?" Newer edits made while the save was in progress remain unsaved; review the editor before saving again.":"")
     :"Save response was uncertain. Canonical read-back found different saved settings; your editor draft was preserved. Review before retrying.";
   }catch(readError){
    savedPersonalityEditor=null;
    personalitySaveError="Save outcome is unknown: "+error.message+" Canonical settings read-back failed: "+readError.message+" Refresh saved settings before saving again.";
   }
  }
 }
 finally{personalitySaveBusy=false;updatePersonalityEditorState(personalitySaveError||undefined);}
};
$("preview").onclick=async()=>{
 const button=$("preview");if(personalitySaveBusy||personalityPreviewBusy)return;
 const snapshot=readPersonalityEditor();
 const overrides={
  consent_prompts_enabled:snapshot["consent-prompts-enabled"],
  personality_preset:snapshot.preset,personality_state:snapshot.state,
  personality_intensity:snapshot.intensity,humour_level:snapshot.humour,
  response_length:snapshot["response-length"],
  trait_curiosity:snapshot.trait_curiosity,trait_humour:snapshot.trait_humour,
  trait_enthusiasm:snapshot.trait_enthusiasm,trait_sarcasm:snapshot.trait_sarcasm,
  trait_friendliness:snapshot.trait_friendliness,trait_eccentricity:snapshot.trait_eccentricity
 };
 personalityPreviewBusy=true;button.disabled=true;button.setAttribute("aria-busy","true");updatePersonalityEditorState();
 $("preview-output").textContent="Generating a preview with the current editor values. Settings will not be saved.";
 try{
  const result=await api("/api/v1/personality/preview",{feedback:false,method:"POST",body:JSON.stringify({message:$("preview-message").value,overrides})});
  $("preview-output").textContent=result.preview+"

Model: "+result.model+"

Preview only — settings were not saved.";
 }catch(error){$("preview-output").textContent="Preview failed: "+error.message}
 finally{personalityPreviewBusy=false;button.disabled=false;button.removeAttribute("aria-busy");updatePersonalityEditorState()}
};
let detectedHardware=null;
let hardwareOperationBusy=false;
let hardwareRefreshInFlight=false;
let hardwareConfigurationKnown=false;
function updateHardwareOperationState(){
 const busy=hardwareOperationBusy||hardwareRefreshInFlight;
 ["hardware-save","hardware-apply-now","hardware-refresh","hardware-recommend","hardware-tuning","hardware-mode","hardware-threads","hardware-gpu-layers","hardware-context","hardware-parallel"].forEach(id=>{const el=$(id);if(el)el.disabled=busy||((id==="hardware-save"||id==="hardware-apply-now")&&!hardwareConfigurationKnown)||(id==="hardware-apply-now"?!window.hardwareApplyPending:false)||(id==="hardware-mode"||id==="hardware-threads"||id==="hardware-gpu-layers"||id==="hardware-context"||id==="hardware-parallel"?$("hardware-tuning").value==="automatic":false)});
 $("hardware-gpu-list").querySelectorAll("input[type=checkbox]").forEach(el=>{el.disabled=busy||!hardwareConfigurationKnown});
}
let advancedSettings=[];
let advancedSettingsSaving=false;
let advancedSettingsBaselineKnown=false;
let advancedSettingsRefreshRequest=0;
let advancedSettingsRefreshInFlight=false;
const pendingSettingResets=new Set();
function isValidAdvancedSettingsInventory(settings){
 if(!Array.isArray(settings))return false;
 const seen=new Set();
 return settings.every(item=>{
  if(!item||typeof item.key!=="string"||!item.key||seen.has(item.key)||typeof item.label!=="string"||typeof item.category!=="string"||typeof item.description!=="string"||!["bool","str","int","number"].includes(item.type)||typeof item.impact!=="string"||typeof item.example!=="string"||typeof item.recommendation!=="string"||typeof item.apply_mode!=="string"||typeof item.apply_description!=="string"||typeof item.restart_required!=="boolean"||typeof item.restart_service!=="string"||typeof item.is_set!=="boolean"||typeof item.read_only!=="boolean"||typeof item.dedicated_tab!=="string"||typeof item.dedicated_label!=="string"||!Object.prototype.hasOwnProperty.call(item,"value")||!Object.prototype.hasOwnProperty.call(item,"default")||!Array.isArray(item.options)||item.options.some(value=>typeof value!=="string")||!Object.prototype.hasOwnProperty.call(item,"minimum")||(item.minimum!==null&&(typeof item.minimum!=="number"||!Number.isFinite(item.minimum)))||!Object.prototype.hasOwnProperty.call(item,"maximum")||(item.maximum!==null&&(typeof item.maximum!=="number"||!Number.isFinite(item.maximum)))||(item.minimum!==null&&item.maximum!==null&&item.minimum>item.maximum))return false;
  const validValue=value=>item.type==="bool"?typeof value==="boolean":item.type==="str"?typeof value==="string":item.type==="int"?Number.isSafeInteger(value):typeof value==="number"&&Number.isFinite(value);
  if(!validValue(item.value)||!validValue(item.default))return false;
  seen.add(item.key);return true;
 });
}
function renderAdvancedSettings(){
 const query=$("advanced-settings-search").value.trim().toLowerCase();
 const root=$("advanced-settings-list");root.replaceChildren();
 const filtered=advancedSettings.filter(item=>(item.key+" "+item.label+" "+item.category+" "+item.description+" "+(item.impact||"")+" "+(item.example||"")).toLowerCase().includes(query));
 const groups=new Map();
 filtered.forEach(item=>{if(!groups.has(item.category))groups.set(item.category,[]);groups.get(item.category).push(item)});
 if(!filtered.length){const empty=document.createElement("p");empty.className="muted";empty.textContent=query?"No supported settings match this filter.":"No supported settings are available in the inventory.";root.appendChild(empty)}
 groups.forEach((items,category)=>{
  const section=document.createElement("section");section.className="settings-category-section";
  const heading=document.createElement("h3");heading.className="settings-category-heading";heading.textContent=category+" ("+items.length+")";section.appendChild(heading);
  const groupKeys=items.filter(item=>!item.read_only).map(item=>item.key);
  if(groupKeys.length){
   const resetGroup=document.createElement("button");resetGroup.type="button";resetGroup.className="secondary settings-group-reset";
   const allPending=groupKeys.every(key=>pendingSettingResets.has(key));
   resetGroup.textContent=allPending?"Undo pending group reset":"Reset editable settings in group…";resetGroup.title=(allPending?"Undo the staged runtime-default reset for ":"Stage runtime-default resets for ")+category+" ("+groupKeys.length+" editable settings)";resetGroup.setAttribute("aria-label",(allPending?"Undo pending reset for ":"Stage runtime-default reset for ")+category+" settings");
   resetGroup.disabled=advancedSettingsSaving||advancedSettingsRefreshInFlight;
   resetGroup.onclick=async()=>{
    if(advancedSettingsSaving||advancedSettingsRefreshInFlight){announceStatus("advanced-settings-status","Wait for the current settings operation to finish before changing staged group resets.");return}
    if(groupKeys.every(key=>pendingSettingResets.has(key))){
     groupKeys.forEach(key=>pendingSettingResets.delete(key));
     announceStatus("advanced-settings-status","Pending runtime-default reset cleared for "+category+". No settings were saved.");
    }else{
     const refreshRequestAtConfirmation=advancedSettingsRefreshRequest;
     let confirmed;
     try{confirmed=await window.LocalCastUI.confirmAction("Mark all "+groupKeys.length+" editable "+category+" settings to use their runtime defaults? This only stages the reset; nothing changes until you click Save changes and resets.");}
     catch(error){announceStatus("advanced-settings-status","Could not confirm the group reset: "+error.message+" No settings were staged. Your current editor values were preserved; try again when confirmation is available.");return}
     if(!confirmed)return;
     if(advancedSettingsSaving||advancedSettingsRefreshInFlight||refreshRequestAtConfirmation!==advancedSettingsRefreshRequest){announceStatus("advanced-settings-status","The settings inventory changed or another settings operation started while confirmation was open. No group resets were staged; review the current settings and try again.");return}
     groupKeys.forEach(key=>pendingSettingResets.add(key));
     announceStatus("advanced-settings-status",groupKeys.length+" "+category+" setting reset(s) staged. Review the pending changes, then save to persist them.");
    }
    renderAdvancedSettings();
   };
   section.appendChild(resetGroup);
  }
  const grid=document.createElement("div");grid.className="settings-category-grid";section.appendChild(grid);
  root.appendChild(section);
  items.forEach(item=>{
   const card=document.createElement("article");card.className="setting-card";
   const label=document.createElement("label");label.htmlFor="advanced-setting-"+item.key;label.textContent=item.label+(item.restart_required?" · restart/recreate "+(item.restart_service||"required service"):"");label.title=[item.description,item.impact,item.example,item.apply_description].filter(Boolean).join(" ");card.appendChild(label);
   const desc=document.createElement("p");desc.className="muted";desc.id="advanced-setting-description-"+item.key;desc.textContent=item.description+" · "+item.key;card.appendChild(desc);const impact=document.createElement("p");impact.className="muted";impact.id="advanced-setting-impact-"+item.key;impact.textContent="Impact: "+(item.impact||"See the setting description; change only when you have a specific operational reason.");card.appendChild(impact);const example=document.createElement("small");example.className="muted";example.id="advanced-setting-example-"+item.key;example.textContent="When to change: "+(item.example||"When the current behaviour does not meet your operational needs.");card.appendChild(example);const recommendation=document.createElement("p");recommendation.className="muted";recommendation.id="advanced-setting-recommendation-"+item.key;recommendation.textContent="Suggested starting point: "+(item.recommendation||"Keep the current value unless you have a specific reason to change it.");card.appendChild(recommendation);
   const apply=document.createElement("p");apply.className="muted";apply.id="advanced-setting-apply-"+item.key;apply.textContent="Apply timing: "+(item.apply_description||"Next runtime operation.");card.appendChild(apply);const defaultInfo=document.createElement("small");defaultInfo.className="muted";const defaultLabel=item.default===true?"Enabled":item.default===false?"Disabled":item.default===null||item.default===undefined?"Not defined":String(item.default);defaultInfo.textContent="Runtime default: "+defaultLabel;card.appendChild(defaultInfo);
   let control;
   if(item.type==="bool"){control=document.createElement("input");control.type="checkbox";control.checked=item.value===true;control.style.width="auto"}
   else if(item.options&&item.options.length){control=document.createElement("select");const empty=document.createElement("option");empty.value="";empty.textContent=item.is_set?"Choose a value":"Use runtime default";control.appendChild(empty);item.options.forEach(value=>{const option=document.createElement("option");option.value=value;option.textContent=value;control.appendChild(option)});control.value=item.is_set?String(item.value):""}
   else if(item.key.endsWith("_json")||item.key==="custom_instructions"){control=document.createElement("textarea");control.rows=4;control.value=item.is_set?String(item.value):""}
   else if(item.type==="int"||item.type==="float"||item.type==="number"){control=document.createElement("input");control.type="number";control.step=item.type==="int"?"1":"0.01";if(item.minimum!==null)control.min=item.minimum;if(item.maximum!==null)control.max=item.maximum;control.value=item.is_set?String(item.value):""}
   else{control=document.createElement("input");control.type="text";control.value=item.is_set?String(item.value):""}
   control.id="advanced-setting-"+item.key;control.dataset.key=item.key;control.dataset.type=item.type;control.dataset.isSet=String(item.is_set);control.disabled=!!item.read_only||advancedSettingsSaving;control.title=[item.description,item.impact,item.example,item.recommendation,item.apply_description].filter(Boolean).join(" ");control.setAttribute("aria-describedby",["advanced-setting-description-"+item.key,"advanced-setting-impact-"+item.key,"advanced-setting-example-"+item.key,"advanced-setting-recommendation-"+item.key,"advanced-setting-apply-"+item.key].join(" "));control.addEventListener("input",renderConfigurationOverview);control.addEventListener("change",renderConfigurationOverview);card.appendChild(control);
   const controlHelp=document.createElement("small");controlHelp.className="muted";controlHelp.id="advanced-setting-help-"+item.key;const updateControlHelp=()=>{const resetPending=pendingSettingResets.has(item.key);control.disabled=!!item.read_only||resetPending||advancedSettingsSaving;controlHelp.hidden=!item.read_only&&!resetPending;controlHelp.textContent=item.read_only?"Read-only here. Manage this setting in "+(item.dedicated_label||"its dedicated workspace")+".":resetPending?"This setting will use its runtime default when the pending changes are saved.":"";const describedBy=["advanced-setting-description-"+item.key,"advanced-setting-impact-"+item.key,"advanced-setting-example-"+item.key,"advanced-setting-apply-"+item.key];if(!controlHelp.hidden)describedBy.push(controlHelp.id);control.setAttribute("aria-describedby",describedBy.join(" "))};updateControlHelp();card.appendChild(controlHelp);
   if(item.read_only){const open=document.createElement("button");open.type="button";open.className="secondary";open.textContent="Manage in "+(item.dedicated_label||"dedicated workspace");open.title="Open the canonical editor for "+item.label+".";open.setAttribute("aria-label","Manage "+item.label+" in "+(item.dedicated_label||"its dedicated workspace"));open.onclick=()=>item.dedicated_tab?activateWorkspacePanel(item.dedicated_tab):activateTab("system");card.appendChild(open)}
   const reset=document.createElement("button");reset.type="button";reset.className="secondary";reset.dataset.resetKey=item.key;reset.disabled=!!item.read_only||advancedSettingsSaving||advancedSettingsRefreshInFlight;reset.title="Stage this setting to use its runtime default. The change is not saved until you choose Save changes.";reset.textContent=pendingSettingResets.has(item.key)?"Will use runtime default":"Use runtime default";reset.title=(pendingSettingResets.has(item.key)?"Undo staged reset for ":"Stage reset for ")+item.label+"; changes are saved only with Save changes.";reset.setAttribute("aria-label",(pendingSettingResets.has(item.key)?"Undo pending runtime-default reset for ":"Use runtime default for ")+item.label);reset.onclick=()=>{if(advancedSettingsSaving||advancedSettingsRefreshInFlight){announceStatus("advanced-settings-status","Wait for the current settings operation to finish before changing staged resets.");return}if(pendingSettingResets.has(item.key))pendingSettingResets.delete(item.key);else pendingSettingResets.add(item.key);reset.textContent=pendingSettingResets.has(item.key)?"Will use runtime default":"Use runtime default";reset.title=(pendingSettingResets.has(item.key)?"Undo staged reset for ":"Stage reset for ")+item.label+"; changes are saved only with Save changes.";reset.setAttribute("aria-label",(pendingSettingResets.has(item.key)?"Undo pending runtime-default reset for ":"Use runtime default for ")+item.label);updateControlHelp();renderConfigurationOverview()};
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
function runtimeComparisonValue(value){
 if(value===null||value===undefined)return "Not set";
 if(typeof value==="string")return value;
 if(typeof value==="object")return JSON.stringify(value);
 return String(value);
}
function renderConfigurationOverview(){
 const container=$("configuration-overview");
 if(!container)return;
 if(!configurationOverview){container.textContent="Refresh the overview to load your saved configuration.";return}
 const root=document.createDocumentFragment();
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
 const overrideEntries=Object.entries(overrides),overrideBox=el("div","configuration-overview-subsection");overrideBox.append(el("strong","","Model-specific overrides"));if(data.model_effective_overrides_available!==true)overrideBox.append(el("p","configuration-overview-muted","Model-specific override status is unavailable. The override store could not be read reliably; refresh the overview before assuming global settings apply."));else if(overrideEntries.length){const rows=el("div","configuration-overview-override-list");overrideEntries.forEach(([key,value])=>{const row=el("div","configuration-overview-override");row.append(el("span","",keyName(key)),el("span","","Global "+valueText(value?.global)+" → Effective "+valueText(value?.effective)));rows.append(row)});overrideBox.append(rows)}else overrideBox.append(el("p","configuration-overview-muted","No model-specific overrides are active; global inference settings apply."));inference.append(overrideBox);grid.append(inference);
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
 const restartBox=el("div","configuration-overview-subsection");restartBox.append(el("strong","","Settings with restart/reload dependencies"),el("p","configuration-overview-muted","These saved settings are consumed only after their affected service reloads. The runtime comparison below reports whether the currently running chatbot is behind the saved values."));metric(restartBox,"Reload-dependent settings",String(restartKeys.length));const restartServices=data.restart_dependency_services&&typeof data.restart_dependency_services==="object"?data.restart_dependency_services:{};list(restartBox,restartKeys.map(key=>keyName(key)+" — "+(restartServices[key]||"manual reload required")),"No reload-dependent settings are currently saved.");changes.append(restartBox);
 const runtimeBox=el("div","configuration-overview-subsection");runtimeBox.append(el("strong","","Running chatbot vs saved settings"));
 if(!data.runtime_running){runtimeBox.append(el("p","configuration-overview-muted","The chatbot runtime is stopped. There is no active runtime configuration to compare; the next start will load the currently saved connection settings."))}
 else if(!data.runtime_start_settings_available){runtimeBox.append(el("p","configuration-overview-muted","The chatbot is running, but its startup-settings snapshot is unavailable. The dashboard cannot confirm whether restart-bound settings match; restart the runtime during a suitable maintenance window to establish a fresh baseline."))}
 else if(data.runtime_restart_pending_settings.length){runtimeBox.append(el("p","configuration-overview-state-label is-warning","Saved connection settings differ from the values loaded when the chatbot started."),el("p","configuration-overview-muted","Restart the chatbot runtime to load these saved changes. The current running connection continues using its startup configuration until then."));
  const comparisons=Array.isArray(data.runtime_restart_comparison)?data.runtime_restart_comparison.filter(item=>item&&data.runtime_restart_pending_settings.includes(item.key)):[];
  const comparisonByKey=new Map(comparisons.map(item=>[item.key,item]));
  data.runtime_restart_pending_settings.forEach(key=>{
   const item=comparisonByKey.get(key),row=el("div","configuration-overview-override"),label=el("strong","",keyName(key));
   const values=el("span","",item?"Saved: "+runtimeComparisonValue(item.saved_value)+" | Loaded: "+runtimeComparisonValue(item.running_value):"Saved/loaded values unavailable — refresh the overview.");
   row.append(label,values);runtimeBox.append(row);
  });
  runtimeBox.append(el("p","configuration-overview-muted","Runtime endpoint source: "+(typeof data.runtime_connection_url_source==="string"&&data.runtime_connection_url_source?data.runtime_connection_url_source:"not reported")+". Exact saved and startup-loaded values are shown above."))
 }
 else{runtimeBox.append(el("p","configuration-overview-state-label is-ok","The running chatbot's restart-bound settings match the saved values."),el("p","configuration-overview-muted","This comparison covers event subscriptions and the effective WebSocket endpoint actually loaded by the runtime, including Docker host/port environment overrides. A saved placeholder URL is not assumed to be the endpoint in use. Inference-model reload state is shown separately in Hardware & inference. Runtime endpoint source: "+(typeof data.runtime_connection_url_source==="string"&&data.runtime_connection_url_source?data.runtime_connection_url_source:"not reported")+"."))}
 changes.append(runtimeBox);
 const applicationBox=el("div","configuration-overview-subsection");
 applicationBox.append(el("strong","","When saved settings take effect"),el("p","configuration-overview-muted","This map covers every saved setting and shows the next operation that consumes it. It describes consumption timing, not proof that a particular inference, event or action has already run with the new value."));
 const applicationGroups=Array.isArray(data.setting_application_groups)?data.setting_application_groups:[];
 const modeLabels={runtime_restart:"After chatbot runtime restart",model_reload:"After model reload",model_suitability:"During model suitability checks",next_inference:"Next inference request",next_event:"Next matching event or queue operation",next_message:"Next outbound message",next_proactive_check:"Next proactive eligibility check",next_memory_operation:"Next memory operation",next_action:"Before next action execution",next_obs_reconciliation:"Next OBS status reconciliation",next_analytics_sample:"Next analytics sample",next_runtime_operation:"Next runtime operation"};
 if(applicationGroups.length){
  applicationGroups.forEach(group=>{
   const block=el("div","configuration-overview-application-group");
   block.append(el("strong","",modeLabels[group.mode]),el("p","configuration-overview-muted",group.description));
   list(block,group.keys.map(keyName),"No settings in this group.");applicationBox.append(block);
  });
 }else applicationBox.append(el("p","configuration-overview-muted","Setting consumption timing is unavailable. Refresh the overview to try again."));
 const terminologyBox=el("div","configuration-overview-subsection");
 terminologyBox.append(el("strong","","Configuration state terminology"),el("p","configuration-overview-muted","These labels describe different stages of a setting; one does not automatically prove another."));
 [
  ["Saved","The value has been persisted by the application. It may still be waiting for its documented consumption boundary or an explicit apply/restart."],
  ["Draft / pending","An editor contains changes that have not yet been saved. Other workspaces and the running service continue to use their existing state."],
  ["Applied","An apply operation has submitted the desired configuration to its target. Confirm the target service status or read-back before assuming it is active."],
  ["Running","The value or configuration currently held by the active service. It can differ from the latest saved value when a reload, reconnect or restart is pending."],
  ["Inherited","A blank per-model override uses the corresponding global inference setting; it does not mean the setting is disabled or zero."],
  ["Restart pending","A saved value differs from the configuration loaded by a service at startup. The running service continues with its loaded value until its documented restart or reconnect occurs."],
  ["Desired vs applied hardware","Desired hardware settings are the configuration you saved. Applied hardware settings are the profile the inference service reports using; save and explicit Apply are separate operations."],
  ["Next operation","A setting marked for the next inference, event, message or other operation is read at that future consumption boundary. It does not retroactively change work already in progress."],
  ["Reconcile","Refresh or compare reported state with the desired configuration. Reconciliation alone does not save settings, apply hardware or restart a service."]
 ].forEach(([term,description])=>{const row=el("div","configuration-overview-application-group");row.append(el("strong","",term),el("p","configuration-overview-muted",description));terminologyBox.append(row)});
 changes.append(terminologyBox);
 changes.append(applicationBox);grid.append(changes);
 const workspaces=card("WORKSPACES","Where to make changes","This overview is intentionally read-only. Edit settings, hardware, profiles and transfers in their own workspaces.","system-complete-supported-settings-inventory"),links=el("div","configuration-overview-workspace-links");
 [["All settings","system-complete-supported-settings-inventory"],["Hardware & inference","system-hardware-and-inference-settings"],["Profiles","system-configuration-profiles"],["Import & export","system-configuration-import-and-export"]].forEach(([label,target])=>{const button=el("button","configuration-overview-link",label);button.type="button";button.onclick=()=>activateWorkspacePanel(target);links.append(button)});workspaces.append(links);grid.append(workspaces);root.append(grid);container.replaceChildren(root);
}
async function refreshConfigurationOverview(){
 if(configurationOverviewRefreshInFlight)return false;
 configurationOverviewRefreshInFlight=true;
 const panel=$("system-configuration-overview"),button=$("configuration-overview-refresh");
 const requestId=++configurationOverviewRefreshRequest;
 panel?.setAttribute("aria-busy","true");if(button)button.disabled=true;
 try{
  const result=await api("/api/v1/configuration/overview");
  if(requestId!==configurationOverviewRefreshRequest)return false;
  if(!result||typeof result!=="object"||Array.isArray(result)||!result.hardware||typeof result.hardware!=="object"||!Array.isArray(result.restart_dependent_settings)||!result.restart_dependency_services||typeof result.restart_dependency_services!=="object"||Array.isArray(result.restart_dependency_services)||Object.values(result.restart_dependency_services).some(value=>typeof value!=="string")||!result.model_effective_overrides||typeof result.model_effective_overrides!=="object"||Array.isArray(result.model_effective_overrides)||typeof result.model_effective_overrides_available!=="boolean"||typeof result.runtime_running!=="boolean"||typeof result.runtime_start_settings_available!=="boolean"||!Array.isArray(result.runtime_restart_pending_settings)||result.runtime_restart_pending_settings.some(key=>typeof key!=="string")||!Array.isArray(result.runtime_restart_comparison)||result.runtime_restart_comparison.some(item=>!item||typeof item.key!=="string"||typeof item.saved_value!=="string"||typeof item.running_value!=="string")||!Array.isArray(result.setting_application_groups)||result.setting_application_groups.some(group=>!group||typeof group.mode!=="string"||typeof group.description!=="string"||!Array.isArray(group.keys)||group.keys.some(key=>typeof key!=="string"||!key.trim()||key!==key.trim())))throw new Error("The configuration overview response has an invalid shape.");
  const modelOverrideKeys=new Set(["temperature","top_p","top_k","repeat_penalty","num_ctx","num_predict","inference_timeout"]);const modelOverrideEntries=Object.entries(result.model_effective_overrides);if((!result.model_effective_overrides_available&&modelOverrideEntries.length)||modelOverrideEntries.some(([key,value])=>!modelOverrideKeys.has(key)||!value||typeof value!=="object"||Array.isArray(value)||Object.keys(value).length!==2||!Object.hasOwn(value,"global")||!Object.hasOwn(value,"effective")||typeof value.global!=="number"||!Number.isFinite(value.global)||typeof value.effective!=="number"||!Number.isFinite(value.effective)||value.global===value.effective))throw new Error("The configuration overview model-override map is malformed or incomplete. Refresh the overview before relying on effective inference values.");
  const restartKeys=result.restart_dependent_settings;
  const restartKeySet=new Set(restartKeys);
  const serviceKeys=Object.keys(result.restart_dependency_services);
  const pendingKeys=result.runtime_restart_pending_settings;
  const comparisonKeys=result.runtime_restart_comparison.map(item=>item.key);
  const runtimeComparisonExpected=result.runtime_running&&result.runtime_start_settings_available?["stream_url","stream_events_json"]:[];
  const comparedPendingKeys=result.runtime_restart_comparison.filter(item=>item.saved_value!==item.running_value).map(item=>item.key);if(restartKeys.some(key=>typeof key!=="string"||!key)||restartKeySet.size!==restartKeys.length||serviceKeys.length!==restartKeys.length||serviceKeys.some(key=>!restartKeySet.has(key)||result.restart_dependency_services[key]!== (key==="model"?"llama.cpp inference service":"chatbot runtime"))||pendingKeys.some(key=>!["stream_url","stream_events_json"].includes(key))||new Set(pendingKeys).size!==pendingKeys.length||comparisonKeys.length!==new Set(comparisonKeys).size||runtimeComparisonExpected.length!==comparisonKeys.length||runtimeComparisonExpected.some(key=>!comparisonKeys.includes(key))||pendingKeys.some(key=>!comparisonKeys.includes(key))||comparedPendingKeys.length!==pendingKeys.length||comparedPendingKeys.some(key=>!pendingKeys.includes(key))||(!result.runtime_running&&result.runtime_start_settings_available)||(!result.runtime_running&&pendingKeys.length))throw new Error("The configuration overview restart/runtime comparison is incomplete or inconsistent. Refresh the overview before relying on its apply status.");
  const applicationModeDescriptions={
   next_obs_reconciliation:"After saving OBS host/port or credentials in Stream → Connections, the editor requests a one-time OBS stream-state reconciliation when the chatbot runtime is connected. If it is disconnected, no query is scheduled; the saved settings are read on the next Streamer.bot connection or reconnection.",
   runtime_restart:"Reconnect/restart the chatbot runtime to apply the WebSocket URL or subscription changes.",
   model_reload:"Load/select the model through Model Manager and confirm model readiness; saving this preference does not load a model.",
   model_suitability:"Used as the legacy global context target for model search/suitability and compatibility checks. The actual llama.cpp server context is controlled separately in System → Hardware & inference settings.",
   next_inference:"Takes effect on the next model inference request.",
   next_event:"Takes effect when the next matching Streamer.bot event or queue operation is processed.",
   next_message:"Takes effect on the next outbound message; Offline Test Mode continues to suppress public output.",
   next_proactive_check:"Takes effect on the next proactive-message eligibility check.",
   next_memory_operation:"Takes effect on the next memory read, write or retention operation.",
   next_action:"Takes effect before the next allowlisted action is considered or executed.",
   next_analytics_sample:"Controls collection at the next analytics/inference sample; it does not change existing records."
  };
  const applicationModesAllowed=new Set(Object.keys(applicationModeDescriptions));
  const applicationKeys=result.setting_application_groups.flatMap(group=>group.keys);
  const uniqueApplicationKeys=new Set(applicationKeys);
  const applicationModes=result.setting_application_groups.map(group=>group.mode);
  const applicationRestartKeys=result.setting_application_groups.filter(group=>group.mode==="runtime_restart"||group.mode==="model_reload").flatMap(group=>group.keys);
  const applicationRestartKeySet=new Set(applicationRestartKeys);
  if(!Number.isInteger(result.saved_settings_count)||result.saved_settings_count<0||applicationKeys.length!==result.saved_settings_count||uniqueApplicationKeys.size!==applicationKeys.length||new Set(applicationModes).size!==applicationModes.length||applicationRestartKeys.length!==restartKeys.length||applicationRestartKeySet.size!==applicationRestartKeys.length||restartKeys.some(key=>!applicationRestartKeySet.has(key))||applicationRestartKeys.some(key=>!restartKeySet.has(key))||result.setting_application_groups.some(group=>!applicationModesAllowed.has(group.mode)||group.description!==applicationModeDescriptions[group.mode]||!group.keys.length))throw new Error("The configuration overview setting-consumption map is incomplete, contains non-canonical timing descriptions or duplicates settings. Refresh the overview; do not assume the displayed application timing is complete.");
  configurationOverview=result;
  renderConfigurationOverview();
  announceStatus("configuration-overview-status","Overview refreshed.");
  return true;
 }catch(error){
  if(requestId!==configurationOverviewRefreshRequest)return false;
  announceStatus("configuration-overview-status","Could not load configuration overview: "+error.message+" The previous overview remains displayed.");return false;
 }finally{
  if(requestId===configurationOverviewRefreshRequest){panel?.setAttribute("aria-busy","false");if(button)button.disabled=false}
  configurationOverviewRefreshInFlight=false;
 }
}
$("configuration-overview-refresh").onclick=refreshConfigurationOverview;
async function refreshAdvancedSettings({allowPending=false}={}){
 if(advancedSettingsRefreshInFlight)return false;
 const panel=$("system-complete-supported-settings-inventory"),button=$("advanced-settings-refresh");
 if(!allowPending&&pendingAdvancedSettingChanges().length){announceStatus("advanced-settings-status","Refresh paused: save or discard the current unsaved setting edits first. Your edits have been preserved.");return false}
 advancedSettingsRefreshInFlight=true;
 const requestId=++advancedSettingsRefreshRequest;
 const draftAtDispatch=JSON.stringify(pendingAdvancedSettingChanges());
 panel?.setAttribute("aria-busy","true");if(button)button.disabled=true;
 const saveButton=$("advanced-settings-save");if(saveButton)saveButton.disabled=true;
 $("advanced-settings-list").querySelectorAll(".settings-group-reset").forEach(control=>control.disabled=true);
  $("advanced-settings-list").querySelectorAll("[data-reset-key]").forEach(control=>control.disabled=true);
 try{
  const [result,compatibility]=await Promise.all([api("/api/v1/settings/inventory"),api("/api/v1/settings/compatibility")]);
  if(requestId!==advancedSettingsRefreshRequest)return false;
  if(!result||!isValidAdvancedSettingsInventory(result.settings)||!compatibility||!Array.isArray(compatibility.warnings))throw new Error("The settings inventory or compatibility response has an invalid shape.");
  const warnings=compatibility.warnings;if(warnings.some(item=>!item||typeof item.message!=="string"))throw new Error("The compatibility warning list is malformed.");
  if(JSON.stringify(pendingAdvancedSettingChanges())!==draftAtDispatch){
   announceStatus("advanced-settings-status","Refresh completed, but the settings editor changed while the request was in flight. Your newer draft was preserved; save or discard it before refreshing again.");
   return false;
  }
  advancedSettings=result.settings;advancedSettingsBaselineKnown=true;pendingSettingResets.clear();renderAdvancedSettings();$("settings-compatibility").textContent=warnings.length?warnings.map(item=>(item.severity==="info"?"INFO: ":"CHECK: ")+item.message).join("\
"):"No cross-setting compatibility warnings detected.";
  return true;
 }catch(error){
  if(requestId!==advancedSettingsRefreshRequest)return false;
  announceStatus("advanced-settings-status","Settings inventory unavailable: "+error.message+" The previous inventory and pending edits remain available.");$("settings-compatibility").textContent="Compatibility refresh failed: "+error.message+" The previous compatibility report remains displayed.";return false;
 }finally{
  if(requestId===advancedSettingsRefreshRequest){panel?.setAttribute("aria-busy","false");if(button)button.disabled=advancedSettingsSaving;if(saveButton)saveButton.disabled=advancedSettingsSaving||!advancedSettingsBaselineKnown;$("advanced-settings-list").querySelectorAll(".settings-group-reset").forEach(control=>control.disabled=advancedSettingsSaving);$("advanced-settings-list").querySelectorAll("[data-reset-key]").forEach(control=>{const item=advancedSettings.find(entry=>entry.key===control.dataset.resetKey);control.disabled=advancedSettingsSaving||!!item?.read_only})}
  advancedSettingsRefreshInFlight=false;
 }
}
$("advanced-settings-refresh").onclick=refreshAdvancedSettings;
$("advanced-settings-search").oninput=renderAdvancedSettings;
function setAdvancedSettingsSaving(saving){
 advancedSettingsSaving=saving;
 const save=$("advanced-settings-save"),refresh=$("advanced-settings-refresh"),search=$("advanced-settings-search");
 if(save)save.disabled=saving||advancedSettingsRefreshInFlight||!advancedSettingsBaselineKnown;
 if(refresh)refresh.disabled=saving||advancedSettingsRefreshInFlight;
 if(search)search.disabled=saving;
 $("advanced-settings-list").querySelectorAll("input,select,textarea,button").forEach(control=>{
  const key=control.dataset.key||control.dataset.resetKey||control.dataset.itemKey;
  const item=advancedSettings.find(entry=>entry.key===key);
  control.disabled=saving||!!item?.read_only||!!(control.dataset.key&&pendingSettingResets.has(key));
 });
}
$("advanced-settings-save").onclick=async()=>{
 if(advancedSettingsSaving||advancedSettingsRefreshInFlight||!advancedSettingsBaselineKnown){if(advancedSettingsRefreshInFlight)announceStatus("advanced-settings-status","Wait for the settings inventory refresh to finish before saving. Any edits made during refresh remain in the editor.");return}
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
 const submittedChanges=JSON.parse(JSON.stringify(changes)),submittedResets=[...reset_keys];
 const expected_values={};
 for(const key of [...Object.keys(changes),...reset_keys]){
  const item=advancedSettings.find(entry=>entry.key===key);
  if(!item){announceStatus("advanced-settings-status","The saved baseline for "+key+" is unavailable. Refresh the inventory before saving.");return}
  expected_values[key]={is_set:item.is_set===true,value:item.is_set===true?item.value:null};
 }
 setAdvancedSettingsSaving(true);
 announceStatus("advanced-settings-status","Saving settings… Editing is paused until the save is confirmed.");
 let requestSubmitted=false,saveConfirmed=false;
 try{
  const request=api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes,reset_keys,expected_values})});
  requestSubmitted=true;
  const result=await request;
  const expectedChanged=Object.keys(changes).sort(),expectedReset=[...reset_keys].sort();
  const expectedTouched=[...expectedChanged,...expectedReset].sort();
  const exactStringList=(value,expected)=>Array.isArray(value)&&value.every(item=>typeof item==="string"&&item.trim()===item)&&new Set(value).size===value.length&&JSON.stringify([...value].sort())===JSON.stringify(expected);
  const applyDescriptions={
   next_obs_reconciliation:"After saving OBS host/port or credentials in Stream → Connections, the editor requests a one-time OBS stream-state reconciliation when the chatbot runtime is connected. If it is disconnected, no query is scheduled; the saved settings are read on the next Streamer.bot connection or reconnection.",
   runtime_restart:"Reconnect/restart the chatbot runtime to apply the WebSocket URL or subscription changes.",
   model_reload:"Load/select the model through Model Manager and confirm model readiness; saving this preference does not load a model.",
   model_suitability:"Used as the legacy global context target for model search/suitability and compatibility checks. The actual llama.cpp server context is controlled separately in System → Hardware & inference settings.",
   next_inference:"Takes effect on the next model inference request.",
   next_event:"Takes effect when the next matching Streamer.bot event or queue operation is processed.",
   next_message:"Takes effect on the next outbound message; Offline Test Mode continues to suppress public output.",
   next_proactive_check:"Takes effect on the next proactive-message eligibility check.",
   next_memory_operation:"Takes effect on the next memory read, write or retention operation.",
   next_action:"Takes effect before the next allowlisted action is considered or executed.",
   next_analytics_sample:"Controls collection at the next analytics/inference sample; it does not change existing records."
  };
  const applyInfo=result&&result.apply_info&&typeof result.apply_info==="object"&&!Array.isArray(result.apply_info)?result.apply_info:null;
  const applyKeys=applyInfo?Object.keys(applyInfo).sort():[];
  const applyInfoValid=!!applyInfo&&JSON.stringify(applyKeys)===JSON.stringify(expectedTouched)&&applyKeys.every(key=>{
   const info=applyInfo[key];
   return info&&typeof info==="object"&&!Array.isArray(info)&&Object.keys(info).sort().join(",")==="description,mode"&&Object.prototype.hasOwnProperty.call(applyDescriptions,info.mode)&&info.description===applyDescriptions[info.mode];
  });
  const expectedRestart=applyInfo?expectedTouched.filter(key=>["runtime_restart","model_reload"].includes(applyInfo[key]?.mode)).sort():[];
  const expectedServices=Object.fromEntries(expectedRestart.map(key=>[key,key==="model"?"llama.cpp inference service":"chatbot runtime"]));
  const serviceMap=result&&result.restart_dependency_services&&typeof result.restart_dependency_services==="object"&&!Array.isArray(result.restart_dependency_services)?result.restart_dependency_services:null;
  const serviceKeys=serviceMap?Object.keys(serviceMap).sort():[];
  const serviceMapValid=!!serviceMap&&JSON.stringify(serviceKeys)===JSON.stringify(expectedRestart)&&serviceKeys.every(key=>serviceMap[key]===expectedServices[key]);
  if(!result||result.saved!==true||!exactStringList(result.changed_keys,expectedChanged)||!exactStringList(result.reset_keys,expectedReset)||!exactStringList(result.restart_required,expectedRestart)||!applyInfoValid||!serviceMapValid)throw new Error("The server did not confirm the exact settings, resets and complete apply/restart metadata submitted.");
  saveConfirmed=true;
  announceStatus("advanced-settings-status","Saved "+result.changed_keys.length+" setting(s), reset "+result.reset_keys.length+". Restart required: "+(result.restart_required.join(", ")||"none")+". Apply timing is listed beside each setting.");
  if(!await refreshAdvancedSettings({allowPending:true})){
   advancedSettingsBaselineKnown=false;
   announceStatus("advanced-settings-status","The server confirmed the settings save, but the follow-up inventory refresh failed. Your editor values remain visible; refresh the inventory before another save.");
  }
  void Promise.allSettled([refreshPermissions(),refreshProfiles(),refreshHardware(),refreshConfigurationOverview()]);
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(requestSubmitted){
   advancedSettingsBaselineKnown=false;setAdvancedSettingsSaving(true);
   announceStatus("advanced-settings-status",error.status===409?"The saved settings changed in another editor. No part of this bulk save was applied; refreshing the canonical inventory while preserving your pending edits.":"Settings save outcome is uncertain: "+error.message+" Reading back the canonical inventory before allowing another save.");
   try{
    const readback=await api("/api/v1/settings/inventory");
    if(!readback||!isValidAdvancedSettingsInventory(readback.settings))throw new Error("The canonical settings inventory is malformed or contains duplicate/incomplete setting records.");
    const byKey=new Map(readback.settings.map(item=>[item.key,item]));
    const changedMatch=Object.entries(submittedChanges).every(([key,value])=>byKey.has(key)&&byKey.get(key).is_set===true&&JSON.stringify(byKey.get(key).value)===JSON.stringify(value));
    const resetMatch=submittedResets.every(key=>byKey.has(key)&&byKey.get(key).is_set===false);
    advancedSettings=readback.settings;
    advancedSettingsBaselineKnown=true;
    const matched=changedMatch&&resetMatch;
    announceStatus("advanced-settings-status",matched?"The canonical inventory confirms all submitted settings and runtime-default resets. Your current editor values were preserved; newer edits, if any, remain visible.":"The canonical inventory was refreshed, but one or more submitted values differ from the server's saved state. The saved baseline is updated and your editor draft is preserved; review before retrying.");
    setAdvancedSettingsSaving(false);
    void Promise.allSettled([refreshPermissions(),refreshProfiles(),refreshHardware(),refreshConfigurationOverview()]);
   }catch(readError){
    advancedSettingsBaselineKnown=false;
    setAdvancedSettingsSaving(false);
    announceStatus("advanced-settings-status","Settings save outcome remains unknown: "+error.message+" Canonical inventory read-back failed: "+readError.message+" Your editor values and pending reset selections were preserved. Refresh the inventory before another save.");
   }
  }else{
   announceStatus("advanced-settings-status","Settings save failed before submission: "+error.message+" No save request was sent; the previous saved baseline is unchanged.");
  }
 }finally{
  setAdvancedSettingsSaving(false);
 }
};
let savedObsConfig=null;
const initialObsConfig={host:$("obs-websocket-host").value.trim(),port:$("obs-websocket-port").value};
function currentObsConfig(){
 return {host:$("obs-websocket-host").value.trim(),port:$("obs-websocket-port").value,password:$("obs-websocket-password").value};
}
function updateObsConfigEditState(){
 const current=currentObsConfig(),saved=savedObsConfig;
 const baseline=saved||initialObsConfig;
 const dirty=current.host!==baseline.host||current.port!==String(baseline.port)||current.password!=="";
 $("obs-config-save").disabled=!dirty;
 $("obs-config-refresh").textContent=dirty?"Discard edits & refresh":"Refresh saved settings";
 if(dirty)announceStatus("obs-config-status","Unsaved OBS connection edits. Saving host/port and any new password is separate from testing; refresh will ask before discarding these edits.");
 return dirty;
}
$("obs-config-save").disabled=true;
["obs-websocket-host","obs-websocket-port","obs-websocket-password"].forEach(id=>$(id).addEventListener("input",updateObsConfigEditState));
let obsConfigOperationBusy=false;
let obsConfigRefreshConfirming=false;
let obsConfigClearConfirming=false;
function renderObsConfigOperationState(){
 const busy=obsConfigOperationBusy||obsConfigRefreshConfirming||obsConfigClearConfirming;
 ["obs-websocket-host","obs-websocket-port","obs-websocket-password"].forEach(id=>$(id).disabled=busy);
 ["obs-config-refresh","obs-config-save","obs-config-clear","obs-config-test"].forEach(id=>$(id).disabled=busy);
 document.querySelector(".obs-connection-settings")?.setAttribute("aria-busy",String(busy));
 if(!busy)updateObsConfigEditState();
}
async function refreshObsConfig({discard=false,afterOperation=false}={}){
 if((obsConfigOperationBusy&&!afterOperation)||obsConfigRefreshConfirming||obsConfigClearConfirming)return false;
 if(!afterOperation&&updateObsConfigEditState()&&!discard){
  const requestedEditorSnapshot=JSON.stringify(["obs-websocket-host","obs-websocket-port","obs-websocket-password"].map(id=>$(id).value));
  const requestedBaselineSnapshot=JSON.stringify(savedObsConfig);
  obsConfigRefreshConfirming=true;renderObsConfigOperationState();
  let confirmed=false,confirmationError=null;
  try{confirmed=await window.LocalCastUI.confirmAction("Discard the unsaved OBS host, port or password entry and reload the saved settings?")}
  catch(error){confirmationError=error}
  finally{obsConfigRefreshConfirming=false;renderObsConfigOperationState()}
  if(confirmationError){announceStatus("obs-config-status","OBS refresh confirmation failed: "+confirmationError.message+" Your current entries were preserved; retry refresh when ready.");return false}
  if(!confirmed)return false;
  const currentEditorSnapshot=JSON.stringify(["obs-websocket-host","obs-websocket-port","obs-websocket-password"].map(id=>$(id).value));
  if(currentEditorSnapshot!==requestedEditorSnapshot||JSON.stringify(savedObsConfig)!==requestedBaselineSnapshot){
   announceStatus("obs-config-status","OBS refresh cancelled because the editor or saved baseline changed while discard confirmation was open. Your current entries were preserved.");
   updateObsConfigEditState();
   return false;
  }
 }
 if(!afterOperation)obsConfigOperationBusy=true;
 renderObsConfigOperationState();
 try{
  const result=await api("/api/v1/obs/status");
  if(!result||typeof result.host!=="string"||!Number.isInteger(result.port)||result.port<1||result.port>65535||typeof result.password_configured!=="boolean"||typeof result.password_source!=="string"||typeof result.source!=="string"||typeof result.credential_revision!=="string"||!result.credential_revision)throw new Error("The OBS configuration response has an invalid shape.");
  $("obs-websocket-host").value=result.host||"";
  $("obs-websocket-port").value=String(result.port||4455);
  $("obs-websocket-password").value="";
  savedObsConfig={host:result.host||"",port:result.port||4455,password_configured:result.password_configured,password_source:result.password_source,source:result.source,credential_revision:result.credential_revision};
  announceStatus("obs-config-status","Saved OBS settings loaded · "+(result.password_source==="dashboard"&&result.password_configured?"dashboard password stored securely":result.password_source==="environment"?"environment password fallback configured":"no password stored")+". Source: "+result.source+". Saved host/port credentials do not prove OBS is currently reachable; use Test OBS connection to verify the live WebSocket connection.");
  return true;
 }catch(error){announceStatus("obs-config-status","OBS settings unavailable: "+error.message+" Your current editor contents were retained.");return false}
 finally{if(!afterOperation)obsConfigOperationBusy=false;renderObsConfigOperationState()}
}
$("obs-config-refresh").onclick=()=>refreshObsConfig();
$("obs-config-save").onclick=async()=>{
 if(obsConfigOperationBusy||obsConfigClearConfirming||obsConfigRefreshConfirming)return;
 const host=$("obs-websocket-host").value.trim(),port=Number($("obs-websocket-port").value),password=$("obs-websocket-password").value;
 if(!Number.isInteger(port)||port<1||port>65535){announceStatus("obs-config-status","OBS port must be a whole number from 1 to 65535.");updateObsConfigEditState();return}
 obsConfigOperationBusy=true;renderObsConfigOperationState();
 let hostPortSubmitted=false,hostPortSaved=false,credentialSubmitted=false,credentialSaved=false,reconciliationSubmitted=false;
 try{
  const obsExpectedValues={};
  for(const key of ["obs_websocket_host","obs_websocket_port"]){
   const saved=advancedSettings.find(item=>item.key===key);
   if(!advancedSettingsBaselineKnown||!saved||typeof saved.is_set!=="boolean")throw new Error("The saved OBS host/port baseline is unavailable. Refresh the Advanced settings inventory before saving.");
   obsExpectedValues[key]={is_set:saved.is_set,value:saved.is_set?saved.value:null};
  }
  const hostPortSavePromise=api("/api/v1/settings/bulk",{method:"POST",body:JSON.stringify({changes:{obs_websocket_host:host,obs_websocket_port:port},reset_keys:[],expected_values:obsExpectedValues})});
  hostPortSubmitted=true;
  const settingsResult=await hostPortSavePromise;
  if(!settingsResult||settingsResult.saved!==true||!Array.isArray(settingsResult.changed_keys)||!["obs_websocket_host","obs_websocket_port"].every(key=>settingsResult.changed_keys.includes(key)))throw new Error("The server did not confirm both OBS host and port settings.");
  hostPortSaved=true;
  if(savedObsConfig)savedObsConfig={...savedObsConfig,host,port};
  // Host/port are a separate committed mutation from the optional password.
  // Advance their canonical inventory baseline immediately so a later
  // credential/reconciliation failure cannot leave the next endpoint save
  // comparing against the pre-save values.
  advancedSettings=advancedSettings.map(item=>item.key==="obs_websocket_host"?{...item,is_set:true,value:host}:item.key==="obs_websocket_port"?{...item,is_set:true,value:port}:item);
  if(password!==""){
   if(!savedObsConfig||!savedObsConfig.credential_revision)throw new Error("The saved OBS credential baseline is unavailable. Refresh OBS settings before replacing the password.");
   const credentialSavePromise=api("/api/v1/obs/credentials",{method:"POST",body:JSON.stringify({password,expected_revision:savedObsConfig?.credential_revision})});
   credentialSubmitted=true;
   const result=await credentialSavePromise;
   if(!result||result.saved!==true||result.password_configured!==true||typeof result.credential_revision!=="string"||!result.credential_revision)throw new Error("The credential endpoint did not confirm a configured password and its new revision.");
   savedObsConfig={...savedObsConfig,host,port,password_configured:true,password_source:"dashboard",credential_revision:result.credential_revision};
   credentialSaved=true;
  }else credentialSaved=true;
  const reconciliationPromise=api("/api/v1/obs/reconcile",{method:"POST",body:JSON.stringify({})});
  reconciliationSubmitted=true;
  const reconciliation=await reconciliationPromise;
  if(!reconciliation||typeof reconciliation.scheduled!=="boolean"||typeof reconciliation.detail!=="string")throw new Error("The OBS reconciliation response could not be verified.");
  announceStatus("obs-config-status","OBS host and port saved. "+(password!==""?"New password stored securely.":"Existing saved password was kept.")+" "+reconciliation.detail+" Saving/reconciling configuration is separate from a successful live connection test; use Test OBS connection to confirm reachability.");
  await refreshObsConfig({discard:true,afterOperation:true});await refreshAdvancedSettings();
 }catch(error){
  if(!hostPortSaved)hostPortSubmitted=hostPortSubmitted||error.requestSubmitted===true;
  else if(password!==""&&!credentialSaved)credentialSubmitted=credentialSubmitted||error.requestSubmitted===true;
  else if(hostPortSaved&&!reconciliationSubmitted)reconciliationSubmitted=error.requestSubmitted===true;
  let outcome="";
  if(hostPortSubmitted||credentialSubmitted){
   try{
    const canonical=await api("/api/v1/obs/status");
    if(!canonical||typeof canonical.host!=="string"||!Number.isInteger(canonical.port)||canonical.port<1||canonical.port>65535||typeof canonical.password_configured!=="boolean"||typeof canonical.password_source!=="string"||typeof canonical.source!=="string"||typeof canonical.credential_revision!=="string"||!canonical.credential_revision)throw new Error("The OBS status response has an invalid shape.");
    savedObsConfig={host:canonical.host,port:canonical.port,password_configured:canonical.password_configured,password_source:canonical.password_source,source:canonical.source,credential_revision:canonical.credential_revision};
    const endpointMatches=canonical.host===host&&canonical.port===port;
    const hostPortConflict=error.status===409&&!hostPortSaved;
    const credentialConflict=error.status===409&&credentialSubmitted&&!credentialSaved;
    outcome=hostPortConflict?"The host/port save was rejected because another editor changed the saved OBS endpoint after this editor loaded it. No host/port values from this request were applied.":endpointMatches?"Canonical read-back confirms the submitted OBS host and port are saved.":"Canonical read-back differs from the submitted OBS host and port; inspect the saved endpoint before retrying.";
    if(hostPortConflict)advancedSettingsBaselineKnown=false;
    if(credentialSubmitted)outcome+=credentialConflict?" The credential replacement was rejected because another editor changed the saved credential. No password from this request was applied.":" The password endpoint was submitted, but status exposes only whether a password is configured—not whether it matches the new secret, so credential persistence remains unverified"+(canonical.password_configured?". A password is configured.":". No password is currently reported as configured.")+".";
    else if(password==="")outcome+=" No password change was submitted; the existing credential was left untouched.";
    if(reconciliationSubmitted)outcome+=" OBS configuration reconciliation was submitted, but its acknowledgement was not confirmed; inspect/retry reconciliation after refreshing saved settings.";
    else if(hostPortSaved)outcome+=" OBS configuration reconciliation was not submitted; the saved endpoint/credential values remain saved, but runtime reconciliation still needs attention.";
   }catch(readError){outcome=" Canonical OBS read-back also failed ("+readError.message+"); the saved endpoint/credential outcome remains unknown. Do not retry until saved status can be refreshed."}
  }
  const progress=hostPortSaved?(credentialSaved?"OBS settings were saved, but reconciliation or follow-up refresh failed.":"OBS host and port were acknowledged, but the password step did not complete."):hostPortSubmitted?"The OBS host/port save was submitted but not acknowledged.":"No OBS host/port save was submitted.";
  announceStatus("obs-config-status",progress+" "+outcome+" "+error.message+" Your current editor values were preserved; refresh saved settings before retrying.");
 }finally{obsConfigOperationBusy=false;renderObsConfigOperationState()}
};
$("obs-config-clear").onclick=async()=>{
 if(obsConfigOperationBusy||obsConfigClearConfirming||obsConfigRefreshConfirming)return;
 if(updateObsConfigEditState()){
  announceStatus("obs-config-status","OBS password clearing is blocked while host, port or password edits are unsaved. Save the connection changes or discard them with Refresh saved settings before clearing the saved password; no editor values were changed.");
  return;
 }
 if(!savedObsConfig||!savedObsConfig.credential_revision){announceStatus("obs-config-status","The saved OBS credential baseline is unavailable. Refresh OBS settings before clearing the password.");return}
 const requestedCredentialRevision=savedObsConfig.credential_revision;
 obsConfigClearConfirming=true;renderObsConfigOperationState();
 let confirmed=false;
 try{confirmed=await window.LocalCastUI.confirmAction("Clear the saved OBS WebSocket password? OBS authentication may then fail if a password is required.")}
 catch(error){announceStatus("obs-config-status","OBS password clearing was cancelled because confirmation failed: "+error.message);return}
 finally{obsConfigClearConfirming=false;renderObsConfigOperationState()}
 if(!confirmed)return;
 if(obsConfigOperationBusy||!savedObsConfig||savedObsConfig.credential_revision!==requestedCredentialRevision){announceStatus("obs-config-status","OBS password clearing was cancelled because the saved credential changed while confirmation was open. Refresh saved OBS settings before trying again.");return}
 obsConfigOperationBusy=true;renderObsConfigOperationState();
 let clearSubmitted=false,clearAcknowledged=false,reconciliationSubmitted=false;
 try{
  const clearPromise=api("/api/v1/obs/credentials",{method:"POST",body:JSON.stringify({clear:true,expected_revision:savedObsConfig?.credential_revision})});
  clearSubmitted=true;
  const result=await clearPromise;
  if(!result||result.saved!==true||typeof result.password_configured!=="boolean"||typeof result.credential_revision!=="string"||!result.credential_revision)throw new Error("The server did not confirm the credential update and its new revision.");
  savedObsConfig={...savedObsConfig,password_configured:result.password_configured,password_source:result.password_configured?"environment":"none",credential_revision:result.credential_revision};
  clearAcknowledged=true;
  const reconciliationPromise=api("/api/v1/obs/reconcile",{method:"POST",body:JSON.stringify({})});
  reconciliationSubmitted=true;
  const reconciliation=await reconciliationPromise;
  if(!reconciliation||typeof reconciliation.scheduled!=="boolean"||typeof reconciliation.detail!=="string")throw new Error("OBS reconciliation could not be confirmed.");
  $("obs-websocket-password").value="";
  announceStatus("obs-config-status","Saved OBS dashboard password cleared. "+reconciliation.detail+" "+(result.password_configured?"An environment password fallback remains configured.":"No OBS password is reported as configured."));
  await refreshObsConfig({discard:true,afterOperation:true});
 }catch(error){
  let outcome="";
  if(clearSubmitted){
   try{
    const canonical=await api("/api/v1/obs/status");
    if(!canonical||typeof canonical.host!=="string"||!Number.isInteger(canonical.port)||canonical.port<1||canonical.port>65535||typeof canonical.password_configured!=="boolean"||typeof canonical.password_source!=="string"||typeof canonical.source!=="string"||typeof canonical.credential_revision!=="string"||!canonical.credential_revision)throw new Error("The OBS status response has an invalid shape.");
    savedObsConfig={host:canonical.host,port:canonical.port,password_configured:canonical.password_configured,password_source:canonical.password_source,source:canonical.source,credential_revision:canonical.credential_revision};
    if(canonical.password_source==="dashboard"){
     outcome="Canonical read-back reports a dashboard-stored password is still present; the clear operation is not reflected in saved status. Do not retry until you have reviewed the credential state.";
    }else if(canonical.password_source==="environment"){
     outcome="Canonical read-back confirms the dashboard-stored password is cleared; an environment password fallback remains configured.";
    }else if(canonical.password_source==="none"){
     outcome="Canonical read-back confirms no OBS password is configured.";
    }else{
     outcome="Canonical read-back reports an unrecognised password source ("+canonical.password_source+"); credential-clear outcome remains uncertain.";
    }
   }catch(readError){outcome=" Canonical OBS status read-back also failed ("+readError.message+"); credential-clear outcome remains unknown. Do not retry until saved status can be refreshed."}
  }
  $("obs-websocket-password").value="";
  announceStatus("obs-config-status",(error.status===409?"The OBS password clear was rejected because another editor changed the saved credential. No clear was applied.":clearAcknowledged?(reconciliationSubmitted?"The OBS dashboard password clear was acknowledged, but reconciliation was submitted without a confirmed acknowledgement or the follow-up refresh failed.":"The OBS dashboard password clear was acknowledged, but reconciliation was not submitted or the follow-up refresh failed."):"The OBS password-clear request was submitted but not acknowledged.")+" "+outcome+" "+error.message);
 }finally{obsConfigOperationBusy=false;renderObsConfigOperationState()}
};
$("obs-config-test").onclick=async()=>{
 if(obsConfigOperationBusy||obsConfigClearConfirming||obsConfigRefreshConfirming)return;
 const host=$("obs-websocket-host").value.trim(),port=Number($("obs-websocket-port").value),password=$("obs-websocket-password").value;
 if(!host){announceStatus("obs-config-status","Enter the OBS host or IP address before testing.");return}
 if(!Number.isInteger(port)||port<1||port>65535){announceStatus("obs-config-status","OBS port must be a whole number from 1 to 65535.");return}
 obsConfigOperationBusy=true;renderObsConfigOperationState();
 announceStatus("obs-config-status","Connecting to OBS WebSocket and requesting stream status…");
 try{
  const payload={host,port};if(password!=="")payload.password=password;
  const result=await api("/api/v1/obs/test",{feedback:false,method:"POST",body:JSON.stringify(payload)});
  if(!result||typeof result.stream_state!=="string")throw new Error("The OBS test response could not be verified.");
  announceStatus("obs-config-status","OBS WebSocket connected successfully · stream is "+result.stream_state+". The test did not change OBS or stream state. "+(updateObsConfigEditState()?"Unsaved editor changes remain; save them separately.":""));
 }catch(error){announceStatus("obs-config-status","OBS connection failed: "+error.message+(updateObsConfigEditState()?" Unsaved editor changes remain.":""))}
 finally{obsConfigOperationBusy=false;renderObsConfigOperationState()}
};
let savedConfigTransferDraft="";
function pendingConfigurationEditorEdits({includeTransferDraft=true,includeImportPreparation=true}={}){
 const pending=[];
 const add=(label,dirty)=>{if(dirty)pending.push(label)};
 if(includeTransferDraft)add("Configuration import/export JSON draft",$("config-transfer-json").value.trim()!==""&&$("config-transfer-json").value!==savedConfigTransferDraft);
 add("Personality and response defaults",savedPersonalityEditor!==null&&JSON.stringify(readPersonalityEditor())!==JSON.stringify(savedPersonalityEditor));
 add("Offline Test Mode",savedOfflineMode!==null&&$("offline-mode").checked!==savedOfflineMode);
 add("Aggregate analytics preference",savedAnalyticsEnabled!==null&&$("analytics-enabled").checked!==savedAnalyticsEnabled);
 add("Streamer.bot connection",savedStreamerBotConnectionState!==null&&currentStreamerBotConnectionState()!==savedStreamerBotConnectionState);
 add("OBS connection",(()=>{const current=currentObsConfig(),baseline=savedObsConfig||initialObsConfig;return current.host!==baseline.host||current.port!==String(baseline.port)||current.password!==""})());
  add("Network allowlist",networkAllowlistBaseline!==null&&JSON.stringify(readNetworkAllowlistEditor())!==JSON.stringify(networkAllowlistBaseline));
 add("Character guidance",savedCharacterGuidance!==null&&$("custom-instructions").value!==savedCharacterGuidance);
 add("Viewer retention",savedViewerRetention!==null&&Number($("viewer-memory-retention").value)!==savedViewerRetention);
 add("Model identifier",savedModelIdentifier!==null&&$("model-id").value.trim()!==savedModelIdentifier);
 add("Inference timeout",savedInferenceTimeout!==null&&Number($("inference-timeout").value)!==savedInferenceTimeout);
 add("Viewer profile notes",currentViewerEditorState()!==savedViewerEditorState);
 add("Viewer deletion target (Advanced privacy operation)",Boolean($("viewer-delete-id")?.value.trim()));
 add("Character continuity",savedContinuityState!==null&&currentContinuityState()!==savedContinuityState);
 add("Stream event subscriptions and reactions",savedStreamEventSettings!==null&&currentStreamEventSettings()!==savedStreamEventSettings);
 add("Stream safeguards and proactive behaviour",savedStreamBehaviourSettings!==null&&currentStreamBehaviourSettings()!==savedStreamBehaviourSettings);
 add("Guarded action settings",savedActionSettings!==null&&currentActionSettings()!==savedActionSettings);
 add("Character profile",characterProfileIsDirty());
 add("Prompt laboratory",savedPromptLabState!==null&&currentPromptLabState()!==savedPromptLabState);
 add("Central permissions",savedPermissionValues!==null&&permissionControlIds.some(id=>$(id).checked!==savedPermissionValues[id]));
 add("Hardware and inference allocation",hasPendingHardwareEdits());
 add("Configuration profile draft",profileEditorDirty());
 add("Advanced settings",pendingAdvancedSettingChanges().length>0);
 add("Next-startup model selection",window.LocalCastModelManager.hasPendingSelectionEdits());
 add("Per-model inference overrides",window.LocalCastModelManager.hasPendingEdits());
 add("Automatic backup schedule",backupScheduleDirty());
 const activeSaveButtons=Array.from(document.querySelectorAll("[data-saving='true']"));
 // Background reads, telemetry refreshes and non-mutating previews may finish while another workspace is open.
 // Only block navigation for writes, destructive/system operations, and explicit import/restore workflows.
 const navigationMutationBusy=configurationImportStarting||configurationImportBusy||networkAllowlistSaveBusy||dashboardTokenRotationBusy||runtimeControlBusy||offlineModeSaving||analyticsSaving||analyticsDeleting||viewerDigestMutationInFlight||characterLibraryMutationInFlight||promptDraftMutationInFlight||modelIdentifierSaving||inferenceTimeoutSaving||personalitySaveBusy||streamEventSaveBusy||streamBehaviourSaveBusy||actionSettingsSaveBusy||viewerSaveBusy||viewerDeleteBusy||continuitySaveBusy||hardwareOperationBusy||permissionSaveBusy||emergencyStopMutationBusy||profileOperationBusy||backupScheduleSaving||backupCreateInFlight||backupRestoreInFlight||setupMutationBusy||advancedSettingsSaving||continuityResetBusy||migrationApplyBusy||activeSaveButtons.length>0;
 add("An editor save, import, restore or system change is still in progress",navigationMutationBusy);
 return pending;
}
let configurationImportBusy=false,configurationImportStarting=false;
function setConfigurationImportBusy(busy){
 const wasBusy=configurationImportBusy;
 configurationImportBusy=busy;
 document.querySelectorAll("[data-workspace-panel] input,[data-workspace-panel] select,[data-workspace-panel] textarea,[data-workspace-panel] button").forEach(control=>{
  if(control.id==="emergency-stop-toggle")return;
  if(busy){
   if(!control.hasAttribute("data-import-disabled-state"))control.setAttribute("data-import-disabled-state",control.disabled?"true":"false");
   control.disabled=true;
  }else if(control.hasAttribute("data-import-disabled-state")){
   control.disabled=control.getAttribute("data-import-disabled-state")==="true";
   control.removeAttribute("data-import-disabled-state");
  }
 });
 if(wasBusy&&!busy){
  updateModelIdentifierState();updateInferenceTimeoutState();updateCharacterGuidanceSaveState();updateViewerRetentionSaveState();
  updateStreamerBotConnectionEditState();updateActionSettingsSaveState();updateOfflineModeSaveState();updateViewerEditorState();
  updateContinuityEditState();updateStreamEventSaveState();updateStreamBehaviourSaveState();updatePersonalityEditorState();
  updateObsConfigEditState();updateCharacterProfileEditState();updatePromptLabEditState();renderProfileEditorState();
  updatePermissionEditState();renderBackupScheduleState();applyHardwareTuningMode();
  if(typeof window.hardwareApplyPending==="boolean")$("hardware-apply-now").disabled=!window.hardwareApplyPending;
  window.LocalCastModelManager?.updateEditorState?.();
 }
}
function validateConfigImportApplyAcknowledgement(result,expectedSummary){if(!result||typeof result!=="object"||Array.isArray(result)||result.imported!==true||typeof result.safety_checkpoint!=="string"||!result.safety_checkpoint.trim()||typeof result.restart_required!=="boolean"||result.restart_required!==expectedSummary.requires_runtime_restart||!isValidConfigImportSummary(result.summary,{requireRuntimeRestart:true})||JSON.stringify(result.summary)!==JSON.stringify(expectedSummary))return false;const summary=result.summary,requiresManualApply=summary.requires_runtime_restart||summary.changed_hardware.length>0||summary.model_reload_required,expectedMode=requiresManualApply?"manual_apply":"next_consumption";let description;if(summary.requires_runtime_restart||summary.changed_hardware.length){description="Configuration package imported and saved. Changed settings: "+(summary.changed_settings.join(", ")||"none")+"; hardware changes: "+(summary.changed_hardware.join(", ")||"none")+"; character profile: "+(summary.character_profile_changed?"replaced":"unchanged")+"; per-model inference parameters: "+(summary.model_parameters_changed?"replaced":"unchanged")+". No service was restarted automatically. Review the affected services and explicitly apply/restart where required.";}else if(summary.model_reload_required){description="Configuration package imported and saved. The selected model changed; reload the imported model in Model Management before expecting inference to use it. No service restart was required or performed.";}else{description="Configuration package imported and saved. Changes are available at their normal setting-consumption boundaries; no service restart was required and none was performed.";}const info=result.apply_info,entry=info&&typeof info==="object"&&!Array.isArray(info)&&Object.keys(info).length===1?info.configuration_import:null;if(!entry||typeof entry!=="object"||Array.isArray(entry)||Object.keys(entry).sort().join(",")!=="description,mode"||entry.mode!==expectedMode||entry.description!==description||!Array.isArray(result.restart_required_settings)||JSON.stringify(result.restart_required_settings)!==JSON.stringify(summary.restart_required))return false;const dependencies=result.restart_dependency_services;if(!dependencies||typeof dependencies!=="object"||Array.isArray(dependencies)||Object.keys(dependencies).length!==Object.keys(summary.restart_dependency_services).length)return false;return Object.entries(summary.restart_dependency_services).every(([key,value])=>Object.hasOwn(dependencies,key)&&dependencies[key]===value)}
function isValidConfigImportSummary(summary,{requireRuntimeRestart=false}={}){if(!summary||typeof summary!=="object"||Array.isArray(summary))return false;const validNames=values=>Array.isArray(values)&&values.every(value=>typeof value==="string"&&value.length>0&&value===value.trim())&&new Set(values).size===values.length; if(!validNames(summary.changed_settings)||!validNames(summary.changed_hardware)||!validNames(summary.restart_required)||typeof summary.character_profile_changed!=="boolean"||typeof summary.model_parameters_changed!=="boolean"||typeof summary.model_reload_required!=="boolean"||summary.model_reload_required!==summary.changed_settings.includes("model"))return false;const services=summary.restart_dependency_services;if(!services||typeof services!=="object"||Array.isArray(services))return false;const restartKeys=[...summary.restart_required].sort();if(Object.keys(services).sort().join("|")!==restartKeys.join("|"))return false;for(const key of restartKeys){const expected=key==="model"||summary.changed_hardware.includes(key)?"llama.cpp inference service":"chatbot runtime";if(typeof services[key]!=="string"||services[key]!==expected)return false;}if(requireRuntimeRestart&&typeof summary.requires_runtime_restart!=="boolean")return false;return !requireRuntimeRestart||summary.requires_runtime_restart===(restartKeys.length>0);}
async function previewConfigImport(){
 const sourceText=$("config-transfer-json").value;
 const packageData=JSON.parse(sourceText);
 const preview=await api("/api/v1/config/import",{feedback:false,method:"POST",body:JSON.stringify({action:"preview",package:packageData})});
 if($("config-transfer-json").value!==sourceText)throw new Error("The import JSON changed while its preview was being checked. Review the current draft and preview it again.");
 const summary=preview&&preview.summary;
 if(!isValidConfigImportSummary(summary,{requireRuntimeRestart:true})||preview.secret_fields_excluded!==true||typeof preview.base_fingerprint!=="string"||!/^[a-f0-9]{64}$/.test(preview.base_fingerprint))throw new Error("The import preview response is incomplete or invalid.");
 $("config-transfer-summary").textContent=
  "Changed settings: "+(summary.changed_settings.join(", ")||"none")+
  "\
Changed hardware: "+(summary.changed_hardware.join(", ")||"none")+
  "\
Character profile: "+(summary.character_profile_changed?"will be replaced":"unchanged")+
  "\
Per-model inference parameters: "+(summary.model_parameters_changed?"will be replaced":"unchanged")+
  "\
Model reload required: "+(summary.model_reload_required?"YES — select/reload the imported model in Model Management":"No")+
  "\
Restart/apply required: "+(summary.requires_runtime_restart?"YES":"No")+
  "\
Restart keys: "+(summary.restart_required.join(", ")||"none")+
  "\
Affected services: "+(Object.entries(summary.restart_dependency_services||{}).map(([key,service])=>key+" → "+service).join(", ")||"none")+"\
Secret fields excluded: yes";
 return {packageData,summary,baseFingerprint:preview.base_fingerprint,sourceText};
}
$("config-export").onclick=async()=>{
 try{const originalDraft=$("config-transfer-json").value;const result=await api("/api/v1/config/export");if(!result||result.schema_version!==1||!result.settings||typeof result.settings!=="object"||!result.hardware||typeof result.hardware!=="object"||!result.character_profile||typeof result.character_profile!=="object"||!result.model_parameters||typeof result.model_parameters!=="object")throw new Error("The configuration export response is incomplete or invalid.");if($("config-transfer-json").value!==originalDraft){announceStatus("config-transfer-status","Export is ready, but the JSON editor changed while the request was in progress. Your draft was preserved; export again when ready to replace it.");return;}const exportedText=JSON.stringify(result,null,2);$("config-transfer-json").value=exportedText;savedConfigTransferDraft=exportedText;announceStatus("config-transfer-status","Secret-filtered configuration export ready.")}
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
 if(configurationImportStarting||configurationImportBusy){announceStatus("config-transfer-status","A configuration import is already being prepared or applied. Wait for it to finish before starting another.");return;}
 configurationImportStarting=true;
 let importRequestSubmitted=false;
 try{
  const pending=pendingConfigurationEditorEdits({includeTransferDraft:false,includeImportPreparation:false});
  if(pending.length){
   announceStatus("config-transfer-status","Import blocked: save or discard these unsaved editors first: "+pending.join(", ")+". No configuration was changed.");
   return;
  }
  const preview=await previewConfigImport();
  const summary=preview.summary;
  const impact="Apply this configuration? Changed settings: "+summary.changed_settings.length+"; hardware changes: "+summary.changed_hardware.length+"; character profile: "+(summary.character_profile_changed?"will be replaced":"unchanged")+"; per-model inference parameters: "+(summary.model_parameters_changed?"will be replaced":"unchanged")+"; model reload: "+(summary.model_reload_required?"required after import":"not required")+". A verified safety backup will be created first. Affected services: "+(Object.entries(summary.restart_dependency_services||{}).map(([key,service])=>key+" → "+service).join(", ")||"none")+". No service restarts automatically.";
  if(!await window.LocalCastUI.confirmAction(impact))return;
  const confirmation=window.prompt("Type IMPORT CONFIGURATION to confirm.");
  if(confirmation!=="IMPORT CONFIGURATION")return;
  if($("config-transfer-json").value!==preview.sourceText){
   announceStatus("config-transfer-status","Import cancelled because the JSON draft changed during confirmation. Review the current draft and preview it again. No configuration was changed.");
   return;
  }
  const finalPending=pendingConfigurationEditorEdits({includeTransferDraft:false,includeImportPreparation:false});
  if(finalPending.length){
   announceStatus("config-transfer-status","Import cancelled because editor state changed during confirmation: "+finalPending.join(", ")+". Save or discard those changes, then preview again. No configuration was changed.");
   return;
  }
  setConfigurationImportBusy(true);
  const importPromise=api("/api/v1/config/import",{method:"POST",body:JSON.stringify({action:"apply",package:preview.packageData,confirmation,base_fingerprint:preview.baseFingerprint})});
  importRequestSubmitted=true;
  const result=await importPromise;
  if(!validateConfigImportApplyAcknowledgement(result,summary))throw new Error("The server response did not confirm a complete, internally consistent configuration-import acknowledgement. Refresh configuration state before retrying.");
  savedConfigTransferDraft=$("config-transfer-json").value;
  announceStatus("config-transfer-status","Configuration imported. Safety backup: "+result.safety_checkpoint+". "+(result.restart_required?"Some changes require a separate manual apply/restart; no service was restarted automatically.":"No service restart is required.")+(result.summary.model_reload_required?" The imported model selection still requires a separate model reload in Model Management.":""));
  $("config-transfer-summary").textContent=
   "Imported settings: "+(result.summary.changed_settings.join(", ")||"none")+
   "\
Changed hardware: "+(result.summary.changed_hardware.join(", ")||"none")+
   "\
Character profile: "+(result.summary.character_profile_changed?"replaced":"unchanged")+
   "\
Per-model inference parameters: "+(result.summary.model_parameters_changed?"replaced":"unchanged")+
   "\
Model reload required: "+result.summary.model_reload_required+
   "\
Manual apply/restart required: "+result.restart_required+
   "\
Affected services: "+(Object.entries(result.summary.restart_dependency_services||{}).map(([key,service])=>key+" → "+service).join(", ")||"none")+
   "\
Safety backup: "+result.safety_checkpoint;
  const reconciliation=[
   ["Hardware & inference",()=>refreshHardware({allowPending:true})],
   ["OBS connection",()=>refreshObsConfig({discard:true})],
   ["Aggregate analytics preference",()=>refreshAnalytics()],
   ["Central permissions",()=>refreshPermissions({discard:true})],
   ["Character profile",()=>refreshCharacterProfile({discard:true})],
   ["Per-model inference overrides",()=>refreshModelParameters({discard:true})],
   ["Saved configuration profiles",()=>refreshProfiles()],
   ["Advanced settings inventory",()=>refreshAdvancedSettings({allowPending:true})],
   ["Configuration overview",()=>refreshConfigurationOverview()]
  ];
  const [settingsReload,runtimeReload]=await Promise.allSettled([Promise.resolve().then(()=>loadSettings()),Promise.resolve().then(()=>refreshRuntime())]);
  const settled=await Promise.allSettled(reconciliation.map(([,refresh])=>Promise.resolve().then(refresh)));
  const failed=[...(settingsReload.status!=="fulfilled"?["Global settings"]:[]),...(runtimeReload.status!=="fulfilled"||runtimeReload.value!==true?["Runtime status"]:[]),...reconciliation.filter(([,],index)=>settled[index].status!=="fulfilled"||settled[index].value!==true).map(([label])=>label)];
  if(failed.length){
   announceStatus("config-transfer-status","Configuration imported successfully, but some editor refreshes could not be confirmed: "+failed.join(", ")+". The import was not rolled back. Use each listed editor's Refresh control to reconcile its displayed values before further edits. Review diagnostics and any separately required restart.");
  }else{
   announceStatus("config-transfer-status","Configuration imported and all affected editor refreshes were confirmed. Review hardware, model overrides and diagnostics before applying any separately required restart.");
  }
 }catch(error){
  importRequestSubmitted=importRequestSubmitted||error.requestSubmitted===true;
  if(!importRequestSubmitted){
   announceStatus("config-transfer-status","Import was not submitted: "+error.message);
  }else{
   try{
    const reconciled=await previewConfigImport();
    const summary=reconciled.summary;
    const matches=summary.changed_settings.length===0&&summary.changed_hardware.length===0
     &&summary.character_profile_changed===false&&summary.model_parameters_changed===false;
    if(!matches){
     announceStatus("config-transfer-status","The import request was submitted but its result is uncertain. Canonical read-back still differs from the package: settings "+(summary.changed_settings.join(", ")||"none")+", hardware "+(summary.changed_hardware.join(", ")||"none")+", character profile "+(summary.character_profile_changed?"differs":"matches")+", per-model parameters "+(summary.model_parameters_changed?"differ":"match")+". Do not retry yet; inspect configuration and backup history, then preview again.");
    }else{
     savedConfigTransferDraft=$("config-transfer-json").value;
     const reconciliation=[
      ["Hardware & inference",()=>refreshHardware({allowPending:true})],
      ["OBS connection",()=>refreshObsConfig({discard:true})],
      ["Aggregate analytics preference",()=>refreshAnalytics()],
      ["Central permissions",()=>refreshPermissions({discard:true})],
      ["Character profile",()=>refreshCharacterProfile({discard:true})],
      ["Per-model inference overrides",()=>refreshModelParameters({discard:true})],
      ["Saved configuration profiles",()=>refreshProfiles()],
      ["Advanced settings inventory",()=>refreshAdvancedSettings({allowPending:true})],
      ["Configuration overview",()=>refreshConfigurationOverview()]
     ];
     const [settingsReload,runtimeReload]=await Promise.allSettled([Promise.resolve().then(()=>loadSettings()),Promise.resolve().then(()=>refreshRuntime())]);
     const settled=await Promise.allSettled(reconciliation.map(([,refresh])=>Promise.resolve().then(refresh)));
     const refreshFailed=[...(settingsReload.status!=="fulfilled"?["global settings"]:[]),...(runtimeReload.status!=="fulfilled"||runtimeReload.value!==true?["runtime status"]:[]),...reconciliation.filter(([,],index)=>settled[index].status!=="fulfilled"||settled[index].value!==true).map(([label])=>label)];
     announceStatus("config-transfer-status","The submitted import response was lost, but canonical read-back now matches the package across settings, hardware, character profile and per-model parameters. The imported state is reconciled, but the safety-checkpoint filename and transaction acknowledgement are unavailable. "+(refreshFailed.length?"Some editor refreshes remain unconfirmed: "+refreshFailed.join(", ")+".":"Editor refreshes were confirmed.")+" Inspect backup history before any retry; review separately required manual apply/restarts.");
    }
   }catch(reconcileError){
    announceStatus("config-transfer-status","The import request was submitted but its outcome remains unknown; canonical read-back failed: "+reconcileError.message+". Do not retry until configuration and backup history have been inspected.");
   }
  }
 }
 finally{setConfigurationImportBusy(false);configurationImportStarting=false}
};
async function refreshGpuTelemetry(){
 if(!hasDashboardSession()||$("dashboard").classList.contains("hidden")||gpuTelemetryRefreshInFlight)return;
 gpuTelemetryRefreshInFlight=true;
 const root=$("hardware-gpu-telemetry");
 try{
  const result=await api("/api/v1/hardware/telemetry");
  const metricKeys=["utilization_gpu_pct","memory_used_mb","memory_total_mb","temperature_c","power_draw_w","power_limit_w"];
  if(!result||!Array.isArray(result.gpus)||result.gpus.some(gpu=>!gpu||typeof gpu.uuid!=="string"||!gpu.uuid||metricKeys.some(key=>gpu[key]!==null&&gpu[key]!==undefined&&!Number.isFinite(gpu[key]))))throw new Error("The GPU telemetry response has an invalid shape.");
  const fragment=document.createDocumentFragment(),selected=new Set((detectedHardware&&detectedHardware.desired&&Array.isArray(detectedHardware.desired.inference_gpu_uuids)?detectedHardware.desired.inference_gpu_uuids:[]));
  const gpus=result.gpus;
  if(!gpus.length){
   const empty=document.createElement("p");empty.className="muted";
   empty.textContent="No NVIDIA GPUs are present in the host inventory. Refresh host GPU discovery if this is unexpected.";
   fragment.appendChild(empty);
  }
  gpus.forEach(gpu=>{
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("strong");title.textContent=gpu.name||gpu.uuid;card.appendChild(title);
   const usage=document.createElement("p");usage.className="muted";
   usage.textContent="GPU utilisation: "+(gpu.utilization_gpu_pct==null?"N/A":gpu.utilization_gpu_pct.toFixed(0)+"%")+
    " · VRAM: "+(gpu.memory_used_mb==null?"N/A":gpu.memory_used_mb.toFixed(0)+" / "+(gpu.memory_total_mb==null?"N/A":gpu.memory_total_mb.toFixed(0))+" MiB");
   card.appendChild(usage);
   const thermal=document.createElement("p");thermal.className="muted";
   thermal.textContent="Temperature: "+(gpu.temperature_c==null?"N/A":gpu.temperature_c.toFixed(0)+" °C")+
    " · Power: "+(gpu.power_draw_w==null?"N/A":gpu.power_draw_w.toFixed(1)+" W")+
    (gpu.power_limit_w==null?"":" / "+gpu.power_limit_w.toFixed(1)+" W");
   card.appendChild(thermal);
   const status=document.createElement("p");status.className="muted";
   status.textContent="Telemetry: "+(gpu.telemetry_status||result.status||"unavailable");
   card.appendChild(status);
   const allocation=document.createElement("p");allocation.className="muted";
   allocation.textContent=selected.has(gpu.uuid)?"Selected for llama.cpp inference":"Not selected for inference · monitor only";
   card.appendChild(allocation);
   const uuid=document.createElement("p");uuid.className="muted";uuid.textContent=gpu.uuid;card.appendChild(uuid);
   fragment.appendChild(card);
  });
  root.replaceChildren(fragment);
  announceStatus("hardware-gpu-telemetry-status","Telemetry "+(result.status||"unavailable")+
   (result.age_seconds===null||result.age_seconds===undefined?"":" · sample "+result.age_seconds+"s ago")+
   " · live stream updates"+(result.error?" · "+result.error:""));
 }catch(error){
  announceStatus("hardware-gpu-telemetry-status","GPU telemetry unavailable: "+error.message+(root.childElementCount?" The previous telemetry snapshot remains displayed.":""));
 }finally{gpuTelemetryRefreshInFlight=false}
}
function hasPendingHardwareEdits(){
 if(!detectedHardware||!detectedHardware.desired)return false;
 const desired=detectedHardware.desired;
 const selected=[...$("hardware-gpu-list").querySelectorAll("input[type=checkbox]:checked")].map(item=>item.value).sort();
 const saved=(Array.isArray(desired.inference_gpu_uuids)?desired.inference_gpu_uuids:[]).slice().sort();
 return $("hardware-tuning").value!==(desired.tuning_mode||"automatic")
  ||$("hardware-mode").value!==desired.backend_mode
  ||JSON.stringify(selected)!==JSON.stringify(saved)
  ||Number($("hardware-threads").value)!==desired.cpu_threads
  ||Number($("hardware-gpu-layers").value)!==desired.gpu_layers
  ||Number($("hardware-context").value)!==desired.context_size
  ||Number($("hardware-parallel").value)!==desired.parallel;
}
async function refreshHardware({allowPending=false}={}){
 if(hardwareRefreshInFlight){announceStatus("hardware-status","Hardware refresh already in progress; the existing request remains authoritative.");return false}
 if(hardwareOperationBusy&&!allowPending){announceStatus("hardware-status","Hardware refresh paused while an inference operation is in progress.");return false}
 const hadPrevious=Boolean(detectedHardware);
 if(!allowPending&&hasPendingHardwareEdits()){announceStatus("hardware-status","Refresh paused: save the current inference edits first. Your unsaved hardware selections have been preserved.");return false}
 hardwareRefreshInFlight=true;updateHardwareOperationState();
 try{
  const result=await api("/api/v1/hardware",{timeoutMs:60000});
  const h=result&&result.hardware,desired=result&&result.desired;
  const seenGpuUuids=new Set();const validGpuInventory=Array.isArray(h?.gpus)&&h.gpus.every(gpu=>{if(!gpu||typeof gpu.uuid!=="string"||!/^GPU-[A-Za-z0-9-]+$/.test(gpu.uuid)||seenGpuUuids.has(gpu.uuid)||typeof gpu.name!=="string"||!gpu.name.trim()||gpu.name!==gpu.name.trim()||!Number.isFinite(gpu.memory_mb)||gpu.memory_mb<0||!Number.isFinite(gpu.memory_free_mb)||gpu.memory_free_mb<0||gpu.memory_free_mb>gpu.memory_mb)return false;seenGpuUuids.add(gpu.uuid);return true});const validGpuSelection=Array.isArray(desired?.inference_gpu_uuids)&&new Set(desired.inference_gpu_uuids).size===desired.inference_gpu_uuids.length&&desired.inference_gpu_uuids.every(uuid=>typeof uuid==="string"&&seenGpuUuids.has(uuid));if(!h||!h.cpu||typeof h.cpu.model!=="string"||!Number.isFinite(h.cpu.logical_cores)||!h.memory||!h.gpu||!h.recommendations||!validGpuInventory||!desired||!validGpuSelection||typeof result.restart_required!=="boolean"||(result.warnings!==undefined&&(!Array.isArray(result.warnings)||result.warnings.some(item=>typeof item!=="string")))){throw new Error("Hardware API returned an incomplete or malformed detection snapshot.");}
  const gpuList=$("hardware-gpu-list"),fragment=document.createDocumentFragment();
  h.gpus.forEach(gpu=>{
   const label=document.createElement("label");label.className="hardware-gpu-option";
   const check=document.createElement("input");check.type="checkbox";check.value=gpu.uuid;check.checked=(result.desired.inference_gpu_uuids||[]).includes(gpu.uuid);check.setAttribute("aria-label","Use "+gpu.name+" ("+gpu.uuid+") for inference");check.setAttribute("aria-describedby","hardware-gpu-assignment-help");check.title="Select this detected GPU for inference. This changes the desired assignment only; save and apply hardware settings to update llama.cpp.";
   const detail=document.createElement("span");detail.textContent=gpu.name+" · "+Math.round(gpu.memory_mb)+" MiB VRAM · "+Math.round(gpu.memory_free_mb)+" MiB free · "+gpu.uuid;
   label.append(check,detail);fragment.appendChild(label);
  });
  if(!h.gpus.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No host GPU inventory found. Run bash docker-detect-gpus.sh on the host, then refresh detection.";fragment.appendChild(empty);}
  gpuList.replaceChildren(fragment);

  detectedHardware={...h,desired:result.desired,applied:result.applied,restart_required:result.restart_required,apply_command:result.apply_command,selected_model:result.selected_model,warnings:result.warnings||[]};
  hardwareConfigurationKnown=true;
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
  ].join("
");
  $("hardware-tuning").value=result.desired.tuning_mode||"automatic";
  $("hardware-mode").value=result.desired.backend_mode;
  $("hardware-threads").value=result.desired.cpu_threads;
  $("hardware-gpu-layers").value=result.desired.gpu_layers;
  $("hardware-context").value=result.desired.context_size;$("hardware-parallel").value=result.desired.parallel;
  const cudaOption=$("hardware-mode").querySelector('option[value="cuda"]');cudaOption.disabled=!h.gpu.available;cudaOption.textContent=h.gpu.available?"CUDA GPU offload":"CUDA GPU offload (no supported GPU detected)";
  applyHardwareTuningMode();
  const applyState=result.restart_required===true?"YES":result.restart_required===false?"No":"Unknown";const applyDetail=result.restart_required===true?"
Apply with the button below.":result.restart_required===false?"":"
No confirmed applied baseline is available; refresh/review the applied configuration before assuming inference settings are current.";announceStatus("hardware-apply-status","Desired: "+JSON.stringify(result.desired)+"
Applied: "+JSON.stringify(result.applied)+"
Restart required: "+applyState+applyDetail);window.hardwareApplyPending=result.restart_required===true;$("hardware-apply-now").disabled=!window.hardwareApplyPending;const applyHelp=$("hardware-apply-help");if(applyHelp)applyHelp.textContent=window.hardwareApplyPending?"Unapplied inference changes are ready. Applying them restarts only llama.cpp; the chatbot backend is not restarted.":result.restart_required===false?"The applied configuration matches the saved settings.":"Apply status is unknown because no valid applied baseline is available; refresh/review hardware status before assuming settings are active.";
  announceStatus("hardware-status","Hardware profile loaded.");
  return true;
 }catch(error){hardwareConfigurationKnown=false;updateHardwareOperationState();announceStatus("hardware-status","Hardware detection failed: "+error.message+(hadPrevious?" The previous hardware configuration remains displayed but is not verified for further saves.":""));if(!hadPrevious)$("hardware-detection").textContent="Configuration unavailable. GPU telemetry remains separate. Retry detection after checking backend logs.";return false}
 finally{hardwareRefreshInFlight=false;updateHardwareOperationState()}
}
$("hardware-refresh").onclick=()=>refreshHardware();
$("hardware-recommend").onclick=()=>{
 if(hardwareOperationBusy||hardwareRefreshInFlight||!detectedHardware)return;
 $("hardware-tuning").value="automatic";
 const r=detectedHardware.recommendations;
 $("hardware-mode").value=r.backend_mode;$("hardware-threads").value=r.cpu_threads;
 $("hardware-gpu-layers").value=r.gpu_layers;$("hardware-context").value=r.context_size;$("hardware-parallel").value=r.parallel;
 applyHardwareTuningMode();
 announceStatus("hardware-status","Hardware-aware recommendations loaded into the editor as unsaved values. Save desired settings to persist them; apply separately to recreate llama.cpp when required.");
};
function applyHardwareTuningMode(){
 const automatic=$("hardware-tuning").value==="automatic";
 const modeHelp=$("hardware-mode-help");
 if(modeHelp){const gpuAvailable=detectedHardware?.gpu?.available===true;const modeMessage=!detectedHardware?"Refresh hardware detection to check CUDA availability.":!gpuAvailable?"CUDA is unavailable because no supported NVIDIA GPU is currently detected. CPU-only and automatic modes remain available.":automatic?"Automatic tuning selects the inference mode and locks the manual inference fields. Choose Manual to edit CPU threads, GPU layers, context size and parallel slots.":"Manual tuning is active. CUDA GPU offload is available because a supported NVIDIA GPU was detected.";modeHelp.textContent=modeMessage;}
 for(const id of ["hardware-mode","hardware-threads","hardware-gpu-layers","hardware-context","hardware-parallel"])$(id).disabled=automatic;
 const applyHelp=$("hardware-apply-help");if(applyHelp){applyHelp.textContent=window.hardwareApplyPending?"Unapplied inference changes are ready. Applying them restarts only llama.cpp; the chatbot backend is not restarted.":"No unapplied inference changes. Save desired settings first; this button becomes available only when the saved settings require an inference restart.";}
 if(automatic&&detectedHardware){
  const r=detectedHardware.recommendations;
  const selected=[...$("hardware-gpu-list").querySelectorAll("input[type=checkbox]:checked")];
  $("hardware-mode").value=selected.length?"cuda":"cpu";$("hardware-threads").value=r.cpu_threads;
  $("hardware-gpu-layers").value=selected.length?(Number(r.gpu_layers)>0?r.gpu_layers:99):0;$("hardware-context").value=r.context_size;
  $("hardware-parallel").value=r.parallel;
 }
 updateHardwareOperationState();
}
$("hardware-gpu-list").addEventListener("change",()=>{
 if($("hardware-tuning").value==="automatic")applyHardwareTuningMode();
});
$("hardware-tuning").onchange=()=>{
 if($("hardware-tuning").value==="manual"&&document.documentElement.dataset.configurationMode!=="advanced")document.dispatchEvent(new CustomEvent("localcast:reveal-advanced-settings"));
 applyHardwareTuningMode();
};
$("hardware-mode").onchange=()=>{
 if($("hardware-mode").value==="cpu")$("hardware-gpu-layers").value=0;
 else if($("hardware-mode").value==="cuda"&&Number($("hardware-gpu-layers").value)===0)$("hardware-gpu-layers").value=99;
};
function validateHardwareSaveAcknowledgement(result,submitted){const keys=["tuning_mode","backend_mode","inference_gpu_uuids","cpu_threads","gpu_layers","context_size","parallel"];if(!result||typeof result!=="object"||Array.isArray(result)||result.saved!==true||!result.desired||typeof result.desired!=="object"||Array.isArray(result.desired)||!result.applied||typeof result.applied!=="object"||Array.isArray(result.applied)||typeof result.restart_required!=="boolean")return false;const desired=result.desired;if(Object.keys(desired).sort().join("|")!==[...keys].sort().join("|")||keys.some(key=>key==="inference_gpu_uuids"? !Array.isArray(desired[key])||JSON.stringify(desired[key])!==JSON.stringify(submitted[key]):desired[key]!==submitted[key]))return false;const pending=result.restart_required,expectedRestart=pending?["inference_hardware"]:[];if(!Array.isArray(result.restart_required_settings)||JSON.stringify(result.restart_required_settings)!==JSON.stringify(expectedRestart))return false;const dependencies=result.restart_dependency_services;if(!dependencies||typeof dependencies!=="object"||Array.isArray(dependencies)||Object.keys(dependencies).sort().join("|")!==(pending?"inference_hardware":""))return false;if(pending&&dependencies.inference_hardware!=="llama.cpp inference service")return false;const info=result.apply_info,entry=info&&typeof info==="object"&&!Array.isArray(info)&&Object.keys(info).length===1?info.inference_hardware:null;const expectedMode=pending?"explicit_apply":"already_applied",expectedDescription=pending?"Desired inference hardware settings are saved but not yet applied. Use Apply inference settings to recreate only the llama.cpp inference service; the chatbot runtime is not restarted.":"The saved inference hardware settings already match the applied configuration; no service recreation is required.";return !!entry&&typeof entry==="object"&&!Array.isArray(entry)&&Object.keys(entry).sort().join("|")==="description|mode"&&entry.mode===expectedMode&&entry.description===expectedDescription}
$("hardware-save").onclick=async()=>{
 if(hardwareOperationBusy||hardwareRefreshInFlight||!hardwareConfigurationKnown)return;
 const button=$("hardware-save");hardwareOperationBusy=true;button.dataset.saving="true";updateHardwareOperationState();
 const payload={tuning_mode:$("hardware-tuning").value,backend_mode:$("hardware-mode").value,inference_gpu_uuids:[...$("hardware-gpu-list").querySelectorAll("input[type=checkbox]:checked")].map(item=>item.value),cpu_threads:Number($("hardware-threads").value),gpu_layers:Number($("hardware-gpu-layers").value),context_size:Number($("hardware-context").value),parallel:Number($("hardware-parallel").value),expected_desired:detectedHardware?.desired?{...detectedHardware.desired,inference_gpu_uuids:[...detectedHardware.desired.inference_gpu_uuids]}:null};
 let saveRequestSubmitted=false,saveConfirmed=false;
 if(!payload.expected_desired){hardwareOperationBusy=false;button.dataset.saving="false";hardwareConfigurationKnown=false;updateHardwareOperationState();announceStatus("hardware-status","Saved hardware baseline is unavailable. Refresh hardware before saving.");return}
 try{
  const saveRequest=api("/api/v1/hardware",{method:"POST",body:JSON.stringify(payload)});
  saveRequestSubmitted=true;
  const result=await saveRequest;
  if(!validateHardwareSaveAcknowledgement(result,payload))throw new Error("The hardware save response did not confirm the exact submitted desired configuration and its apply/restart metadata.");
  saveConfirmed=true;hardwareConfigurationKnown=true;
  window.hardwareApplyPending=result.restart_required===true;
  announceStatus("hardware-status","Hardware settings saved. Use Apply inference settings to restart llama.cpp with confirmation.");
  announceStatus("hardware-apply-status","Desired: "+JSON.stringify(result.desired)+"
Applied: "+JSON.stringify(result.applied)+"
Restart required: "+(result.restart_required?"YES":"No")+"
"+(result.restart_required?"Apply with the button below.":"No apply is needed."));
  const refreshed=await refreshHardware({allowPending:true});
  if(!refreshed)announceStatus("hardware-status","Hardware settings were confirmed saved, but the follow-up hardware refresh failed. The saved response was acknowledged; refresh hardware before making further changes.");
  await refreshConfigurationOverview();
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveConfirmed){
   hardwareConfigurationKnown=false;updateHardwareOperationState();
   announceStatus("hardware-status","Hardware settings were confirmed saved, but follow-up reconciliation failed: "+error.message+" Refresh hardware before making further changes.");
  }else if(saveRequestSubmitted&&error.status===409){
   announceStatus("hardware-status","Another editor changed the saved inference hardware configuration. Refreshing the saved baseline while preserving your draft.");
   const draft={...payload,inference_gpu_uuids:[...payload.inference_gpu_uuids]};
   const refreshed=await refreshHardware({allowPending:true});
   if(refreshed){
    $("hardware-tuning").value=draft.tuning_mode;
    $("hardware-mode").value=draft.backend_mode;
    $("hardware-threads").value=String(draft.cpu_threads);
    $("hardware-gpu-layers").value=String(draft.gpu_layers);
    $("hardware-context").value=String(draft.context_size);
    $("hardware-parallel").value=String(draft.parallel);
    $("hardware-gpu-list").querySelectorAll("input[type=checkbox]").forEach(input=>{input.checked=draft.inference_gpu_uuids.includes(input.value)});
    applyHardwareTuningMode();
    updateHardwareOperationState();
    announceStatus("hardware-status","The save was rejected because the saved hardware profile changed elsewhere. The latest saved baseline is loaded and your draft was preserved; review it before saving again.");
   }else{
    hardwareConfigurationKnown=false;updateHardwareOperationState();
    announceStatus("hardware-status","The save was rejected because the saved hardware profile changed elsewhere, but the latest baseline could not be loaded. Your draft was preserved; refresh hardware before saving.");
   }
  }else if(saveRequestSubmitted){
   hardwareConfigurationKnown=false;updateHardwareOperationState();
   announceStatus("hardware-status","Hardware save outcome is uncertain: "+error.message+" Reading back the canonical desired/applied hardware configuration before allowing another save.");
   const reconciled=await refreshHardware({allowPending:true});
   if(reconciled){
    const canonical=detectedHardware.desired;
    const matches=canonical&&canonical.tuning_mode===payload.tuning_mode&&canonical.backend_mode===payload.backend_mode&&JSON.stringify([...(canonical.inference_gpu_uuids||[])].sort())===JSON.stringify([...payload.inference_gpu_uuids].sort())&&canonical.cpu_threads===payload.cpu_threads&&canonical.gpu_layers===payload.gpu_layers&&canonical.context_size===payload.context_size&&canonical.parallel===payload.parallel;
    announceStatus("hardware-status",matches?"The canonical hardware read-back matches the submitted settings. The save is confirmed; review desired-versus-applied status before applying llama.cpp.":"The canonical hardware read-back completed but differs from the submitted settings. The saved baseline now reflects the server; review it before editing or retrying.");
    await refreshConfigurationOverview();
   }else{
    hardwareConfigurationKnown=false;updateHardwareOperationState();
    announceStatus("hardware-status","Hardware save outcome remains unknown because canonical read-back failed. Your displayed values are not verified; use Refresh hardware to establish the saved baseline before another save or apply.");
   }
  }else{
   announceStatus("hardware-status","Hardware save failed before submission: "+error.message+" No save request was sent; the previous saved baseline is unchanged.");
  }
 }
 finally{button.dataset.saving="false";hardwareOperationBusy=false;updateHardwareOperationState()}
};
function validateHardwareApplyAcknowledgement(result,expected){const keys=["tuning_mode","backend_mode","inference_gpu_uuids","cpu_threads","gpu_layers","context_size","parallel"];const matches=value=>!!value&&typeof value==="object"&&!Array.isArray(value)&&Object.keys(value).sort().join("|")===[...keys].sort().join("|")&&keys.every(key=>key==="inference_gpu_uuids"?Array.isArray(value[key])&&JSON.stringify(value[key])===JSON.stringify(expected[key]):value[key]===expected[key]);return !!result&&typeof result==="object"&&!Array.isArray(result)&&matches(expected)&&matches(result.desired)&&matches(result.applied)&&keys.every(key=>key==="inference_gpu_uuids"?JSON.stringify(result.desired[key])===JSON.stringify(expected[key]):result.desired[key]===expected[key])&&keys.every(key=>key==="inference_gpu_uuids"?JSON.stringify(result.applied[key])===JSON.stringify(expected[key]):result.applied[key]===expected[key])&&result.restart_required===false&&(result.output===undefined||typeof result.output==="string")}
$("hardware-apply-now").onclick=async()=>{
 if(hardwareOperationBusy||!window.hardwareApplyPending)return;
 if(!window.confirm("Apply the saved inference settings now? Only the llama.cpp container will be recreated. The chatbot may be unable to generate replies while it restarts."))return;
 const button=$("hardware-apply-now");hardwareOperationBusy=true;button.dataset.saving="true";button.textContent="Applying…";updateHardwareOperationState();
 announceStatus("hardware-status","Applying inference settings on the host. This may take several minutes.");
 let applyRequestSubmitted=false,applyAcknowledged=false,applyResponse=null;
 const expectedApplied=detectedHardware?.desired?{...detectedHardware.desired,inference_gpu_uuids:[...detectedHardware.desired.inference_gpu_uuids]}:null;
 try{
  if(!expectedApplied)throw new Error("The saved desired hardware profile is unavailable. Refresh hardware before applying.");
  const applyRequest=api("/api/v1/hardware/apply",{timeoutMs:930000,method:"POST",body:JSON.stringify({confirmation:"APPLY INFERENCE SETTINGS"})});
  applyRequestSubmitted=true;
  const result=await applyRequest;
  if(!validateHardwareApplyAcknowledgement(result,expectedApplied))throw new Error("The apply response did not confirm that the exact saved desired hardware profile is now applied; checking the canonical applied state.");
  applyAcknowledged=true;applyResponse=result;
  announceStatus("hardware-apply-status","Applied configuration: "+JSON.stringify(result.applied)+"
Desired configuration: "+JSON.stringify(result.desired)+"
Restart required: "+(result.restart_required?"YES":"No")+(result.output?"

"+result.output:""));
 }catch(error){
  applyRequestSubmitted=applyRequestSubmitted||error.requestSubmitted===true;
  if(!applyRequestSubmitted){
   announceStatus("hardware-status","Inference apply was not submitted: "+error.message+" The saved desired settings are unchanged.");
   return;
  }
  announceStatus("hardware-status","Inference apply acknowledgement is unavailable: "+error.message+" Reading back the canonical desired/applied state before deciding whether another apply is needed.");
 }
 finally{
  if(applyRequestSubmitted){
   const refreshed=await refreshHardware({allowPending:true});
   await refreshConfigurationOverview();
   if(refreshed){
    const pending=detectedHardware?.restart_required===true;
    if(applyAcknowledged&&applyResponse){
     if(pending)announceStatus("hardware-status","The apply endpoint acknowledged the operation, but canonical read-back still reports unapplied inference changes. Review the refreshed state before another apply.");
     else announceStatus("hardware-status","The apply endpoint acknowledged the operation and canonical read-back confirms the desired inference configuration is now applied.");
    }else if(!pending){
     announceStatus("hardware-status","The apply acknowledgement was not received, but canonical read-back confirms there are no remaining desired-versus-applied inference changes. The operation is reconciled; transaction acknowledgement remains unavailable.");
    }else{
     announceStatus("hardware-status","Canonical read-back confirms inference changes are still pending. The apply outcome is not confirmed; review host/container status before deciding whether to retry.");
    }
   }else{
    announceStatus("hardware-status",applyAcknowledged?"The apply endpoint acknowledged the operation, but canonical applied-state read-back failed. Do not assume the inference service is healthy; refresh hardware before another apply.":"The apply request was submitted but its outcome remains unknown because canonical applied-state read-back failed. Do not retry until hardware status can be refreshed.");
   }
  }
  button.dataset.saving="false";button.textContent="Apply inference settings…";hardwareOperationBusy=false;updateHardwareOperationState();
 }
};
// The former copy-host-command control was removed when inference apply became
// an in-dashboard, confirmed operation. Do not bind a handler to that retired ID.

let profileTemplatesRefreshInFlight=false;
async function refreshProfileTemplates(){
 if(profileTemplatesRefreshInFlight||profileOperationBusy||profileRefreshBusy)return false;
 profileTemplatesRefreshInFlight=true;
 renderProfileEditorState();
 try{
  const result=await api("/api/v1/profiles/templates");const templates=result?.templates;if(!Array.isArray(templates)||templates.length>32||templates.some(item=>!item||typeof item!=="object"||Array.isArray(item)||typeof item.name!=="string"||item.name!==item.name.trim()||item.name.length<1||item.name.length>48||typeof item.description!=="string"||item.description!==item.description.trim()||item.description.length<1||item.description.length>240)||new Set(templates.map(item=>item.name)).size!==templates.length)throw new Error("The profile-template response has invalid names, descriptions or duplicate entries.");
  const select=$("profile-template"),previous=select.value,fragment=document.createDocumentFragment(),empty=document.createElement("option");empty.value="";empty.textContent=result.templates.length?"Choose a starting profile":"No built-in templates are currently available";fragment.appendChild(empty);
  result.templates.forEach(item=>{const option=document.createElement("option");option.value=item.name;option.textContent=item.name+" — "+item.description;fragment.appendChild(option)});
  select.replaceChildren(fragment);if(result.templates.some(item=>item.name===previous))select.value=previous;renderProfilesEmptyState(Math.max(0,$("profile-select").options.length-1));renderProfileEditorState();
 }catch(error){announceStatus("profiles-status","Could not refresh profile templates: "+error.message+" The previous template list remains displayed.");renderProfileEditorState();return false}
 finally{profileTemplatesRefreshInFlight=false;renderProfileEditorState()}
}
$("profile-create-template").onclick=async()=>{
 if(profileTemplatesRefreshInFlight||profileOperationBusy||profileRefreshBusy){announceStatus("profiles-status","Wait for profile refresh activity to finish before creating a template profile.");return}
 const name=$("profile-template").value;if(!name){announceStatus("profiles-status","Choose a built-in template first.");return}
 if(profileEditorDirty()&&!await confirmProfileEditorDiscard("Create a profile from this template"))return;
 setProfileOperationBusy(true);
 let createSubmitted=false,creationConfirmed=false;
 try{
  const createPromise=api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"template",name})});
  createSubmitted=true;
  const result=await createPromise;
  if(!result||!validateCreatedProfileIdentity(result.profile,name))throw new Error("The server did not confirm the template profile identity.");
  creationConfirmed=true;
  profileEditorSelectedId=result.profile.id;await refreshProfiles({discard:true});$("profile-select").value=result.profile.id;
  if(!await loadSelectedProfile({discard:true}))throw new Error("The template was created, but its saved contents could not be loaded.");
  announceStatus("profiles-status","Created saved profile from "+name+". Review it; it has not been applied.");
 }catch(error){
  createSubmitted=createSubmitted||error.requestSubmitted===true;
  if(creationConfirmed){
   announceStatus("profiles-status","The saved profile was created, but a follow-up refresh/load failed: "+error.message+" Refresh the profile list before retrying; the profile has not been applied.");
  }else if(createSubmitted){
   const refreshed=await refreshProfiles({discard:true});
   announceStatus("profiles-status","Template creation outcome is uncertain: "+error.message+(refreshed?" The saved-profile inventory was refreshed; inspect it for the new template before retrying.":" The saved-profile inventory could not be refreshed; do not assume creation failed or retry until you can inspect it."));
  }else announceStatus("profiles-status","Could not create template; no creation request was submitted: "+error.message);
 }
 finally{setProfileOperationBusy(false)}
};
let setupOverview=null;
function characterListValue(id){return $(id).value.split("
").map(item=>item.trim()).filter(Boolean)}
function characterExamplesValue(){
 return $("character-examples").value.split(/
---+
/).map(block=>block.trim()).filter(Boolean).map(block=>{
  const lines=block.split("
");const user=lines.find(line=>line.startsWith("User:"));const character=lines.find(line=>line.startsWith("Companion:"));
  if(!user||!character)throw new Error("Each example block must contain one User: line and one Companion: line.");
  return {user:user.slice(5).trim(),character:character.slice(9).trim()};
 });
}
function renderCharacterExamples(examples){
 $("character-examples").value=(examples||[]).map(item=>"User: "+item.user+"
Companion: "+item.character).join("
---
");
}
function characterProfileValue(){return {name:$("character-name").value,short_description:$("character-short").value,description:$("character-description").value,backstory:$("character-backstory").value,voice_style:$("character-voice").value,vocabulary:$("character-vocabulary").value,catchphrases:characterListValue("character-catchphrases"),avoid_phrases:characterListValue("character-avoid"),likes:characterListValue("character-likes"),dislikes:characterListValue("character-dislikes"),interests:characterListValue("character-interests"),boundaries:characterListValue("character-boundaries"),examples:characterExamplesValue()};}
let namedCharacterRevisions=new Map();
let namedCharacterRefreshInFlight=false;
let promptDraftRefreshInFlight=false;
async function validateCharacterLibraryInventoryResponse(result){
 if(!result||typeof result!=="object"||Array.isArray(result)||Object.keys(result).sort().join(",")!=="characters"||!Array.isArray(result.characters)||result.characters.length>100)throw new Error("The saved-character response has an invalid inventory envelope.");
 const seen=new Set();
 const validUtc=value=>{if(typeof value!=="string")return false;const match=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?(?:Z|\+00:00)$/.exec(value);if(!match)return false;const year=Number(match[1]),month=Number(match[2]),day=Number(match[3]),hour=Number(match[4]),minute=Number(match[5]),second=Number(match[6]);const leap=year%4===0&&(year%100!==0||year%400===0);const monthDays=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31];return month>=1&&month<=12&&day>=1&&day<=monthDays[month-1]&&hour<=23&&minute<=59&&second<=59&&Number.isFinite(Date.parse(value))};
 for(const item of result.characters){if(!item||typeof item!=="object"||Array.isArray(item)||Object.keys(item).sort().join(",")!=="created_at,description,id,name,updated_at"||typeof item.id!=="string"||!/^[a-f0-9]{16}$/.test(item.id)||seen.has(item.id)||typeof item.name!=="string"||!item.name.trim()||item.name!==item.name.trim()||Array.from(item.name).length>48||typeof item.description!=="string"||item.description!==item.description.trim()||Array.from(item.description).length>240||!validUtc(item.created_at)||!validUtc(item.updated_at))throw new Error("The saved-character response contains an invalid or duplicate inventory entry.");seen.add(item.id)}
 return result.characters;
}
async function refreshNamedCharacters(preferredId){
 if(namedCharacterRefreshInFlight)return false;
 namedCharacterRefreshInFlight=true;
 try{
  const result=await api("/api/v1/character/profiles");const characters=validateCharacterLibraryInventoryResponse(result);
  namedCharacterRevisions=new Map(result.characters.map(item=>[item.id,item.updated_at]));
  const select=$("character-library-select"),previous=preferredId||select.value,fragment=document.createDocumentFragment(),empty=document.createElement("option");empty.value="";empty.textContent=result.characters.length?"Choose a saved character":"No saved characters yet — create one or import a character JSON file";fragment.appendChild(empty);
  result.characters.forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.name+(item.description?" · "+item.description:"");fragment.appendChild(option)});
  select.replaceChildren(fragment);if(result.characters.some(item=>item.id===previous))select.value=previous;
  const emptyState=$("character-library-empty-state");
  if(emptyState){emptyState.hidden=result.characters.length>0;emptyState.replaceChildren();if(!result.characters.length){const message=document.createElement("p");message.className="muted";message.textContent="Your character library is empty. Save the current editor as a named character, or import a character JSON file. Creating a library entry does not apply or replace the active character until you explicitly load it.";const create=document.createElement("button");create.type="button";create.className="secondary";create.textContent="Name a new character";create.setAttribute("aria-describedby","character-library-empty-state");create.addEventListener("click",()=> $("character-library-create")?.click());const importAction=document.createElement("button");importAction.type="button";importAction.className="secondary";importAction.textContent="Import character JSON";importAction.setAttribute("aria-describedby","character-library-empty-state");importAction.addEventListener("click",()=> $("character-library-import")?.click());emptyState.append(message,create,document.createTextNode(" "),importAction)}}
  announceStatus("character-library-status",result.characters.length?result.characters.length+" saved character(s) in your library.":"No saved characters yet. Save the current editor as a named character or import a character JSON file; loading remains a separate explicit action.");
  return true;
 }catch(error){announceStatus("character-library-status","Saved character library unavailable: "+error.message+" The previous character list remains displayed.");return false}
 finally{namedCharacterRefreshInFlight=false}
}
let savedCharacterProfile=null;
function characterProfileIsDirty(){
 if(!savedCharacterProfile)return false;
 try{return JSON.stringify(characterProfileValue())!==savedCharacterProfile}catch{return true}
}
let characterProfileRefreshInFlight=false,characterProfileConfirming=false;
function updateCharacterProfileEditState(){
 const dirty=characterProfileIsDirty(),saving=$("character-profile-save").dataset.saving==="true",loading=characterProfileRefreshInFlight,confirming=characterProfileConfirming,restore=$("character-profile-restore"),versionSelect=$("character-profile-versions");
 ["character-name","character-short","character-description","character-backstory","character-voice","character-vocabulary","character-catchphrases","character-avoid","character-likes","character-dislikes","character-interests","character-boundaries","character-examples"].forEach(id=>$(id).disabled=confirming);
 $("character-profile-save").disabled=!dirty||saving||loading||confirming;
 restore.disabled=!versionSelect.value||!savedCharacterProfile||savedCharacterProfile==="__save_outcome_unknown__"||saving||loading||confirming||restore.dataset.saving==="true";
 $("character-profile-refresh").disabled=saving||loading||confirming;
 $("character-profile-refresh").textContent=loading?"Refreshing active profile…":dirty?"Discard edits & reload":"Reload active profile";
 if(confirming)announceStatus("character-profile-status","Waiting for confirmation to discard character profile edits…");
 else if(saving)announceStatus("character-profile-status","Saving the submitted character profile snapshot. New edits remain unsaved and will be preserved.");
 else if(loading)announceStatus("character-profile-status","Refreshing the canonical active character profile. Changes made while loading will remain as an unsaved draft.");
 else if(dirty)announceStatus("character-profile-status","Unsaved character profile edits. Save them before leaving, or reload and explicitly discard them.");
 return dirty;
}
["character-name","character-short","character-description","character-backstory","character-voice","character-vocabulary","character-catchphrases","character-avoid","character-likes","character-dislikes","character-interests","character-boundaries","character-examples"].forEach(id=>{
 $(id).addEventListener("input",updateCharacterProfileEditState);
 $(id).addEventListener("change",updateCharacterProfileEditState);
});
$("character-profile-save").disabled=true;
function normalizeCharacterProfileAcknowledgement(profile){
 const textFields=["name","short_description","description","backstory","voice_style","vocabulary"];
 const listFields=["catchphrases","avoid_phrases","likes","dislikes","interests","boundaries"];
 const expectedKeys=[...textFields,...listFields,"examples"].sort().join(",");
 if(!profile||typeof profile!=="object"||Array.isArray(profile)||Object.keys(profile).sort().join(",")!==expectedKeys)throw new Error("The server returned an incomplete character profile.");
 const clean={};
 for(const key of textFields){if(typeof profile[key]!=="string")throw new Error("The server returned invalid character profile text.");clean[key]=profile[key].trim()}
 if(!clean.name)throw new Error("The server returned an empty character name.");
 for(const key of listFields){
  if(!Array.isArray(profile[key]))throw new Error("The server returned an invalid "+key+" list.");
  const values=[];for(const item of profile[key]){if(typeof item!=="string"||!item.trim())throw new Error("The server returned an empty or invalid "+key+" entry.");const value=item.trim().replace(/\s+/g," ");if(!values.includes(value))values.push(value)}
  clean[key]=values;
 }
 if(!Array.isArray(profile.examples)||profile.examples.length>5)throw new Error("The server returned invalid character examples.");
 clean.examples=profile.examples.map(item=>{
  if(!item||typeof item!=="object"||Array.isArray(item)||Object.keys(item).sort().join(",")!=="character,user"||typeof item.user!=="string"||!item.user.trim()||typeof item.character!=="string"||!item.character.trim())throw new Error("The server returned an invalid character example.");
  return {user:item.user.trim(),character:item.character.trim()};
 });
 return clean;
}
function applyCharacterProfileEditor(profile){
 $("character-name").value=profile.name;$("character-short").value=profile.short_description;$("character-description").value=profile.description;$("character-backstory").value=profile.backstory;$("character-voice").value=profile.voice_style;$("character-vocabulary").value=profile.vocabulary;
 $("character-catchphrases").value=profile.catchphrases.join("
");$("character-avoid").value=profile.avoid_phrases.join("
");$("character-likes").value=profile.likes.join("
");$("character-dislikes").value=profile.dislikes.join("
");$("character-interests").value=profile.interests.join("
");$("character-boundaries").value=profile.boundaries.join("
");renderCharacterExamples(profile.examples);
}
function validateCharacterProfileVersions(versions){
 if(!Array.isArray(versions)||versions.length>20)throw new Error("The character version history exceeds its supported size.");
 const seen=new Set();
 for(const item of versions){
  if(!item||typeof item!=="object"||Array.isArray(item)||Object.keys(item).sort().join(",")!=="created_at,description,id,name"||typeof item.id!=="string"||!/^[0-9]{8}T[0-9]{6}Z-[a-f0-9]{6}$/.test(item.id)||seen.has(item.id)||typeof item.name!=="string"||!item.name.trim()||item.name!==item.name.trim()||Array.from(item.name).length>48||typeof item.description!=="string"||item.description!==item.description.trim()||Array.from(item.description).length>240||typeof item.created_at!=="string"||!/^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.\d{6}\+00:00$/.test(item.created_at)||!Number.isFinite(Date.parse(item.created_at)))throw new Error("The character version history contains an invalid entry.");
  const versionTime=new Date(item.created_at),canonicalTime=versionTime.toISOString().slice(0,19).replace(/[-:]/g,"")+"Z";
  if(versionTime.toISOString().slice(0,19)!==item.created_at.slice(0,19)||canonicalTime!==item.id.slice(0,16))throw new Error("A character version ID does not match its creation timestamp.");
  seen.add(item.id);
 }
 return versions;
}
async function refreshCharacterProfile({discard=false,preserveDraft=false}={}){
 if(characterProfileRefreshInFlight||characterProfileConfirming||$("character-profile-save").dataset.saving==="true"){
  announceStatus("character-profile-status","The active character profile is already being saved or refreshed. Wait for it to finish before reloading.");
  return false;
 }
 const requestedEditorSnapshot=JSON.stringify(characterProfileValue());
 if(characterProfileIsDirty()&&!discard&&!preserveDraft){
  characterProfileConfirming=true;updateCharacterProfileEditState();
  let confirmed=false,confirmationError=null;
  try{confirmed=await window.LocalCastUI.confirmAction("Discard the unsaved character profile edits and reload the active saved profile?")}
  catch(error){confirmationError=error}
  finally{characterProfileConfirming=false;updateCharacterProfileEditState()}
  if(confirmationError){announceStatus("character-profile-status","Character profile refresh confirmation failed: "+confirmationError.message+" Your current edits were preserved; retry refresh when ready.");return false}
  if(!confirmed)return false;
  if(JSON.stringify(characterProfileValue())!==requestedEditorSnapshot){
   announceStatus("character-profile-status","The character editor changed while confirmation was open. Reload was cancelled; your newer edits were preserved.");
   return false;
  }
 }
 characterProfileRefreshInFlight=true;updateCharacterProfileEditState();
 try{
  const result=await api("/api/v1/character/profile"),p=result&&result.profile;
  const canonicalProfile=normalizeCharacterProfileAcknowledgement(p);
  validateCharacterProfileVersions(result.versions);
  const keepDraft=preserveDraft||JSON.stringify(characterProfileValue())!==requestedEditorSnapshot;
  const select=$("character-profile-versions"),previous=select.value,fragment=document.createDocumentFragment(),empty=document.createElement("option");empty.value="";empty.textContent=result.versions.length?"Previous versions":"No previous versions available yet";fragment.appendChild(empty);
  result.versions.forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.created_at+" · "+item.name;fragment.appendChild(option)});
  select.replaceChildren(fragment);if(result.versions.some(item=>item.id===previous))select.value=previous;
  if(!keepDraft)applyCharacterProfileEditor(canonicalProfile);
  savedCharacterProfile=JSON.stringify(canonicalProfile);
  announceStatus("character-profile-status",keepDraft
   ?"The canonical active character profile and version history were refreshed. Your editor changes made during the request remain as an unsaved draft."
   :result.versions.length?"Active character loaded · "+result.versions.length+" previous version(s).":"Active character loaded. No previous versions are available yet; saving changes to this profile will preserve the current saved profile in version history.");
  await refreshNamedCharacters();return true;
 }catch(error){announceStatus("character-profile-status","Character profile unavailable: "+error.message+" The previous editor contents remain displayed.");return false}
 finally{characterProfileRefreshInFlight=false;updateCharacterProfileEditState()}
}
$("character-profile-versions").addEventListener("change",updateCharacterProfileEditState);
$("character-profile-refresh").onclick=()=>refreshCharacterProfile();
$("character-profile-save").onclick=async()=>{
 const button=$("character-profile-save");if(button.dataset.saving==="true"||characterProfileRefreshInFlight)return;
 if(!savedCharacterProfile||savedCharacterProfile==="__save_outcome_unknown__"){announceStatus("character-profile-status","The saved character baseline is unavailable. Reload the active profile before saving; your current editor draft remains visible.");return}
 const profile=characterProfileValue(),submittedSnapshot=JSON.stringify(profile),expectedProfile=JSON.parse(savedCharacterProfile);
 const selectedCharacterId=$("character-library-select").value,expectedCharacterRevision=selectedCharacterId?namedCharacterRevisions.get(selectedCharacterId):null;
 if(selectedCharacterId&&!expectedCharacterRevision){announceStatus("character-profile-status","The selected saved-character revision is unknown. Refresh the character library before saving; the active profile was not changed.");return}
 button.dataset.saving="true";updateCharacterProfileEditState();
 let requestSubmitted=false,activeSaved=false;
 try{
  const request=api("/api/v1/character/profile",{method:"POST",body:JSON.stringify({profile,expected_profile:expectedProfile})});
  requestSubmitted=true;
  const result=await request;
  const canonicalProfile=normalizeCharacterProfileAcknowledgement(result&&result.profile);
  const expectedCanonical=normalizeCharacterProfileAcknowledgement(profile);
  if(JSON.stringify(canonicalProfile)!==JSON.stringify(expectedCanonical))throw new Error("The server acknowledgement does not match the submitted character profile.");
  validateCharacterProfileVersions(result.versions);
  activeSaved=true;savedCharacterProfile=JSON.stringify(canonicalProfile);
  if(JSON.stringify(characterProfileValue())===submittedSnapshot)applyCharacterProfileEditor(canonicalProfile);
  if(selectedCharacterId){
   let libraryUpdateSubmitted=false;
   try{
    const libraryUpdateRequest=api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"save",character_id:selectedCharacterId,profile,expected_updated_at:expectedCharacterRevision})});
    libraryUpdateSubmitted=true;
    const libraryResult=await libraryUpdateRequest;
    validateCharacterLibraryMutationAcknowledgement(libraryResult,selectedCharacterId,profile);
    const refreshed=await refreshNamedCharacters(selectedCharacterId);
    if(!refreshed){announceStatus("character-profile-status","Active character profile was saved, but saved library entry "+selectedCharacterId+" could not be refreshed. Inspect the library before retrying its update.");return}
   }catch(error){
    libraryUpdateSubmitted=libraryUpdateSubmitted||error.requestSubmitted===true;
    if(error.status===409){await refreshNamedCharacters(selectedCharacterId);announceStatus("character-profile-status","Active character profile was saved, but saved library entry "+selectedCharacterId+" changed elsewhere. Its update was rejected before mutation; the latest library list was refreshed. Review the entry before retrying.");}
    else if(!libraryUpdateSubmitted)announceStatus("character-profile-status","Active character profile was saved, but the saved library entry update was not submitted: "+error.message+" The library entry was not changed by this step; retry its update after reviewing the active profile.");
    else announceStatus("character-profile-status","Active character profile was saved, but saved library entry "+selectedCharacterId+" update outcome is uncertain: "+error.message+" Refresh and inspect the entry before retrying.");
    return;
   }
  }
  announceStatus("character-profile-status","Active character profile saved. Previous versions retained: "+result.versions.length+".");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(activeSaved)announceStatus("character-profile-status","Active profile was saved, but a follow-up step failed: "+error.message);
  else if(requestSubmitted&&error.status===409){
   savedCharacterProfile=null;
   announceStatus("character-profile-status","The active character profile changed in another editor. This save was rejected before mutation; your current draft is preserved. Reload the active profile and review the latest saved version before reapplying your changes.");
  }else if(requestSubmitted){
   savedCharacterProfile="__save_outcome_unknown__";
   announceStatus("character-profile-status","The profile save request was submitted, but its outcome could not be confirmed: "+error.message+" Your editor draft has been preserved. Reload the active profile to reconcile the saved version before retrying; do not assume the save failed.");
  }else announceStatus("character-profile-status","Character profile was not saved; no save request was submitted: "+error.message);
 }finally{button.dataset.saving="false";updateCharacterProfileEditState()}
};
let characterLibraryMutationInFlight=false;
async function runCharacterLibraryMutation(button,operation){
 if(characterLibraryMutationInFlight)return false;
 characterLibraryMutationInFlight=true;
 const controls=["character-library-create","character-library-save","character-library-load","character-library-delete","character-library-import","character-library-import-file","character-library-export"];
 const previous=controls.map(id=>({id,disabled:$(id).disabled}));
 controls.forEach(id=>{$(id).disabled=true});
 if(button)button.dataset.saving="true";
 try{await operation();return true}
 finally{if(button)button.dataset.saving="false";characterLibraryMutationInFlight=false;previous.forEach(item=>$(item.id).disabled=item.disabled)}
}
function characterLibraryIds(){return new Set(Array.from($("character-library-select").options).map(option=>option.value).filter(Boolean))}
function validateCharacterLibraryDeletionAcknowledgement(result,expectedId){
 if(!result||typeof result!=="object"||Array.isArray(result)||Object.keys(result).sort().join(",")!=="characters,deleted_id"||result.deleted_id!==expectedId||!Array.isArray(result.characters)||result.characters.length>100)throw new Error("The server returned an invalid saved-character deletion acknowledgement.");
 const validUtc=value=>{if(typeof value!=="string")return false;const match=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:Z|\+00:00)$/.exec(value);if(!match)return false;const timestamp=Date.parse(value);if(!Number.isFinite(timestamp))return false;const date=new Date(timestamp);return date.getUTCFullYear()===Number(match[1])&&date.getUTCMonth()+1===Number(match[2])&&date.getUTCDate()===Number(match[3])&&date.getUTCHours()===Number(match[4])&&date.getUTCMinutes()===Number(match[5])&&date.getUTCSeconds()===Number(match[6])};
 const seen=new Set();
 for(const item of result.characters){
  if(!item||typeof item!=="object"||Array.isArray(item)||Object.keys(item).sort().join(",")!=="created_at,description,id,name,updated_at"||typeof item.id!=="string"||!/^[a-f0-9]{16}$/.test(item.id)||item.id===expectedId||seen.has(item.id)||typeof item.name!=="string"||!item.name.trim()||item.name!==item.name.trim()||Array.from(item.name).length>48||typeof item.description!=="string"||item.description!==item.description.trim()||Array.from(item.description).length>240||!validUtc(item.created_at)||!validUtc(item.updated_at))throw new Error("The saved-character deletion acknowledgement contains an invalid remaining inventory entry.");
  seen.add(item.id);
 }
 return expectedId;
}
function validateCharacterLibraryMutationAcknowledgement(result,expectedId=null,expectedProfile=null){
 if(!result||typeof result!=="object"||Array.isArray(result)||Object.keys(result).sort().join(",")!=="characters,id"||typeof result.id!=="string"||!/^[a-f0-9]{16}$/.test(result.id)||(expectedId!==null&&result.id!==expectedId)||!Array.isArray(result.characters)||result.characters.length>100)throw new Error("The server returned an invalid saved-character mutation acknowledgement.");
 const validUtc=value=>{if(typeof value!=="string")return false;const match=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:Z|\+00:00)$/.exec(value);if(!match)return false;const timestamp=Date.parse(value);if(!Number.isFinite(timestamp))return false;const date=new Date(timestamp);return date.getUTCFullYear()===Number(match[1])&&date.getUTCMonth()+1===Number(match[2])&&date.getUTCDate()===Number(match[3])&&date.getUTCHours()===Number(match[4])&&date.getUTCMinutes()===Number(match[5])&&date.getUTCSeconds()===Number(match[6])};
 const seen=new Set();let target=null;
 for(const item of result.characters){
  if(!item||typeof item!=="object"||Array.isArray(item)||Object.keys(item).sort().join(",")!=="created_at,description,id,name,updated_at"||typeof item.id!=="string"||!/^[a-f0-9]{16}$/.test(item.id)||seen.has(item.id)||typeof item.name!=="string"||!item.name.trim()||item.name!==item.name.trim()||Array.from(item.name).length>48||typeof item.description!=="string"||item.description!==item.description.trim()||Array.from(item.description).length>240||!validUtc(item.created_at)||!validUtc(item.updated_at))throw new Error("The saved-character mutation acknowledgement contains an invalid inventory entry.");
  seen.add(item.id);if(item.id===result.id)target=item;
 }
 if(!target)throw new Error("The saved-character mutation acknowledgement omitted its target entry.");
 if(expectedProfile!==null){
  const canonical=normalizeCharacterProfileAcknowledgement(expectedProfile);
  if(target.name!==canonical.name||target.description!==canonical.short_description)throw new Error("The saved-character mutation acknowledgement does not match the submitted profile.");
 }
 return result.id;
}
function validateCharacterExportDocument(document){
 const profile=document&&document.profile,listLimits={catchphrases:[12,160],avoid_phrases:[12,160],likes:[20,120],dislikes:[20,120],interests:[20,120],boundaries:[20,240]},textLimits={name:48,short_description:240,description:3000,backstory:3000,voice_style:1200,vocabulary:1200};
 const length=value=>Array.from(value).length;
 if(!document||typeof document!=="object"||Array.isArray(document)||Object.keys(document).sort().join(",")!=="format,profile,schema_version"||document.format!=="saint-character-profile"||typeof document.schema_version!=="number"||!Number.isInteger(document.schema_version)||document.schema_version!==1||!profile||typeof profile!=="object"||Array.isArray(profile))throw new Error("The export response has an unsupported document format or schema.");
 if(Object.keys(profile).sort().join(",")!=="backstory,boundaries,catchphrases,description,dislikes,examples,interests,likes,name,short_description,voice_style,vocabulary"||Object.entries(textLimits).some(([key,limit])=>typeof profile[key]!=="string"||length(profile[key])>limit)||!profile.name.trim())throw new Error("The exported character profile has incomplete or invalid text fields.");
 for(const [key,[maximum,itemLimit]] of Object.entries(listLimits)){
  const values=profile[key];if(!Array.isArray(values)||values.length>maximum)throw new Error("The exported character profile contains an invalid "+key+" list.");
  const normalized=new Set();for(const value of values){if(typeof value!=="string"||!value.trim()||length(value.trim())>itemLimit||value!==value.trim().replace(/\s+/g," "))throw new Error("The exported character profile contains an invalid "+key+" entry.");const canonical=value.trim().replace(/\s+/g," ");if(normalized.has(canonical))throw new Error("The exported character profile contains duplicate "+key+" entries.");normalized.add(canonical)}
 }
 if(!Array.isArray(profile.examples)||profile.examples.length>5||profile.examples.some(item=>!item||typeof item!=="object"||Array.isArray(item)||Object.keys(item).sort().join(",")!=="character,user"||typeof item.user!=="string"||!item.user.trim()||length(item.user)>500||typeof item.character!=="string"||!item.character.trim()||length(item.character)>800))throw new Error("The exported character profile contains invalid example conversations.");
 return document;
}
async function reconcileCharacterLibraryMutation(action,{id="",beforeIds=new Set(),error}={}){
 const refreshed=await refreshNamedCharacters(id);
 if(!refreshed){announceStatus("character-library-status",action+" request was submitted, but its outcome is unconfirmed: "+error.message+" The saved-character list could not be refreshed; do not retry until it has been refreshed and inspected.");return false}
 const currentIds=characterLibraryIds();
 if(action==="Create"||action==="Import"){
  const candidates=Array.from(currentIds).filter(candidate=>!beforeIds.has(candidate));
  announceStatus("character-library-status",action+" request was submitted but its response was not confirmed: "+error.message+(candidates.length?" Newly visible character ID(s): "+candidates.join(", ")+". These are candidates only and may have been created by another operation. Inspect the list before retrying.":" No new character is visible in the refreshed list. Inspect before retrying."));
 }else if(action==="Delete"){
  announceStatus("character-library-status",error.message+(id&&!currentIds.has(id)?" The selected character is absent from the refreshed list.":" The selected character remains in the refreshed list; deletion is not confirmed. Inspect before retrying."));
 }else if(action==="Update"){
  announceStatus("character-library-status","The update request was submitted but its response was not confirmed: "+error.message+" The selected entry is still listed, but list presence cannot confirm its contents. Inspect or reload it before retrying.");
 }else{
  const refreshedProfile=await refreshCharacterProfile({discard:true});
  announceStatus("character-library-status","The load request was submitted but its response was not confirmed: "+error.message+(refreshedProfile?" The active character editor and version history were refreshed; inspect the active profile before retrying.":" The active character could not be refreshed; do not assume the load did or did not complete."));
 }
 return false;
}
$("character-library-create").onclick=async()=>runCharacterLibraryMutation($("character-library-create"),async()=>{
 const profile=characterProfileValue(),beforeIds=characterLibraryIds();let submitted=false;
 try{const createPromise=api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"create",profile})});submitted=true;const result=await createPromise;const createdId=validateCharacterLibraryMutationAcknowledgement(result,null,profile);const refreshed=await refreshNamedCharacters(createdId);if(refreshed&&!characterLibraryIds().has(createdId))throw new Error("The created character was not present in the refreshed inventory.");announceStatus("character-library-status",refreshed?"Saved new character: "+profile.name+".":"Character creation was confirmed, but the saved-character list could not be refreshed.")}
 catch(error){submitted=submitted||error.requestSubmitted===true;if(submitted)await reconcileCharacterLibraryMutation("Create",{beforeIds,error});else announceStatus("character-library-status","Character was not created; no create request was submitted: "+error.message)}
});
$("character-library-save").onclick=async()=>runCharacterLibraryMutation($("character-library-save"),async()=>{
 const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to update.");return}
 const profile=characterProfileValue(),submittedSnapshot=JSON.stringify(profile),expected_updated_at=namedCharacterRevisions.get(id);let submitted=false;
 if(!expected_updated_at){announceStatus("character-library-status","The selected character revision is unknown. Refresh the library before updating it.");return}
 try{const savePromise=api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"save",character_id:id,profile,expected_updated_at})});submitted=true;const result=await savePromise;validateCharacterLibraryMutationAcknowledgement(result,id,profile);const refreshed=await refreshNamedCharacters(id);announceStatus("character-library-status",refreshed?(JSON.stringify(characterProfileValue())===submittedSnapshot?"Saved character updated.":"Saved character updated from the submitted snapshot. Active profile edits made during the request remain unsaved."):"Saved character update was confirmed, but the library list could not be refreshed.")}
 catch(error){submitted=submitted||error.requestSubmitted===true;if(submitted&&error.status===409){await refreshNamedCharacters(id);announceStatus("character-library-status","This saved character changed in another editor. The update was rejected before mutation; your active character editor draft is preserved. Review the refreshed library entry before trying again.")}else submitted=submitted||error.requestSubmitted===true;if(submitted)await reconcileCharacterLibraryMutation("Update",{id,error});else announceStatus("character-library-status","Character was not updated; no update request was submitted: "+error.message)}
});
$("character-library-load").onclick=async()=>runCharacterLibraryMutation($("character-library-load"),async()=>{
 const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to load.");return}
 if(!savedCharacterProfile||savedCharacterProfile==="__save_outcome_unknown__"){announceStatus("character-library-status","The active character baseline is unavailable. Refresh the active profile before loading a saved character.");return}
 if(characterProfileIsDirty()){let confirmed=false;try{confirmed=await window.LocalCastUI.confirmAction("Loading a saved character replaces the unsaved active profile edits. Continue?")}catch(error){announceStatus("character-library-status","Character load cancelled because discard confirmation could not be completed: "+error.message+". Your active profile draft was preserved.");return}if(!confirmed)return;}
 let submitted=false;
 try{const loadPromise=api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"load",character_id:id,expected_profile:JSON.parse(savedCharacterProfile)})});submitted=true;const result=await loadPromise;const loaded=normalizeCharacterProfileAcknowledgement(result&&result.profile);validateCharacterProfileVersions(result.versions);if(!result.apply_info||Object.keys(result.apply_info).join(",")!=="character_profile"||result.apply_info.character_profile?.mode!=="next_inference"||!Array.isArray(result.restart_required)||result.restart_required.length!==0||!result.restart_dependency_services||Array.isArray(result.restart_dependency_services)||Object.keys(result.restart_dependency_services).length!==0)throw new Error("The server returned an invalid saved-character load acknowledgement.");const refreshed=await refreshCharacterProfile({discard:true});if(refreshed&&JSON.stringify(normalizeCharacterProfileAcknowledgement(characterProfileValue()))!==JSON.stringify(loaded))throw new Error("The active character read-back did not match the loaded saved character.");if(refreshed)$("character-library-select").value=id;announceStatus("character-library-status",refreshed?"Loaded "+loaded.name+" as active. Previous active profile retained in version history.":"Character load was acknowledged, but the active profile could not be refreshed.")}
 catch(error){if(submitted&&error.status===409){const refreshed=await refreshCharacterProfile({preserveDraft:true});announceStatus("character-library-status","The active character changed in another editor. Loading was rejected before mutation; your current editor draft is preserved. "+(refreshed?"The saved baseline was refreshed. Review the current profile before loading again.":"Refresh the active profile before retrying."))}else submitted=submitted||error.requestSubmitted===true;if(submitted)await reconcileCharacterLibraryMutation("Load",{id,error});else announceStatus("character-library-status","Character was not loaded; no load request was submitted: "+error.message)}
});
$("character-library-delete").onclick=async()=>runCharacterLibraryMutation($("character-library-delete"),async()=>{
 const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to delete.");return}
 const name=$("character-library-select").selectedOptions[0]?.textContent||"this character";
 let confirmed=false;try{confirmed=await window.LocalCastUI.confirmAction("Delete "+name+" from the saved character library? The active profile and version history are not changed.")}catch(error){announceStatus("character-library-status","Character deletion cancelled because confirmation could not be completed: "+error.message+". The saved character was not deleted.");return}if(!confirmed)return;
 const expected_updated_at=namedCharacterRevisions.get(id);if(!expected_updated_at){announceStatus("character-library-status","The selected character revision is unknown. Refresh the library before deleting it.");return}
 let submitted=false;
 try{const deletePromise=api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"delete",character_id:id,expected_updated_at})});submitted=true;const result=await deletePromise;validateCharacterLibraryDeletionAcknowledgement(result,id);const refreshed=await refreshNamedCharacters();if(refreshed&&characterLibraryIds().has(id))throw new Error("The deleted character is still present in the refreshed inventory.");announceStatus("character-library-status",refreshed?"Saved character deleted. The active profile was not changed.":"Character deletion was acknowledged, but the saved-character list could not be refreshed.")}
 catch(error){if(submitted&&error.status===409){await refreshNamedCharacters(id);announceStatus("character-library-status","This saved character changed in another editor. Deletion was rejected before mutation; review the refreshed entry before trying again.")}else submitted=submitted||error.requestSubmitted===true;if(submitted)await reconcileCharacterLibraryMutation("Delete",{id,error});else announceStatus("character-library-status","Character was not deleted; no delete request was submitted: "+error.message)}
});
$("character-library-export").onclick=async()=>{const id=$("character-library-select").value;if(!id){announceStatus("character-library-status","Choose a saved character to export.");return}try{const exportDocument=validateCharacterExportDocument(await api("/api/v1/character/profiles",{feedback:false,method:"POST",body:JSON.stringify({action:"export",character_id:id})}));const blob=new Blob([JSON.stringify(exportDocument,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download=exportDocument.profile.name.trim().replace(/[^a-z0-9._-]+/gi,"-").replace(/^-+|-+$/g,"").toLowerCase()+"-character.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),0);announceStatus("character-library-status","Character exported as a portable JSON file.")}catch(error){announceStatus("character-library-status","Could not export character: "+error.message)}};
$("character-library-import").onclick=()=> $("character-library-import-file").click();
$("character-library-import-file").onchange=event=>{const input=event.target,file=input.files&&input.files[0];if(!file)return;void runCharacterLibraryMutation(null,async()=>{const beforeIds=characterLibraryIds();let submitted=false;try{if(file.size>262144)throw new Error("Character import files must be 256 KB or smaller.");const importedDocument=JSON.parse(await file.text());const importPromise=api("/api/v1/character/profiles",{method:"POST",body:JSON.stringify({action:"import",document:importedDocument})});submitted=true;const result=await importPromise;const importedId=validateCharacterLibraryMutationAcknowledgement(result,null,importedDocument.profile);const refreshed=await refreshNamedCharacters(importedId);if(refreshed&&!characterLibraryIds().has(importedId))throw new Error("The imported character was not present in the refreshed inventory.");announceStatus("character-library-status",refreshed?"Imported "+(importedDocument.profile&&importedDocument.profile.name||"character")+" as a new saved character. The active character was not changed.":"Character import was confirmed, but the saved-character list could not be refreshed.")}catch(error){submitted=submitted||error.requestSubmitted===true;if(submitted)await reconcileCharacterLibraryMutation("Import",{beforeIds,error});else announceStatus("character-library-status","Could not import character; no import request was submitted: "+error.message)}finally{input.value=""}})};
$("character-profile-reset").onclick=async()=>{if(!savedCharacterProfile||savedCharacterProfile==="__save_outcome_unknown__"){announceStatus("character-profile-status","The saved active-profile baseline is unavailable. Reload the active profile before restoring defaults.");return}if(characterProfileConfirming||characterProfileRefreshInFlight||$("character-profile-save").dataset.saving==="true"||$("character-profile-restore").dataset.saving==="true"||$("character-profile-reset").dataset.saving==="true"){announceStatus("character-profile-status","Another character-profile operation is already in progress. Wait for it to finish before restoring defaults.");return}const requestedEditorSnapshot=JSON.stringify(characterProfileValue());characterProfileConfirming=true;updateCharacterProfileEditState();let confirmed=false,confirmationError=null;try{confirmed=await window.LocalCastUI.confirmAction("Restore the default companion character profile? The current profile will be saved as a previous version. Any unsaved editor changes will also be discarded.")}catch(error){confirmationError=error}finally{characterProfileConfirming=false;updateCharacterProfileEditState()}if(confirmationError){announceStatus("character-profile-status","Default-profile confirmation failed: "+confirmationError.message+" No restore request was submitted and your current edits were preserved; retry when ready.");return}if(!confirmed)return;if(JSON.stringify(characterProfileValue())!==requestedEditorSnapshot){announceStatus("character-profile-status","The character editor changed while confirmation was open. Default restoration was cancelled; your newer edits were preserved.");return}const button=$("character-profile-reset");button.dataset.saving="true";button.disabled=true;const profile={name:"Companion",short_description:"",description:"",backstory:"",voice_style:"",vocabulary:"",catchphrases:[],avoid_phrases:[],likes:[],dislikes:[],interests:[],boundaries:[],examples:[]};let submitted=false;try{const savePromise=api("/api/v1/character/profile",{method:"POST",body:JSON.stringify({profile,expected_profile:JSON.parse(savedCharacterProfile)} )});submitted=true;await savePromise;const refreshed=await refreshCharacterProfile({discard:true});announceStatus("character-profile-status",refreshed?"Default character profile restored; previous version retained.":"Default profile save was confirmed, but the active profile could not be refreshed. Refresh it before further edits.")}catch(error){submitted=submitted||error.requestSubmitted===true;if(!submitted){announceStatus("character-profile-status","Could not restore defaults; no restore request was submitted: "+error.message)}else{const refreshed=await refreshCharacterProfile({discard:true});announceStatus("character-profile-status","Default-profile restore outcome is uncertain: "+error.message+(refreshed?" The active profile and version history were refreshed; inspect the active profile before retrying.":" The active profile could not be refreshed; do not assume the restore did or did not complete."))}}finally{button.dataset.saving="false";button.disabled=false;updateCharacterProfileEditState()}};
$("character-profile-restore").onclick=async()=>{const id=$("character-profile-versions").value;if(!id){announceStatus("character-profile-status","Select a previous version first.");return}if(characterProfileConfirming||characterProfileRefreshInFlight||$("character-profile-save").dataset.saving==="true"||$("character-profile-reset").dataset.saving==="true"||$("character-profile-restore").dataset.saving==="true"){announceStatus("character-profile-status","Another character-profile operation is already in progress. Wait for it to finish before restoring a version.");return}if(!savedCharacterProfile||savedCharacterProfile==="__save_outcome_unknown__"){announceStatus("character-profile-status","The saved active-profile baseline is unavailable. Reload the active profile before restoring a previous version.");return}const requestedEditorSnapshot=JSON.stringify(characterProfileValue());if(characterProfileIsDirty()){characterProfileConfirming=true;updateCharacterProfileEditState();let confirmed=false,confirmationError=null;try{confirmed=await window.LocalCastUI.confirmAction("Restoring a previous version replaces the active character profile and discards your unsaved editor changes. Continue?")}catch(error){confirmationError=error}finally{characterProfileConfirming=false;updateCharacterProfileEditState()}if(confirmationError){announceStatus("character-profile-status","Version-restore confirmation failed: "+confirmationError.message+" No restore request was submitted and your current edits were preserved; retry when ready.");return}if(!confirmed)return;if(JSON.stringify(characterProfileValue())!==requestedEditorSnapshot){announceStatus("character-profile-status","The character editor changed while confirmation was open. Version restoration was cancelled; your newer edits were preserved.");return}}const confirmation=window.prompt("Type RESTORE CHARACTER VERSION "+id+" to restore this version.");if(confirmation!=="RESTORE CHARACTER VERSION "+id)return;if(JSON.stringify(characterProfileValue())!==requestedEditorSnapshot){announceStatus("character-profile-status","The character editor changed before version restoration. The restore was cancelled; your edits were preserved.");return}const button=$("character-profile-restore");button.dataset.saving="true";updateCharacterProfileEditState();let submitted=false;try{const restorePromise=api("/api/v1/character/profile/restore",{method:"POST",body:JSON.stringify({version_id:id,confirmation,expected_profile:JSON.parse(savedCharacterProfile)})});submitted=true;await restorePromise;const refreshed=await refreshCharacterProfile({discard:true});announceStatus("character-profile-status",refreshed?"Previous character profile restored. The replaced active profile was retained in version history.":"Version restore was confirmed, but the active profile could not be refreshed. Refresh it before further edits.")}catch(error){submitted=submitted||error.requestSubmitted===true;if(!submitted){announceStatus("character-profile-status","Previous version was not restored; no restore request was submitted: "+error.message)}else{const refreshed=await refreshCharacterProfile({discard:true});announceStatus("character-profile-status","Restore outcome could not be confirmed: "+error.message+(refreshed?" The active profile and version list have been refreshed from the server; inspect them before retrying.":" The active profile could not be refreshed; do not assume the restore did or did not complete."))}}finally{button.dataset.saving="false";updateCharacterProfileEditState()}};
const promptLabFieldIds=["prompt-draft-name","prompt-lab-message","prompt-a","prompt-b"];
let savedPromptLabState=null;
function currentPromptLabState(){return JSON.stringify(promptLabFieldIds.map(id=>$(id)?.value??""))}
let promptDraftMutationInFlight=false;
const promptDraftRevisions=new Map();
function updatePromptLabEditState(){
 const dirty=savedPromptLabState!==null&&currentPromptLabState()!==savedPromptLabState;
 const status=$("prompt-edit-state"),draftId=$("prompt-draft-select").value,hasDraft=Boolean(draftId&&promptDraftRevisions.has(draftId)),hasVersion=Boolean($("prompt-version-select").value);
 if(status)status.textContent=dirty?"Unsaved laboratory edits — loading a draft will ask before replacing them.":"Laboratory edits saved or loaded.";
 $("prompt-update").disabled=!dirty||!hasDraft||promptDraftMutationInFlight;
 $("prompt-save").disabled=(!dirty&&!$("prompt-draft-name").value.trim())||promptDraftMutationInFlight;
 $("prompt-load").disabled=!hasDraft||promptDraftMutationInFlight;
 $("prompt-delete").disabled=!hasDraft||promptDraftMutationInFlight;
 $("prompt-restore-version").disabled=!hasDraft||!hasVersion||promptDraftMutationInFlight;
 return dirty;
}
function acceptPromptLabState(snapshot=currentPromptLabState()){savedPromptLabState=snapshot;updatePromptLabEditState()}
promptLabFieldIds.forEach(id=>$(id)?.addEventListener("input",updatePromptLabEditState));
let promptDraftLoadGeneration=0;
$("prompt-draft-select").addEventListener("change",()=>{promptDraftLoadGeneration++;updatePromptLabEditState()});
$("prompt-version-select").addEventListener("change",updatePromptLabEditState);
acceptPromptLabState();
const promptDraftMutationControlIds=["prompt-save","prompt-load","prompt-update","prompt-restore-version","prompt-delete","prompt-draft-select","prompt-version-select"];
async function runPromptDraftMutation(operation){
 if(promptDraftMutationInFlight){announceStatus("prompt-status","A prompt-draft operation is already in progress. Wait for it to finish.");return false}
 promptDraftMutationInFlight=true;
 promptDraftMutationControlIds.forEach(id=>{const control=$(id);if(!control)return;if(!control.hasAttribute("data-prompt-mutation-disabled"))control.setAttribute("data-prompt-mutation-disabled",control.disabled?"true":"false");control.disabled=true});
 $("prompt-laboratory")?.setAttribute("aria-busy","true");
 try{await operation();return true}
 finally{
  promptDraftMutationInFlight=false;
  promptDraftMutationControlIds.forEach(id=>{const control=$(id);if(!control||!control.hasAttribute("data-prompt-mutation-disabled"))return;control.disabled=control.getAttribute("data-prompt-mutation-disabled")==="true";control.removeAttribute("data-prompt-mutation-disabled")});
  $("prompt-laboratory")?.removeAttribute("aria-busy");
  updatePromptLabEditState();
 }
}
async function refreshPromptDrafts({afterMutation=false}={}){
 if(promptDraftRefreshInFlight||promptDraftMutationInFlight&&!afterMutation)return false;
 promptDraftRefreshInFlight=true;
 try{
  const result=await api("/api/v1/prompt-drafts");if(!result||!Array.isArray(result.drafts)||result.drafts.some(item=>!item||typeof item.id!=="string"||!item.id||typeof item.name!=="string"||!Number.isInteger(item.version)||item.version<1))throw new Error("The prompt-draft response has an invalid shape.");
  promptDraftRevisions.clear();result.drafts.forEach(item=>promptDraftRevisions.set(item.id,item.version));
  const select=$("prompt-draft-select"),previous=select.value,fragment=document.createDocumentFragment(),empty=document.createElement("option");empty.value="";empty.textContent=result.drafts.length?"Choose a draft":"No saved prompt drafts yet — save Candidate A or create a draft";fragment.appendChild(empty);
  result.drafts.forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.name+" · v"+(item.version||1);fragment.appendChild(option)});
  select.replaceChildren(fragment);if(result.drafts.some(item=>item.id===previous))select.value=previous;
  const emptyState=$("prompt-drafts-empty-state");
  if(emptyState){emptyState.hidden=result.drafts.length>0;emptyState.replaceChildren();if(!result.drafts.length){const message=document.createElement("p");message.className="muted";message.textContent="No saved prompt drafts yet. Enter a draft name, edit Candidate A, optionally preview it locally, then choose Save A as draft. Saving creates a reusable draft only; it does not change the active personality or send anything to chat.";const focus=document.createElement("button");focus.type="button";focus.className="secondary";focus.textContent="Name your first draft";focus.setAttribute("aria-describedby","prompt-drafts-empty-state");focus.addEventListener("click",()=> $("prompt-draft-name")?.focus());emptyState.append(message,focus)}}
  updatePromptLabEditState();
  announceStatus("prompt-status",result.drafts.length?result.drafts.length+" saved prompt draft(s).":"No saved prompt drafts yet. Name a draft and save Candidate A to create the first reusable draft.");
  return true;
 }catch(error){announceStatus("prompt-status","Could not refresh prompt drafts: "+error.message+" The previous draft list and selection remain displayed.");return false}
 finally{promptDraftRefreshInFlight=false}
}
function promptLabOverrides(instructions){
 return {
  custom_instructions:instructions,
  consent_prompts_enabled:$("consent-prompts-enabled").checked,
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
  context_messages:Number($("context-messages").value)
 };
}
const promptPreviewGenerations={a:0,b:0};
function currentPromptPreviewWorkspaceState(){
 return JSON.stringify({message:$("prompt-lab-message").value,promptA:$("prompt-a").value,promptB:$("prompt-b").value,overrides:promptLabOverrides("")});
}
async function runPromptPreview(candidate){
 const key=candidate.toLowerCase(),generation=++promptPreviewGenerations[key],workspaceSnapshot=currentPromptPreviewWorkspaceState();
 const instructions=$("prompt-"+key).value,message=$("prompt-lab-message").value,overrides=promptLabOverrides(instructions);
 let result;
 try{
  result=await api("/api/v1/personality/preview",{feedback:false,method:"POST",body:JSON.stringify({message,overrides})});
 }catch(error){
  if(generation!==promptPreviewGenerations[key]||currentPromptPreviewWorkspaceState()!==workspaceSnapshot)return {stale:true};
  throw error;
 }
 if(generation!==promptPreviewGenerations[key]||currentPromptPreviewWorkspaceState()!==workspaceSnapshot)return {stale:true};
 $("prompt-output-"+key).textContent=result.preview+"

Model: "+result.model+"
Effective settings: "+JSON.stringify(result.effective_settings);
 $("prompt-effective-"+key).textContent=result.effective_prompt;
 return {...result,stale:false,workspaceSnapshot};
}
$("prompt-preview-a").onclick=async()=>{try{announceStatus("prompt-status","Generating candidate A locally…");const result=await runPromptPreview("A");announceStatus("prompt-status",result.stale?"Candidate A preview was not applied because the laboratory changed or a newer preview replaced it. Run it again for the current inputs.":"Candidate A preview ready; nothing was sent to chat.")}catch(error){announceStatus("prompt-status","Candidate A failed: "+error.message)}};
$("prompt-preview-b").onclick=async()=>{try{announceStatus("prompt-status","Generating candidate B locally…");const result=await runPromptPreview("B");announceStatus("prompt-status",result.stale?"Candidate B preview was not applied because the laboratory changed or a newer preview replaced it. Run it again for the current inputs.":"Candidate B preview ready; nothing was sent to chat.")}catch(error){announceStatus("prompt-status","Candidate B failed: "+error.message)}};
$("prompt-compare").onclick=async()=>{
 try{
  announceStatus("prompt-status","Comparing both candidates locally…");
  const first=await runPromptPreview("A");
  if(first.stale){announceStatus("prompt-status","Comparison stopped because the laboratory changed or a newer candidate A preview replaced it. Run Compare again.");return}
  const second=await runPromptPreview("B");
  if(second.stale||second.workspaceSnapshot!==first.workspaceSnapshot){announceStatus("prompt-status","Comparison stopped because the laboratory changed or a newer preview replaced one candidate. Run Compare again so both results use the same inputs.");return}
  announceStatus("prompt-status","Both previews generated sequentially with model "+first.model+"; neither was sent to chat.");
 }catch(error){announceStatus("prompt-status","Prompt comparison failed: "+error.message)}
};
$("prompt-save").onclick=async()=>{
 await runPromptDraftMutation(async()=>{
 const submittedLabState=currentPromptLabState(),submittedName=$("prompt-draft-name").value,overrides=promptLabOverrides($("prompt-a").value);
 let requestSubmitted=false;
 try{
  const createPromise=api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"create",name:submittedName,overrides})});
  requestSubmitted=true;
  const result=await createPromise;
  if(!result?.draft||typeof result.draft.id!=="string"||!/^[a-f0-9]{12}$/.test(result.draft.id)||result.draft.version!==1)throw new Error("The server did not confirm the canonical new draft ID and initial version.");
  $("prompt-draft-select").value=result.draft.id;acceptPromptLabState(submittedLabState);
  const refreshed=await refreshPromptDrafts({afterMutation:true});
  announceStatus("prompt-status",(currentPromptLabState()===submittedLabState?"Prompt draft saved.":"Prompt draft saved from the submitted snapshot. Edits made while saving remain unsaved.")+(refreshed?"":" The saved-draft list could not be refreshed; refresh it before continuing."));
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(requestSubmitted){const refreshed=await refreshPromptDrafts({afterMutation:true});announceStatus("prompt-status","Prompt draft creation outcome is unconfirmed: "+error.message+" "+(refreshed?"The saved-draft list was refreshed; inspect it before retrying.":"The saved-draft list could not be refreshed; do not assume creation failed or retry until the list can be inspected."));}
  else announceStatus("prompt-status","Prompt draft creation was not submitted: "+error.message+" No creation request was sent.");
 }
 });
};
$("prompt-load").onclick=async({discard=false}={})=>{
 const id=$("prompt-draft-select").value;if(!id){announceStatus("prompt-status","Select a prompt draft first.");return}
 const editorStateBeforeConfirmation=currentPromptLabState(),selectionBeforeConfirmation=$("prompt-draft-select").value,loadGenerationBeforeConfirmation=promptDraftLoadGeneration;
 if(updatePromptLabEditState()&&!discard){
  let confirmed=false;
  try{confirmed=await window.LocalCastUI.confirmAction("Load this saved draft and replace the current unsaved laboratory edits?");}
  catch(error){announceStatus("prompt-status","Prompt draft load cancelled because discard confirmation could not be completed: "+error.message+" No load request was submitted and your current laboratory edits were preserved. Retry when confirmation is available.");return}
  if(!confirmed)return;
  if(currentPromptLabState()!==editorStateBeforeConfirmation||$("prompt-draft-select").value!==selectionBeforeConfirmation||promptDraftLoadGeneration!==loadGenerationBeforeConfirmation){announceStatus("prompt-status","The laboratory editor or selected draft changed while confirmation was open. Your current edits were preserved; review them and load again if you still want to replace them.");return}
 }
 const loadGeneration=++promptDraftLoadGeneration,requestedEditorState=currentPromptLabState();
 try{const result=await api("/api/v1/prompt-drafts/"+encodeURIComponent(id));const d=result.draft;promptDraftRevisions.set(id,d.version);if(loadGeneration!==promptDraftLoadGeneration||$("prompt-draft-select").value!==id||currentPromptLabState()!==requestedEditorState){announceStatus("prompt-status","The saved draft was fetched, but the selected draft or laboratory contents changed while it was loading. Your current editor and selection were preserved; load again if you still want to replace them.");return}$("prompt-draft-name").value=d.name;$("prompt-a").value=d.overrides.custom_instructions||"";const versions=$("prompt-version-select");versions.replaceChildren();(d.history||[]).slice().reverse().forEach(item=>{const option=document.createElement("option");option.value=String(item.version);option.textContent="Version "+item.version+" · "+new Date(item.updated_at).toLocaleString();versions.appendChild(option)});if(!(d.history||[]).length){const option=document.createElement("option");option.value="";option.textContent="No previous versions";versions.appendChild(option)}for(const [key,value] of Object.entries(d.overrides)){const target={personality_state:"state",personality_preset:"preset",personality_intensity:"intensity",humour_level:"humour",trait_curiosity:"trait_curiosity",trait_humour:"trait_humour",trait_enthusiasm:"trait_enthusiasm",trait_sarcasm:"trait_sarcasm",trait_friendliness:"trait_friendliness",trait_eccentricity:"trait_eccentricity",response_length:"response-length",temperature:"temperature",top_p:"top-p",top_k:"top-k",repeat_penalty:"repeat-penalty",num_predict:"num-predict",context_messages:"context-messages"}[key];if(target&&$(target))$(target).value=value}
 acceptPromptLabState();
 announceStatus("prompt-status","Draft loaded into the laboratory controls; it has not been applied to live settings.")}
 catch(error){announceStatus("prompt-status","Could not load prompt draft: "+error.message)}
};
$("prompt-update").onclick=async()=>{
 await runPromptDraftMutation(async()=>{
 const id=$("prompt-draft-select").value;if(!id){announceStatus("prompt-status","Select a prompt draft first.");return}
 let requestSubmitted=false;
 try{
  const submittedLabState=currentPromptLabState(),submittedName=$("prompt-draft-name").value,overrides=promptLabOverrides($("prompt-a").value),expectedVersion=promptDraftRevisions.get(id);
  const updatePromise=api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"update",draft_id:id,name:submittedName,overrides,expected_version:expectedVersion})});
  requestSubmitted=true;
  const result=await updatePromise;
  if(!result?.draft||result.draft.id!==id||!Number.isSafeInteger(expectedVersion)||!Number.isSafeInteger(result.draft.version)||result.draft.version!==expectedVersion+1)throw new Error("The server did not confirm the exact updated draft ID and next version.");
  acceptPromptLabState(submittedLabState);
  const refreshed=await refreshPromptDrafts({afterMutation:true});
  announceStatus("prompt-status",(currentPromptLabState()===submittedLabState?"Draft updated to version "+result.draft.version+"; previous version retained.":"Draft updated to version "+result.draft.version+" from the submitted snapshot. Edits made while saving remain unsaved.")+(refreshed?"":" The saved-draft list could not be refreshed; refresh it before another update."));
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(error.status===409){await refreshPromptDrafts({afterMutation:true});announceStatus("prompt-status","This prompt draft changed in another editor. Your current laboratory edits were preserved; reload the saved draft and review before updating again.")}
  else if(requestSubmitted){const refreshed=await refreshPromptDrafts({afterMutation:true});announceStatus("prompt-status","Prompt draft update outcome is unconfirmed: "+error.message+" "+(refreshed?"The saved-draft list was refreshed; inspect its current version before retrying.":"The saved-draft list could not be refreshed; refresh it before retrying."))}
  else announceStatus("prompt-status","Prompt draft update was not submitted: "+error.message+" No update request was sent.");
 }
 });
};
$("prompt-restore-version").onclick=async()=>{
 await runPromptDraftMutation(async()=>{
 const id=$("prompt-draft-select").value;const version=Number($("prompt-version-select").value);
 if(!id||!version){announceStatus("prompt-status","Select a draft and one of its previous versions first.");return}
 if(updatePromptLabEditState()){
  let confirmed=false;
  try{confirmed=await window.LocalCastUI.confirmAction("Restore this saved version? The current unsaved laboratory edits will be replaced when the restored draft is loaded.");}
  catch(error){announceStatus("prompt-status","Prompt-version restore cancelled because discard confirmation could not be completed: "+error.message+" No restore request was submitted and your current laboratory edits were preserved. Retry when confirmation is available.");return}
  if(!confirmed)return;
 }
 const confirmation=window.prompt("Type RESTORE PROMPT "+id+" VERSION "+version+" to restore this version as a new current version.");
 if(confirmation!=="RESTORE PROMPT "+id+" VERSION "+version)return;
 let requestSubmitted=false;
 try{
  const restorePromise=api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"restore",draft_id:id,version,confirmation,expected_version:promptDraftRevisions.get(id)})});
  requestSubmitted=true;
  const result=await restorePromise;
  if(!result?.draft||result.draft.id!==id||!Number.isSafeInteger(promptDraftRevisions.get(id))||!Number.isSafeInteger(result.draft.version)||result.draft.version!==promptDraftRevisions.get(id)+1||result.restored!==true)throw new Error("The server did not confirm restoration of the exact draft as its next version.");
  const refreshed=await refreshPromptDrafts({afterMutation:true});
  if(!refreshed){announceStatus("prompt-status","The server confirmed restoration as version "+result.draft.version+", but the draft list could not be refreshed. Refresh the list and load the draft manually.");return}
  await $("prompt-load").onclick({discard:true});
  announceStatus("prompt-status","Restored draft content as version "+result.draft.version+" and loaded it into the laboratory. It has not been applied to live settings.");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(error.status===409){await refreshPromptDrafts({afterMutation:true});announceStatus("prompt-status","This prompt draft changed in another editor. The restore was rejected; reload the current draft and review before restoring again.")}
  else if(requestSubmitted){const refreshed=await refreshPromptDrafts({afterMutation:true});announceStatus("prompt-status","Prompt version restore outcome is unconfirmed: "+error.message+" "+(refreshed?"The saved-draft list was refreshed; inspect its current version before retrying.":"The saved-draft list could not be refreshed; refresh it before retrying."))}
  else announceStatus("prompt-status","Prompt version restore was not submitted: "+error.message+" No restore request was sent.");
 }
 });
};
$("prompt-delete").onclick=async()=>{
 await runPromptDraftMutation(async()=>{
 const id=$("prompt-draft-select").value;if(!id){announceStatus("prompt-status","Select a prompt draft first.");return}
 const confirmation=window.prompt("Type DELETE PROMPT "+id+" to delete this draft.");
 if(confirmation!=="DELETE PROMPT "+id)return;
 let requestSubmitted=false;
 try{
  const deletePromise=api("/api/v1/prompt-drafts",{method:"POST",body:JSON.stringify({action:"delete",draft_id:id,confirmation,expected_version:promptDraftRevisions.get(id)})});
  requestSubmitted=true;
  const result=await deletePromise;
  if(result?.deleted!==true)throw new Error("The server did not confirm prompt-draft deletion.");
  $("prompt-draft-select").value="";
  const refreshed=await refreshPromptDrafts({afterMutation:true});
  announceStatus("prompt-status","Prompt draft deletion confirmed. "+(refreshed?"The refreshed list no longer includes the deleted draft.":"The draft list could not be refreshed; refresh it before continuing."));
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(error.status===409){await refreshPromptDrafts({afterMutation:true});announceStatus("prompt-status","This prompt draft changed in another editor. Deletion was rejected; reload and review the current draft before trying again.")}
  else if(requestSubmitted){const refreshed=await refreshPromptDrafts({afterMutation:true});announceStatus("prompt-status","Prompt draft deletion outcome is unconfirmed: "+error.message+" "+(refreshed?"The saved-draft list was refreshed; inspect whether the draft remains before retrying.":"The saved-draft list could not be refreshed; refresh it before retrying."))}
  else announceStatus("prompt-status","Prompt draft deletion was not submitted: "+error.message+" No deletion request was sent.");
 }
 });
};
let setupRefreshBusy=false,setupMutationBusy=false,setupPreviewBusy=false;
function renderSetupPreviewState(){const busy=setupPreviewBusy||setupRefreshBusy||setupMutationBusy;["setup-inference-test","setup-event-preview"].forEach(id=>{const button=$(id);if(button)button.disabled=busy})}
function renderSetupOperationState(){
 const busy=setupRefreshBusy||setupMutationBusy||setupPreviewBusy;
 const panel=$("setup-wizard");
 panel?.setAttribute("aria-busy",String(busy));
 $("setup-refresh").disabled=busy;
 renderSetupPreviewState();
 $("setup-complete").disabled=busy||!setupOverview||!setupOverview.required_ready||setupOverview.completed;
 $("setup-reopen").disabled=busy||!setupOverview||!setupOverview.completed;
 const emptyRetry=$("setup-empty-retry");if(emptyRetry)emptyRetry.disabled=busy;
}
async function refreshSetup({afterMutation=false}={}){
 if(setupPreviewBusy||setupMutationBusy&&!afterMutation)return false;
 if(setupRefreshBusy)return false;
 setupRefreshBusy=true;renderSetupOperationState();
 const panel=$("setup-wizard"),root=$("setup-steps"),hadPrevious=Boolean(root&&root.childElementCount);
 announceStatus("setup-status","Checking setup…");
 try{
  const result=await api("/api/v1/setup"),nextSetup=result&&result.setup;
  if(!nextSetup||typeof nextSetup.existing_installation!=="boolean"||typeof nextSetup.completed!=="boolean"||typeof nextSetup.completed_at!=="string"||(nextSetup.completed?(!/(?:Z|\+00:00)$/.test(nextSetup.completed_at)||parseStrictDashboardTimestamp(nextSetup.completed_at)===null):nextSetup.completed_at!=="")||typeof nextSetup.non_destructive!=="boolean"||nextSetup.non_destructive!==true||!Array.isArray(nextSetup.steps)||nextSetup.steps.length!==10||nextSetup.steps.some(step=>!step||!["hardware","inference","character","twitch","streamerbot","obs","events","memory","event_preview","offline"].includes(step.id)||typeof step.title!=="string"||!step.title.trim()||!["ready","attention","optional"].includes(step.state)||typeof step.detail!=="string"||typeof step.tab!=="string"||typeof step.required!=="boolean"||step.required!==["inference","character","twitch","streamerbot"].includes(step.id))||new Set(nextSetup.steps.map(step=>step.id)).size!==10||!Array.isArray(nextSetup.warnings)||nextSetup.warnings.some(item=>typeof item!=="string")||typeof nextSetup.note!=="string"||!nextSetup.note.trim()||typeof nextSetup.required_ready!=="boolean"||nextSetup.required_ready!==nextSetup.steps.filter(step=>step.required).every(step=>step.state==="ready")||typeof nextSetup.go_live_ready!=="boolean"||nextSetup.go_live_ready!==(nextSetup.required_ready&&Array.isArray(nextSetup.live_blockers)&&nextSetup.live_blockers.length===0)||!Array.isArray(nextSetup.live_blockers)||nextSetup.live_blockers.some(item=>typeof item!=="string")||nextSetup.warnings.length!==nextSetup.steps.filter(step=>step.required&&step.state!=="ready").length||nextSetup.warnings.some((item,index)=>item!==nextSetup.steps.filter(step=>step.required&&step.state!=="ready")[index].detail)||nextSetup.live_blockers.some((item,index)=>index<nextSetup.warnings.length&&item!==nextSetup.warnings[index]))throw new Error("The setup preflight response has an invalid shape.");
  const fragment=document.createDocumentFragment();
  const setupOwners={hardware:"system-hardware-and-inference-settings",inference:"model-library-workspace",character:"character-identity",twitch:"system-connection-settings",streamerbot:"system-connection-settings",events:"streamerbot-event-settings",memory:"system-central-permissions-and-outbound-controls",obs:"system-connection-settings",event_preview:"setup-wizard",offline:"system-offline-test-mode"};
  const setupSecondaryOwners={character:[["Open personality defaults","personality-controls"]],events:[["Review event permissions","system-central-permissions-and-outbound-controls"]],memory:[["Open viewer profiles","viewer-profile-editor"]]};
  if(!nextSetup.steps.length){const empty=document.createElement("div");empty.className="empty-state";const message=document.createElement("p");message.className="muted";message.textContent="The setup preflight returned no checklist steps. This is not confirmation that setup is complete; refresh the preflight to retrieve the required and optional checks.";const retry=document.createElement("button");retry.type="button";retry.className="secondary";retry.id="setup-empty-retry";retry.textContent="Refresh setup checklist";retry.setAttribute("aria-describedby","setup-status");retry.disabled=setupRefreshBusy||setupMutationBusy;retry.addEventListener("click",()=> $("setup-refresh")?.click());empty.append(message,retry);fragment.appendChild(empty)}
  nextSetup.steps.forEach(step=>{
   const card=document.createElement("article");card.className="card setup-step-card";
   const state=String(step.state).toLowerCase(),stateLabels={ready:"Ready",attention:"Needs attention",optional:"Optional"};
   const title=document.createElement("strong");title.textContent=step.title+" · "+(stateLabels[state]||"Status: "+state);card.appendChild(title);
   const detail=document.createElement("p");detail.className="muted";detail.textContent=step.detail;card.appendChild(detail);
   const targetId=setupOwners[step.id],target=targetId?document.getElementById(targetId):null;
   detail.id="setup-step-"+step.id+"-detail";const open=document.createElement("button");open.className="secondary";open.textContent=target?"Open relevant settings":"Open workspace";open.setAttribute("aria-label",(target?"Open relevant settings for setup step ":"Open workspace for setup step ")+step.title);open.setAttribute("aria-describedby",detail.id);open.title="Open the settings related to "+step.title;
   open.onclick=()=>target&&target.hasAttribute("data-workspace-panel")?activateWorkspacePanel(targetId):activateTab(step.tab);card.appendChild(open);
   (setupSecondaryOwners[step.id]||[]).forEach(([label,secondaryId])=>{const secondary=document.getElementById(secondaryId);if(!secondary)return;const link=document.createElement("button");link.className="secondary";link.textContent=label;link.title=label+" for setup step "+step.title;link.setAttribute("aria-label",label+" for setup step "+step.title);link.onclick=()=>activateWorkspacePanel(secondaryId);card.appendChild(link)});
   fragment.appendChild(card);
  });
  setupOverview=nextSetup;
  $("setup-warnings").textContent=(setupOverview.existing_installation?"Existing installation detected. Current settings and data will not be overwritten.
":"New installation detected.
")+(setupOverview.completed?"Setup was marked complete "+(setupOverview.completed_at||"")+".
":"Setup is not marked complete.
")+(setupOverview.warnings.length?setupOverview.warnings.map(item=>"- "+item).join("
"):"All required setup steps are ready.")+"

"+(setupOverview.go_live_ready?"LIVE READINESS: Ready — required services are available and live safety gates are clear.":"LIVE READINESS: Not ready.
"+setupOverview.live_blockers.map(item=>"- "+item).join("
"))+"

"+setupOverview.note;
  root.replaceChildren(fragment);
  announceStatus("setup-status",setupOverview.completed?"Setup complete"+(setupOverview.go_live_ready?" · live readiness clear":" · live readiness needs attention"):setupOverview.required_ready?(setupOverview.go_live_ready?"Required steps ready · live readiness clear":"Required steps ready · live safety gates still need attention"):"Some required steps need attention");
  return true;
 }catch(error){announceStatus("setup-status","Setup preflight failed: "+error.message+(hadPrevious?" The previous setup checklist remains displayed.":""));return false}
 finally{setupRefreshBusy=false;renderSetupOperationState()}
}
$("setup-refresh").onclick=()=>refreshSetup();
$("setup-inference-test").onclick=async()=>{
 if(setupPreviewBusy||setupRefreshBusy||setupMutationBusy)return;setupPreviewBusy=true;renderSetupPreviewState();renderSetupOperationState();
 $("setup-inference-result").textContent="Generating a local-only preview; nothing will be sent to chat…";announceStatus("setup-inference-status","Generating a local-only inference preview…");
 try{const result=await api("/api/v1/personality/preview",{feedback:false,method:"POST",body:JSON.stringify({message:"For the setup check, introduce yourself in one short, friendly sentence."})});$("setup-inference-result").textContent=result.preview+"

Model: "+result.model;announceStatus("setup-inference-status","Local inference preview completed. Nothing was sent to chat.")}
 catch(error){$("setup-inference-result").textContent="Local inference preview failed: "+error.message;announceStatus("setup-inference-status","Local inference preview failed: "+error.message)}
 finally{setupPreviewBusy=false;renderSetupPreviewState();renderSetupOperationState()}
};
$("setup-offline-test").onclick=()=>activateTab("safety");
$("setup-event-preview").onclick=async()=>{
 if(setupPreviewBusy||setupRefreshBusy||setupMutationBusy)return;setupPreviewBusy=true;renderSetupPreviewState();renderSetupOperationState();
 $("setup-event-preview-result").textContent="Generating a synthetic OBS scene-change reaction locally; no event will be sent to Streamer.bot…";announceStatus("setup-event-preview-status","Generating an offline event-reaction preview…");
 try{
  const result=await api("/api/v1/setup",{feedback:false,method:"POST",body:JSON.stringify({action:"offline_event_preview"})});
  $("setup-event-preview-result").textContent=result.preview+"

Event: "+result.event_type+" · Scene: "+result.scene_name+"
No public output, Streamer.bot action, viewer-history write or live stream-state change occurred.";announceStatus("setup-event-preview-status","Offline event-reaction preview completed. No public output or Streamer.bot action occurred.");
 }catch(error){$("setup-event-preview-result").textContent="Offline event-reaction preview failed: "+error.message;announceStatus("setup-event-preview-status","Offline event-reaction preview failed: "+error.message)}
 finally{setupPreviewBusy=false;renderSetupPreviewState();renderSetupOperationState()}
};

async function runSetupMutation(action){
 if(setupMutationBusy||setupRefreshBusy||setupPreviewBusy)return;
 if(action==="complete"&&(!setupOverview||!setupOverview.required_ready||setupOverview.completed))return;
 if(action==="reopen"&&(!setupOverview||!setupOverview.completed))return;
 const phrase=action==="complete"?"COMPLETE SETUP":"REOPEN SETUP";
 const promptText=action==="complete"?"Type COMPLETE SETUP to mark this installation configured.":"Type REOPEN SETUP to resume the wizard.";
 const confirmation=window.prompt(promptText);
 if(confirmation!==phrase)return;
 setupMutationBusy=true;renderSetupOperationState();
 let requestSubmitted=false,confirmed=false;
 try{
  const request=api("/api/v1/setup",{method:"POST",body:JSON.stringify({action,confirmation})});
  requestSubmitted=true;
  const result=await request;
  if(!result||typeof result.completed!=="boolean"||result.completed!==(action==="complete"))throw new Error("The server did not confirm the requested setup state.");
  if(action==="complete"&&(!result.state||result.state.schema_version!==1||result.state.completed!==true||typeof result.state.completed_at!=="string"||!Number.isFinite(Date.parse(result.state.completed_at))||!/(?:Z|\+00:00)$/.test(result.state.completed_at)))throw new Error("The server did not return a valid persisted setup-completion record.");
  confirmed=true;
  const refreshed=await refreshSetup({afterMutation:true});
  if(!refreshed)announceStatus("setup-status",action==="complete"?"Setup was marked complete, but the follow-up checklist refresh failed. Refresh to inspect the current state.":"Setup was reopened, but the follow-up checklist refresh failed. Refresh to inspect the current state.");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(!requestSubmitted){
   announceStatus("setup-status","Setup change was not submitted: "+error.message);
  }else{
   const refreshed=await refreshSetup({afterMutation:true});
   if(!refreshed){
    announceStatus("setup-status",(confirmed?"Setup change was confirmed, but checklist refresh failed. ":"Setup change outcome is unknown. ")+"The current setup state could not be verified; refresh before retrying.");
   }else if(setupOverview.completed===(action==="complete")){
    announceStatus("setup-status",confirmed?(action==="complete"?"Setup completion is confirmed.":"Setup reopening is confirmed."):(action==="complete"?"The response was uncertain, but refreshed setup status confirms completion.":"The response was uncertain, but refreshed setup status confirms setup is reopened."));
   }else{
    announceStatus("setup-status","Refreshed setup status does not match the requested change. Current state: "+(setupOverview.completed?"complete":"not complete")+". Review the checklist before retrying.");
   }
  }
 }
 finally{setupMutationBusy=false;renderSetupOperationState()}
}
$("setup-complete").onclick=()=>runSetupMutation("complete");
$("setup-reopen").onclick=()=>runSetupMutation("reopen");
let profileEditorBaseline=null;
let profileEditorHasLoaded=false;
let profileLoadRequest=0;
let profileRefreshRequest=0;
let profileRefreshBusy=false;
let profileOperationBusy=false;
function profileEditorValue(){return JSON.stringify({name:$("profile-name").value,json:$("profile-json").value})}
profileEditorBaseline=profileEditorValue();
function profileEditorDirty(){return profileEditorBaseline!==null&&profileEditorValue()!==profileEditorBaseline}
function profileJsonDraftDirty(){if(!$("profile-json").value)return false;try{return JSON.parse(profileEditorBaseline||"{}").json!==$("profile-json").value}catch{return true}}
function renderProfileEditorState(){
 const dirty=profileEditorDirty();
 $("profile-select").disabled=profileOperationBusy||profileRefreshBusy;
 $("profile-name").disabled=profileOperationBusy||profileRefreshBusy;
 $("profile-json").disabled=profileOperationBusy||profileRefreshBusy;
 $("profiles-refresh").disabled=profileOperationBusy||profileRefreshBusy;
 $("profile-load").disabled=profileOperationBusy||profileRefreshBusy||!$("profile-select").value;
 $("profile-create").disabled=profileOperationBusy||profileRefreshBusy;
 $("profile-update").disabled=profileOperationBusy||profileRefreshBusy||!$("profile-select").value;
 $("profile-duplicate").disabled=profileOperationBusy||profileRefreshBusy||!$("profile-select").value;
 $("profile-apply").disabled=profileOperationBusy||profileRefreshBusy||!$("profile-select").value;
 $("profile-delete").disabled=profileOperationBusy||profileRefreshBusy||!$("profile-select").value;
 $("profile-export").disabled=profileOperationBusy||profileRefreshBusy||!$("profile-select").value;
 $("profile-import").disabled=profileOperationBusy||profileRefreshBusy||!$("profile-json").value.trim();
 const hasProfileTemplates=$("profile-template").options.length>1;
 $("profile-template").disabled=profileOperationBusy||profileRefreshBusy||profileTemplatesRefreshInFlight;
 $("profile-create-template").disabled=profileOperationBusy||profileRefreshBusy||profileTemplatesRefreshInFlight||!hasProfileTemplates;
 $("profile-create-template").title=hasProfileTemplates?"Create a saved profile from the selected built-in template. This does not apply the profile.":"No built-in templates are currently available; save current settings as a new profile or import profile JSON instead.";
 $("profiles-edit-state").textContent=!profileEditorHasLoaded&&!$("profile-select").value
  ?"New profile draft. Save current settings as a new profile or import the JSON draft to create a saved profile."
  :dirty
   ?"Unsaved profile draft. Save current settings as a new profile, update from current settings, or import the JSON draft; refresh/reload will ask before discarding."
   :"Profile editor matches its last loaded or imported state.";
 $("profile-load-help").textContent=$("profile-select").value
  ?"Reloads the selected saved profile and replaces the local name/JSON draft."
  :"Choose a saved profile to enable reload.";
 return dirty;
}
function acceptProfileEditorState(){profileEditorBaseline=profileEditorValue();profileEditorHasLoaded=true;renderProfileEditorState()}
async function confirmProfileEditorDiscard(action){
 if(!profileEditorDirty())return true;
 if(profileOperationBusy){announceStatus("profiles-status","A saved-profile operation is already in progress. Wait for it to finish before confirming this action.");return false}
 const requestedEditorSnapshot=profileEditorValue();
 const requestedSelectedId=profileEditorSelectedId;
 const requestedSelection=$("profile-select").value;
 setProfileOperationBusy(true);
 let confirmed=false;
 try{
  confirmed=await window.LocalCastUI.confirmAction(action+"? This will discard the unsaved profile name/JSON draft.");
  if(!confirmed)return false;
  if(profileEditorValue()!==requestedEditorSnapshot||profileEditorSelectedId!==requestedSelectedId||$("profile-select").value!==requestedSelection){
   announceStatus("profiles-status","The profile editor or selection changed while discard confirmation was open. The action was cancelled and your current draft was preserved.");
   return false;
  }
  return true;
 }catch(error){
  announceStatus("profiles-status","The action was cancelled because discard confirmation could not be completed: "+error.message+". Your current draft was preserved.");
  return false;
 }finally{setProfileOperationBusy(false)}
}
function setProfileOperationBusy(value){profileOperationBusy=Boolean(value);renderProfileEditorState()}
function validateUpdatedProfileIdentity(profile,expectedId,expectedName,previousRevision){
 const normalizedName=typeof expectedName==="string"?expectedName.trim().replace(/\s+/g," "):"";
 const validUtc=value=>typeof value==="string"
  &&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)$/.test(value)
  &&Number.isFinite(Date.parse(value));
 return Boolean(profile&&typeof profile==="object"&&!Array.isArray(profile)
  &&profile.id===expectedId&&/^[a-f0-9]{12}$/.test(expectedId)
  &&typeof profile.name==="string"&&profile.name===normalizedName
  &&profile.name.length>=1&&profile.name.length<=48
  &&validUtc(profile.created_at)&&validUtc(profile.updated_at)
  &&profile.updated_at!==previousRevision
  &&profile.settings&&typeof profile.settings==="object"&&!Array.isArray(profile.settings)
  &&profile.hardware&&typeof profile.hardware==="object"&&!Array.isArray(profile.hardware)
  &&profile.character_profile&&typeof profile.character_profile==="object"&&!Array.isArray(profile.character_profile)
  &&profile.model_parameters&&typeof profile.model_parameters==="object"&&!Array.isArray(profile.model_parameters));
}
function validateLoadedProfileIdentity(profile,expectedId){
 const expectedRevision=profileRevisions.get(expectedId);
 return Boolean(profile&&typeof profile==="object"&&!Array.isArray(profile)
  &&profile.id===expectedId&&/^[a-f0-9]{12}$/.test(expectedId)
  &&typeof profile.name==="string"&&profile.name.trim()===profile.name
  &&profile.name.length>=1&&profile.name.length<=48
  &&typeof profile.updated_at==="string"
  &&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)$/.test(profile.updated_at)
  &&Number.isFinite(Date.parse(profile.updated_at))
  &&(!expectedRevision||profile.updated_at===expectedRevision)
  &&profile.settings&&typeof profile.settings==="object"&&!Array.isArray(profile.settings)
  &&profile.hardware&&typeof profile.hardware==="object"&&!Array.isArray(profile.hardware)
  &&profile.character_profile&&typeof profile.character_profile==="object"&&!Array.isArray(profile.character_profile)
  &&profile.model_parameters&&typeof profile.model_parameters==="object"&&!Array.isArray(profile.model_parameters));
}
function renderProfilePayload(profile){
 if(!profile||typeof profile.name!=="string"||!profile.settings||typeof profile.settings!=="object"||Array.isArray(profile.settings))throw new Error("The profile response is missing its name or settings.");
 $("profile-name").value=profile.name;
 $("profile-json").value=JSON.stringify({name:profile.name,settings:profile.settings,hardware:profile.hardware||{},character_profile:profile.character_profile||{},model_parameters:profile.model_parameters||{}},null,2);
 acceptProfileEditorState();
}
function renderProfilesEmptyState(profileCount){
 const emptyState=$("profiles-empty-state");
 if(!emptyState)return;
 const hasTemplates=$("profile-template").options.length>1;
 emptyState.hidden=profileCount>0;
 emptyState.replaceChildren();
 if(profileCount>0)return;
 const createAction=document.createElement("button");
 createAction.type="button";createAction.className="secondary";createAction.textContent="Save current configuration as a profile";
 createAction.setAttribute("aria-describedby","profiles-empty-state");
 createAction.addEventListener("click",()=>{
  const name=$("profile-name");
  if(name){name.focus();name.scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"center"});}
 });
 emptyState.appendChild(createAction);
 const explanation=document.createElement("span");
 explanation.textContent="No saved profiles yet. Save the current configuration as a named profile"+(hasTemplates?", create one from a built-in template":"")+", or import a profile JSON file. Saving a profile creates a reusable snapshot; it does not apply or restart services.";
 emptyState.appendChild(explanation);
 if(hasTemplates){
  const templateAction=document.createElement("button");
  templateAction.type="button";templateAction.className="secondary";templateAction.textContent="Choose a built-in template";
  templateAction.setAttribute("aria-describedby","profiles-empty-state");
  templateAction.addEventListener("click",()=>$("profile-template")?.focus());
  emptyState.appendChild(document.createTextNode(" "));
  emptyState.appendChild(templateAction);
 }
 const importAction=document.createElement("button");
 importAction.type="button";importAction.className="secondary";importAction.textContent="Import profile JSON";
 importAction.setAttribute("aria-describedby","profiles-empty-state");
 importAction.addEventListener("click",()=>$("profile-import")?.click());
 emptyState.appendChild(document.createTextNode(" "));
 emptyState.appendChild(importAction);
}
async function refreshProfiles({discard=false,preserveDraft=false}={}){
 if(profileRefreshBusy){announceStatus("profiles-status","A saved-profile refresh is already in progress. Wait for it to finish before refreshing again.");return false}
 if(profileOperationBusy){announceStatus("profiles-status","Profile refresh is paused while a profile operation is in progress.");return false}
 const requestId=++profileRefreshRequest;
 profileLoadRequest++;
 profileRefreshBusy=true;renderProfileEditorState();
 const select=$("profile-select"),previous=select.value,shouldReloadDraft=profileEditorDirty()&&!discard&&!preserveDraft;
 if(shouldReloadDraft){
  const requestedEditorSnapshot=profileEditorValue();
  const requestedSelectedId=profileEditorSelectedId;
  const requestedSelection=select.value;
  const confirmed=await confirmProfileEditorDiscard("Refresh the saved profile list");
  if(!confirmed){profileRefreshBusy=false;renderProfileEditorState();return false;}
  if(profileEditorValue()!==requestedEditorSnapshot||profileEditorSelectedId!==requestedSelectedId||select.value!==requestedSelection){
   announceStatus("profiles-status","Profile refresh cancelled because the editor or selected profile changed while discard confirmation was open. Your current draft was preserved.");
   profileRefreshBusy=false;renderProfileEditorState();return false;
  }
 }
 try{
  const result=await api("/api/v1/profiles");
  if(requestId!==profileRefreshRequest)return false;
  if(!result||!Array.isArray(result.profiles)||result.profiles.some(item=>{if(!item||typeof item.id!=="string"||!/^[a-f0-9]{12}$/.test(item.id)||typeof item.name!=="string"||!item.name.trim()||item.name.length>48||typeof item.created_at!=="string"||typeof item.updated_at!=="string"||![item.created_at,item.updated_at].every(value=>/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)$/.test(value)&&Number.isFinite(Date.parse(value)))||!["setting_count","hardware_setting_count","character_field_count","model_override_count"].every(key=>Number.isSafeInteger(item[key])&&item[key]>=0)||typeof item.last_applied!=="boolean"||typeof item.active!=="boolean"||item.active!==item.last_applied)return true;return false;})||new Set(result.profiles.map(item=>item.id)).size!==result.profiles.length)throw new Error("The profile response has an invalid shape.");
  profileRevisions=new Map(result.profiles.map(item=>[item.id,item.updated_at]));
  const fragment=document.createDocumentFragment(),empty=document.createElement("option");empty.value="";empty.textContent=result.profiles.length?"Choose a profile":"No saved profiles yet — save current settings as a new profile";fragment.appendChild(empty);
  result.profiles.forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.name+(item.last_applied?" · last applied":"");fragment.appendChild(option)});
  select.replaceChildren(fragment);
  renderProfilesEmptyState(result.profiles.length);
  if(result.profiles.some(item=>item.id===previous))select.value=previous;
  else if(previous){
   select.value="";profileEditorSelectedId="";
   if(discard||!profileEditorDirty()){$("profile-name").value="";$("profile-json").value="";profileEditorBaseline=profileEditorValue();profileEditorHasLoaded=false}
   announceStatus("profiles-status","The selected profile no longer exists. Choose another profile; the local draft was "+(profileEditorDirty()?"preserved.":"cleared."));
  }
  if(shouldReloadDraft&&select.value){profileEditorSelectedId=select.value;profileRefreshBusy=false;renderProfileEditorState();await loadSelectedProfile({discard:true})}
  else if(shouldReloadDraft&&!select.value){$("profile-name").value="";$("profile-json").value="";profileEditorBaseline=profileEditorValue();profileEditorHasLoaded=false}
  renderProfileEditorState();
  if(!previous||select.value)announceStatus("profiles-status",result.profiles.length+" saved profile(s) available."+(profileEditorDirty()?" Unsaved local draft preserved.":""));
  return true;
 }catch(error){if(requestId===profileRefreshRequest)announceStatus("profiles-status","Could not refresh profiles: "+error.message+" The previous profile list and editor remain available.");return false}
 finally{if(requestId===profileRefreshRequest){profileRefreshBusy=false;renderProfileEditorState()}}
}
async function loadSelectedProfile({discard=false}={}){
 if(profileOperationBusy||profileRefreshBusy)return false;
 const id=$("profile-select").value;if(!id)return false;
 if(profileEditorDirty()&&!discard){
  const requestedEditorSnapshot=profileEditorValue(),requestedSelectedId=profileEditorSelectedId,requestedSelection=$("profile-select").value,requestedSelectionGeneration=profileSelectionRequest;
  const confirmed=await confirmProfileEditorDiscard("Reload the selected saved profile");
  if(!confirmed)return false;
  if(profileEditorValue()!==requestedEditorSnapshot||profileEditorSelectedId!==requestedSelectedId||$("profile-select").value!==requestedSelection||profileSelectionRequest!==requestedSelectionGeneration){
   announceStatus("profiles-status","Profile load cancelled because the editor or selection changed while discard confirmation was open. Your current draft was preserved.");
   renderProfileEditorState();return false;
  }
 }
 const requestId=++profileLoadRequest;
 $("profile-load").disabled=true;
 try{
  const result=await api("/api/v1/profiles/"+encodeURIComponent(id));
  if(requestId!==profileLoadRequest||$("profile-select").value!==id)return false;
  if(!result||!validateLoadedProfileIdentity(result.profile,id))throw new Error("The server returned a profile with an invalid identity, revision or data shape.");
  renderProfilePayload(result.profile);
  announceStatus("profiles-status","Loaded saved profile “"+result.profile.name+"”. This is an editor load only; it has not been applied to current settings.");
  return true;
 }catch(error){if(requestId===profileLoadRequest)announceStatus("profiles-status","Could not load profile: "+error.message+" The previous editor contents remain.");return false}
 finally{if(requestId===profileLoadRequest)renderProfileEditorState()}
}
$("profile-name").addEventListener("input",renderProfileEditorState);
$("profile-json").addEventListener("input",renderProfileEditorState);
$("profiles-refresh").onclick=()=>refreshProfiles();
let profileSelectionRequest=0;
$("profile-select").onchange=async()=>{
 const selectionRequest=++profileSelectionRequest;
 const nextId=$("profile-select").value;
 const requestedEditorSnapshot=profileEditorValue();
 const requestedSelectedId=profileEditorSelectedId;
 if(profileEditorDirty()){
  const confirmed=await confirmProfileEditorDiscard("Switch to another saved profile");
  if(selectionRequest!==profileSelectionRequest)return;
  if(!confirmed){
   if($("profile-select").value===nextId&&profileEditorSelectedId===requestedSelectedId&&profileEditorValue()===requestedEditorSnapshot)$("profile-select").value=requestedSelectedId||"";
   renderProfileEditorState();return;
  }
  if(profileEditorValue()!==requestedEditorSnapshot||profileEditorSelectedId!==requestedSelectedId||$("profile-select").value!==nextId){
   announceStatus("profiles-status","Profile switch cancelled because the editor or selection changed while discard confirmation was open. Your current draft was preserved.");
   if(selectionRequest===profileSelectionRequest&&$("profile-select").value===nextId)$("profile-select").value=requestedSelectedId||"";
   renderProfileEditorState();return;
  }
 }
 if(selectionRequest!==profileSelectionRequest)return;
 profileEditorSelectedId=nextId;
 if(nextId)await loadSelectedProfile({discard:true});
 else{profileLoadRequest++;$("profile-name").value="";$("profile-json").value="";profileEditorBaseline=profileEditorValue();profileEditorHasLoaded=false;renderProfileEditorState()}
};
let profileRevisions=new Map();
let profileEditorSelectedId="";
$("profile-load").onclick=()=>loadSelectedProfile();
function validateCreatedProfileIdentity(profile,expectedName){
 const normalizedName=typeof expectedName==="string"?expectedName.trim().replace(/\s+/g," "):"";
 return Boolean(profile&&typeof profile==="object"&&!Array.isArray(profile)
  &&typeof profile.id==="string"&&/^[a-f0-9]{12}$/.test(profile.id)
  &&typeof profile.name==="string"&&profile.name===normalizedName
  &&profile.name.length>0&&profile.name.length<=48);
}
$("profile-create").onclick=async()=>{
 if(profileOperationBusy||profileRefreshBusy){announceStatus("profiles-status","Another saved-profile operation is already in progress. Wait for it to finish before creating a profile.");return}
 const draftSnapshot=profileEditorValue(),selectedIdSnapshot=$("profile-select").value;
 if(profileJsonDraftDirty()){
  setProfileOperationBusy(true);
  let confirmed=false;
  try{confirmed=await window.LocalCastUI.confirmAction("Save current settings as a new profile? The unsaved JSON draft will be replaced; the profile name will be used.")}
  catch(error){setProfileOperationBusy(false);announceStatus("profiles-status","Profile creation cancelled because confirmation could not be completed: "+error.message+". Your draft was preserved.");return}
  if(!confirmed){setProfileOperationBusy(false);return}
  if(profileEditorValue()!==draftSnapshot||$("profile-select").value!==selectedIdSnapshot){
   setProfileOperationBusy(false);
   announceStatus("profiles-status","Profile creation cancelled because the editor or selected profile changed while confirmation was open. Your current draft was preserved; review it and try again.");
   return;
  }
 }
 const previousIds=new Set(Array.from($("profile-select").options,option=>option.value).filter(Boolean));
 setProfileOperationBusy(true);
 let requestSubmitted=false,createdId="",operationError="";
 try{
  const createPromise=api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"create",name:$("profile-name").value})});
  requestSubmitted=true;
  const result=await createPromise;
  if(!result||!validateCreatedProfileIdentity(result.profile,$("profile-name").value))throw new Error("The server did not confirm the new profile with the requested name and a valid profile ID.");
  createdId=result.profile.id;
 }catch(error){requestSubmitted=requestSubmitted||error.requestSubmitted===true;operationError=error.message}
 finally{setProfileOperationBusy(false)}
 if(!requestSubmitted){announceStatus("profiles-status","Profile creation was not submitted: "+operationError+" No create request was sent.");return}
 if(!createdId){
  const refreshed=await refreshProfiles({preserveDraft:true});
  if(!refreshed){announceStatus("profiles-status","Profile creation outcome is unknown: "+operationError+" The inventory refresh also failed. The editor draft was preserved; refresh profiles before retrying.");return}
  const candidates=Array.from($("profile-select").options).filter(option=>option.value&&!previousIds.has(option.value));
  announceStatus("profiles-status","Profile creation response was unconfirmed: "+operationError+(candidates.length?" Newly visible profile candidate(s): "+candidates.map(option=>option.textContent+" ("+option.value+")").join(", ")+". This inventory difference is not proof that this request created them; inspect before retrying.":" No new profile is visible in the refreshed list. Inspect the inventory before retrying.")+" The editor draft was preserved.");
  return;
 }
 profileEditorSelectedId=createdId;
 const refreshed=await refreshProfiles({discard:true});
 if(!refreshed){announceStatus("profiles-status","The server confirmed profile creation (ID "+createdId+"), but the profile list could not be refreshed. Refresh profiles before continuing; current settings were the source and were not separately applied.");return}
 $("profile-select").value=createdId;
 const loaded=await loadSelectedProfile({discard:true});
 if(!loaded){announceStatus("profiles-status","The server confirmed profile creation (ID "+createdId+"), but its saved contents could not be reloaded. Refresh the list and load the profile manually.");return}
 announceStatus("profiles-status","New profile saved from current settings. It is not applied separately; current settings were already the source.");
};
$("profile-update").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 if(profileEditorDirty()&&!await confirmProfileEditorDiscard("Update the selected saved profile from current settings"))return;
 setProfileOperationBusy(true);
 let requestSubmitted=false,updateConfirmed=false,updateError="";
 try{
  const expectedUpdatedAt=profileRevisions.get(id);if(!expectedUpdatedAt)throw new Error("The selected profile revision is unavailable. Refresh the profile list before updating.");
  const requestedName=$("profile-name").value;
  const updatePromise=api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"update",profile_id:id,name:requestedName,expected_updated_at:expectedUpdatedAt})});
  requestSubmitted=true;
  const result=await updatePromise;
  if(!result||!validateUpdatedProfileIdentity(result.profile,id,requestedName,expectedUpdatedAt))throw new Error("The server did not confirm the selected profile update with its expected identity, new revision and complete saved data.");
  updateConfirmed=true;
 }catch(error){requestSubmitted=requestSubmitted||error.requestSubmitted===true;updateError=error.message}
 finally{setProfileOperationBusy(false)}
 if(!requestSubmitted){announceStatus("profiles-status","Profile update was not submitted: "+updateError+" No update request was sent.");return}
 if(!updateConfirmed){
  const refreshed=await refreshProfiles({preserveDraft:true});
  if(requestSubmitted&&updateError&&/409|conflict/i.test(updateError)){
   announceStatus("profiles-status",refreshed?"This saved profile changed in another editor. The stale update was rejected before mutation; the latest profile list and revision were refreshed, and your editor draft was preserved. Review the current saved profile before trying again.":"This saved profile changed in another editor, but the latest profile list could not be refreshed. Your editor draft was preserved; refresh profiles before retrying.");
  }else announceStatus("profiles-status",refreshed?"Profile update outcome is unconfirmed: "+updateError+" The saved-profile list was refreshed and the selected profile remains listed, but the list cannot confirm whether its contents or name were updated. The editor draft was preserved; inspect/reload the saved profile before retrying.":"Profile update outcome is unknown: "+updateError+" The follow-up profile-list refresh also failed. The editor draft was preserved; refresh the list and inspect the saved profile before retrying.");
  return;
 }
 const refreshed=await refreshProfiles({discard:true});
 if(!refreshed){announceStatus("profiles-status","The server confirmed the selected profile update, but the saved-profile list could not be refreshed. Refresh profiles before continuing.");return}
 $("profile-select").value=id;profileEditorSelectedId=id;
 const loaded=await loadSelectedProfile({discard:true});
 if(!loaded){announceStatus("profiles-status","The server confirmed the profile update, but its saved contents could not be reloaded. Refresh the list and load the profile manually.");return}
 announceStatus("profiles-status","Selected profile updated from current settings. The JSON editor is an import/export view; editing it alone does not change the stored profile.");
};
$("profile-duplicate").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 if(profileEditorDirty()&&!await confirmProfileEditorDiscard("Duplicate the selected saved profile"))return;
 const previousIds=new Set(Array.from($("profile-select").options,option=>option.value).filter(Boolean));
 setProfileOperationBusy(true);
 let requestSubmitted=false,duplicateId="",operationError="";
 try{
  const expectedUpdatedAt=profileRevisions.get(id);if(!expectedUpdatedAt)throw new Error("The selected source profile revision is unavailable. Refresh the profile list before duplicating.");
  const duplicatePromise=api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"duplicate",profile_id:id,name:$("profile-name").value,expected_updated_at:expectedUpdatedAt})});
  requestSubmitted=true;
  const result=await duplicatePromise;
  if(!result||!validateCreatedProfileIdentity(result.profile,$("profile-name").value))throw new Error("The server did not confirm the duplicate with the requested name and a valid profile ID.");
  duplicateId=result.profile.id;
 }catch(error){requestSubmitted=requestSubmitted||error.requestSubmitted===true;operationError=error.message}
 finally{setProfileOperationBusy(false)}
 if(!requestSubmitted){announceStatus("profiles-status","Profile duplication was not submitted: "+operationError+" No duplicate request was sent.");return}
 if(!duplicateId){
  const refreshed=await refreshProfiles({preserveDraft:true});
  if(requestSubmitted&&operationError&&/409|conflict/i.test(operationError)){
   announceStatus("profiles-status",refreshed?"The source profile changed in another editor. Duplication was rejected before mutation; the latest profile revision was refreshed and the editor draft was preserved. Review the source profile before trying again.":"The source profile changed in another editor, but its latest revision could not be refreshed. Your editor draft was preserved; refresh profiles before retrying.");
   return;
  }
  if(!refreshed){announceStatus("profiles-status","Profile duplication outcome is unknown: "+operationError+" The inventory refresh also failed. Refresh profiles before retrying.");return}
  const candidates=Array.from($("profile-select").options).filter(option=>option.value&&!previousIds.has(option.value));
  announceStatus("profiles-status","Profile duplication response was unconfirmed: "+operationError+(candidates.length?" Newly visible profile candidate(s): "+candidates.map(option=>option.textContent+" ("+option.value+")").join(", ")+". This inventory difference is not proof that this request created them; inspect before retrying.":" No new profile is visible in the refreshed list. Inspect the inventory before retrying."));
  return;
 }
 profileEditorSelectedId=duplicateId;
 const refreshed=await refreshProfiles({discard:true});
 if(!refreshed){announceStatus("profiles-status","The server confirmed duplication (ID "+duplicateId+"), but the profile list could not be refreshed. Refresh profiles before continuing; the duplicate has not been applied.");return}
 $("profile-select").value=duplicateId;
 if(!await loadSelectedProfile({discard:true})){announceStatus("profiles-status","The server confirmed duplication (ID "+duplicateId+"), but its contents could not be reloaded. Refresh the list and load it manually; the duplicate has not been applied.");return}
 announceStatus("profiles-status","Profile duplicated. The duplicate is saved but not applied.");
};
function validateProfileApplyAcknowledgement(result,expectedName){if(!result||typeof result!=="object"||Array.isArray(result)||result.applied!==true||result.profile!==expectedName||!validateProfileApplySummary(result.summary))return false;const summary=result.summary,requiresManualApply=summary.restart_required_keys.length>0||summary.hardware_changed_keys.length>0,expectedMode=requiresManualApply?"manual_apply":"next_consumption";const expectedDescription="Saved profile “"+expectedName+"” is now the desired configuration. Changed settings: "+(summary.changed_keys.join(", ")||"none")+"; hardware changes: "+(summary.hardware_changed_keys.join(", ")||"none")+"; character profile: "+(summary.character_profile_changed?"changed":"unchanged")+"; per-model inference parameters: "+(summary.model_parameters_changed?"changed":"unchanged")+(requiresManualApply?". Running services were not restarted. Review the affected services and explicitly apply/restart where required.":". Changes take effect at their normal consumption boundaries; no service restart was required and none was performed.");const info=result.apply_info,entry=info&&typeof info==="object"&&!Array.isArray(info)&&Object.keys(info).length===1?info.configuration_profile:null;if(!entry||typeof entry!=="object"||Array.isArray(entry)||Object.keys(entry).sort().join(",")!=="description,mode"||entry.mode!==expectedMode||entry.description!==expectedDescription)return false;if(!Array.isArray(result.restart_required_settings)||JSON.stringify(result.restart_required_settings)!==JSON.stringify(summary.restart_required_keys))return false;const dependencies=result.restart_dependency_services;if(!dependencies||typeof dependencies!=="object"||Array.isArray(dependencies)||Object.keys(dependencies).length!==Object.keys(summary.restart_dependency_services).length)return false;return Object.entries(summary.restart_dependency_services).every(([key,value])=>Object.hasOwn(dependencies,key)&&dependencies[key]===value)}
function validateProfileApplySummary(summary){
 const stringList=value=>Array.isArray(value)&&value.every(item=>typeof item==="string"&&item.length>0&&item.trim()===item)&&new Set(value).size===value.length;
 if(!summary||typeof summary!=="object"||Array.isArray(summary)
  ||!stringList(summary.changed_keys)||!stringList(summary.hardware_changed_keys)
  ||!stringList(summary.restart_required_keys)
  ||!summary.hardware_changed_keys.every(key=>summary.restart_required_keys.includes(key))
  ||typeof summary.character_profile_changed!=="boolean"
  ||typeof summary.model_parameters_changed!=="boolean"
  ||typeof summary.model_reload_required!=="boolean"
  ||summary.model_reload_required!==summary.changed_keys.includes("model")
  ||!summary.restart_dependency_services||typeof summary.restart_dependency_services!=="object"
  ||Array.isArray(summary.restart_dependency_services)
  ||Object.keys(summary.restart_dependency_services).length!==summary.restart_required_keys.length
  ||summary.restart_required_keys.some(key=>typeof summary.restart_dependency_services[key]!=="string"||summary.restart_dependency_services[key]!== (key==="model"||summary.hardware_changed_keys.includes(key)?"llama.cpp inference service":"chatbot runtime"))
  ||typeof summary.takes_effect!=="string")return false;
 const expectedEffect=summary.restart_required_keys.length?"after llama.cpp/chatbot runtime restart":summary.model_reload_required?"after the selected model is reloaded":summary.model_parameters_changed?"on subsequent inference requests for affected models":"on subsequent runtime operations";
 if(summary.takes_effect!==expectedEffect)return false;
 return summary.restart_required_keys.every(key=>Object.hasOwn(summary.restart_dependency_services,key));
}
$("profile-apply").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a saved profile first.");return}
 let applyRequestSubmitted=false;
 setProfileOperationBusy(true);
 try{
  const preview=await api("/api/v1/profiles",{feedback:false,method:"POST",body:JSON.stringify({action:"preview",profile_id:id})});
  const summary=preview?.summary;
  if(!preview?.profile||preview.profile.id!==id||typeof preview.profile.name!=="string"||!preview.profile.name.trim()||typeof preview.base_fingerprint!=="string"||!/^[a-f0-9]{64}$/.test(preview.base_fingerprint)||typeof preview.profile_fingerprint!=="string"||!/^[a-f0-9]{64}$/.test(preview.profile_fingerprint)||!validateProfileApplySummary(summary))throw new Error("The profile preview response is incomplete or has no valid configuration fingerprint.");
  $("profile-summary").textContent="Profile: "+preview.profile.name+"
Changed settings: "+(summary.changed_keys.join(", ")||"none")+"
Hardware changes: "+((summary.hardware_changed_keys||[]).join(", ")||"none")+"
Restart-required: "+(summary.restart_required_keys.join(", ")||"none")+"
Affected services: "+(Object.entries(summary.restart_dependency_services).map(([key,service])=>key+" → "+service).join(", ")||"none")+"
Effect: "+(summary.takes_effect||"Not reported");
  if(!await window.LocalCastUI.confirmAction("Apply saved profile "+preview.profile.name+"?
Changed: "+(summary.changed_keys.join(", ")||"none")+"
Hardware: "+((summary.hardware_changed_keys||[]).join(", ")||"none")+"
Restart required for: "+(summary.restart_required_keys.join(", ")||"none")+"
Affected services: "+(Object.entries(summary.restart_dependency_services).map(([key,service])=>key+" → "+service).join(", ")||"none")+"
Effect: "+summary.takes_effect+". No services will be restarted automatically."))return;
  const confirmation=window.prompt("Type APPLY PROFILE "+id+" to confirm.");
  if(confirmation!=="APPLY PROFILE "+id){announceStatus("profiles-status","Profile apply cancelled. Current settings were not changed.");return}
  const applyPromise=api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"apply",profile_id:id,confirmation,base_fingerprint:preview.base_fingerprint,profile_fingerprint:preview.profile_fingerprint})});
  applyRequestSubmitted=true;
  const applied=await applyPromise;
  if(!validateProfileApplyAcknowledgement(applied,preview.profile.name))throw new Error("The server did not confirm the selected profile with a complete, internally consistent apply acknowledgement.");
  $("profile-summary").textContent=JSON.stringify(applied.summary,null,2);
  const appliedSummary=applied.summary;
   const restartKeys=Array.isArray(appliedSummary.restart_required_keys)?appliedSummary.restart_required_keys:(summary.restart_required_keys||[]);
   const dependencyMap=appliedSummary.restart_dependency_services&&typeof appliedSummary.restart_dependency_services==="object"?appliedSummary.restart_dependency_services:summary.restart_dependency_services;
   const affectedServices=Object.entries(dependencyMap||{}).map(([key,service])=>key+" → "+service);
   const restartGuidance=restartKeys.length?" Restart-required settings: "+restartKeys.join(", ")+".":" No restart-required settings were reported.";
   const serviceGuidance=affectedServices.length?" Affected services (not restarted): "+affectedServices.join(", ")+".":" No dependent service restart was reported.";
   const postApplyRefreshes=[
    ["Saved profile inventory",()=>refreshProfiles({preserveDraft:true})],
    ["Configuration overview",()=>refreshConfigurationOverview()],
    ["Runtime status",()=>refreshRuntime()]
   ];
   const postApplyResults=await Promise.allSettled(postApplyRefreshes.map(([,refresh])=>Promise.resolve().then(refresh)));
   const postApplyFailures=postApplyRefreshes.filter(([,],index)=>postApplyResults[index].status!=="fulfilled"||postApplyResults[index].value!==true).map(([label])=>label);
   announceStatus("profiles-status","Profile values are now saved as the desired configuration. Running services were not restarted."+restartGuidance+serviceGuidance+(postApplyFailures.length?" Follow-up read-back is incomplete for: "+postApplyFailures.join(", ")+". Refresh those views before relying on their displayed state.":" Saved profile inventory, configuration overview and runtime status were refreshed.")+(profileEditorDirty()?" Your separate unsaved name/JSON draft remains in the editor.":""));
 }catch(error){
  applyRequestSubmitted=applyRequestSubmitted||error.requestSubmitted===true;
  if(!applyRequestSubmitted){
   announceStatus("profiles-status","Profile apply was not submitted: "+error.message+" The saved profile was not sent for application. Review the profile and preview again before retrying.");
  }else{
   try{
    const reconciled=await api("/api/v1/profiles",{feedback:false,method:"POST",body:JSON.stringify({action:"preview",profile_id:id})});
    const state=reconciled?.summary;
    if(!reconciled?.profile||reconciled.profile.id!==id||typeof reconciled.profile.name!=="string"||!validateProfileApplySummary(state))throw new Error("The profile preview read-back response is incomplete.");
    const matches=state.changed_keys.length===0&&state.hardware_changed_keys.length===0
     &&state.character_profile_changed===false&&state.model_parameters_changed===false;
    if(!matches){
     announceStatus("profiles-status","The profile apply request was submitted but its outcome remains uncertain. Canonical configuration still differs from the saved profile: settings "+(state.changed_keys.join(", ")||"none")+", hardware "+(state.hardware_changed_keys.join(", ")||"none")+", character profile "+(state.character_profile_changed?"differs":"matches")+", per-model parameters "+(state.model_parameters_changed?"differ":"match")+". Do not retry blindly; inspect configuration and preview the profile again. Running services are not restarted automatically.");
    }else{
     let refreshFailed=[],lastAppliedMarkerStatus="unknown";
     try{
      const inventory=await api("/api/v1/profiles");
      if(!inventory||!Array.isArray(inventory.profiles)||inventory.profiles.some(item=>!item||typeof item.id!=="string"||typeof item.last_applied!=="boolean"))throw new Error("The profile inventory response is incomplete.");
      const activeProfiles=inventory.profiles.filter(item=>item.last_applied);
      lastAppliedMarkerStatus=activeProfiles.length===1&&activeProfiles[0].id===id?"confirmed":activeProfiles.length===0?"no last-applied profile":activeProfiles.length===1?"points to another last-applied profile":"inconsistent: multiple last-applied profiles";
     }catch(markerError){lastAppliedMarkerStatus="unavailable: "+markerError.message}
     const reconciliation=[
      ["Global settings",()=>loadSettings()],
      ["Hardware & inference",()=>refreshHardware({allowPending:true})],
      ["OBS connection",()=>refreshObsConfig({discard:true})],
      ["Aggregate analytics preference",()=>refreshAnalytics()],
      ["Central permissions",()=>refreshPermissions({discard:true})],
      ["Character profile",()=>refreshCharacterProfile({discard:true})],
      ["Per-model inference overrides",()=>refreshModelParameters({discard:true})],
      ["Saved configuration profiles",()=>refreshProfiles()],
      ["Advanced settings inventory",()=>refreshAdvancedSettings({allowPending:true})],
      ["Configuration overview",()=>refreshConfigurationOverview()],
      ["Runtime status",()=>refreshRuntime()]
     ];
     const settled=await Promise.allSettled(reconciliation.map(([,refresh])=>Promise.resolve().then(refresh)));
     refreshFailed=reconciliation.filter(([,],index)=>settled[index].status!=="fulfilled"||settled[index].value!==true).map(([label])=>label);
     const markerGuidance=lastAppliedMarkerStatus==="confirmed"?" The last-applied marker also identifies this profile; later manual edits may have changed the current configuration.":lastAppliedMarkerStatus==="no last-applied profile"?" No saved profile is marked as last applied.":lastAppliedMarkerStatus==="points to another last-applied profile"?" The last-applied marker identifies a different saved profile.":" The last-applied marker could not be confirmed ("+lastAppliedMarkerStatus+").";
     announceStatus("profiles-status","The submitted profile response was not confirmed, but canonical read-back now matches the saved profile across settings, hardware, character profile and per-model parameters. This reconciles the desired configuration; it does not prove which request changed it."+markerGuidance+" "+(refreshFailed.length?"Some editor refreshes remain unconfirmed: "+refreshFailed.join(", ")+".":"Affected editor refreshes were confirmed.")+" Running services were not restarted. Review diagnostics and separately required manual apply/restarts.");
     $("profile-summary").textContent="Canonical configuration matches the selected saved profile. Apply transaction acknowledgement was not confirmed. Active-profile marker: "+lastAppliedMarkerStatus+". Refresh status: "+(refreshFailed.join(", ")||"all affected editors refreshed")+".";
    }
   }catch(reconcileError){
    announceStatus("profiles-status","The profile apply request was submitted but its outcome remains unknown; canonical read-back failed: "+reconcileError.message+". Do not retry until configuration and the profile list have been inspected.");
   }
  }
 }
 finally{setProfileOperationBusy(false)}
};
$("profile-delete").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 if(profileEditorDirty()&&!await confirmProfileEditorDiscard("Delete the selected profile"))return;
 const expectedUpdatedAt=profileRevisions.get(id);if(!expectedUpdatedAt){announceStatus("profiles-status","The selected profile revision is unavailable. Refresh the profile list before deleting.");return}
 const confirmation=window.prompt("Type DELETE PROFILE "+id+" to permanently delete this profile.");
 if(confirmation!=="DELETE PROFILE "+id){announceStatus("profiles-status","Profile deletion cancelled.");return}
 setProfileOperationBusy(true);
 let requestSubmitted=false,deleted=false,deleteError="";
 try{
  const deletePromise=api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"delete",profile_id:id,confirmation,expected_updated_at:profileRevisions.get(id)})});
  requestSubmitted=true;
  const result=await deletePromise;
  if(result?.deleted!==true||result.profile_id!==id)throw new Error("The server did not confirm deletion of the selected profile.");
  deleted=true;
  profileEditorSelectedId="";$("profile-select").value="";$("profile-name").value="";$("profile-json").value="";profileEditorBaseline=profileEditorValue();profileEditorHasLoaded=false;
 }catch(error){deleteError=error.message;requestSubmitted=requestSubmitted||error.requestSubmitted===true}
 finally{setProfileOperationBusy(false)}
 if(deleted){
  const refreshed=await refreshProfiles({discard:true});
  announceStatus("profiles-status",refreshed?"Selected saved profile deleted. The refreshed list confirms the profile is absent; no current settings were changed.":"The server confirmed profile deletion, but the profile list could not be refreshed. Refresh the list before continuing.");
 }else if(requestSubmitted){
  const refreshed=await refreshProfiles({discard:true});
  if(!refreshed)announceStatus("profiles-status","Profile deletion outcome is unknown: "+deleteError+" The follow-up profile-list refresh also failed. Refresh profiles before retrying.");
  else if(Array.from($("profile-select").options).some(option=>option.value===id))announceStatus("profiles-status","Profile deletion was not confirmed: "+deleteError+" The refreshed list still contains the selected profile. No current settings were changed; review its state before retrying.");
  else announceStatus("profiles-status","Profile deletion response was unconfirmed ("+deleteError+"), but the refreshed list no longer contains the profile. No current settings were changed.");
 }else announceStatus("profiles-status","Profile deletion was not submitted: "+deleteError+" No deletion request was sent.");
};
$("profile-export").onclick=async()=>{
 const id=$("profile-select").value;if(!id){announceStatus("profiles-status","Select a profile first.");return}
 if(profileEditorDirty()&&!await confirmProfileEditorDiscard("Export the selected saved profile into the JSON editor"))return;
 setProfileOperationBusy(true);
 try{
  const result=await api("/api/v1/profiles",{feedback:false,method:"POST",body:JSON.stringify({action:"export",profile_id:id})});
  if(!result||!result.profile||typeof result.profile!=="object"||Array.isArray(result.profile)||Object.keys(result.profile).sort().join(",")!=="character_profile,hardware,model_parameters,name,settings"||typeof result.profile.name!=="string"||!result.profile.name.trim()||result.profile.name.length>48||!result.profile.settings||typeof result.profile.settings!=="object"||Array.isArray(result.profile.settings)||!result.profile.hardware||typeof result.profile.hardware!=="object"||Array.isArray(result.profile.hardware)||!result.profile.character_profile||typeof result.profile.character_profile!=="object"||Array.isArray(result.profile.character_profile)||!result.profile.model_parameters||typeof result.profile.model_parameters!=="object"||Array.isArray(result.profile.model_parameters))throw new Error("The server returned an incomplete or invalid secret-free profile export.");
  $("profile-json").value=JSON.stringify(result.profile,null,2);acceptProfileEditorState();
  announceStatus("profiles-status","Secret-free export loaded into the JSON editor. Copy it or edit/import it; export does not modify the saved profile.");
 }catch(error){announceStatus("profiles-status","Could not export profile: "+error.message)}
 finally{setProfileOperationBusy(false)}
};
$("profile-import").onclick=async()=>{
 const sourceText=$("profile-json").value;
 let profile;try{profile=JSON.parse(sourceText)}catch(error){announceStatus("profiles-status","Import JSON is invalid: "+error.message);return}
 setProfileOperationBusy(true);
 let requestSubmitted=false,importedId="",importError="",draftChanged=false;
 try{
  const importPromise=api("/api/v1/profiles",{method:"POST",body:JSON.stringify({action:"import",profile})});
  requestSubmitted=true;
  const result=await importPromise;
  draftChanged=$("profile-json").value!==sourceText;
  if(!result||!validateCreatedProfileIdentity(result.profile,profile.name))throw new Error("The server did not confirm an imported profile with the requested normalized name and a valid profile ID.");
  importedId=result.profile.id;
 }catch(error){importError=error.message;requestSubmitted=requestSubmitted||error.requestSubmitted===true;draftChanged=$("profile-json").value!==sourceText}
 finally{setProfileOperationBusy(false)}
 if(!requestSubmitted){announceStatus("profiles-status","Profile import was not submitted: "+importError+" No import request was sent.");return}
 if(!importedId){
  const refreshed=await refreshProfiles({preserveDraft:true});
  announceStatus("profiles-status",refreshed?"Profile import outcome is unconfirmed: "+importError+" The saved-profile list has been refreshed, but it does not identify whether this import created a profile. Inspect the list before retrying; the JSON editor was preserved.":"Profile import outcome is unknown: "+importError+" The follow-up profile-list refresh also failed. Keep the JSON draft and refresh profiles before retrying.");
  return;
 }
 if(draftChanged){
  const refreshed=await refreshProfiles({preserveDraft:true});
  announceStatus("profiles-status","Profile JSON was imported and saved (ID "+importedId+"), but the editor changed while the request was in progress. Your newer JSON draft was preserved."+(refreshed?" The saved-profile list was refreshed; load the imported profile when ready.":" The profile list could not be refreshed; refresh it before continuing.")+" The imported profile has not been applied to current settings.");
  return;
 }
 profileEditorSelectedId=importedId;
 const refreshed=await refreshProfiles({discard:true});
 if(!refreshed){announceStatus("profiles-status","The server confirmed profile import (ID "+importedId+"), but the saved-profile list could not be refreshed. Refresh profiles before continuing; the import has not been applied to current settings.");return}
 $("profile-select").value=importedId;
 const loaded=await loadSelectedProfile({discard:true});
 if(!loaded){announceStatus("profiles-status","The server confirmed profile import (ID "+importedId+"), but its saved contents could not be reloaded. Refresh the list and load the profile manually; it has not been applied to current settings.");return}
 announceStatus("profiles-status","Profile JSON imported and saved. It has not been applied to current settings.");
};
let capabilityInventoryBusy=false;
function renderCapabilityInventoryState(){const busy=capabilityInventoryBusy;$('capabilities-refresh').disabled=busy;$('capabilities-check').disabled=busy;$('system-capability-manager')?.setAttribute('aria-busy',String(busy))}
async function refreshCapabilities({afterCheck=false}={}){
 if(capabilityInventoryBusy&&!afterCheck)return false;
 if(!afterCheck)capabilityInventoryBusy=true;
 renderCapabilityInventoryState();
 const panel=$("system-capability-manager"),refreshButton=$("capabilities-refresh"),checkButton=$("capabilities-check"),root=$("capabilities-list"),discovered=$("capabilities-discovered");
 const hadPrevious=Boolean(root&&root.childElementCount);
 panel?.setAttribute("aria-busy","true");if(refreshButton)refreshButton.disabled=true;if(checkButton)checkButton.disabled=true;
 announceStatus("capabilities-status","Inspecting capabilities…");
 try{
  const result=await api("/api/v1/capabilities");if(!result||!Array.isArray(result.capabilities)||result.capabilities.some(item=>!item||typeof item!=="object"||typeof (item.title||item.name)!=="string"||typeof item.state!=="string"||typeof item.description!=="string")||typeof result.discovery_status!=="string"||!Array.isArray(result.discovered_capability_names)||result.discovered_capability_names.some(name=>typeof name!=="string"))throw new Error("The capability response has an invalid shape.");const fragment=document.createDocumentFragment();
  if(!result.capabilities.length){const empty=document.createElement("div");empty.className="empty-state";const message=document.createElement("p");message.className="muted";const discoveredNames=result.discovered_capability_names;message.textContent=discoveredNames.length?"Streamer.bot discovery reported "+discoveredNames.length+" capability name(s), but no registered capability entries are available to manage. Discovered names: "+discoveredNames.join(", ")+". Check the installed capability manifests and integration compatibility.":"No registered capability entries are currently available. Streamer.bot discovery status: "+result.discovery_status+". Run the safe connection checks after the backend and integrations reconnect; these checks inspect reachability and do not send chat messages or execute actions.";const check=document.createElement("button");check.type="button";check.className="secondary";check.textContent="Run safe connection checks";check.setAttribute("aria-describedby","capabilities-status");check.disabled=capabilityInventoryBusy;check.addEventListener("click",()=> $("capabilities-check")?.click());empty.append(message,check);fragment.appendChild(empty)}
  result.capabilities.forEach(item=>{
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("strong");title.textContent=(item.title||item.name||"Unnamed capability")+" · "+String(item.state||"unknown").toUpperCase()+" · v"+(item.capability_version||"unknown");card.appendChild(title);
   const detail=document.createElement("p");detail.className="muted";detail.textContent=item.description;card.appendChild(detail);
   if(item.blocked_reason){const reason=document.createElement("p");reason.className="muted";reason.textContent="Blocked: "+item.blocked_reason;card.appendChild(reason)}
   const deps=document.createElement("p");deps.className="muted";const dependencies=Array.isArray(item.dependencies)?item.dependencies:[];deps.textContent="Dependencies: "+(dependencies.length?dependencies.join(", "):"none");card.appendChild(deps);
   const scope=document.createElement("p");scope.className="muted";scope.textContent="Permission scope: "+(item.permission_scope||"not specified");card.appendChild(scope);
   const support=document.createElement("p");support.className="muted";support.textContent="Supported: "+(item.supported?"Yes":"No")+(item.implementation_evidence&&item.implementation_evidence.module?" · Implementation: "+item.implementation_evidence.module+" · Regression coverage: "+item.implementation_evidence.tests:"");card.appendChild(support);
   const manifest=document.createElement("p");manifest.className="muted";manifest.textContent="Capability type: "+(item.capability_type||"unknown")+" · required permissions: "+((item.required_permissions||[]).join(", ")||"none");card.appendChild(manifest);
   const compatibility=document.createElement("p");compatibility.className="muted";compatibility.textContent="Compatible app versions: "+((item.compatibility&&item.compatibility.minimum_app_version)||"unknown")+" – "+((item.compatibility&&item.compatibility.maximum_app_version)||"unknown");card.appendChild(compatibility);
   const health=document.createElement("p");health.className="muted";health.textContent="Health: "+(item.health||"unknown")+" · "+(item.configured?"configured":"not configured");card.appendChild(health);
   if(item.last_successful_operation){const last=document.createElement("p");last.className="muted";last.textContent="Last successful operation: "+item.last_successful_operation;card.appendChild(last)}
   const control=item.control||"System";const action=document.createElement("button");action.className="secondary";action.textContent="Open "+control;action.title="Open the "+control+" workspace for capability "+(item.title||item.name||"Unnamed capability");action.setAttribute("aria-label","Open "+control+" workspace for capability "+(item.title||item.name||"Unnamed capability"));action.onclick=()=>activateTab(control==="Models"?"models":control==="Streamer.bot"?"stream":"system");card.appendChild(action);
   fragment.appendChild(card);
  });
  $("capabilities-discovered").textContent="Streamer.bot discovery: "+result.discovery_status+"
Discovered capability names: "+(result.discovered_capability_names||[]).join(", ");
  root.replaceChildren(fragment);
  announceStatus("capabilities-status",result.capabilities.length+" capabilities inspected.");
 }catch(error){announceStatus("capabilities-status","Capability inspection failed: "+error.message+(hadPrevious?" The previous capability inventory remains displayed.":""))}
 finally{if(!afterCheck)capabilityInventoryBusy=false;renderCapabilityInventoryState()}
}
$("capabilities-refresh").onclick=refreshCapabilities;
$("capabilities-check").onclick=async()=>{
 if(capabilityInventoryBusy)return;
 capabilityInventoryBusy=true;renderCapabilityInventoryState();
 announceStatus("capabilities-status","Checking local inference and Streamer.bot reachability…");
 try{const result=await api("/api/v1/diagnostics");await refreshCapabilities({afterCheck:true});announceStatus("capabilities-status","Safe checks completed: "+result.overall+". No messages or actions were sent.")}
 catch(error){announceStatus("capabilities-status","Safe connection checks failed: "+error.message)}finally{capabilityInventoryBusy=false;renderCapabilityInventoryState()}
};
const permissionControlIds=["permission-chat-output","permission-event-reactions","permission-actions","permission-proactive","permission-viewer-memory","permission-stream-memory"];
let savedPermissionValues=null,permissionSaveBusy=false,permissionRefreshBusy=false;
function currentPermissionValues(){return Object.fromEntries(permissionControlIds.map(id=>[id,$(id).checked]));}
function updatePermissionEditState(message){
 const current=currentPermissionValues();
 const changed=savedPermissionValues!==null&&permissionControlIds.some(id=>current[id]!==savedPermissionValues[id]);
 $("permissions-save").disabled=permissionSaveBusy||permissionRefreshBusy||!changed;
 permissionControlIds.forEach(id=>{$(id).disabled=permissionSaveBusy||permissionRefreshBusy});
 $("permissions-refresh").disabled=permissionSaveBusy||permissionRefreshBusy;
 $("permissions-refresh").textContent=changed?"Discard changes & refresh":"Refresh permissions";
 announceStatus("permissions-status",message||(permissionSaveBusy?"Saving permissions…":permissionRefreshBusy?"Loading saved permissions…":savedPermissionValues===null?"Saved permission baseline is unknown — refresh permissions before saving.":changed?"Unsaved permission changes — save or discard them before leaving this panel.":"Permissions loaded."));
 return changed;
}
permissionControlIds.forEach(id=>$(id).addEventListener("change",()=>updatePermissionEditState()));
async function refreshPermissions({discard=false,afterSave=false}={}){
 if(permissionSaveBusy&&!afterSave)return false;
 if(permissionRefreshBusy)return false;
 const requestedEditorSnapshot=JSON.stringify(currentPermissionValues());
 const hasPendingChanges=updatePermissionEditState();
 if(hasPendingChanges&&!discard&&!window.confirm("Discard your unsaved permission changes and reload the saved values?"))return false;
 if(JSON.stringify(currentPermissionValues())!==requestedEditorSnapshot){
  updatePermissionEditState("Permissions refresh cancelled because the editor changed while discard confirmation was open. Your current edits were preserved.");
  return false;
 }
 const panel=$("system-central-permissions-and-outbound-controls");
 permissionRefreshBusy=true;panel?.setAttribute("aria-busy","true");updatePermissionEditState();
 try{
  const result=await api("/api/v1/permissions");const p=result&&result.permissions,sections=["chat_output","event_reactions","streamerbot_actions","proactive_messages","viewer_memory_writes","stream_memory","offline_test_mode","emergency_stop"];
  if(!p||sections.some(key=>!p[key]||typeof p[key]!=="object"||typeof p[key].enabled!=="boolean"))throw new Error("The permissions response has an invalid shape.");
  $("permission-chat-output").checked=p.chat_output.enabled!==false;
  $("permission-event-reactions").checked=p.event_reactions.enabled===true;
  $("permission-actions").checked=p.streamerbot_actions.enabled===true;
  $("permission-proactive").checked=p.proactive_messages.enabled===true;
  $("permission-viewer-memory").checked=p.viewer_memory_writes.enabled===true;
  $("permission-stream-memory").checked=p.stream_memory.enabled===true;
  savedPermissionValues=currentPermissionValues();
  $("permissions-summary").textContent=[
   "Chat output: "+(p.chat_output.enabled?"enabled":"disabled")+" ("+p.chat_output.platform+")",
   "Event reactions: "+(p.event_reactions.enabled?"enabled":"disabled")+" · "+p.event_reactions.selected_event_count+" selected response event(s)",
   "Streamer.bot actions: "+(p.streamerbot_actions.enabled?"enabled":"disabled")+" · "+p.streamerbot_actions.allowlisted_action_count+" allowlisted action(s) · confirmation required",
   "Proactive messages: "+(p.proactive_messages.enabled?"enabled":"disabled"),
   "Viewer memory writes: "+(p.viewer_memory_writes.enabled?"enabled":"disabled")+" · retention "+p.viewer_memory_writes.retention_days+" day(s)",
   "Temporary stream memory: "+(p.stream_memory.enabled?"enabled":"disabled"),
   "Offline test mode: "+(p.offline_test_mode.enabled?"enabled":"disabled"),
   "Emergency stop: "+(p.emergency_stop.enabled?"ACTIVE":"inactive")
  ].join("
");
  updatePermissionEditState("Saved permissions reloaded from the server.");
  return true;
 }catch(error){updatePermissionEditState("Could not refresh permissions: "+error.message+" Previous values and unsaved edits were retained.");return false}
 finally{permissionRefreshBusy=false;panel?.setAttribute("aria-busy","false");const status=$("permissions-status").textContent;updatePermissionEditState(status)}
}
$("permissions-refresh").onclick=()=>refreshPermissions();
async function readBackPermissionValues(){
 const result=await api("/api/v1/permissions");
 const p=result&&result.permissions,sections=["chat_output","event_reactions","streamerbot_actions","proactive_messages","viewer_memory_writes","stream_memory","offline_test_mode","emergency_stop"];
 if(!p||sections.some(key=>!p[key]||typeof p[key]!=="object"||typeof p[key].enabled!=="boolean"))throw new Error("The canonical permissions response has an invalid shape.");
 return {
  "permission-chat-output":p.chat_output.enabled,
  "permission-event-reactions":p.event_reactions.enabled,
  "permission-actions":p.streamerbot_actions.enabled,
  "permission-proactive":p.proactive_messages.enabled,
  "permission-viewer-memory":p.viewer_memory_writes.enabled,
  "permission-stream-memory":p.stream_memory.enabled
 };
}
$("permissions-save").onclick=async()=>{
 if(permissionSaveBusy||permissionRefreshBusy)return;
 const submitted={...currentPermissionValues()};
 const payload={
  chat_output_enabled:submitted["permission-chat-output"],
  event_reactions_enabled:submitted["permission-event-reactions"],
  action_execution_enabled:submitted["permission-actions"],
  proactive_enabled:submitted["permission-proactive"],
  viewer_memory_enabled:submitted["permission-viewer-memory"],
  stream_memory_enabled:submitted["permission-stream-memory"]
 };
 let requestSubmitted=false;
 permissionSaveBusy=true;const panel=$("system-central-permissions-and-outbound-controls");panel?.setAttribute("aria-busy","true");updatePermissionEditState();
 try{
  const expectedPermissions={
   chat_output_enabled:savedPermissionValues["permission-chat-output"],
   event_reactions_enabled:savedPermissionValues["permission-event-reactions"],
   action_execution_enabled:savedPermissionValues["permission-actions"],
   proactive_enabled:savedPermissionValues["permission-proactive"],
   viewer_memory_enabled:savedPermissionValues["permission-viewer-memory"],
   stream_memory_enabled:savedPermissionValues["permission-stream-memory"]
  };
  if(Object.values(expectedPermissions).some(value=>typeof value!=="boolean"))throw new Error("Refresh permissions before saving because the saved baseline is unavailable.");
  const request=api("/api/v1/permissions/save",{method:"POST",body:JSON.stringify({permissions:payload,expected_permissions:expectedPermissions})});
  requestSubmitted=true;
  const result=await request;
  const expectedApplyModes={chat_output_enabled:"next_message",event_reactions_enabled:"next_event",action_execution_enabled:"next_action",proactive_enabled:"next_proactive_check",viewer_memory_enabled:"next_memory_operation",stream_memory_enabled:"next_event"};
  const applyInfo=result?.apply_info;
  const applyInfoValid=!!applyInfo&&typeof applyInfo==="object"&&!Array.isArray(applyInfo)&&Object.keys(applyInfo).length===Object.keys(expectedApplyModes).length&&Object.entries(expectedApplyModes).every(([key,mode])=>{
   const entry=applyInfo[key];
   return !!entry&&typeof entry==="object"&&!Array.isArray(entry)&&Object.keys(entry).sort().join(",")==="description,mode"&&entry.mode===mode&&typeof entry.description==="string"&&entry.description.length>0&&entry.description===entry.description.trim();
  });
  const restartServices=result?.restart_dependency_services;
  const restartMetadataValid=Array.isArray(result?.restart_required)&&result.restart_required.length===0&&!!restartServices&&typeof restartServices==="object"&&!Array.isArray(restartServices)&&Object.keys(restartServices).length===0;
  if(!result||result.saved!==true||!result.settings||!Object.entries(payload).every(([key,value])=>result.settings[key]===value)||!applyInfoValid||!restartMetadataValid)throw new Error("The server did not confirm every submitted permission setting and its exact apply/restart metadata.");
  savedPermissionValues=submitted;
  updatePermissionEditState("Permission changes saved and confirmed for all six switches. The permissions summary remains at its last refresh; use Refresh permissions when you want to reload the broader effective-permission view.");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(!requestSubmitted){
   updatePermissionEditState("Permission save was not submitted: "+error.message+" No settings request was sent.");
  }else{
   try{
    const canonical=await readBackPermissionValues();
    savedPermissionValues=canonical;
    const matches=permissionControlIds.every(id=>canonical[id]===submitted[id]);
    updatePermissionEditState(error.status===409
     ?"Permission settings changed in another editor. The latest saved switch baseline was reloaded; your current draft and the broader permissions summary were preserved. Review the switches before saving again; use Refresh permissions to reload the broader summary."
     :matches
      ?"Permission save response was uncertain, but canonical read-back matches all six submitted switches. Your current editor values and the broader permissions summary were preserved; use Refresh permissions to reload the summary."
      :"Permission save response was uncertain. Canonical read-back differs from the submitted switches; your current editor values and the broader permissions summary were preserved. Use Refresh permissions to review the saved state before retrying.");
   }catch(readError){
    savedPermissionValues=null;
    updatePermissionEditState("Permission save outcome is unknown: "+error.message+" Canonical read-back also failed: "+readError.message+" Your edits were retained, but saving is locked until Refresh permissions succeeds.");
   }
  }
 }finally{permissionSaveBusy=false;panel?.setAttribute("aria-busy","false");const status=$("permissions-status").textContent;updatePermissionEditState(status)}
};
let emergencyStopEnabled=false,emergencyStopBaseline=null,emergencyStopRefreshBusy=false,emergencyStopMutationBusy=false;
function renderEmergencyStopState(){
 const toggle=$("emergency-stop-toggle"),refreshButton=$("emergency-stop-refresh"),panel=$("system-central-permissions-and-outbound-controls");
 $("emergency-stop-banner").hidden=!emergencyStopEnabled;
 $("emergency-stop-status").className=emergencyStopEnabled?"bad":"ok";
 toggle.textContent=emergencyStopEnabled?"Clear emergency stop…":"Activate emergency stop…";
 toggle.disabled=emergencyStopMutationBusy||emergencyStopRefreshBusy||typeof emergencyStopBaseline!=="boolean";
 refreshButton.disabled=emergencyStopMutationBusy||emergencyStopRefreshBusy;
 panel?.setAttribute("aria-busy",String(emergencyStopMutationBusy||emergencyStopRefreshBusy));
}
async function refreshEmergencyStop({afterMutation=false}={}){
 if(emergencyStopMutationBusy&&!afterMutation)return false;
 if(emergencyStopRefreshBusy)return false;
 emergencyStopRefreshBusy=true;renderEmergencyStopState();
 try{
  const state=await api("/api/v1/emergency-stop");
  if(!state||typeof state.enabled!=="boolean")throw new Error("The emergency-stop status response has an invalid shape.");
  emergencyStopEnabled=state.enabled;
  emergencyStopBaseline=state.enabled;
  announceStatus("emergency-stop-status",emergencyStopEnabled?"ACTIVE — outbound effects blocked":"Inactive — normal permissions apply");
  $("emergency-stop-help").textContent=emergencyStopEnabled?"The stop is persisted in the application data volume and survives reconnects, runtime restarts and configuration changes.":"Emergency stop is not active.";
  return true;
 }catch(error){
  emergencyStopBaseline=null;
  announceStatus("emergency-stop-status","Status unavailable: "+error.message+" The previous emergency-stop state remains displayed but cannot be changed until Refresh status succeeds.");
  return false
 }
 finally{emergencyStopRefreshBusy=false;renderEmergencyStopState()}
}
$("emergency-stop-refresh").onclick=()=>refreshEmergencyStop();
$("emergency-stop-open").onclick=()=>activateTab("safety");
$("emergency-stop-toggle").onclick=async()=>{
 if(emergencyStopMutationBusy||emergencyStopRefreshBusy||typeof emergencyStopBaseline!=="boolean")return;
 emergencyStopMutationBusy=true;renderEmergencyStopState();
 let mutationRequestSubmitted=false;
 try{
  const expectedEnabled=emergencyStopBaseline;
  const enabled=!expectedEnabled;
  const phrase=enabled?"ENABLE EMERGENCY STOP":"CLEAR EMERGENCY STOP";
  if(!await window.LocalCastUI.confirmAction(enabled?"Immediately block all outbound messages and external actions?":"Clearing the stop re-enables normal outbound permissions for future events. Continue?"))return;
  const typed=window.prompt("Type "+phrase+" to confirm.");
  if(typed!==phrase){$("emergency-stop-help").textContent="No change made; confirmation did not match.";return}
  
  const emergencyStopPromise=api("/api/v1/emergency-stop",{method:"POST",body:JSON.stringify({enabled,expected_enabled:expectedEnabled,confirmation:phrase})});
   mutationRequestSubmitted=true;
   const result=await emergencyStopPromise;
  if(!result||!result.emergency_stop||typeof result.emergency_stop.enabled!=="boolean"||result.emergency_stop.enabled!==enabled)throw new Error("The server did not confirm the requested emergency-stop state.");
  emergencyStopEnabled=result.emergency_stop.enabled;
  emergencyStopBaseline=result.emergency_stop.enabled;
  announceStatus("emergency-stop-status",enabled?"ACTIVE — outbound effects blocked":"Inactive — normal permissions apply");
  $("emergency-stop-help").textContent=enabled?"Emergency stop is active. Queued work was discarded; pending external effects are blocked.":"Emergency stop cleared. No queued messages were replayed.";
  await refreshEmergencyStop({afterMutation:true});
 }catch(error){
  mutationRequestSubmitted=mutationRequestSubmitted||error.requestSubmitted===true;
  if(!mutationRequestSubmitted){
   $("emergency-stop-help").textContent="Emergency-stop change was not submitted: "+error.message+" No state change was requested.";
  }else{
   $("emergency-stop-help").textContent=error.status===409
    ?"Emergency-stop state changed in another dashboard. No change was applied by this request; the latest persisted state is being refreshed. Review it before trying again."
    :"Emergency-stop change is unconfirmed: "+error.message+" The server may have applied it. Checking the persisted state now; do not retry until that state is known.";
   const reconciled=await refreshEmergencyStop({afterMutation:true});
   if(reconciled)$("emergency-stop-help").textContent=error.status===409
    ?"The latest emergency-stop state was loaded after a stale-dashboard conflict. Review the current state before making another change."
    :"Persisted emergency-stop state refreshed after an unconfirmed change. "+(emergencyStopEnabled?"Emergency stop is ACTIVE; outbound effects are blocked.":"Emergency stop is INACTIVE; normal permissions apply. No queued messages are replayed automatically.");
   else $("emergency-stop-help").textContent="Emergency-stop state remains unknown because the change response and follow-up status read could not be confirmed. Keep the current displayed state as unverified and use Refresh status before attempting another change.";
  }
 }
 finally{emergencyStopMutationBusy=false;renderEmergencyStopState()}
};
function diagnosticsOwner(component){
 const name=String(component||"").toLowerCase();
 if(/streamer.?bot|obs|connection|websocket/.test(name))return {label:"Open connection settings",target:"system-connection-settings",reason:"Check the endpoint, credentials and connection status in the owning connection editor."};
 if(/llama|model|inference|engine/.test(name))return {label:"Open model and inference settings",target:"model-library-workspace",reason:"Check model availability and server readiness. Hardware allocation is managed separately under Hardware & inference."};
 if(/gpu|hardware|cpu|memory|resource/.test(name))return {label:"Open hardware and inference",target:"system-hardware-and-inference-settings",reason:"Review detected hardware, resource availability and inference allocation."};
 if(/runtime|chatbot|companion/.test(name))return {label:"Open runtime controls",target:"system-connection-settings",reason:"Review companion runtime state and its service dependencies."};
 if(/storage|database|backup|disk/.test(name))return {label:"Open backup centre",target:"system-backup-centre",reason:"Review application-data storage and verified backups before attempting recovery."};
 if(/permission|security|auth/.test(name))return {label:"Open safety and permissions",target:"system-central-permissions-and-outbound-controls",reason:"Review access policy and the relevant permission switches."};
 return {label:"Open diagnostics",target:"system-diagnostics-and-troubleshooting",reason:"Review the technical report and recent sanitized errors."};
}
function renderDiagnosticsGuidance(report){
 const root=$("diagnostics-guidance");if(!root)return;
 const fragment=document.createDocumentFragment(),items=[];
 const healthy=new Set(["ok","healthy","ready","connected","running","available","success","passed","enabled"]);
 Object.entries(report.components||{}).forEach(([name,component])=>{
  const state=String(component.state||"unknown"),normalized=state.toLowerCase();
  if(healthy.has(normalized))return;
  const owner=diagnosticsOwner(name);
  items.push({title:name+" · "+state,detail:component.last_error_type?"Last error type: "+String(component.last_error_type):owner.reason,...owner});
 });
 const issues=Array.isArray(report.issues)?report.issues:[];
 issues.slice(0,20).forEach(issue=>{
  const owner=diagnosticsOwner(issue.component);
  const title=typeof issue.title==="string"&&issue.title.trim()?issue.title:[issue.component,issue.severity].filter(Boolean).join(" · ")||"Diagnostic issue";
  const detail=[issue.detail,typeof issue.possible_cause==="string"&&issue.possible_cause.trim()?"Possible cause (not confirmed): "+issue.possible_cause:"",typeof issue.remediation==="string"&&issue.remediation.trim()?"Next step: "+issue.remediation:""].filter(Boolean).join(" ");
  items.push({title,detail:detail||owner.reason,severity:issue.severity,...owner});
 });
 if(!issues.length)(report.recent_errors||[]).slice(0,8).forEach(error=>{
  const owner=diagnosticsOwner(error.component);
  const title=[error.component,error.error_type].filter(Boolean).join(" · ")||"Recent error";
  const detail=typeof error.remediation==="string"&&error.remediation.trim()?error.remediation:owner.reason;
  items.push({title,detail,...owner});
 });
 (report.bottlenecks||[]).forEach(value=>items.push({title:"Potential bottleneck",detail:String(value),label:"Review diagnostics",target:"system-diagnostics-and-troubleshooting"}));
 (report.warnings||[]).forEach(value=>items.push({title:"Warning",detail:String(value),label:"Review diagnostics",target:"system-diagnostics-and-troubleshooting"}));
 const seen=new Set();
 items.forEach(item=>{
  const key=item.title+"|"+item.detail+"|"+item.target;if(seen.has(key))return;seen.add(key);
  const card=document.createElement("article");card.className="diagnostics-guidance-item";
  const heading=document.createElement("h3");heading.textContent=item.title;
  const detail=document.createElement("p");detail.className="muted";detail.textContent=item.detail;
  const severity=document.createElement("p");severity.className="muted";severity.textContent=item.severity?"Severity: "+String(item.severity):"Review the reported condition; this guidance does not change settings or restart services.";
  const button=document.createElement("button");button.type="button";button.className="secondary";button.textContent=item.label;button.title=item.label+": "+item.title;button.setAttribute("aria-label",item.label+": "+item.title);
  button.addEventListener("click",()=>activateWorkspacePanel(item.target));
  card.append(heading,detail,severity,button);fragment.appendChild(card);
 });
 if(!items.length){const empty=document.createElement("div");empty.className="empty-state";const heading=document.createElement("h3");heading.textContent="No actionable issues found";const message=document.createElement("p");message.className="muted";message.textContent="This self-check returned no component warnings, actionable issues, recent errors, bottlenecks or warnings that need follow-up. It is a point-in-time local diagnostic result, not proof that every external integration or live-stream workflow is functioning.";empty.append(heading,message);fragment.appendChild(empty)}
 root.replaceChildren(fragment);
}
let diagnosticsRefreshBusy=false;
async function refreshDiagnostics(){
 if(diagnosticsRefreshBusy)return false;
 diagnosticsRefreshBusy=true;
 const panel=$("system-diagnostics-and-troubleshooting"),refreshButton=$("diagnostics-refresh"),output=$("diagnostics-output");
 const hadPrevious=Boolean(output&&output.textContent&&output.textContent!=="No diagnostic report loaded.");
 panel?.setAttribute("aria-busy","true");if(refreshButton)refreshButton.disabled=true;
 announceStatus("diagnostics-status","Checking…");
 try{
  const report=await api("/api/v1/diagnostics");
  const isRecord=value=>Boolean(value)&&typeof value==="object"&&!Array.isArray(value);
  const invalidDiagnosticsReport=!isRecord(report)||typeof report.generated_at!=="string"||!Number.isFinite(Date.parse(report.generated_at))||typeof report.overall!=="string"||!isRecord(report.components)||Object.values(report.components).some(item=>!isRecord(item)||typeof item.state!=="string"||(item.last_error_type!==undefined&&typeof item.last_error_type!=="string"))||!isRecord(report.resources)||!isRecord(report.hardware)||!isRecord(report.inference_metrics)||!Array.isArray(report.bottlenecks)||report.bottlenecks.some(item=>typeof item!=="string")||!Array.isArray(report.recent_errors)||report.recent_errors.some(item=>!isRecord(item)||typeof item.observed_at!=="string"||typeof item.component!=="string"||typeof item.severity!=="string"||typeof item.error_type!=="string"||typeof item.detail!=="string"||typeof item.remediation!=="string")||!Array.isArray(report.recent_events)||report.recent_events.some(item=>!isRecord(item)||typeof item.timestamp!=="string"||typeof item.event!=="string")||!Array.isArray(report.warnings)||report.warnings.some(item=>typeof item!=="string")||typeof report.privacy!=="string"||report.read_only!==true;
  const invalidDiagnosticIssues=report&&report.issues!==undefined&&(!Array.isArray(report.issues)||report.issues.some(item=>!isRecord(item)||typeof item.observed_at!=="string"||typeof item.component!=="string"||typeof item.severity!=="string"||typeof item.title!=="string"||typeof item.detail!=="string"||typeof item.remediation!=="string"||(item.possible_cause!==undefined&&typeof item.possible_cause!=="string")));
  if(invalidDiagnosticsReport||invalidDiagnosticIssues)throw new Error("The diagnostics response has an invalid shape.");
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
   "Actionable issues (sanitized):",
   ...(report.issues||[]).length?(report.issues||[]).map(item=>(item.observed_at||"time unavailable")+" · "+item.severity+" · "+item.component+" · "+item.title+" · "+item.detail+(item.possible_cause?" Possible cause (not confirmed): "+item.possible_cause:"")+" Next step: "+item.remediation):["No actionable issues were included in this diagnostic report."],
   "",
   "Recent errors (sanitized):",
   ...(report.recent_errors||[]).length?(report.recent_errors||[]).map(item=>(item.observed_at||"time unavailable")+" · "+item.severity+" · "+item.component+" · "+item.error_type+" · "+item.remediation):["No recent errors were included in this diagnostic report."],
   "",
   "Recent safe events:",
   ...(report.recent_events||[]).length?(report.recent_events||[]).map(event=>(event.timestamp?event.timestamp+" ":"")+event.event):["No recent safe events were included in this diagnostic report."],
   "",
   "Warnings:",
   ...(report.warnings||[]).length?(report.warnings||[]).map(item=>"- "+item):["No warnings were included in this diagnostic report."],
  ];
  renderDiagnosticsGuidance(report);
  output.textContent=lines.join("
");
  announceStatus("diagnostics-status","Updated "+(report.generated_at&&Number.isFinite(Date.parse(report.generated_at))?new Date(report.generated_at).toLocaleTimeString():"time unavailable")+" · "+report.overall);
 }catch(error){announceStatus("diagnostics-status","Diagnostic check failed: "+error.message+(hadPrevious?" The previous report remains displayed.":""))}
 finally{diagnosticsRefreshBusy=false;panel?.setAttribute("aria-busy","false");if(refreshButton)refreshButton.disabled=false}
}
$("diagnostics-refresh").onclick=refreshDiagnostics;
$("diagnostics-copy").onclick=async()=>{
 try{await navigator.clipboard.writeText($("diagnostics-output").textContent);announceStatus("diagnostics-status","Diagnostic report copied.")}
 catch(error){announceStatus("diagnostics-status","Clipboard unavailable; select and copy the report manually.")}
};
let backupRestoreInFlight=false,backupCreateInFlight=false,backupInspectInFlight=false;let backupInventoryRefreshInFlight=false;
function renderBackupMutationState(){
 const busy=backupRestoreInFlight||backupCreateInFlight||backupInspectInFlight;
 const create=$("backup-create"),refresh=$("backup-refresh"),panel=$("system-backup-centre");
 if(create)create.disabled=busy;
 if(refresh)refresh.disabled=busy;
 document.querySelectorAll("[data-backup-restore],[data-backup-inspect]").forEach(button=>{button.disabled=busy});
 panel?.setAttribute("aria-busy",busy?"true":"false");
}
function setBackupRestoreInFlight(value){backupRestoreInFlight=Boolean(value);renderBackupMutationState()}
function setBackupInspectInFlight(value){backupInspectInFlight=Boolean(value);renderBackupMutationState()}
async function refreshRestoredApplicationState(){
 const tasks=[
  ["Saved settings",()=>loadSettings()],
  ["Runtime status",()=>refreshRuntime()],
  ["Analytics",()=>refreshAnalytics()],
  ["Network allowlist",()=>refreshNetworkAllowlist({discard:true})],
  ["Per-model inference parameters",()=>refreshModelParameters()],
  ["Emergency stop",()=>refreshEmergencyStop()],
  ["Diagnostics",()=>refreshDiagnostics()],
  ["OBS connection",()=>refreshObsConfig({discard:true})],
  ["Central permissions",()=>refreshPermissions()],
  ["Saved configuration profiles",()=>refreshProfiles({discard:true})],
  ["Profile templates",()=>refreshProfileTemplates()],
  ["Character profile",()=>refreshCharacterProfile({discard:true})],
  ["Saved character library",()=>refreshNamedCharacters()],
  ["Character continuity",()=>refreshCharacterContinuity({discard:true})],
  ["Viewer records",()=>refreshViewers({discard:true})],
  ["Viewer digests",()=>refreshViewerDigests({afterMutation:true})],
  ["Prompt drafts",()=>refreshPromptDrafts()],
  ["Inference hardware",()=>refreshHardware({allowPending:true})],
  ["Advanced settings",()=>refreshAdvancedSettings({allowPending:true})],
  ["Automatic backup schedule",()=>refreshBackupSchedule({discard:true})],
  ["Setup state",()=>refreshSetup()],
  ["Configuration overview",()=>refreshConfigurationOverview()]
 ];
 const results=await Promise.allSettled(tasks.map(([,refresh])=>Promise.resolve().then(refresh)));
 const failed=tasks.filter((task,index)=>results[index].status==="rejected"||results[index].value===false).map(([label])=>label);
 return {refreshed:tasks.length-failed.length,failed};
}
function isValidBackupCreationResponse(backup){
 return Boolean(backup&&typeof backup==="object"&&!Array.isArray(backup)
  &&Object.keys(backup).sort().join(",")==="created_at,file_count,filename,includes_models,scope,size_bytes"
  &&typeof backup.filename==="string"&&/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(backup.filename)
  &&isValidBackupTimestamp(backup.created_at)
  &&Number.isSafeInteger(backup.size_bytes)&&backup.size_bytes>0
  &&Number.isSafeInteger(backup.file_count)&&backup.file_count>=0
  &&backup.scope==="application-data-only"&&backup.includes_models===false);
}
function isValidBackupTimestamp(value){
 if(typeof value!=="string"||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)$/.test(value))return false;
 const timestamp=Date.parse(value);
 if(!Number.isFinite(timestamp))return false;
 const parsed=new Date(timestamp);
 return parsed.toISOString().slice(0,19)===value.slice(0,19);
}
async function refreshBackups(options={}){
 if(backupInventoryRefreshInFlight||((backupRestoreInFlight||backupCreateInFlight||backupInspectInFlight)&&!options.afterMutation))return false;
 backupInventoryRefreshInFlight=true;
 const root=$("backup-list"),panel=$("system-backup-centre"),refreshButton=$("backup-refresh");
 const hadPrevious=Boolean(root&&root.childElementCount),fragment=document.createDocumentFragment();
 panel?.setAttribute("aria-busy","true");if(refreshButton)refreshButton.disabled=true;
 announceStatus("backup-status","Loading verified backups…");
 try{
  const data=await api("/api/v1/backups");
  if(!data||!Array.isArray(data.backups)||data.backups.some(item=>{if(!item||typeof item.filename!=="string"||!/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(item.filename)||!Number.isSafeInteger(item.file_count)||item.file_count<0||!Number.isSafeInteger(item.size_bytes)||item.size_bytes<0||!isValidBackupTimestamp(item.created_at)||item.scope!=="application-data-only"||item.includes_models!==false)return true;return false;})||new Set(data.backups.map(item=>item.filename)).size!==data.backups.length)throw new Error("The verified-backup response has an invalid shape or duplicate archive identities.");
  if(!data.backups.length){const empty=document.createElement("div");empty.className="empty-state";const heading=document.createElement("h3");heading.textContent="No verified recovery points";const message=document.createElement("p");message.className="muted";message.textContent="Create an application-data backup before changing settings, applying migrations or restoring older state. Backups protect application settings, viewer memory and conversation continuity; model files are stored separately and are not included.";message.id="backup-empty-help";const create=document.createElement("button");create.type="button";create.textContent="Create application-data backup";create.setAttribute("aria-describedby","backup-empty-help");create.disabled=backupCreateInFlight||backupRestoreInFlight||backupInspectInFlight;create.addEventListener("click",()=> $("backup-create")?.click());empty.append(heading,message,create);root.replaceChildren(empty);announceStatus("backup-status","No verified backups yet. Create an application-data backup to establish your first recovery point.");return true}
  data.backups.forEach(item=>{
   const card=document.createElement("article");card.className="card";
   const title=document.createElement("strong");title.textContent=item.filename;card.appendChild(title);
   const detail=document.createElement("p");detail.className="muted";
   detail.textContent=(item.created_at?new Date(item.created_at).toLocaleString():"Date unavailable")+" · "+item.file_count+" files · "+(item.size_bytes/1024/1024).toFixed(2)+" MB · application data only · models excluded";
   card.appendChild(detail);
   const actions=document.createElement("div");actions.className="row";
   const inspect=document.createElement("button");inspect.className="secondary";inspect.textContent="Inspect";inspect.title="Inspect the verified contents of backup "+item.filename;inspect.setAttribute("aria-label","Inspect backup "+item.filename);inspect.dataset.backupInspect="true";
   inspect.onclick=async()=>{
    if(backupRestoreInFlight||backupCreateInFlight||backupInspectInFlight){announceStatus("backup-status","Another backup operation is already in progress.");return}
    setBackupInspectInFlight(true);announceStatus("backup-status","Inspecting and verifying "+item.filename+"…");
    try{
     const info=await api("/api/v1/backups/inspect?filename="+encodeURIComponent(item.filename));
     const b=info?.backup;
     if(!b||b.filename!==item.filename||!/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(b.filename)||!isValidBackupTimestamp(b.created_at)||!Number.isSafeInteger(b.size_bytes)||b.size_bytes<0||b.scope!=="application-data-only"||b.includes_models!==false||b.integrity!=="verified"||typeof b.restore_effect!=="string"||!b.restore_effect||!Array.isArray(b.files)||!Number.isSafeInteger(b.file_count)||b.file_count<0||b.file_count!==b.files.length||b.files.some(file=>!file||typeof file.path!=="string"||!file.path||!Number.isSafeInteger(file.size_bytes)||file.size_bytes<0||typeof file.sha256!=="string"||!/^[0-9a-f]{64}$/.test(file.sha256))||new Set(b.files.map(file=>file.path)).size!==b.files.length)throw new Error("The backup inspection response has an invalid shape.");
     const lines=b.files.map(file=>file.path+" ("+file.size_bytes+" bytes)").join("
");
     announceStatus("backup-status","Verified "+b.file_count+" files in "+b.filename+".
"+(lines||"The verified backup contains no file entries."));
    }catch(error){announceStatus("backup-status","Inspection failed: "+error.message)}
    finally{setBackupInspectInFlight(false)}
   };
   const restore=document.createElement("button");restore.className="secondary";restore.textContent="Restore…";restore.title="Restore application data from backup "+item.filename+"; requires confirmation";restore.setAttribute("aria-label","Restore application data from backup "+item.filename);restore.dataset.backupRestore="true";restore.dataset.configAdvanced="true";restore.hidden=document.documentElement.dataset.configurationMode!=="advanced";restore.disabled=backupRestoreInFlight;
   restore.onclick=async()=>{
    if(backupRestoreInFlight||backupCreateInFlight){announceStatus("backup-status","Another backup operation is already in progress.");return}
    const pendingDrafts=pendingConfigurationEditorEdits({includeTransferDraft:false});
    if(pendingDrafts.includes("An editor save, refresh, preview, import or system operation is still in progress")){
     announceStatus("backup-status","Restore blocked because an editor or system operation is still in progress. Wait for it to finish, then inspect the selected backup again.");
     return;
    }
    const draftSnapshot=pendingDrafts.filter(label=>label!=="An editor save, refresh, preview, import or system operation is still in progress").slice().sort();
    let restoreRequestStarted=false;
    setBackupRestoreInFlight(true);
    try{
     if(draftSnapshot.length){
      const confirmed=await window.LocalCastUI.confirmAction("A full application restore replaces saved application data. The following unsaved dashboard drafts are not part of the backup and will be discarded when restored state is reloaded:

"+draftSnapshot.join("
")+"

Continue with the restore?");
      if(!confirmed)return;
      const currentDrafts=pendingConfigurationEditorEdits({includeTransferDraft:false}).filter(label=>label!=="An editor save, refresh, preview, import or system operation is still in progress").slice().sort();
      if(JSON.stringify(currentDrafts)!==JSON.stringify(draftSnapshot)){
       announceStatus("backup-status","Restore cancelled because the set of unsaved dashboard drafts changed while confirmation was open. Your current edits were preserved; review them and start the restore again.");
       return;
      }
     }
     const info=await api("/api/v1/backups/inspect?filename="+encodeURIComponent(item.filename));
     const b=info?.backup;
     if(!b||b.filename!==item.filename||!/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(b.filename)||!isValidBackupTimestamp(b.created_at)||!Number.isSafeInteger(b.size_bytes)||b.size_bytes<0||b.scope!=="application-data-only"||b.includes_models!==false||b.integrity!=="verified"||typeof b.restore_effect!=="string"||!b.restore_effect||!Array.isArray(b.files)||!Number.isSafeInteger(b.file_count)||b.file_count<0||b.file_count!==b.files.length||b.files.some(file=>!file||typeof file.path!=="string"||!file.path||!Number.isSafeInteger(file.size_bytes)||file.size_bytes<0||typeof file.sha256!=="string"||!/^[0-9a-f]{64}$/.test(file.sha256))||new Set(b.files.map(file=>file.path)).size!==b.files.length)throw new Error("The backup inspection response is incomplete or invalid; restore confirmation was not opened.");
     if(!await window.LocalCastUI.confirmAction("Restore "+b.filename+"? This replaces application settings, memory and continuity data with this "+b.file_count+"-file snapshot. A safety checkpoint will be created first. Models and existing backups are preserved."))return;
     const latestDrafts=pendingConfigurationEditorEdits({includeTransferDraft:false});
     if(latestDrafts.includes("An editor save, refresh, preview, import or system operation is still in progress")){
      announceStatus("backup-status","Restore cancelled because an editor or system operation started while confirmation was open. No application data was replaced; wait for it to finish and inspect the backup again.");return;
     }
     const latestDraftSnapshot=latestDrafts.slice().sort();
     if(JSON.stringify(latestDraftSnapshot)!==JSON.stringify(draftSnapshot)){
      announceStatus("backup-status","Restore cancelled because the set of unsaved dashboard drafts changed while the final confirmation was open. Your current edits were preserved; review them and start the restore again.");return;
     }
     const runtime=await api("/api/v1/runtime");
     if(runtime.runtime&&runtime.runtime.running){announceStatus("backup-status","Stop the companion runtime before restoring. The dashboard/backend will remain available.");return}
     const typed=window.prompt("Type RESTORE BACKUP "+item.filename+" to confirm. No service will be restarted automatically.");
     if(typed!=="RESTORE BACKUP "+item.filename){announceStatus("backup-status","Restore cancelled.");return}
     restore.disabled=true;announceStatus("backup-status","Creating safety checkpoint and restoring…");
     restoreRequestStarted=true;
     const result=await api("/api/v1/backups/restore",{method:"POST",body:JSON.stringify({filename:item.filename,confirmation:typed})});
     if(!result?.restore||result.restore.restored!==true||result.restore.filename!==item.filename||!Number.isSafeInteger(result.restore.file_count)||result.restore.file_count!==b.file_count||typeof result.restore.safety_checkpoint!=="string"||!/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(result.restore.safety_checkpoint)||result.restore.safety_checkpoint===item.filename||result.restore.models_preserved!==true||result.restore.backups_preserved!==true||result.restore.runtime_restarted!==false)throw new Error("The server response did not confirm the selected backup, restored file count, distinct safety checkpoint, model/backup preservation and stopped-runtime state.");
     const [inventoryRefreshed,stateRefresh]=await Promise.all([refreshBackups({afterMutation:true}),refreshRestoredApplicationState()]);
     announceStatus("backup-status","Restore confirmed: "+result.restore.file_count+" files. Safety checkpoint: "+result.restore.safety_checkpoint+". "+(inventoryRefreshed?"Backup inventory refreshed. ":"Backup inventory refresh failed. ")+stateRefresh.refreshed+"/"+(stateRefresh.refreshed+stateRefresh.failed.length)+" restored application views refreshed."+(stateRefresh.failed.length?" Could not refresh: "+stateRefresh.failed.join(", ")+". Do not rely on stale dashboard values; refresh these views before editing or starting the runtime.":" All refreshed views now reflect the restored saved state.")+" Review the restored configuration before starting the chatbot runtime.");
    }catch(error){
     if(restoreRequestStarted&&error.status===409&&/stop the companion runtime before restoring/i.test(error.message)){
      announceStatus("backup-status","Restore was rejected before any application data was replaced: the companion runtime is running. Stop the runtime and review the selected backup before trying again.");
     }else if(restoreRequestStarted&&error.requestSubmitted!==false){
      const [inventoryRefreshed,stateRefresh]=await Promise.all([refreshBackups({afterMutation:true}),refreshRestoredApplicationState()]);
      announceStatus("backup-status","Restore outcome is unconfirmed: "+error.message+" The server may have completed the restore before its response was lost. "+(inventoryRefreshed?"The backup inventory was refreshed. ":"The backup inventory could not be refreshed. ")+stateRefresh.refreshed+"/"+(stateRefresh.refreshed+stateRefresh.failed.length)+" application views were refreshed."+(stateRefresh.failed.length?" Could not refresh: "+stateRefresh.failed.join(", ")+".":"")+" These read-backs cannot prove whether the restore completed. Inspect the active settings and runtime state before retrying; do not assume the restore failed.");
     }else announceStatus("backup-status","Restore could not be started: "+error.message);
    }
    finally{setBackupRestoreInFlight(false)}
   };
   actions.append(inspect,restore);card.appendChild(actions);fragment.appendChild(card);
  });
  root.replaceChildren(fragment);
  announceStatus("backup-status",data.backups.length+" verified backup(s).");return true;
 }catch(error){announceStatus("backup-status",error.message+(hadPrevious?" The previous verified backup list remains displayed.":""));return false}
 finally{backupInventoryRefreshInFlight=false;panel?.setAttribute("aria-busy",(backupRestoreInFlight||backupCreateInFlight||backupInspectInFlight)?"true":"false");if(refreshButton)refreshButton.disabled=backupRestoreInFlight||backupCreateInFlight||backupInspectInFlight}
}
const BACKUP_SCHEDULE_FIELDS={enabled:"backup-schedule-enabled",interval_hours:"backup-schedule-interval",retention_count:"backup-schedule-retention"};
let backupScheduleBaseline=null,backupScheduleLoading=false,backupScheduleSaving=false,backupScheduleConfirmingRefresh=false,backupScheduleRefreshRequest=0;
function readBackupScheduleEditor(){return {enabled:$("backup-schedule-enabled").checked,interval_hours:Number($("backup-schedule-interval").value),retention_count:Number($("backup-schedule-retention").value)}}
function backupScheduleDirty(){return Boolean(backupScheduleBaseline)&&JSON.stringify(readBackupScheduleEditor())!==JSON.stringify(backupScheduleBaseline)}
function renderBackupScheduleState(message){
 const dirty=backupScheduleDirty();
 $("backup-schedule-save").disabled=backupScheduleLoading||backupScheduleSaving||backupScheduleConfirmingRefresh||!backupScheduleBaseline||!dirty;
 $("backup-schedule-refresh").disabled=backupScheduleLoading||backupScheduleSaving||backupScheduleConfirmingRefresh;
 Object.values(BACKUP_SCHEDULE_FIELDS).forEach(id=>{$(id).disabled=backupScheduleLoading||backupScheduleSaving||backupScheduleConfirmingRefresh});
 const state=message||(backupScheduleLoading?"Loading saved backup schedule…":backupScheduleSaving?"Saving backup schedule…":backupScheduleConfirmingRefresh?"Confirming schedule refresh…":!backupScheduleBaseline?"Load the saved schedule before editing.":dirty?"Unsaved backup schedule changes.":"Backup schedule is saved.");
 const status=$("backup-schedule-status");status.setAttribute("aria-busy",backupScheduleLoading||backupScheduleSaving||backupScheduleConfirmingRefresh?"true":"false");
 announceStatus("backup-schedule-status",state);
}
function isValidBackupScheduleTimestamp(value){
 if(typeof value!=="string")return false;
 const match=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|\+00:00)$/.exec(value);
 if(!match)return false;
 const [,yearText,monthText,dayText,hourText,minuteText,secondText]=match;
 const year=Number(yearText),month=Number(monthText),day=Number(dayText),hour=Number(hourText),minute=Number(minuteText),second=Number(secondText);
 const leapYear=year%4===0&&(year%100!==0||year%400===0),monthDays=[31,leapYear?29:28,31,30,31,30,31,31,30,31,30,31];
 if(month<1||month>12||day<1||day>monthDays[month-1]||hour>23||minute>59||second>59)return false;
 return Number.isFinite(Date.parse(value));
}
function isValidBackupScheduleResponse(schedule){
 return Boolean(schedule&&typeof schedule==="object"&&!Array.isArray(schedule)
  &&Object.keys(schedule).sort().join(",")==="enabled,interval_hours,last_filename,last_run_at,retention_count"
  &&typeof schedule.enabled==="boolean"
  &&Number.isInteger(schedule.interval_hours)&&[6,12,24,48,168].includes(schedule.interval_hours)
  &&Number.isInteger(schedule.retention_count)&&[3,7,14,30,60].includes(schedule.retention_count)
  &&(schedule.last_run_at===null||isValidBackupScheduleTimestamp(schedule.last_run_at))
  &&(schedule.last_filename===null||(typeof schedule.last_filename==="string"&&/^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$/.test(schedule.last_filename))));
}
function renderPreRestoreBackupInventory(root,recovery,allowRecovery=false){
 const inventory=recovery?.pre_restore_backups||{};
 if(inventory.status==="clear"||inventory.status==="not_attempted")return;
 const card=document.createElement("div");card.className="card";card.style.margin="8px 0";
 const title=document.createElement("strong");
 title.textContent=inventory.status==="detected"?"Pre-install forensic journal backups retained ("+(inventory.count??inventory.items?.length??0)+")":"Pre-install forensic backup inventory unavailable";
 card.append(title);
 const explanation=document.createElement("p");explanation.className="muted";
 explanation.textContent=inventory.status==="detected"?"Backups are read-only hashed and compared with the SHA-256 digest embedded in newer backup filenames. A checksum mismatch means do not promote or restore that file; preserve it unchanged for investigation. Legacy files without a recorded digest remain unverified. No backup is automatically repaired, deleted or modified.":"The recovery directory could not be safely inspected. No backup cleanup or automatic recovery was attempted.";
 card.append(explanation);
 if(inventory.truncated===true){const note=document.createElement("p");note.className="muted";note.textContent="The inventory is capped at 16 entries; additional backups may exist.";card.append(note);}
 for(const item of inventory.items||[]){const detail=document.createElement("p");detail.className="muted";detail.textContent=String(item.filename||"Unknown file")+" · "+(item.size_bytes==null?"size unavailable":item.size_bytes+" bytes")+" · "+String(item.checksum_status||"not verified")+" · "+String(item.category||"unverified")+(item.sha256?" · SHA-256 "+item.sha256:"");card.append(detail);if(allowRecovery&&item.checksum_status==="verified"&&item.sha256){const use=document.createElement("button");use.type="button";use.textContent="Create candidate from this verified backup";use.addEventListener("click",async()=>{use.disabled=true;try{const result=await api("/api/v1/actions/invocations/restore-candidate-from-backup",{method:"POST",body:JSON.stringify({confirmation:"CREATE_CANDIDATE_FROM_VERIFIED_BACKUP",filename:item.filename,sha256:item.sha256})});window.dispatchEvent(new CustomEvent("journal-candidate-created",{detail:{filename:result.filename,sha256:result.sha256}}));use.textContent="Candidate created · validate next";}catch(error){use.disabled=false;use.textContent="Retry candidate creation";const status=document.createElement("p");status.className="muted";status.textContent="Candidate creation failed: "+error.message;use.after(status);}});card.append(use);}}
 root.append(card);
}
function backupScheduleSummary(schedule){
 return schedule.enabled
  ?"Enabled · every "+schedule.interval_hours+" hours · last run: "+(schedule.last_run_at?new Date(schedule.last_run_at).toLocaleString():"not yet")
  :"Disabled · no automatic backups will run"+(schedule.last_run_at?" · last run: "+new Date(schedule.last_run_at).toLocaleString():"");
}
async function refreshBackupSchedule({discard=false}={}){
 if(backupScheduleLoading||backupScheduleSaving||backupScheduleConfirmingRefresh)return false;
 const requestId=++backupScheduleRefreshRequest;
 const before=JSON.stringify(readBackupScheduleEditor());
 const baselineBefore=JSON.stringify(backupScheduleBaseline);
 if(backupScheduleDirty()&&!discard){
  backupScheduleConfirmingRefresh=true;renderBackupScheduleState();
  let confirmed=false,confirmationError=null;
  try{confirmed=await window.LocalCastUI.confirmAction("Discard unsaved automatic-backup schedule changes and reload the saved schedule?")}
  catch(error){confirmationError=error}
  finally{backupScheduleConfirmingRefresh=false;renderBackupScheduleState()}
  if(confirmationError){renderBackupScheduleState("Schedule refresh confirmation failed: "+confirmationError.message+" Your current draft was preserved; retry refresh when ready.");return false}
  if(!confirmed)return false;
 }
 if(requestId!==backupScheduleRefreshRequest)return;
 if(before!==JSON.stringify(readBackupScheduleEditor())||baselineBefore!==JSON.stringify(backupScheduleBaseline)){
  renderBackupScheduleState("Schedule refresh cancelled because the editor or saved baseline changed while confirmation was open. Your current draft was preserved.");
  return;
 }
 if(backupScheduleLoading||backupScheduleSaving)return;
 backupScheduleLoading=true;renderBackupScheduleState();
 try{
  const result=await api("/api/v1/backups/schedule"),schedule=result&&result.schedule;
  if(!isValidBackupScheduleResponse(schedule))throw new Error("The backup-schedule response has an invalid shape.");
  const baseline={enabled:schedule.enabled,interval_hours:schedule.interval_hours,retention_count:schedule.retention_count};
  backupScheduleBaseline=baseline;
  if(before!==JSON.stringify(readBackupScheduleEditor())){renderBackupScheduleState("Saved schedule loaded. Edits made while loading were preserved and remain unsaved.");return}
  $("backup-schedule-enabled").checked=baseline.enabled;
  $("backup-schedule-interval").value=String(baseline.interval_hours);
  $("backup-schedule-retention").value=String(baseline.retention_count);
  renderBackupScheduleState(backupScheduleSummary(schedule));
 }catch(error){renderBackupScheduleState("Schedule unavailable: "+error.message+" The current editor contents were retained.")}
 finally{backupScheduleLoading=false;const current=$("backup-schedule-status").textContent;renderBackupScheduleState(current)}
}
$("backup-schedule-save").disabled=true;
$("backup-schedule-refresh").onclick=refreshBackupSchedule;
Object.values(BACKUP_SCHEDULE_FIELDS).forEach(id=>$(id).addEventListener("change",()=>renderBackupScheduleState()));
$("backup-schedule-save").onclick=async()=>{
 const payload=readBackupScheduleEditor(),submitted=JSON.stringify(payload);
 if(!backupScheduleBaseline){renderBackupScheduleState("Load the saved backup schedule before saving.");return}
 if(backupScheduleLoading||backupScheduleSaving||backupScheduleConfirmingRefresh)return;
 let saveRequestSubmitted=false;
 backupScheduleSaving=true;renderBackupScheduleState();
 try{
  const scheduleSavePromise=api("/api/v1/backups/schedule",{method:"POST",body:JSON.stringify({...payload,expected_schedule:backupScheduleBaseline})});
   saveRequestSubmitted=true;
   const result=await scheduleSavePromise;
  const schedule=result&&result.schedule;
  if(result?.saved!==true||!isValidBackupScheduleResponse(schedule)||schedule.enabled!==payload.enabled||schedule.interval_hours!==payload.interval_hours||schedule.retention_count!==payload.retention_count)throw new Error("The server did not confirm a complete, valid backup schedule with the requested values. Reload to reconcile before retrying.");
  backupScheduleBaseline={enabled:schedule.enabled,interval_hours:schedule.interval_hours,retention_count:schedule.retention_count};
  if(submitted!==JSON.stringify(readBackupScheduleEditor())){renderBackupScheduleState("Schedule saved. Newer edits made during the save remain unsaved.");return}
  renderBackupScheduleState(schedule.enabled?"Saved · first automatic backup in "+schedule.interval_hours+" hours":"Saved · automatic backups disabled");
  refreshBackups().catch(()=>{});
 }catch(error){
  saveRequestSubmitted=saveRequestSubmitted||error.requestSubmitted===true;
  if(saveRequestSubmitted){
   backupScheduleBaseline=null;
   renderBackupScheduleState(error.status===409?"The saved schedule changed elsewhere. Your draft is preserved while the latest saved baseline is reloaded.":"Backup schedule save is unconfirmed: "+error.message+" The server may have stored the submitted schedule. The editor is locked until the saved schedule is reloaded; do not assume the previous schedule remains active.");
   try{
    const current=await api("/api/v1/backups/schedule"),schedule=current&&current.schedule;
    if(!isValidBackupScheduleResponse(schedule))throw new Error("The schedule response did not contain valid saved values.");
    const canonical={enabled:schedule.enabled,interval_hours:schedule.interval_hours,retention_count:schedule.retention_count};
    backupScheduleBaseline=canonical;
    const matchesSubmitted=JSON.stringify(canonical)===submitted;
    renderBackupScheduleState(error.status===409
     ?"A newer schedule was saved elsewhere. The latest saved baseline is loaded; your editor draft was preserved. Review it before saving again."
     :matchesSubmitted
      ?"Save response was uncertain, but canonical read-back matches the submitted schedule. Current editor contents were preserved."
      :"Save response was uncertain. Canonical read-back differs from the submitted schedule; current editor contents were preserved. Review the saved schedule before retrying.");
   }catch(refreshError){
    renderBackupScheduleState("Backup schedule outcome remains unknown. Refresh the saved schedule before editing or retrying ("+refreshError.message+").");
   }
  }else renderBackupScheduleState("Backup schedule save was not submitted: "+error.message+" Your editor contents were retained; correct the issue before retrying.");
 }
 finally{backupScheduleSaving=false;const current=$("backup-schedule-status").textContent;renderBackupScheduleState(current)}
};
$("backup-refresh").onclick=refreshBackups;
$("backup-create").onclick=async()=>{
 if(backupRestoreInFlight||backupCreateInFlight){announceStatus("backup-status","Another backup operation is already in progress.");return}
 backupCreateInFlight=true;renderBackupMutationState();
 let requestSubmitted=false;
 announceStatus("backup-status","Creating and verifying backup…");
 try{
  
  const createPromise=api("/api/v1/backups",{method:"POST",body:"{}"});
  requestSubmitted=true;
  const result=await createPromise;
  if(!isValidBackupCreationResponse(result?.backup))throw new Error("The server did not confirm a complete, verified application-data backup record.");
  const inventoryRefreshed=await refreshBackups({afterMutation:true});
  announceStatus("backup-status","Backup creation confirmed: "+result.backup.filename+". "+(inventoryRefreshed?"The verified-backup inventory is current.":"The backup was confirmed, but the inventory could not be refreshed; refresh before inspecting or relying on it."));
 }catch(error){
   requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(requestSubmitted){
   const inventoryRefreshed=await refreshBackups({afterMutation:true});
   announceStatus("backup-status","Backup creation outcome is unconfirmed: "+error.message+" The server may have created and verified a backup before the response failed. "+(inventoryRefreshed?"The verified-backup inventory was refreshed; ":"The verified-backup inventory could not be refreshed; ")+"inspect any candidate backup before relying on it or retrying.");
  }else announceStatus("backup-status","Backup creation was not submitted: "+error.message+" No backup request was sent.");
 }
 finally{backupCreateInFlight=false;renderBackupMutationState()}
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

window.addEventListener("beforeunload",event=>{
 if(typeof pendingConfigurationEditorEdits!=="function")return;
 const pending=pendingConfigurationEditorEdits();
 if(!pending.length)return;
 event.preventDefault();
 event.returnValue="";
});
initialiseConfigurationMode();
void initialiseDashboardAccess();


/* Native action-definition editor and guarded manual execution control. */
(()=>{
 const state={revision:0,actions:[],selectedId:null,dirty:false,saveAllInFlight:false,targetElseId:null,targetGroupId:null,targetActionId:null,triggerCatalogue:[],setsRevision:0,sets:[],selectedSetStepIds:new Set(),favoriteTypes:[],recentTypes:[],undoStack:[],redoStack:[],lastSnapshot:null,clipboard:null,setsWriteInFlight:false,setsLoadGeneration:0,selectedTriggerIds:new Set(),selectedSubactionIds:new Set(),selectedActionIds:new Set(),collapsedActionGroups:new Set(),groupOrder:[]};
 const byId=id=>document.getElementById(id);
 const status=message=>{const node=byId("actions-editor-status");if(node)node.textContent=message};
 const make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node};

 const selected=()=>state.actions.find(item=>item.id===state.selectedId)||null;
 const selectionSet=kind=>kind==="trigger"?state.selectedTriggerIds:state.selectedSubactionIds;
 const collectIds=(items,kind,result=[])=>{for(const item of items||[]){result.push(item.id);if(kind==="subaction"){if(Array.isArray(item.children))collectIds(item.children,kind,result);if(Array.isArray(item.else_children))collectIds(item.else_children,kind,result)}}return result};
 const pruneSubactionSelections=action=>{const live=new Set(collectIds(action?.subactions||[],"subaction",[]));state.selectedSubactionIds.forEach(id=>{if(!live.has(id))state.selectedSubactionIds.delete(id)});state.selectedSetStepIds.forEach(id=>{if(!live.has(id))state.selectedSetStepIds.delete(id)});byId("actions-save-selected-subaction-set").disabled=state.selectedSetStepIds.size===0};
 const refreshBulkControls=()=>{
  const action=selected();
  ["trigger","subaction"].forEach(kind=>{
   const count=selectionSet(kind).size,has=Boolean(action&&count);
   ["select-all","clear-selection","delete-selected","move-up-selected","move-down-selected","enable-selected","disable-selected","duplicate-selected"].forEach(operation=>{
    const node=byId("actions-"+kind+"-"+operation);if(node)node.disabled=!action||(operation!=="select-all"&&operation!=="clear-selection"&&!has);
   });
  });
 };
 const toggleBulkSelection=(kind,id,checked)=>{const set=selectionSet(kind);if(checked)set.add(id);else set.delete(id);refreshBulkControls()};
 const bulkOperate=(kind,operation)=>{
  const action=selected();if(!action)return;
  const set=selectionSet(kind);if(!set.size)return;
  const process=items=>{
   if(operation==="duplicate"&&kind==="subaction"){
    const originals=items.slice();
    for(let i=originals.length-1;i>=0;i--){
     const item=originals[i];
     if(set.has(item.id)){
      const copy=regenerateClipboardIds(JSON.parse(JSON.stringify(item)),kind);
      const at=items.findIndex(entry=>entry.id===item.id);
      if(at>=0)items.splice(at+1,0,copy);
     }else{
      if(Array.isArray(item.children))process(item.children);
      if(Array.isArray(item.else_children))process(item.else_children);
     }
    }
    return;
   }
   if(kind==="subaction")items.slice().forEach(item=>{if(Array.isArray(item.children))process(item.children);if(Array.isArray(item.else_children))process(item.else_children)});
   if(operation==="delete"){for(let i=items.length-1;i>=0;i--)if(set.has(items[i].id)){if(kind==="subaction")clearInsertionTargetIfRemoved(items[i]);items.splice(i,1)}}
   else if(operation==="up"){for(let i=1;i<items.length;i++)if(set.has(items[i].id)&&!set.has(items[i-1].id))[items[i-1],items[i]]=[items[i],items[i-1]]}
   else if(operation==="down"){for(let i=items.length-2;i>=0;i--)if(set.has(items[i].id)&&!set.has(items[i+1].id))[items[i],items[i+1]]=[items[i+1],items[i]]}
   else if(operation==="enable"||operation==="disable"){items.forEach(item=>{if(set.has(item.id))item.enabled=operation==="enable"})}
   else if(operation==="duplicate"){
    const originals=items.slice();for(let i=originals.length-1;i>=0;i--){const item=originals[i];if(!set.has(item.id))continue;const copy=regenerateClipboardIds(JSON.parse(JSON.stringify(item)),kind);const at=items.findIndex(entry=>entry.id===item.id);if(at>=0)items.splice(at+1,0,copy)}
   }
  };
  if(operation==="delete"&&!window.confirm("Delete "+set.size+" selected "+(kind==="trigger"?"trigger(s)":"sub-action(s)")+" from this draft?"))return;
  if(operation==="duplicate"&&!window.confirm("Duplicate "+set.size+" selected "+(kind==="trigger"?"trigger(s)":"sub-action(s)")+" in this draft?"))return;
  const items=kind==="trigger"?action.triggers:action.subactions;process(items);
  if(kind==="subaction")pruneSubactionSelections(action);
  set.clear();if(kind==="subaction")state.selectedSetStepIds.clear();markDirty();renderDetail();status("Bulk "+operation+" applied to "+(kind==="trigger"?"triggers":"sub-actions")+". Save action to persist.");
 };
 const bindBulkControls=kind=>{
  byId("actions-"+kind+"-select-all").addEventListener("click",()=>{const action=selected();if(!action)return;collectIds(kind==="trigger"?action.triggers:action.subactions,kind,[]).forEach(id=>selectionSet(kind).add(id));renderDetail()});
  byId("actions-"+kind+"-clear-selection").addEventListener("click",()=>{selectionSet(kind).clear();renderDetail()});
  byId("actions-"+kind+"-delete-selected").addEventListener("click",()=>bulkOperate(kind,"delete"));
  byId("actions-"+kind+"-move-up-selected").addEventListener("click",()=>bulkOperate(kind,"up"));
  byId("actions-"+kind+"-move-down-selected").addEventListener("click",()=>bulkOperate(kind,"down"));
  byId("actions-"+kind+"-enable-selected").addEventListener("click",()=>bulkOperate(kind,"enable"));
  byId("actions-"+kind+"-disable-selected").addEventListener("click",()=>bulkOperate(kind,"disable"));
  byId("actions-"+kind+"-duplicate-selected").addEventListener("click",()=>bulkOperate(kind,"duplicate"));
 };

 const regenerateClipboardIds=(item,kind)=>{
  if(kind==="trigger")item.id="trigger-"+crypto.randomUUID().replaceAll("-","").slice(0,16);
  else{
   const visit=node=>{node.id="step-"+crypto.randomUUID().replaceAll("-","").slice(0,16);if(Array.isArray(node.children))node.children.forEach(visit);if(Array.isArray(node.else_children))node.else_children.forEach(visit)};
   visit(item);
  }
  return item;
 };
 const refreshClipboardControls=()=>{
  const has=Boolean(state.clipboard&&selected());
  ["actions-paste-trigger","actions-paste-subaction"].forEach(id=>{const node=byId(id);if(node)node.disabled=!has||state.clipboard.kind!==(id.endsWith("trigger")?"trigger":"subaction")});
  document.querySelectorAll("[data-clipboard-paste]").forEach(node=>{node.disabled=!has||state.clipboard.kind!==node.dataset.clipboardPaste});
 };
 const copyEditorItem=(kind,item,items,index,cut=false)=>{
  state.clipboard={kind,mode:cut?"cut":"copy",item:JSON.parse(JSON.stringify(item))};
  if(cut){if(kind==="subaction")clearInsertionTargetIfRemoved(item);items.splice(index,1);if(kind==="subaction"){const action=selected();if(action)pruneSubactionSelections(action)}markDirty();renderDetail();status(kind==="trigger"?"Trigger cut. Paste it into another action or position.":"Sub-action cut with its nested children. Paste it into another position.");}
  else{refreshClipboardControls();status(kind==="trigger"?"Trigger copied. Paste is available for trigger rows.":"Sub-action copied with its nested groups. Paste is available for sub-action rows.");}
 };
 const pasteEditorItem=(kind,items,index)=>{
  const clip=state.clipboard;if(!clip||clip.kind!==kind)return false;
  clearInsertionTarget();
  const item=regenerateClipboardIds(JSON.parse(JSON.stringify(clip.item)),kind);
  items.splice(index,0,item);
  if(clip.mode==="cut")state.clipboard=null;
  markDirty();renderDetail();refreshClipboardControls();
  status(kind==="trigger"?"Trigger pasted with a fresh ID. Review its settings before saving.":"Sub-action pasted with fresh IDs for every nested child. Review before saving.");
  return true;
 };
 const stepTypeLabels=()=>Array.from(byId("actions-step-type").options).map(option=>({type:option.value,label:option.textContent}));
 const readTypeList=(key,limit)=>{try{const value=JSON.parse(localStorage.getItem(key)||"[]");return Array.isArray(value)?value.filter(item=>typeof item==="string").slice(0,limit):[]}catch(_){return []}};
 state.favoriteTypes=readTypeList("native-action-favorite-types",20);
 state.recentTypes=readTypeList("native-action-recent-types",5);
 const saveTypeLists=()=>{try{localStorage.setItem("native-action-favorite-types",JSON.stringify(state.favoriteTypes));localStorage.setItem("native-action-recent-types",JSON.stringify(state.recentTypes))}catch(_){}};
 const renderQuickAdd=()=>{
  const labels=stepTypeLabels();
  [["actions-favorite-steps",state.favoriteTypes,"No favorites yet."],["actions-recent-steps",state.recentTypes,"No recently used sub-actions."]].forEach(entry=>{
   const id=entry[0],types=entry[1],empty=entry[2],root=byId(id);if(!root)return;root.replaceChildren();
   const known=types.map(type=>labels.find(item=>item.type===type)).filter(Boolean);
   if(!known.length){root.append(make("span",empty,"muted"));return}
   known.forEach(item=>{const button=make("button",item.label,"secondary");button.type="button";button.disabled=!selected();button.addEventListener("click",()=>quickAddStep(item.type));root.append(button)});
  });
 };
 const clearInsertionTarget=()=>{state.targetElseId=null;state.targetGroupId=null;state.targetActionId=null};
 const clearEditorSelections=()=>{state.selectedTriggerIds.clear();state.selectedSubactionIds.clear();state.selectedSetStepIds.clear();byId("actions-save-selected-subaction-set").disabled=true};
 const findNestedStep=(items,id)=>{for(const step of items||[]){if(step.id===id)return step;const found=findNestedStep(step.children,id)||findNestedStep(step.else_children,id);if(found)return found}return null};
 const validateInsertionTarget=action=>{
  if(!state.targetElseId&&!state.targetGroupId)return true;
  if(state.targetActionId!==action.id){clearInsertionTarget();return false}
  const target=findNestedStep(action.subactions,state.targetElseId||state.targetGroupId);
  const valid=state.targetElseId?target?.type==="condition":Boolean(target&&Array.isArray(target.children));
  if(!valid)clearInsertionTarget();
  return valid;
 };
 const clearInsertionTargetIfRemoved=item=>{
  const targetId=state.targetElseId||state.targetGroupId;
  if(targetId&&findNestedStep([item],targetId))clearInsertionTarget();
 };
 const consumeInsertionTarget=action=>{
  let target=action.subactions;
  const elseId=state.targetElseId,groupId=state.targetGroupId,targetActionId=state.targetActionId;
  state.targetElseId=null;state.targetGroupId=null;state.targetActionId=null;
  if((elseId||groupId)&&targetActionId!==action.id){status("The insertion target belongs to a different action. Choose the destination branch again.");return null}
  if(elseId){const parent=findNestedStep(action.subactions,elseId);if(parent?.type==="condition"){if(!Array.isArray(parent.else_children))parent.else_children=[];return parent.else_children}status("The selected ELSE insertion target no longer exists. Choose a branch again.");return null}
  if(groupId){const parent=findNestedStep(action.subactions,groupId);if(parent&&Array.isArray(parent.children))return parent.children;status("The selected group insertion target no longer exists. Choose a group again.");return null}
  return target;
 };
 const quickAddStep=type=>{
  const action=selected();if(!action)return;
  const destination=consumeInsertionTarget(action);if(!destination)return;
  appendStep(destination,type,"");markDirty();renderDetail();
 };

 const setEnabled=enabled=>{
  ["actions-name","actions-group","actions-queue","actions-enabled","actions-concurrent","actions-always-run","actions-exclude-history","actions-offline-safe","actions-weight","actions-add-trigger","actions-add-step","actions-add-group","actions-step-value","actions-save-subaction-set","actions-save-selected-subaction-set","actions-insert-subaction-set","actions-delete-subaction-set","actions-subaction-set-picker","actions-edit-set-name","actions-edit-set-description","actions-update-subaction-set"].forEach(id=>{const n=byId(id);if(n)n.disabled=!enabled});
  byId("actions-save").disabled=!enabled;
  byId("actions-undo").disabled=!enabled||state.undoStack.length===0;
  byId("actions-redo").disabled=!enabled||state.redoStack.length===0;
  byId("actions-delete").disabled=!enabled||state.saveAllInFlight||!selected();
  byId("actions-duplicate").disabled=!enabled||state.saveAllInFlight||!selected()||state.dirty;
  byId("actions-run").disabled=!enabled||state.dirty||!selected()?.id||selected()?.enabled!==true;
 };
 const draftSnapshot=()=>{const action=selected();return action?JSON.stringify(action):null};
 const updateUndoRedo=()=>{byId("actions-undo").disabled=!selected()||state.undoStack.length===0;byId("actions-redo").disabled=!selected()||state.redoStack.length===0};
 const resetDraftHistory=()=>{state.undoStack=[];state.redoStack=[];state.lastSnapshot=draftSnapshot();updateUndoRedo()};
 const markDirty=(historySnapshot=null)=>{
  const current=draftSnapshot();
  if(historySnapshot!==null){state.undoStack.push(historySnapshot);if(state.undoStack.length>100)state.undoStack.shift();state.redoStack=[]}
  else if(current!==null&&state.lastSnapshot!==null&&current!==state.lastSnapshot){state.undoStack.push(state.lastSnapshot);if(state.undoStack.length>100)state.undoStack.shift();state.redoStack=[]}
  state.lastSnapshot=current;state.dirty=true;byId("actions-run").disabled=true;updateUndoRedo();status("Unsaved changes. Save before manual execution.")
 };
 const restoreDraftSnapshot=(snapshot,source,destination)=>{
  if(!snapshot)return;
  if(snapshot&&typeof snapshot==="object"&&snapshot.scope==="all"&&typeof snapshot.value==="string"){
   destination.push({scope:"all",value:JSON.stringify(state.actions)});if(destination.length>100)destination.shift();
   const restored=JSON.parse(snapshot.value);if(!Array.isArray(restored))return;
   state.actions=restored;
   const actionIds=new Set(restored.map(item=>item.id));
   state.selectedActionIds=new Set([...state.selectedActionIds].filter(id=>actionIds.has(id)));
   const action=selected();
   if(action){
    const liveTriggers=new Set(collectIds(action.triggers||[],"trigger",[]));
    state.selectedTriggerIds.forEach(id=>{if(!liveTriggers.has(id))state.selectedTriggerIds.delete(id)});
    pruneSubactionSelections(action);validateInsertionTarget(action);
   }
   state.lastSnapshot=draftSnapshot();state.dirty=true;
   refreshBulkControls();updateUndoRedo();render();status(source+" applied to the Actions draft. Save to persist the restored changes.");
   return;
  }
  const action=selected();if(!action)return;
  destination.push(draftSnapshot());if(destination.length>100)destination.shift();
  const restored=JSON.parse(snapshot),index=state.actions.findIndex(item=>item.id===action.id);
  if(index<0)return;state.actions[index]=restored;
  const liveTriggers=new Set(collectIds(restored.triggers||[],"trigger",[]));
  state.selectedTriggerIds.forEach(id=>{if(!liveTriggers.has(id))state.selectedTriggerIds.delete(id)});
  pruneSubactionSelections(restored);
  validateInsertionTarget(restored);
  state.lastSnapshot=JSON.stringify(restored);state.dirty=true;
  refreshBulkControls();updateUndoRedo();render();status(source+" applied. Save action to persist the restored draft.");
 };
 const undoDraft=()=>{if(!state.undoStack.length)return;const snapshot=state.undoStack.pop();restoreDraftSnapshot(snapshot,"Undo",state.redoStack)};
 const redoDraft=()=>{if(!state.redoStack.length)return;const snapshot=state.redoStack.pop();restoreDraftSnapshot(snapshot,"Redo",state.undoStack)};

 const moveActionsToGroup=(ids,targetGroup)=>{const group=String(targetGroup||"").trim();if(!group||group.length>80)return false;const moving=state.actions.filter(a=>ids.includes(a.id));if(!moving.length||moving.every(a=>a.group===group))return false;const before={scope:"all",value:JSON.stringify(state.actions)};moving.forEach(a=>a.group=group);state.selectedActionIds=new Set(ids.filter(id=>state.actions.some(a=>a.id===id)));markDirty(before);render();status("Moved "+moving.length+" action(s) to "+group+". Undo restores the entire move; save to persist.");return true};
 const actionDragPayload=event=>{try{const raw=event.dataTransfer.getData("application/x-native-action-ids");const ids=JSON.parse(raw);return Array.isArray(ids)&&ids.length&&ids.length<=500&&ids.every(id=>typeof id==="string"&&id.length<=80)?ids:null}catch(_){return null}};
 const render=()=>{
  const list=byId("actions-list");list.replaceChildren();
  const query=(byId("actions-search").value||"").trim().toLowerCase(),picker=byId("actions-group-filter"),prior=picker.value;
  const groups=[...new Set(state.actions.map(a=>a.group))];if(!state.groupOrder.length){try{const saved=JSON.parse(localStorage.getItem("native-action-group-order")||"[]");if(Array.isArray(saved))state.groupOrder=saved.filter(g=>typeof g==="string"&&g.length<=80)}catch(_){state.groupOrder=[]}}state.groupOrder=state.groupOrder.filter(g=>groups.includes(g));groups.forEach(g=>{if(!state.groupOrder.includes(g))state.groupOrder.push(g)});const orderedGroups=state.groupOrder.filter(g=>groups.includes(g));
  picker.replaceChildren();const all=make("option","All groups");all.value="";picker.append(all);groups.forEach(group=>{const option=make("option",group);option.value=group;picker.append(option)});picker.value=groups.includes(prior)?prior:"";
  const visible=state.actions.filter(a=>(a.name+" "+a.group+" "+a.id).toLowerCase().includes(query)&&(!picker.value||a.group===picker.value));
  const grouped=new Map();visible.forEach(a=>{if(!grouped.has(a.group))grouped.set(a.group,[]);grouped.get(a.group).push(a)});
  orderedGroups.filter(group=>grouped.has(group)).forEach(group=>{
   const heading=make("div");heading.style.display="flex";heading.style.gap="6px";heading.style.alignItems="center";const groupToggle=make("button",(state.collapsedActionGroups.has(group)?"▸ ":"▾ ")+group+" ("+grouped.get(group).length+")");groupToggle.type="button";groupToggle.className="secondary";groupToggle.style.flex="1";groupToggle.style.textAlign="left";groupToggle.setAttribute("aria-expanded",String(!state.collapsedActionGroups.has(group)));const groupIndex=orderedGroups.indexOf(group);const groupUp=make("button","↑","secondary"),groupDown=make("button","↓","secondary");groupUp.type=groupDown.type="button";groupUp.disabled=groupIndex<=0;groupDown.disabled=groupIndex===orderedGroups.length-1;groupUp.title="Move group up";groupDown.title="Move group down";groupUp.addEventListener("click",()=>reorderActionGroup(group,-1));groupDown.addEventListener("click",()=>reorderActionGroup(group,1));heading.append(groupToggle,groupUp,groupDown);groupToggle.addEventListener("click",()=>{if(state.collapsedActionGroups.has(group))state.collapsedActionGroups.delete(group);else state.collapsedActionGroups.add(group);render()});heading.addEventListener("dragover",event=>{if(event.dataTransfer.types.includes("application/x-native-action-ids")){event.preventDefault();event.dataTransfer.dropEffect="move";heading.classList.add("drag-over")}});heading.addEventListener("dragleave",()=>heading.classList.remove("drag-over"));heading.addEventListener("drop",event=>{event.preventDefault();heading.classList.remove("drag-over");const ids=actionDragPayload(event);if(ids)moveActionsToGroup(ids,group)});list.append(heading);
   if(state.collapsedActionGroups.has(group))return;
   grouped.get(group).sort((a,b)=>a.name.localeCompare(b.name)).forEach(a=>{const row=make("div");row.style.display="flex";row.style.alignItems="center";row.style.gap="6px";const handle=make("span","⋮⋮");handle.draggable=true;handle.tabIndex=0;handle.title="Drag to another group; selected actions move together";handle.setAttribute("role","button");handle.setAttribute("aria-label","Drag "+a.name+" to another group");handle.addEventListener("dragstart",event=>{const ids=state.selectedActionIds.has(a.id)?[...state.selectedActionIds]:[a.id];event.dataTransfer.effectAllowed="move";event.dataTransfer.setData("application/x-native-action-ids",JSON.stringify(ids))});const check=make("input");check.type="checkbox";check.checked=state.selectedActionIds.has(a.id);check.setAttribute("aria-label","Select action "+a.name);check.addEventListener("change",()=>{if(check.checked)state.selectedActionIds.add(a.id);else state.selectedActionIds.delete(a.id);refreshActionSelection()});const button=make("button",a.name+(a.enabled?"":" (disabled)"));button.type="button";button.className="secondary";button.style.flex="1";button.setAttribute("aria-pressed",String(a.id===state.selectedId));button.addEventListener("click",()=>select(a.id));row.append(handle,check,button);list.append(row)});
  });
  if(!state.actions.length)list.textContent="No saved actions. Create one to begin.";else if(!visible.length)list.textContent="No actions match this search and group filter.";
  refreshActionSelection();renderDetail();byId("actions-revision").textContent="Revision "+state.revision;
 };
 const refreshActionSelection=()=>{const count=state.selectedActionIds.size;byId("actions-selection-status").textContent=count+" action(s) selected.";byId("actions-clear-selection").disabled=!count;["actions-enable-selected","actions-disable-selected","actions-move-selected-group"].forEach(id=>byId(id).disabled=!count);byId("actions-rename-group").disabled=!byId("actions-group-filter").value};
 const operateSelectedActions=operation=>{const ids=[...state.selectedActionIds],items=state.actions.filter(a=>ids.includes(a.id));if(!items.length)return;if(operation==="move"){const target=window.prompt("Move selected actions to which group?","General");if(target===null)return;const group=target.trim();if(!group||group.length>80){status("Group name must contain 1–80 characters.");return}items.forEach(a=>a.group=group)}else items.forEach(a=>a.enabled=operation==="enable");markDirty();render();status(items.length+" selected action(s) updated. Save to persist.")};
 const persistGroupOrder=()=>{try{localStorage.setItem("native-action-group-order",JSON.stringify(state.groupOrder))}catch(_){status("Group order changed for this session; browser storage is unavailable.")}};
 const reorderActionGroup=(group,direction)=>{const index=state.groupOrder.indexOf(group),next=index+direction;if(index<0||next<0||next>=state.groupOrder.length)return;[state.groupOrder[index],state.groupOrder[next]]=[state.groupOrder[next],state.groupOrder[index]];persistGroupOrder();render();status("Group order updated on this browser.")};
 const duplicateCurrentActionGroup=()=>{const source=byId("actions-group-filter").value;if(!source){status("Choose a group filter before duplicating a group.");return}const originals=state.actions.filter(a=>a.group===source);if(!originals.length)return;let target=source+" Copy",suffix=2;const names=new Set(state.actions.map(a=>a.group));while(names.has(target)){target=source+" Copy "+suffix++;if(suffix>1000)return}const copies=originals.map(original=>{const clone=JSON.parse(JSON.stringify(original));clone.id="action-"+crypto.randomUUID().replaceAll("-","").slice(0,20);clone.name=original.name+" (copy)";clone.group=target;clone.triggers.forEach(t=>{t.id="trigger-"+crypto.randomUUID().replaceAll("-","").slice(0,16)});const regenerate=step=>{step.id="step-"+crypto.randomUUID().replaceAll("-","").slice(0,16);if(Array.isArray(step.children))step.children.forEach(regenerate)};clone.subactions.forEach(regenerate);return clone});state.actions.push(...copies);state.groupOrder.push(target);persistGroupOrder();byId("actions-group-filter").value=target;state.selectedActionIds=new Set(copies.map(a=>a.id));markDirty();render();status("Duplicated "+copies.length+" action(s) into "+target+". Review and save the new drafts.")};
 const deleteCurrentActionGroup=()=>{const source=byId("actions-group-filter").value;if(!source){status("Choose a group filter before deleting a group.");return}const targets=[...new Set(state.actions.map(a=>a.group).filter(g=>g!==source))];if(!targets.length){status("Cannot delete the only group. Create another group or move actions first.");return}const destination=window.prompt("Reassign every action in "+source+" to which existing group? "+targets.join(", "),targets[0]);if(destination===null)return;if(!targets.includes(destination)){status("Choose one of the listed existing destination groups. No actions were changed.");return}if(!window.confirm("Move all actions from "+source+" to "+destination+" and remove the empty group?"))return;const moving=state.actions.filter(a=>a.group===source);moving.forEach(a=>a.group=destination);state.groupOrder=state.groupOrder.filter(g=>g!==source);state.collapsedActionGroups.delete(source);byId("actions-group-filter").value=destination;persistGroupOrder();markDirty();render();status("Reassigned "+moving.length+" action(s) to "+destination+". No action definitions were deleted; save to persist.")};
 const renameCurrentActionGroup=()=>{const old=byId("actions-group-filter").value;if(!old)return;const next=window.prompt("Rename group "+old+" to:",old);if(next===null)return;const group=next.trim();if(!group||group.length>80){status("Group name must contain 1–80 characters.");return}const affected=state.actions.filter(a=>a.group===old);affected.forEach(a=>a.group=group);state.collapsedActionGroups.delete(old);markDirty();render();byId("actions-group-filter").value=group;status("Renamed "+affected.length+" action(s) in group.")};
 const renderDetail=()=>{
  const a=selected();setEnabled(Boolean(a));renderQuickAdd();refreshClipboardControls();refreshBulkControls();
  const triggers=byId("actions-triggers"),steps=byId("actions-subactions");triggers.replaceChildren();steps.replaceChildren();
  if(!a){triggers.textContent="Create or select an action.";steps.textContent="Create or select an action.";return}
  byId("actions-name").value=a.name;byId("actions-group").value=a.group;byId("actions-queue").value=a.options.queue;
  byId("actions-enabled").checked=a.enabled;byId("actions-concurrent").checked=a.options.concurrent;
  byId("actions-always-run").checked=a.options.always_run;byId("actions-exclude-history").checked=a.options.exclude_from_history;byId("actions-offline-safe").checked=a.options.offline_safe===true;byId("actions-weight").value=a.options.random_weight;
  a.triggers.forEach((trigger,index)=>{
   const row=make("div");row.style.display="grid";row.style.gap="6px";row.style.padding="8px";row.style.border="1px solid var(--border, #888)";
   const heading=make("strong",trigger.type+" · "+trigger.id);const selectTrigger=make("input");selectTrigger.type="checkbox";selectTrigger.checked=state.selectedTriggerIds.has(trigger.id);selectTrigger.setAttribute("aria-label","Select trigger "+trigger.id);selectTrigger.addEventListener("change",()=>toggleBulkSelection("trigger",trigger.id,selectTrigger.checked));const selectTriggerLabel=make("label","Select ");selectTriggerLabel.prepend(selectTrigger);row.append(selectTriggerLabel,heading);
   const enabled=make("input");enabled.type="checkbox";enabled.checked=trigger.enabled;const enabledLabel=make("label","Enabled ");enabledLabel.prepend(enabled);row.append(enabledLabel);
   enabled.addEventListener("change",()=>{trigger.enabled=enabled.checked;markDirty()});
   let readConfig=()=>trigger.config;
   if(trigger.type==="file.tail"){
    const draft={...trigger.config};
    const wrap=make("label","Sandbox-relative file path (inside data/action-files)");
    const input=make("input");input.type="text";input.maxLength=512;input.placeholder="logs/events.txt";input.value=draft.path||"";
    input.addEventListener("input",()=>{draft.path=input.value});
    wrap.append(input);row.append(wrap);
    row.append(make("p","The watcher starts at the current end of the file when enabled. Only newly appended complete UTF-8 lines are dispatched; absolute paths, traversal and symlinks are rejected."));
    readConfig=()=>{const path=String(draft.path||"").trim();if(!path||path.length>512)throw new Error("Enter a sandbox-relative file path.");return {path}};
   }else if(["file.folder.changed","file.folder.created","file.folder.deleted","file.folder.renamed"].includes(trigger.type)){
    const draft={...trigger.config};
    const field=(label,key,placeholder,max=512)=>{
     const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=max;input.placeholder=placeholder;input.value=draft[key]||"";
     input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap);return input;
    };
    const pathInput=field("Sandbox-relative file or folder path","path","watched-folder");
    const selectorWrap=make("label","Shared watcher selector");
    const selector=make("select");selector.append(new Option("Any (all enabled watchers)","Any"));
    const selectedWatcher=String(draft.watcher_name||"default");
    let registryLoaded=false,watcherRegistryEntries=[];
    api("/api/v1/actions/file-watchers").then(data=>{
     const entries=Array.isArray(data.watchers)?data.watchers:[];watcherRegistryEntries=entries;
     entries.filter(w=>w.enabled).forEach(w=>selector.append(new Option(w.name,w.name)));
     const exists=entries.some(w=>w.enabled&&w.name===selectedWatcher);
     if(!exists&&selectedWatcher!=="Any"){
      const stale=new Option("Missing / disabled: "+selectedWatcher,selectedWatcher);stale.disabled=true;selector.append(stale);
     }
     selector.value=selectedWatcher;registryLoaded=true;
     if(!exists&&selectedWatcher!=="Any")selector.setCustomValidity("Selected watcher is missing or disabled. Choose an enabled watcher or Any.");
    }).catch(()=>{selector.append(new Option("Registry unavailable","__unavailable__"));selector.value=selectedWatcher;selector.setCustomValidity("Could not load shared watcher registry.");});
    selector.addEventListener("change",()=>{
     draft.watcher_name=selector.value;selector.setCustomValidity("");
     const selected=watcherRegistryEntries.find(w=>w.enabled&&w.name===selector.value);
     if(selected){draft.path=selected.path;draft.filter=selected.filter;pathInput.value=selected.path;filterInput.value=selected.filter;}
    });
    selectorWrap.append(selector);row.append(selectorWrap);
    const filterInput=field("File name filter (glob)","filter","*.*",128);
    row.append(make("p","Watches only beneath data/action-files. Use the same watcher selector on triggers that should share a watcher; Any subscribes to events from every named watcher with the same sandbox path and filter. Existing files establish the initial baseline; changes are polled. Symlinks are ignored; scans are bounded."));
    readConfig=()=>{
     const path=String(draft.path||"").trim();const watcher_name=String(draft.watcher_name||"default").trim();const filter=String(draft.filter||"*").trim();
     if(!registryLoaded)throw new Error("Wait for the shared watcher registry to load before saving this trigger.");
     if(selector.value!=="Any"&&!Array.from(selector.options).some(option=>option.value===selector.value&&!option.disabled))throw new Error("Choose an enabled shared watcher or Any.");
     if(watcher_name!=="Any"){const source=watcherRegistryEntries.find(w=>w.enabled&&w.name===watcher_name);if(!source||source.path!==path||source.filter!==filter)throw new Error("The selected watcher owns its path and filter. Select it again to copy its settings.");}
     if(!path||path.length>512||path.startsWith("/")||/^[A-Za-z]:/.test(path)||path.replaceAll("\\","/").split("/").some(part=>!part||part==="."||part===".."))throw new Error("Enter a sandbox-relative path without traversal.");
     if(!watcher_name||watcher_name.length>80||!filter||filter.length>128)throw new Error("Watcher selector and filter are required and bounded.");
     return {path:path.replaceAll("\\","/"),watcher_name,filter};
    };
   }else if(trigger.type==="channel.reward_redemption"||trigger.type==="channel.reward_redemption_update"){
    const draft={...trigger.config};
    const field=(label,key,type="text",placeholder="")=>{
     const wrap=make("label",label);const input=make("input");input.type=type;input.maxLength=type==="text"?500:undefined;
     if(type==="number"){input.min="0";input.max="10000000";input.step="1"}
     input.value=draft[key]===undefined?"":String(draft[key]);if(placeholder)input.placeholder=placeholder;
     input.addEventListener("input",()=>{draft[key]=type==="number"?(input.value===""?undefined:Number(input.value)):input.value});
     wrap.append(input);row.append(wrap);
    };
    field("Reward ID (exact)","reward_id");
    field("Reward title (exact)","reward_title");
    const statusWrap=make("label","Redemption status");const statusSelect=make("select");
    [["","Any status"],["unfulfilled","Unfulfilled"],["fulfilled","Fulfilled"],["canceled","Canceled"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;statusSelect.append(option)});
    statusSelect.value=draft.status||"";statusSelect.addEventListener("change",()=>{draft.status=statusSelect.value||undefined});statusWrap.append(statusSelect);row.append(statusWrap);
    field("Minimum reward cost","minimum_cost","number");
    field("Maximum reward cost","maximum_cost","number");
    field("User input contains (case-insensitive)","user_input_contains");
    readConfig=()=>{
     const result={};
     ["reward_id","reward_title","status","minimum_cost","maximum_cost","user_input_contains"].forEach(key=>{
      if(draft[key]!==undefined&&draft[key]!=="")result[key]=draft[key];
     });
     return result;
    };
   }else if(trigger.type==="channel.ad_break.begin"){
    const draft={...trigger.config};
    const field=(label,key,max=256)=>{const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=max;input.value=draft[key]||"";input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap)};
    field("Platform filter (optional)","platform",40);field("Broadcaster channel ID filter (optional)","channel_id");field("Ad-break requester ID filter (optional)","actor_id");
    readConfig=()=>{const result={};["platform","channel_id","actor_id"].forEach(key=>{if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim()});return result};
   }else if(trigger.type==="stream.online"||trigger.type==="stream.offline"){
    const draft={...trigger.config};
    const field=(label,key,max=256)=>{const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=max;input.value=draft[key]||"";input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap)};
    field("Platform filter (optional)","platform",40);field("Channel ID filter (optional)","channel_id");field("Actor ID filter (optional)","actor_id");
    readConfig=()=>{const result={};["platform","channel_id","actor_id"].forEach(key=>{if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim()});return result};
   }else if(trigger.type==="channel.follow"){
    const draft={...trigger.config};
    const field=(label,key,max=256)=>{const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=max;input.value=draft[key]||"";input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap)};
    field("Platform filter (optional)","platform",40);field("Channel ID filter (optional)","channel_id");field("Follower ID filter (optional)","actor_id");
    readConfig=()=>{const result={};["platform","channel_id","actor_id"].forEach(key=>{if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim()});return result};
   }else if(trigger.type==="channel.raid"){
    const draft={...trigger.config};
    const field=(label,key)=>{const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=256;input.value=draft[key]===undefined?"":String(draft[key]);input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap)};
    field("Platform filter (optional)","platform");field("Target channel ID filter (optional)","channel_id");field("Raiding channel ID (optional)","source_channel_id");
    const numberField=(label,key)=>{const wrap=make("label",label);const input=make("input");input.type="number";input.min="0";input.max="10000000";input.step="1";input.value=draft[key]===undefined?"":String(draft[key]);input.addEventListener("input",()=>{draft[key]=input.value===""?undefined:Number(input.value)});wrap.append(input);row.append(wrap)};
    numberField("Minimum viewers (optional)","minimum_viewers");numberField("Maximum viewers (optional)","maximum_viewers");
    readConfig=()=>{const result={};["platform","channel_id","source_channel_id"].forEach(key=>{if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim()});["minimum_viewers","maximum_viewers"].forEach(key=>{if(draft[key]!==undefined&&draft[key]!=="")result[key]=draft[key]});return result};
   }else if(trigger.type==="channel.subscription"){
    const draft={...trigger.config};
    const field=(label,key)=>{const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=key==="tier"?4:256;input.value=draft[key]===undefined?"":String(draft[key]);input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap)};
    field("Platform filter (optional)","platform");field("Channel ID filter (optional)","channel_id");field("Actor ID filter (optional)","actor_id");
    const tierWrap=make("label","Subscription tier (optional)");const tier=make("select");
    [["","Any tier"],["1000","Tier 1"],["2000","Tier 2"],["3000","Tier 3"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;tier.append(option)});
    tier.value=draft.tier||"";tier.addEventListener("change",()=>{draft.tier=tier.value});tierWrap.append(tier);row.append(tierWrap);
    const gift=make("select");[["","Any subscription"],["true","Gifted"],["false","Not gifted"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;gift.append(option)});
    gift.value=draft.is_gift===true?"true":draft.is_gift===false?"false":"";gift.addEventListener("change",()=>{draft.is_gift=gift.value===""?undefined:gift.value==="true"});
    row.append(make("label","Gift status (optional)"),gift);
    const subtypeWrap=make("label","Event types (optional; empty means all)");const subtype=make("select");subtype.multiple=true;subtype.size=4;
    [["channel.subscribe","New subscription"],["channel.subscription.gift","Gift subscriptions"],["channel.subscription.message","Resubscription message"],["channel.subscription.end","Subscription ended"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;option.selected=Array.isArray(draft.event_types)&&draft.event_types.includes(value);subtype.append(option)});
    subtype.addEventListener("change",()=>{draft.event_types=Array.from(subtype.selectedOptions).map(option=>option.value)});
    subtypeWrap.append(subtype);row.append(subtypeWrap);
    readConfig=()=>{const result={};["platform","channel_id","actor_id"].forEach(key=>{if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim()});if(draft.tier)result.tier=draft.tier;if(typeof draft.is_gift==="boolean")result.is_gift=draft.is_gift;if(Array.isArray(draft.event_types)&&draft.event_types.length)result.event_types=[...new Set(draft.event_types)];return result};
   }else if(trigger.type==="custom.event"){
    const draft={...trigger.config};
    const wrap=make("label","Exact custom event name (required)");const input=make("input");input.type="text";input.maxLength=128;input.value=typeof draft.event_name==="string"?draft.event_name:"";input.placeholder="for example inventory.updated";input.addEventListener("input",()=>{draft.event_name=input.value});wrap.append(input);row.append(wrap);
    row.append(make("p","Matches only a locally emitted custom event with this exact name. Provider events do not create native custom events."));
    readConfig=()=>{const name=input.value.trim();if(!name||name.length>128)throw new Error("Enter a custom event name (1–128 characters).");return {event_name:name};};
   }else if(["global.variable.changed","global.variable.created","global.variable.updated","global.variable.deleted","user.global.variable.updated"].includes(trigger.type)){
    const draft={...trigger.config};
    const field=(label,key,max=128)=>{const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=max;input.value=draft[key]===undefined?"":String(draft[key]);input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap);return input};
    field("Variable name (optional, exact)","name");
    const isUser=trigger.type==="user.global.variable.updated";
    const isFixed=trigger.type!=="global.variable.changed";
    const persisted=make("select");
    [["","Any persistence"],["true","Persistent"],["false","Non-persistent"]].forEach(([value,label])=>persisted.append(new Option(label,value)));
    persisted.value=typeof draft.persisted==="boolean"?String(draft.persisted):"";
    persisted.addEventListener("change",()=>{draft.persisted=persisted.value===""?undefined:persisted.value==="true"});
    row.append(make("label","Persistence filter (optional)"),persisted);
    if(!isFixed){
     const scope=make("select");[["","Any scope"],["global","Application global"],["user","User global"]].forEach(([value,label])=>scope.append(new Option(label,value)));
     scope.value=draft.scope||"";scope.addEventListener("change",()=>{draft.scope=scope.value||undefined});row.append(make("label","Scope (optional)"),scope);
     const operation=make("select");[["","Any operation"],["created","Created"],["updated","Updated"],["deleted","Deleted"]].forEach(([value,label])=>operation.append(new Option(label,value)));
     operation.value=draft.operation||"";operation.addEventListener("change",()=>{draft.operation=operation.value||undefined});row.append(make("label","Operation (optional)"),operation);
    }else{
     row.append(make("p",isUser?"This trigger is fixed to user-scope updates. Application global created/updated/deleted triggers are fixed to their corresponding global operation.":"This trigger is fixed to its corresponding global operation."));
    }
    if(isUser){field("User platform (optional, exact)","user_platform",40);field("User ID (optional, exact)","user_id",256);}
    row.append(make("p","External changes made outside this application's native global-variable store are not observed. User login/display-name filters are unavailable; matching uses canonical platform and user ID."));
    readConfig=()=>{
     const result={};
     if(typeof draft.name==="string"&&draft.name.trim())result.name=draft.name.trim();
     if(typeof draft.persisted==="boolean")result.persisted=draft.persisted;
     if(!isFixed){if(draft.scope)result.scope=draft.scope;if(draft.operation)result.operation=draft.operation;}
     if(isUser){for(const key of ["user_platform","user_id"])if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim();}
     return result;
    };
   }else if(trigger.type==="timer.interval"){
    const draft={...trigger.config};
    const wrap=make("label","Interval seconds (5–86400)");
    const input=make("input");input.type="number";input.min="5";input.max="86400";input.step="1";
    input.inputMode="numeric";input.value=draft.interval_seconds===undefined?"60":String(draft.interval_seconds);
    wrap.append(input);row.append(wrap);
    row.append(make("p","The first tick occurs after one full interval. Missed ticks are not replayed. Scheduling runs only while connected, live and permitted by runtime safety interlocks."));
    readConfig=()=>{
     const raw=input.value.trim();
     if(!/^[0-9]+$/.test(raw))throw new Error("Enter a whole-number interval from 5 to 86400 seconds.");
     const seconds=Number(raw);
     if(!Number.isSafeInteger(seconds)||seconds<5||seconds>86400)throw new Error("Interval must be from 5 to 86400 seconds.");
     return {interval_seconds:seconds};
    };
   }else if(trigger.type.startsWith("obs.")){
    const draft={...trigger.config};
    const field=(label,key,max=256)=>{const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=max;input.value=draft[key]===undefined?"":String(draft[key]);input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap);return input};
    field("OBS connection ID (optional; blank matches any configured connection)","connection_id");
    if(trigger.type==="obs.scene.changed")field("Scene name (optional, exact)","scene_name");
    if(trigger.type==="obs.event"){
     field("OBS event name (required, exact)","event_name");
     const eventPropertyInput=field("Flattened event property path (optional)","event_property");
     const eventValueInput=field("Property value (exact string; optional)","event_value",512);
     row.append(make("p","Property path uses the bounded dotted obsEvent property name, for example inputName. Empty values are valid; configure both property and value or neither."));
    }
    if(trigger.type==="obs.vendor_event"){
     field("Vendor name (optional, exact)","vendor_name");
     field("Vendor event type (optional, exact)","vendor_event_type");
    }
    readConfig=()=>{
     const result={};
     ["connection_id","scene_name","event_name","vendor_name","vendor_event_type"].forEach(key=>{if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim()});
     if(trigger.type==="obs.event"){
      if(!result.event_name)throw new Error("Enter the exact OBS event name.");
      const property=eventPropertyInput.value.trim();
      const value=eventValueInput.value;
      if(property){result.event_property=property;result.event_value=value;}
      else if(value!=="")throw new Error("Configure an event property path when supplying an exact property value.");
     }
     return result;
    };
   }else if(trigger.type==="chat.message"||trigger.type==="chat.command"){
    const draft={...trigger.config};
    const field=(label,key,placeholder="")=>{
     const wrap=make("label",label);const input=make("input");input.type="text";input.maxLength=key==="command"?64:500;
     input.value=draft[key]===undefined?"":String(draft[key]);if(placeholder)input.placeholder=placeholder;
     input.addEventListener("input",()=>{draft[key]=input.value});wrap.append(input);row.append(wrap);
    };
    field("Platform filter (optional)","platform");
    field("Channel ID filter (optional)","channel_id");
    field("Actor ID filter (optional)","actor_id");
    if(trigger.type==="chat.message"){
     field("Message contains (case-insensitive)","message_contains");
    }else{
     field("Command token (for example !hello)","command");
     const sensitive=make("input");sensitive.type="checkbox";sensitive.checked=draft.case_sensitive===true;
     const sensitiveLabel=make("label","Case-sensitive command matching ");sensitiveLabel.prepend(sensitive);row.append(sensitiveLabel);
     sensitive.addEventListener("change",()=>{draft.case_sensitive=sensitive.checked});
    }
    readConfig=()=>{
     const keys=trigger.type==="chat.message"?["platform","channel_id","actor_id","message_contains"]:["platform","channel_id","actor_id","command"];
     const result={};keys.forEach(key=>{if(typeof draft[key]==="string"&&draft[key].trim())result[key]=draft[key].trim()});
     if(trigger.type==="chat.command")result.case_sensitive=draft.case_sensitive===true;
     return result;
    };
   }else{
    const config=make("textarea");config.rows=3;config.value=JSON.stringify(trigger.config,null,2);config.setAttribute("aria-label","Trigger configuration JSON");row.append(config);
    readConfig=()=>{const parsed=JSON.parse(config.value);if(!parsed||Array.isArray(parsed)||typeof parsed!=="object")throw new Error("Configuration must be a JSON object.");return parsed};
   }
   if(["chat.message","chat.command","channel.follow","channel.subscription","channel.raid","channel.reward_redemption","channel.reward_redemption_update","channel.ad_break.begin","stream.online","stream.offline","quote.added","quote.shown"].includes(trigger.type)){   const accountFilterWrap=make("label","Account ID filter (optional)");const accountFilterInput=make("input");accountFilterInput.type="text";accountFilterInput.maxLength=256;accountFilterInput.value=trigger.config.account_id||"";accountFilterInput.setAttribute("aria-label","Account ID filter");accountFilterWrap.append(accountFilterInput);row.append(accountFilterWrap);const existingReadConfig=readConfig;readConfig=()=>{const result=existingReadConfig();if(accountFilterInput.value.trim())result.account_id=accountFilterInput.value.trim();return result};}

   const actions=make("div");const copyTrigger=make("button","Copy","secondary"),cutTrigger=make("button","Cut","secondary"),pasteTrigger=make("button","Paste after","secondary");
   [copyTrigger,cutTrigger,pasteTrigger].forEach(button=>{button.type="button";actions.append(button)});
   copyTrigger.addEventListener("click",()=>copyEditorItem("trigger",trigger,a.triggers,index,false));
   cutTrigger.addEventListener("click",()=>copyEditorItem("trigger",trigger,a.triggers,index,true));
   pasteTrigger.dataset.clipboardPaste="trigger";pasteTrigger.disabled=!state.clipboard||state.clipboard.kind!=="trigger";pasteTrigger.addEventListener("click",()=>pasteEditorItem("trigger",a.triggers,index+1));
   const testMatch=make("button","Test trigger match","secondary");testMatch.type="button";testMatch.title="Preview matching against a synthetic event. This never queues or executes the action.";testMatch.addEventListener("click",async()=>{try{const config=readConfig();const typeMap={"custom.event":"custom.event","chat.message":"channel.chat.message","chat.command":"channel.chat.message","channel.follow":"channel.follow","channel.subscription":"channel.subscription","channel.raid":"channel.raid","channel.reward_redemption":"channel.reward_redemption","channel.reward_redemption_update":"channel.reward_redemption_update","channel.ad_break.begin":"channel.ad_break.begin","stream.online":"stream.online","stream.offline":"stream.offline","quote.added":"quote.added","quote.shown":"quote.shown","global.variable.changed":"global.variable.changed","global.variable.created":"global.variable.changed","global.variable.updated":"global.variable.changed","global.variable.deleted":"global.variable.changed","user.global.variable.updated":"global.variable.changed","obs.connected":"obs.connected","obs.disconnected":"obs.disconnected","obs.streaming.started":"obs.streaming.started","obs.streaming.stopped":"obs.streaming.stopped","obs.recording.started":"obs.recording.started","obs.recording.stopped":"obs.recording.stopped","obs.scene.changed":"obs.scene.changed","obs.event":"obs.event","obs.vendor_event":"obs.vendor_event"};const eventType=typeMap[trigger.type];if(!eventType){status("This trigger type has no event preview.");return}let data={};if(trigger.type==="custom.event")data={event_name:config.event_name||"sample.custom.event",payload:{sample:true}};if(trigger.type==="chat.message")data={text:"sample chat message"};if(trigger.type==="chat.command")data={text:config.command||"!sample"};if(trigger.type==="channel.subscription"){const subtype=Array.isArray(config.event_types)&&config.event_types.length?config.event_types[0]:"channel.subscribe";data={event_type:subtype,tier:config.tier??"1000",is_gift:subtype==="channel.subscription.gift"||(subtype==="channel.subscribe"&&config.is_gift===true),user_id:config.actor_id||"sample-subscriber"};}if(trigger.type==="channel.raid")data={from_broadcaster_user_id:config.source_channel_id||"sample-source",viewers:config.minimum_viewers??1};if(trigger.type==="channel.ad_break.begin")data={broadcaster_user_id:config.channel_id||"sample-channel",duration_seconds:30,started_at:"2026-12-24T12:00:00Z",is_automatic:true,requester_user_id:config.actor_id||"sample-requester"};if(trigger.type==="channel.reward_redemption"||trigger.type==="channel.reward_redemption_update")data={redemption_id:"sample-redemption",reward:{id:config.reward_id||"sample-reward",title:config.reward_title||"Sample reward",cost:config.minimum_cost??1},status:config.status||"unfulfilled",user_input:config.user_input_contains||""};if(trigger.type==="quote.added"||trigger.type==="quote.shown")data={quote:{id:1,text:"A sample quote",author_id:config.actor_id||"sample-author",author:"Sample Author",platform:config.platform||"twitch",game:"Sample Game",timestamp:"2026-12-25T12:00:00Z"}};if(["global.variable.changed","global.variable.created","global.variable.updated","global.variable.deleted","user.global.variable.updated"].includes(trigger.type)){const fixed={ "global.variable.created":{scope:"global",operation:"created"},"global.variable.updated":{scope:"global",operation:"updated"},"global.variable.deleted":{scope:"global",operation:"deleted"},"user.global.variable.updated":{scope:"user",operation:"updated"}}[trigger.type]||{};const scope=config.scope||fixed.scope||"global";const operation=config.operation||fixed.operation||"updated";data={name:config.name||"sampleVariable",scope,operation,persisted:typeof config.persisted==="boolean"?config.persisted:false,old_value:operation==="created"?null:"previous sample value",new_value:operation==="deleted"?null:"sample value"};if(scope==="user")data.user_identity={provider:config.user_platform||"twitch",platform:config.user_platform||"twitch",account_id:"sample-account",actor_id:config.user_id||"sample-user"};}if(trigger.type.startsWith("obs.")){if(config.connection_id)data.connection_id=config.connection_id;if(trigger.type==="obs.scene.changed")data.scene_name=config.scene_name||"Sample Scene";if(trigger.type==="obs.event"){data.event_name=config.event_name||"InputMuteStateChanged";data.obs_event={};if(config.event_property)data.obs_event[config.event_property]=config.event_value??"sample-value";}if(trigger.type==="obs.vendor_event"){data.vendor_name=config.vendor_name||"sample.vendor";data.vendor_event_type=config.vendor_event_type||"SampleEvent";data.vendor_data={sample:true};}}const raw=window.prompt("Synthetic event data JSON. This is a match preview only; no action will run.",JSON.stringify(data,null,2));if(raw===null)return;const parsed=JSON.parse(raw);if(!parsed||Array.isArray(parsed)||typeof parsed!=="object")throw new Error("Event data must be a JSON object.");const result=await api("/api/v1/actions/definitions/trigger-test",{method:"POST",body:JSON.stringify({action_id:a.id,trigger_id:trigger.id,event:{provider:"test",platform:config.platform||"twitch",event_type:eventType,channel_id:config.channel_id||"sample-channel",account_id:config.account_id||undefined,actor_id:config.actor_id||"sample-actor",data:parsed}})});status((result.matched?"MATCH: ":"NO MATCH: ")+result.message+" Synthetic event only; nothing was queued or executed.");}catch(error){status("Trigger test failed: "+error.message)}});const invokeManual=make("button","Invoke manual trigger","secondary");invokeManual.type="button";invokeManual.disabled=trigger.type!=="manual"||state.dirty;invokeManual.title="Queues this saved action only after runtime safety interlocks pass.";invokeManual.addEventListener("click",async()=>{if(trigger.type!=="manual"||state.dirty)return;if(!window.confirm("Queue the saved action through this enabled manual trigger? Runtime safety interlocks still apply."))return;try{const result=await api("/api/v1/actions/native/trigger",{method:"POST",body:JSON.stringify({action_id:a.id,trigger_id:trigger.id})});status("Manual trigger queued. Job ID: "+result.job_id);}catch(error){status("Manual trigger was not queued: "+error.message)}});const apply=make("button","Apply trigger filters","secondary");apply.type="button";apply.addEventListener("click",()=>{try{trigger.config=readConfig();markDirty();status("Trigger filters updated in the draft.")}catch(error){status("Invalid trigger configuration: "+error.message)}});
   const up=make("button","Move up","secondary"),down=make("button","Move down","secondary"),duplicate=make("button","Duplicate trigger","secondary"),remove=make("button","Remove trigger","secondary");
   [up,down,duplicate,remove].forEach(button=>{button.type="button";actions.append(button)});
   up.disabled=index===0;down.disabled=index===a.triggers.length-1;
   up.addEventListener("click",()=>{[a.triggers[index-1],a.triggers[index]]=[a.triggers[index],a.triggers[index-1]];markDirty();renderDetail()});
   down.addEventListener("click",()=>{[a.triggers[index+1],a.triggers[index]]=[a.triggers[index],a.triggers[index+1]];markDirty();renderDetail()});
   duplicate.addEventListener("click",()=>{const copy=JSON.parse(JSON.stringify(trigger));copy.id="trigger-"+crypto.randomUUID().replaceAll("-","").slice(0,16);a.triggers.splice(index+1,0,copy);markDirty();renderDetail();status("Trigger duplicated. Review its filters before saving.")});
   remove.addEventListener("click",()=>{a.triggers.splice(index,1);markDirty();renderDetail()});actions.append(testMatch,apply);if(trigger.type==="manual")actions.append(invokeManual);row.append(actions);triggers.append(row);
  });
  if(!a.triggers.length)triggers.textContent="No triggers assigned.";
  const renderSteps=(items,depth=0)=>{
   let draggedIndex=null;
   items.forEach((step,index)=>{
    const row=make("div");row.style.marginLeft=(depth*14)+"px";row.style.padding="8px";row.style.border="1px solid var(--border, #888)";row.style.marginTop="6px";row.style.display="grid";row.style.gap="6px";
    if(step.type==="comment"&&typeof step.config.color==="string"&&/^#[0-9a-f]{6}$/i.test(step.config.color))row.style.borderLeft="4px solid "+step.config.color;
    const selectStep=make("input");selectStep.type="checkbox";selectStep.checked=state.selectedSubactionIds.has(step.id);selectStep.setAttribute("aria-label","Select sub-action "+(step.name||step.id));selectStep.addEventListener("change",()=>toggleBulkSelection("subaction",step.id,selectStep.checked));const selectStepLabel=make("label","Select for bulk actions ");selectStepLabel.prepend(selectStep);row.append(selectStepLabel);
    const dragHandle=make("strong","↕ "+(index+1)+". "+step.type+" — "+(step.name||step.id));
    dragHandle.draggable=true;dragHandle.tabIndex=0;dragHandle.setAttribute("role","button");dragHandle.setAttribute("aria-label","Drag to reorder "+(step.name||step.type));dragHandle.title="Drag this handle to reorder within this group. Keyboard users can use the move buttons.";
    dragHandle.addEventListener("dragstart",event=>{draggedIndex=index;event.dataTransfer.effectAllowed="move";event.dataTransfer.setData("text/plain",String(index));});
    dragHandle.addEventListener("dragend",()=>{draggedIndex=null});
    row.addEventListener("dragover",event=>{if(draggedIndex!==null){event.preventDefault();event.dataTransfer.dropEffect="move"}});
    row.addEventListener("drop",event=>{
     event.stopPropagation();
     if(draggedIndex===null)return;
     const from=Number(event.dataTransfer.getData("text/plain"));
     if(!Number.isInteger(from)||from!==draggedIndex||from<0||from>=items.length||from===index)return;
     event.preventDefault();
     const moved=items.splice(from,1)[0];const destination=from<index?index-1:index;
     items.splice(destination,0,moved);draggedIndex=null;markDirty();renderDetail();
    });
    row.append(dragHandle);
    const help=subactionHelp[step.type];
    const helpDetails=make("details");const helpSummary=make("summary","Help and requirements");helpDetails.append(helpSummary);
    if(help){[["Purpose",help.purpose],["Configuration",help.settings],["Requirements",help.requirements]].forEach(([label,value])=>{const paragraph=make("p");paragraph.append(make("strong",label+": "),document.createTextNode(value));helpDetails.append(paragraph)})}
    else helpDetails.append(make("p","No native help is available. Reference-only catalogue items cannot be executed."));
    row.append(helpDetails);
    const favorite=make("button",state.favoriteTypes.includes(step.type)?"★ Remove favorite":"☆ Add favorite","secondary");favorite.type="button";
    favorite.addEventListener("click",()=>{state.favoriteTypes=state.favoriteTypes.includes(step.type)?state.favoriteTypes.filter(type=>type!==step.type):[...state.favoriteTypes,step.type].slice(-20);saveTypeLists();renderQuickAdd();renderDetail()});row.append(favorite);
    const chooseStep=make("input");chooseStep.type="checkbox";chooseStep.checked=state.selectedSetStepIds.has(step.id);chooseStep.setAttribute("aria-label","Include "+(step.name||step.type)+" in reusable set");
    const chooseLabel=make("label","Include in reusable set ");chooseLabel.prepend(chooseStep);row.append(chooseLabel);
    chooseStep.addEventListener("change",()=>{if(chooseStep.checked)state.selectedSetStepIds.add(step.id);else state.selectedSetStepIds.delete(step.id);byId("actions-save-selected-subaction-set").disabled=state.selectedSetStepIds.size===0});

    const controls=make("div");const up=make("button","↑","secondary"),down=make("button","↓","secondary"),duplicate=make("button","Duplicate","secondary"),copyStep=make("button","Copy","secondary"),cutStep=make("button","Cut","secondary"),pasteStep=make("button","Paste after","secondary"),remove=make("button","Delete","secondary");
    [up,down,duplicate,copyStep,cutStep,pasteStep,remove].forEach(b=>{b.type="button";controls.append(b)});
    copyStep.addEventListener("click",()=>copyEditorItem("subaction",step,items,index,false));
    cutStep.addEventListener("click",()=>copyEditorItem("subaction",step,items,index,true));
    pasteStep.dataset.clipboardPaste="subaction";pasteStep.disabled=!state.clipboard||state.clipboard.kind!=="subaction";pasteStep.addEventListener("click",()=>pasteEditorItem("subaction",items,index+1));
    up.disabled=index===0;down.disabled=index===items.length-1;
    up.addEventListener("click",()=>{[items[index-1],items[index]]=[items[index],items[index-1]];markDirty();renderDetail()});
    down.addEventListener("click",()=>{[items[index+1],items[index]]=[items[index],items[index+1]];markDirty();renderDetail()});
    duplicate.addEventListener("click",()=>{
     const clone=regenerateClipboardIds(JSON.parse(JSON.stringify(step)),"subaction");
     items.splice(index+1,0,clone);markDirty();renderDetail();
     status("Sub-action duplicated, including true and else branches, with fresh IDs.");
    });
    remove.addEventListener("click",()=>{clearInsertionTargetIfRemoved(step);items.splice(index,1);pruneSubactionSelections(a);markDirty();renderDetail()});
    const enabled=make("input");enabled.type="checkbox";enabled.checked=step.enabled;const label=make("label","Enabled ");label.prepend(enabled);controls.append(label);enabled.addEventListener("change",()=>{step.enabled=enabled.checked;markDirty()});
    row.append(controls);
    const stepWeight=make("input");stepWeight.type="number";stepWeight.min="1";stepWeight.max="1000000";stepWeight.value=String(step.weight||1);stepWeight.setAttribute("aria-label","Random group child weight");stepWeight.addEventListener("change",()=>{step.weight=Number(stepWeight.value);markDirty()});row.append(make("label","Selection weight "),stepWeight);
    let readStepConfig;
    if(step.type==="group"){
     const groupName=make("input");groupName.value=step.name||"Group";groupName.maxLength=160;groupName.setAttribute("aria-label","Group name");groupName.addEventListener("input",()=>{step.name=groupName.value;markDirty()});row.append(groupName);
     const random=make("input");random.type="checkbox";random.checked=step.config.random===true;const randomLabel=make("label","Choose children randomly (weighted) ");randomLabel.prepend(random);row.append(randomLabel);
     random.addEventListener("change",()=>{step.config.random=random.checked;markDirty()});
     const addChild=make("button","Add child step","secondary");addChild.type="button";addChild.addEventListener("click",()=>{state.targetElseId=null;state.targetGroupId=step.id;state.targetActionId=state.selectedId;byId("actions-step-type").focus();status("New sub-actions will be added inside "+step.name+".")});row.append(addChild);
    }else if(step.type==="logic.switch"){
      const switchName=make("input");switchName.maxLength=64;switchName.value=step.config.name||"";switchName.setAttribute("aria-label","Switch value name");
      const source=make("select");[["variable","Execution variable"],["argument","Event argument"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;source.append(option)});source.value=step.config.source||"variable";
      row.append(make("label","Switch value source"),source,make("label","Value name"),switchName);
      readStepConfig=()=>({source:source.value,name:switchName.value});
      const addCase=make("button","Add case","secondary");addCase.type="button";addCase.addEventListener("click",()=>{const branch={id:"case-"+crypto.randomUUID().replaceAll("-","").slice(0,16),type:"logic.case",enabled:true,name:"Case",config:{value:""},children:[],weight:1};const defaultIndex=step.children.findIndex(item=>item.type==="logic.default");step.children.splice(defaultIndex<0?step.children.length:defaultIndex,0,branch);markDirty();renderDetail()});row.append(addCase);
      const addDefault=make("button","Add default branch","secondary");addDefault.type="button";addDefault.disabled=step.children.some(branch=>branch.type==="logic.default");addDefault.addEventListener("click",()=>{step.children.push({id:"default-"+crypto.randomUUID().replaceAll("-","").slice(0,16),type:"logic.default",enabled:true,name:"Default",config:{},children:[],weight:1});markDirty();renderDetail()});row.append(addDefault);
    }else if(step.type==="logic.case"){
      const caseValue=make("textarea");caseValue.rows=2;caseValue.value=JSON.stringify(step.config.value??"",null,2);caseValue.setAttribute("aria-label","Switch case value as JSON scalar");
      row.append(make("label","Match value (JSON scalar)"),caseValue);
      readStepConfig=()=>{const value=JSON.parse(caseValue.value);if(value!==null&&typeof value==="object")throw new Error("Case values must be JSON scalars.");return {value}};
      const addChild=make("button","Add case step","secondary");addChild.type="button";addChild.addEventListener("click",()=>{state.targetElseId=null;state.targetGroupId=step.id;state.targetActionId=state.selectedId;byId("actions-step-type").focus();status("New sub-actions will run when this case matches.")});row.append(addChild);
    }else if(step.type==="logic.default"){
      readStepConfig=()=>({});
      const addChild=make("button","Add default step","secondary");addChild.type="button";addChild.addEventListener("click",()=>{state.targetElseId=null;state.targetGroupId=step.id;state.targetActionId=state.selectedId;byId("actions-step-type").focus();status("New sub-actions will run when no case matches.")});row.append(addChild);
    }else if(step.type==="condition"){
      const conditionName=make("input");conditionName.value=step.name||"Condition";conditionName.maxLength=160;conditionName.setAttribute("aria-label","Condition name");conditionName.addEventListener("input",()=>{step.name=conditionName.value;markDirty()});row.append(make("label","Condition name"),conditionName);
      const source=make("select");[["variable","Execution variable"],["argument","Event argument"],["membership_group","Viewer membership group"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;source.append(option)});source.value=step.config.source||"variable";
      const variable=make("input");variable.maxLength=64;variable.value=step.config.name||"";variable.setAttribute("aria-label","Condition value name");
      const groupId=make("select");groupId.setAttribute("aria-label","Membership group");
      const configuredGroupId=typeof step.config.group_id==="string"?step.config.group_id:"";
      const groupPlaceholder=make("option","Loading membership groups…");groupPlaceholder.value="";groupId.append(groupPlaceholder);
      // Resolve IDs from the application-owned group inventory instead of
      // requiring operators to copy opaque IDs from a separate workspace.
      void api("/api/v1/membership-groups",{feedback:false}).then(inventory=>{
       if(!inventory||!Array.isArray(inventory.groups))throw new Error("Invalid membership group inventory.");
       groupId.replaceChildren();const placeholder=make("option","Select a membership group…");placeholder.value="";groupId.append(placeholder);
       inventory.groups.forEach(group=>{if(!group||typeof group.id!=="string"||typeof group.name!=="string")return;const option=make("option",group.name+" ("+group.members.length+")");option.value=group.id;groupId.append(option)});
       if(configuredGroupId&&!inventory.groups.some(group=>group.id===configuredGroupId)){const missing=make("option","Unavailable group · "+configuredGroupId);missing.value=configuredGroupId;groupId.append(missing)}
       groupId.value=configuredGroupId;
      }).catch(()=>{groupId.replaceChildren();const unavailable=make("option","Could not load groups — refresh editor");unavailable.value="";groupId.append(unavailable);if(configuredGroupId){const retained=make("option","Saved group · "+configuredGroupId);retained.value=configuredGroupId;groupId.append(retained);groupId.value=configuredGroupId}});
      groupId.addEventListener("change",markDirty);
      const operator=make("select");[["equals","Equals"],["not_equals","Does not equal"],["equals_ignore_case","Equals ignoring case"],["not_equals_ignore_case","Does not equal ignoring case"],["contains","Contains"],["regex_match","Regex Match"],["greater_than","Greater than"],["greater_or_equal","Greater than or equal"],["less_than","Less than"],["less_or_equal","Less than or equal"],["starts_with","Starts with"],["ends_with","Ends with"],["is_empty","Is empty"],["null_or_empty","Is null or empty"],["is_not_empty","Is not empty"],["exists","Value exists"],["not_exists","Value does not exist"],["one_of","Is one of"],["not_one_of","Is not one of"],["truthy","Is truthy"],["falsy","Is falsy"],["is_member","Is a member"],["is_not_member","Is not a member"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;operator.append(option)});operator.value=step.config.operator||"equals";
      const expected=make("textarea");expected.rows=2;expected.value=JSON.stringify(step.config.value??"",null,2);expected.setAttribute("aria-label","Condition comparison value as JSON");
      const autoType=make("input");autoType.type="checkbox";autoType.checked=step.config.auto_type!==false;autoType.setAttribute("aria-label","Automatically convert numeric and boolean text values");
      const autoTypeLabel=make("label","Auto Type (convert numeric and boolean text)");autoTypeLabel.prepend(autoType);
      const nameLabel=make("label","Value name"),groupLabel=make("label","Membership group");
      const noValueOperators=["truthy","falsy","is_empty","null_or_empty","is_not_empty","exists","not_exists","is_member","is_not_member"];
      const expectedLabel=make("label","Compare against (JSON scalar or membership list)");
      const syncExpected=()=>{const hide=noValueOperators.includes(operator.value);expectedLabel.hidden=hide;expected.hidden=hide};
      const syncSource=()=>{const isGroup=source.value==="membership_group";nameLabel.hidden=variable.hidden=isGroup;groupLabel.hidden=groupId.hidden=!isGroup;[...operator.options].forEach(option=>{option.hidden=isGroup?!["is_member","is_not_member"].includes(option.value):["is_member","is_not_member"].includes(option.value)});if(isGroup&&!["is_member","is_not_member"].includes(operator.value))operator.value="is_member";else if(!isGroup&&["is_member","is_not_member"].includes(operator.value))operator.value="equals";syncExpected()};
      row.append(make("label","Value source"),source,nameLabel,variable,groupLabel,groupId,make("label","Operator"),operator,expectedLabel,expected,autoTypeLabel);
      syncSource();syncExpected();
      source.addEventListener("change",()=>{syncSource();markDirty()});
      operator.addEventListener("change",()=>{syncExpected();markDirty()});
      autoType.addEventListener("change",markDirty);
      const addChild=make("button","Add true-branch step","secondary");addChild.type="button";addChild.addEventListener("click",()=>{state.targetElseId=null;state.targetGroupId=step.id;state.targetActionId=state.selectedId;byId("actions-step-type").focus();status("New sub-actions will run only when this condition matches.")});row.append(addChild);
      const addElse=make("button","Add else-branch step","secondary");addElse.type="button";addElse.addEventListener("click",()=>{state.targetGroupId=null;state.targetElseId=step.id;state.targetActionId=state.selectedId;byId("actions-step-type").focus();status("New sub-actions will run only when this condition does not match.")});row.append(addElse);
      readStepConfig=()=>{if(source.value==="membership_group")return {source:source.value,group_id:groupId.value.trim(),operator:operator.value};const result={source:source.value,name:variable.value,operator:operator.value,auto_type:autoType.checked};if(!noValueOperators.includes(operator.value))result.value=JSON.parse(expected.value);return result};if(!noValueOperators.includes(operator.value))result.value=JSON.parse(expected.value);return result};
      const apply=make("button","Apply condition","secondary");apply.type="button";apply.addEventListener("click",()=>{try{step.config=readStepConfig();markDirty();status("Condition updated in the draft.")}catch(error){status("Invalid condition: "+error.message)}});row.append(apply);
     }else{
     const name=make("input");name.value=step.name||step.type;name.maxLength=160;name.setAttribute("aria-label","Sub-action name");name.addEventListener("input",()=>{step.name=name.value;markDirty()});row.append(name);
     if(step.type==="twitch.channel.follow_age"){
      const broadcaster=make("input");broadcaster.maxLength=32;broadcaster.value=step.config.broadcaster_id||"";broadcaster.inputMode="numeric";
      const source=make("select");[["invoking_user","Invoking user"],["input_token","First input token"],["variable","Named execution variable"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;source.append(option)});source.value=step.config.target_source||"invoking_user";
      const targetVariable=make("input");targetVariable.maxLength=64;targetVariable.value=step.config.target_variable||"targetUser";
      const output=make("input");output.maxLength=48;output.value=step.config.variable_name||"followAge";
      const targetLabel=make("label","Target variable name");targetLabel.hidden=source.value!=="variable";targetVariable.hidden=source.value!=="variable";
      source.addEventListener("change",()=>{targetLabel.hidden=targetVariable.hidden=source.value!=="variable"});
      row.append(make("label","Broadcaster ID (blank uses action broadcaster_id/channel_id)"),broadcaster,
       make("label","Target source"),source,targetLabel,targetVariable,
       make("label","Output variable prefix"),output,
       make("p","The first input token accepts a Twitch login or numeric user ID. Invoking user uses the verified event actor. Requires the connected broadcaster grant with moderator:read:followers."));
      readStepConfig=()=>({...(broadcaster.value.trim()?{broadcaster_id:broadcaster.value.trim()}:{}),
       target_source:source.value,target_variable:targetVariable.value.trim()||"targetUser",variable_name:output.value.trim()||"followAge"});
     }else if(step.type==="moderation.ban"){
      const reason=make("textarea");reason.maxLength=500;reason.value=step.config.reason||"";reason.setAttribute("aria-label","Permanent ban reason");
      row.append(make("label","Reason (optional)"),reason);
      const confirmed=make("input");confirmed.type="checkbox";confirmed.checked=step.config.operator_confirmed===true;
      const confirmLabel=make("label","I explicitly authorize this action to permanently ban its triggering user");confirmLabel.prepend(confirmed);row.append(confirmLabel);
      readStepConfig=()=>({reason:reason.value,operator_confirmed:confirmed.checked});
      const note=make("p","Permanent and high-impact. The verified actor ID from the triggering event is the only permitted target. Save is rejected until the operator explicitly checks the confirmation box.");note.className="muted";row.append(note);
     }else if(step.type==="moderation.unban"){
      readStepConfig=()=>({});
      const note=make("p","Unbans the verified actor ID from the triggering event. No free-form user ID is accepted.");note.className="muted";row.append(note);
     }else if(step.type==="moderation.timeout"){
      const duration=make("input");duration.type="number";duration.min="1";duration.max="1209600";duration.step="1";duration.value=step.config.duration_seconds??300;
      const durationLabel=make("label","Timeout duration (seconds)");durationLabel.append(duration);row.append(durationLabel);
      const reason=make("textarea");reason.maxLength=500;reason.value=step.config.reason||"";const reasonLabel=make("label","Reason (optional)");reasonLabel.append(reason);row.append(reasonLabel);
      readStepConfig=()=>({duration_seconds:Number(duration.value),reason:reason.value});
      const note=make("p","Target is the verified actor ID from the triggering event. No free-form user ID is accepted.");note.className="muted";row.append(note);
     }else if(step.type==="chat.send"||step.type==="chat.reply"){
      const message=make("textarea");message.rows=3;message.maxLength=step.type==="chat.reply"?500:1000;message.value=step.config.message||"";message.setAttribute("aria-label","Chat message template");row.append(make("label","Message (supports ${variable} interpolation)"),message);
      if(step.type==="chat.send"){
       const platform=make("select");[["twitch","Twitch"],["youtube","YouTube"],["kick","Kick"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;platform.append(option)});platform.value=step.config.platform||"twitch";row.append(make("label","Platform"),platform);
       readStepConfig=()=>({message:message.value,platform:platform.value});
      }else{
       row.append(make("p","Replies use the verified message ID from the triggering Twitch chat event."));
       readStepConfig=()=>({message:message.value});
      }
     }else if(step.type==="input.get"){
      const prompt=make("textarea");prompt.rows=2;prompt.maxLength=500;prompt.value=step.config.prompt||"";prompt.setAttribute("aria-label","Operator prompt text");
      const inputType=make("select");[["text","Text"],["number","Number"],["boolean","True / false"],["choice","Choose an option"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;inputType.append(option)});inputType.value=step.config.input_type||"text";
      const variableName=make("input");variableName.maxLength=64;variableName.value=step.config.variable_name||"inputValue";
      const successName=make("input");successName.maxLength=64;successName.value=step.config.success_variable||"inputSuccess";
      const placeholder=make("input");placeholder.maxLength=120;placeholder.value=step.config.placeholder||"";
      const timeout=make("input");timeout.type="number";timeout.min="1";timeout.max="60";timeout.step="1";timeout.value=step.config.timeout_seconds??30;
      const required=make("input");required.type="checkbox";required.checked=step.config.required!==false;
      const choices=make("textarea");choices.rows=4;choices.maxLength=2000;choices.value=Array.isArray(step.config.choices)?step.config.choices.join("
"):"";
      const choicesLabel=make("label","Choice options (one per line; up to 20)");choicesLabel.append(choices);choicesLabel.hidden=inputType.value!=="choice";
      inputType.addEventListener("change",()=>{choicesLabel.hidden=inputType.value!=="choice"});
      row.append(make("label","Prompt shown to the operator"),prompt,make("label","Response type"),inputType,
       make("label","Store response in variable"),variableName,make("label","Store success flag in variable"),successName,
       make("label","Input placeholder (text only)"),placeholder,make("label","Timeout (seconds, 1–60)"),timeout,
       make("label","Require a non-empty response"),required,choicesLabel);
      readStepConfig=()=>{const result={prompt:prompt.value,input_type:inputType.value,variable_name:variableName.value,
       success_variable:successName.value,timeout_seconds:Number(timeout.value),required:required.checked,placeholder:placeholder.value};
       if(inputType.value==="choice")result.choices=choices.value.split("
").map(item=>item.trim()).filter(Boolean);
       return result};
      const note=make("p","The action waits only while an authenticated dashboard operator is actively connected. The response is stored in this invocation's variable scope; timeout, dismissal or operator disconnect sets the success flag to false and continues. The action's shared 60-second deadline still applies.");note.className="muted";row.append(note);
     }else if(step.type==="comment"){
      const text=make("textarea");text.rows=3;text.maxLength=2000;text.value=step.config.text||"";text.setAttribute("aria-label","Editor-only comment annotation");
      const useColor=make("input");useColor.type="checkbox";useColor.checked=typeof step.config.color==="string"&&/^#[0-9a-f]{6}$/i.test(step.config.color);
      const color=make("input");color.type="color";color.value=useColor.checked?step.config.color:"#64748b";color.disabled=!useColor.checked;color.setAttribute("aria-label","Comment annotation color");
      useColor.addEventListener("change",()=>{color.disabled=!useColor.checked});
      const colorLabel=make("label","Use annotation color ");colorLabel.prepend(useColor);
      row.append(make("label","Comment annotation (not executed)"),text,colorLabel,color);
      readStepConfig=()=>({text:text.value,...(useColor.checked?{color:color.value.toLowerCase()}:{})});
     }else if(step.type==="log.write"){
      const message=make("textarea");message.rows=3;message.maxLength=2000;message.value=step.config.message||"";message.setAttribute("aria-label","Log message template");
      const level=make("select");[["verbose","Verbose"],["debug","Debug"],["info","Information"],["warning","Warning"],["error","Error"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;level.append(option)});level.value=step.config.level||"info";
      row.append(make("label","Log message (supports ${variable} interpolation)"),message,make("label","Log level"),level);
      readStepConfig=()=>({message:message.value,level:level.value});
     }else if(step.type==="file.exists"||step.type==="folder.exists"){
      const path=make("input");path.type="text";path.maxLength=512;path.value=step.config.path||"";path.setAttribute("aria-label","Relative path under data/action-files");
      const variableName=make("input");variableName.maxLength=64;variableName.value=step.config.variable_name||(step.type==="file.exists"?"fileExists":"folderExists");variableName.setAttribute("aria-label","Boolean result variable name");
      row.append(make("label","Relative path under data/action-files (no .. or absolute paths)"),path,make("label","Store boolean result in variable"),variableName);
      readStepConfig=()=>({path:path.value,variable_name:variableName.value});
      const note=make("p","Checks only file/folder existence. Files are confined to the application's action-files directory; file contents are not read.");note.className="muted";row.append(note);
     }else if(["file.read_lines","file.read_random_line","file.read_line","file.write"].includes(step.type)){
      const path=make("input");path.type="text";path.maxLength=512;path.value=step.config.path||"";path.setAttribute("aria-label","Relative action file path");
      row.append(make("label","Relative path under data/action-files"),path);
      if(step.type==="file.write"){
       const content=make("textarea");content.rows=4;content.maxLength=1000000;content.value=step.config.content||"";content.setAttribute("aria-label","File content");
       const append=make("input");append.type="checkbox";append.checked=step.config.append===true;
       const interpolate=make("input");interpolate.type="checkbox";interpolate.checked=step.config.interpolate!==false;
       row.append(make("label","UTF-8 content (maximum 1 MB; supports ${variable} interpolation)"),content,make("label","Append instead of replacing"),append,make("label","Interpolate execution variables before writing"),interpolate);
       readStepConfig=()=>({path:path.value,content:content.value,append:append.checked,interpolate:interpolate.checked});
      }else{
       const variableName=make("input");variableName.maxLength=64;variableName.value=step.config.variable_name||(step.type==="file.read_lines"?"fileLines":step.type==="file.read_line"?"line":"fileLine");variableName.setAttribute("aria-label","File result variable");
       row.append(make("label","Store result in variable"),variableName);
       const parse=make("input");parse.type="checkbox";parse.checked=step.config.parse_variables===true;
       const autoType=make("input");autoType.type="checkbox";autoType.checked=step.config.auto_type===true;
       row.append(make("label","Parse %variables% in file contents"),parse,make("label","Attempt line-by-line auto-typing"),autoType);
       if(step.type==="file.read_line"){
        const lineNumber=make("input");lineNumber.type="number";lineNumber.min="1";lineNumber.max="100000";lineNumber.step="1";lineNumber.value=String(step.config.line_number??1);
        const foundVariable=make("input");foundVariable.maxLength=64;foundVariable.value=step.config.file_found_variable||"fileFound";
        row.append(make("label","Line number (1-based)"),lineNumber,make("label","Store file-found flag in"),foundVariable);
        readStepConfig=()=>({path:path.value,variable_name:variableName.value,line_number:Number(lineNumber.value),file_found_variable:foundVariable.value,parse_variables:parse.checked,auto_type:autoType.checked});
       }else if(step.type==="file.read_random_line"){
        const count=make("input");count.type="number";count.min="1";count.max="100";count.step="1";count.value=String(step.config.count??1);
        const indicesVariable=make("input");indicesVariable.maxLength=64;indicesVariable.value=step.config.indices_variable||"fileLineIndices";
        const foundVariable=make("input");foundVariable.maxLength=64;foundVariable.value=step.config.file_found_variable||"fileFound";
        row.append(make("label","Number of distinct random lines (1–100)"),count,make("label","Store original zero-based line indices in"),indicesVariable,make("label","Store file-found flag in"),foundVariable);
        readStepConfig=()=>({path:path.value,variable_name:variableName.value,count:Number(count.value),indices_variable:indicesVariable.value,file_found_variable:foundVariable.value,parse_variables:parse.checked,auto_type:autoType.checked});
       }else if(step.type==="file.read_lines"){
        const foundVariable=make("input");foundVariable.maxLength=64;foundVariable.value=step.config.file_found_variable||"fileFound";
        const countVariable=make("input");countVariable.maxLength=64;countVariable.value=step.config.line_count_variable||"lineCount";
        row.append(make("label","Store file-found flag in"),foundVariable,make("label","Store line count in"),countVariable);
        readStepConfig=()=>({path:path.value,variable_name:variableName.value,file_found_variable:foundVariable.value,line_count_variable:countVariable.value,parse_variables:parse.checked,auto_type:autoType.checked});
       }
      const note=make("p","File access is confined to data/action-files. Reads are limited to 1 MB and 10000 lines; writes are limited to 1 MB.");note.className="muted";row.append(note);
     }else if(step.type==="delay"){
      const milliseconds=make("input");milliseconds.type="number";milliseconds.min="0";milliseconds.max="3600000";milliseconds.step="1";milliseconds.value=String(step.config.milliseconds??0);milliseconds.setAttribute("aria-label","Delay milliseconds");
      const randomDelay=make("input");randomDelay.type="checkbox";randomDelay.checked=step.config.random===true;randomDelay.setAttribute("aria-label","Use random delay");
      const upper=make("input");upper.type="number";upper.min="0";upper.max="3600000";upper.step="1";upper.value=String(step.config.to_milliseconds??step.config.milliseconds??0);upper.setAttribute("aria-label","Random delay upper bound in milliseconds");
      const upperWrap=make("div");upperWrap.append(make("label","Random upper bound (milliseconds)"),upper);upperWrap.hidden=!randomDelay.checked;
      randomDelay.addEventListener("change",()=>{upperWrap.hidden=!randomDelay.checked;if(randomDelay.checked&&Number(upper.value)<Number(milliseconds.value))upper.value=milliseconds.value});
      row.append(make("label","Delay duration / random minimum (milliseconds)"),milliseconds,make("label","Random delay"),randomDelay,upperWrap);
      readStepConfig=()=>{if(!milliseconds.value.trim())throw new Error("Enter a delay duration.");const result={milliseconds:Number(milliseconds.value)};if(randomDelay.checked){if(!upper.value.trim()||Number(upper.value)<Number(milliseconds.value))throw new Error("Random upper bound must be at least the minimum delay.");result.random=true;result.to_milliseconds=Number(upper.value)}return result};
     }else if(step.type==="global.get"){
      const name=make("input");name.maxLength=64;name.value=step.config.name||"value";
      const scope=make("select");[["global","Application global"],["user","User global"]].forEach(([v,t])=>{const o=make("option",t);o.value=v;scope.append(o)});scope.value=step.config.scope||"global";
      const persisted=make("input");persisted.type="checkbox";persisted.checked=step.config.persisted!==false;
      const target=make("input");target.maxLength=64;target.value=step.config.variable_name||"globalValue";
      const found=make("input");found.maxLength=64;found.value=step.config.found_variable||"globalFound";
      const create=make("input");create.type="checkbox";create.checked=step.config.create_if_missing===true;
      const defaultValue=make("textarea");defaultValue.rows=2;defaultValue.value=JSON.stringify(step.config.default_value??null,null,2);
      const defaultLabel=make("label","Default JSON value when creating a missing global");defaultLabel.append(defaultValue);defaultLabel.hidden=!create.checked;
      create.addEventListener("change",()=>{defaultLabel.hidden=!create.checked});
      row.append(make("label","Global name"),name,make("label","Scope"),scope,make("label","Persist across restart"),persisted,
       make("label","Store result in execution variable"),target,make("label","Optional found flag variable (blank disables)"),found,
       make("label","Create if missing"),create,defaultLabel);
      readStepConfig=()=>{const result={name:name.value,scope:scope.value,persisted:persisted.checked,variable_name:target.value,create_if_missing:create.checked};
       if(found.value.trim())result.found_variable=found.value.trim();
       if(create.checked)result.default_value=JSON.parse(defaultValue.value);
       return result};
     }else if(step.type==="global.set"){
      const name=make("input");name.maxLength=64;name.value=step.config.name||"value";
      const scope=make("select");[["global","Application global"],["user","User global"]].forEach(([v,t])=>{const o=make("option",t);o.value=v;scope.append(o)});scope.value=step.config.scope||"global";
      const persisted=make("input");persisted.type="checkbox";persisted.checked=step.config.persisted!==false;
      const mode=make("select");[["set","Set value"],["increment","Increment"],["decrement","Decrement"]].forEach(([v,t])=>{const o=make("option",t);o.value=v;mode.append(o)});mode.value=step.config.mode||"set";
      const value=make("textarea");value.rows=2;value.value=JSON.stringify(step.config.value??"",null,2);
      const valueLabel=make("label","Value or numeric amount (JSON)");valueLabel.append(value);
      row.append(make("label","Global name"),name,make("label","Scope"),scope,make("label","Persist across restart"),persisted,make("label","Update mode"),mode,valueLabel);
      readStepConfig=()=>{const result={name:name.value,scope:scope.value,persisted:persisted.checked,mode:mode.value};
       if(mode.value==="set"||value.value.trim())result.value=JSON.parse(value.value);
       return result};
     }else if(step.type==="global.delete"){
      const name=make("input");name.maxLength=64;name.value=step.config.name||"value";
      const scope=make("select");[["global","Application global"],["user","User global"]].forEach(([v,t])=>{const o=make("option",t);o.value=v;scope.append(o)});scope.value=step.config.scope||"global";
      const persisted=make("input");persisted.type="checkbox";persisted.checked=step.config.persisted!==false;
      const found=make("input");found.maxLength=64;found.value=step.config.found_variable||"globalDeleted";
      row.append(make("label","Global name"),name,make("label","Scope"),scope,
       make("label","Persistent value (survives restart)"),persisted,
       make("label","Optional found-result variable (blank disables)"),found);
      const note=make("p","Deletes exactly one value from the selected scope. The found-result variable is true only when a value existed; successful deletion emits the global-variable-changed event. Persistent deletion is subject to runtime safety controls.");note.className="muted";row.append(note);
      readStepConfig=()=>{const result={name:name.value,scope:scope.value,persisted:persisted.checked};if(found.value.trim())result.found_variable=found.value.trim();return result};
     }else if(step.type==="points.definition.create"){
      const id=make("input");id.maxLength=64;id.value=step.config.definition_id||"points";
      const name=make("input");name.maxLength=128;name.value=step.config.name||"Points";
      const currency=make("input");currency.maxLength=64;currency.value=step.config.currency||"Points";
      const starting=make("input");starting.type="number";starting.min="0";starting.step="1";starting.value=String(step.config.starting_balance??0);
      row.append(make("label","Definition ID"),id,make("label","Display name"),name,
       make("label","Currency label"),currency,make("label","Starting balance for new users"),starting);
      readStepConfig=()=>({definition_id:id.value,name:name.value,currency:currency.value,starting_balance:Number(starting.value)});
     }else if(step.type==="points.definition.get"||step.type==="points.definition.reset"){
      const id=make("input");id.maxLength=64;id.value=step.config.definition_id||"points";
      row.append(make("label","Points definition ID"),id);
      if(step.type==="points.definition.reset"){
       const confirm=make("input");confirm.type="checkbox";confirm.checked=step.config.confirm_reset===true;
       row.append(make("label","I understand this resets every stored balance in this definition to zero"),confirm);
       readStepConfig=()=>({definition_id:id.value,confirm_reset:confirm.checked});
      }else readStepConfig=()=>({definition_id:id.value});
     }else if(step.type==="points.leaderboard"){
      const definition=make("input");definition.maxLength=64;definition.value=step.config.definition_id||"points";
      const count=make("input");count.type="number";count.min="1";count.max="100";count.value=String(step.config.count??10);
      const offset=make("input");offset.type="number";offset.min="0";offset.max="100000";offset.value=String(step.config.offset??0);
      const platform=make("input");platform.maxLength=48;platform.value=step.config.platform||"";
      row.append(make("label","Points definition ID"),definition,make("label","Top users (1-100)"),count,
       make("label","Offset"),offset,make("label","Platform (blank = all)"),platform);
      readStepConfig=()=>({definition_id:definition.value,count:Number(count.value),offset:Number(offset.value),...(platform.value.trim()?{platform:platform.value.trim()}:{})});
     }else if(["points.group_multiplier.get","points.group_multiplier.set","points.group_multiplier.remove"].includes(step.type)){
      const definition=make("input");definition.maxLength=64;definition.value=step.config.definition_id||"points";
      const group=make("input");group.maxLength=128;group.value=step.config.group||"";
      const multiplier=make("input");multiplier.type="text";multiplier.maxLength=128;multiplier.value=String(step.config.multiplier??1);
      const variable=make("input");variable.maxLength=64;variable.value=step.config.variable_name||"groupMultiplier";
      row.append(make("label","Points definition ID"),definition,make("label","Group name or %variable%"),group);
      if(step.type==="points.group_multiplier.set")row.append(make("label","Multiplier (0-1000)"),multiplier);
      if(step.type==="points.group_multiplier.get")row.append(make("label","Output variable"),variable);
      readStepConfig=()=>({definition_id:definition.value,group:group.value,
       ...(step.type==="points.group_multiplier.set"?{multiplier:/^\\d+(?:\\.\\d+)?$/.test(multiplier.value.trim())?Number(multiplier.value):multiplier.value}:{}),
       ...(step.type==="points.group_multiplier.get"?{variable_name:variable.value}:{})});
     }else if(step.type==="points.award_group"){
      const definition=make("input");definition.maxLength=64;definition.value=step.config.definition_id||"points";
      const group=make("select");group.setAttribute("aria-label","Points award membership group");
      const configuredGroupId=typeof step.config.group_id==="string"?step.config.group_id:"";
      const placeholder=make("option","Loading membership groups…");placeholder.value="";group.append(placeholder);
      void api("/api/v1/membership-groups",{feedback:false}).then(inventory=>{
       if(!inventory||!Array.isArray(inventory.groups))throw new Error("Invalid membership group inventory.");
       group.replaceChildren();const empty=make("option","Select a membership group…");empty.value="";group.append(empty);
       inventory.groups.forEach(item=>{if(!item||typeof item.id!=="string"||typeof item.name!=="string")return;const option=make("option",item.name+" ("+item.members.length+")");option.value=item.id;group.append(option)});
       if(configuredGroupId&&!inventory.groups.some(item=>item.id===configuredGroupId)){const missing=make("option","Unavailable group · "+configuredGroupId);missing.value=configuredGroupId;group.append(missing)}
       group.value=configuredGroupId;
      }).catch(()=>{group.replaceChildren();const unavailable=make("option","Could not load groups — refresh editor");unavailable.value="";group.append(unavailable);if(configuredGroupId){const saved=make("option","Saved group · "+configuredGroupId);saved.value=configuredGroupId;group.append(saved);group.value=configuredGroupId}});
      const amount=make("input");amount.type="text";amount.maxLength=128;amount.value=String(step.config.amount??0);
      const variable=make("input");variable.maxLength=64;variable.value=step.config.variable_name||"pointsAwardedUsers";
      row.append(make("label","Points definition ID"),definition,make("label","Application membership group (current provider account only; maximum 1000 members)"),group,
       make("label","Amount (integer or %variable%)"),amount,make("label","Output variable (number of recipients)"),variable);
      readStepConfig=()=>({definition_id:definition.value,group_id:group.value,amount:/^\d+$/.test(amount.value.trim())?Number(amount.value):amount.value,variable_name:variable.value});
     }else if(step.type==="membership.group.clear"){
      const group=make("select");group.setAttribute("aria-label","Membership group to clear");
      const configuredGroupId=typeof step.config.group_id==="string"?step.config.group_id:"";
      const placeholder=make("option","Loading membership groups…");placeholder.value="";group.append(placeholder);
      void api("/api/v1/membership-groups",{feedback:false}).then(inventory=>{
       if(!inventory||!Array.isArray(inventory.groups))throw new Error("Invalid membership group inventory.");
       group.replaceChildren();const empty=make("option","Select a membership group…");empty.value="";group.append(empty);
       inventory.groups.forEach(item=>{if(!item||typeof item.id!=="string"||typeof item.name!=="string"||!Array.isArray(item.members))return;const option=make("option",item.name+" ("+item.members.length+" members)");option.value=item.id;group.append(option)});
       if(configuredGroupId&&!inventory.groups.some(item=>item.id===configuredGroupId)){const missing=make("option","Unavailable group · "+configuredGroupId);missing.value=configuredGroupId;group.append(missing)}
       group.value=configuredGroupId;
      }).catch(()=>{group.replaceChildren();const unavailable=make("option","Could not load groups — refresh editor");unavailable.value="";group.append(unavailable);if(configuredGroupId){const saved=make("option","Saved group · "+configuredGroupId);saved.value=configuredGroupId;group.append(saved);group.value=configuredGroupId}});
      const confirm=make("input");confirm.type="checkbox";confirm.checked=step.config.confirmation==="CLEAR GROUP MEMBERS";
      const warning=make("p","Destructive: removes every member from the selected application-owned group. This does not change Streamer.bot-managed groups.","muted");
      row.append(make("label","Application membership group"),group,warning,
       make("label","I understand this permanently clears all members from this group"),confirm);
      readStepConfig=()=>({group_id:group.value,confirmation:confirm.checked?"CLEAR GROUP MEMBERS":""});
     }else if(step.type==="sub_counter.get"||step.type==="sub_counter.set"){
      const channel=make("input");channel.maxLength=128;channel.value=step.config.channel_id||"";
      const variable=make("input");variable.maxLength=64;variable.value=step.config.variable_name||"subCounter";
      row.append(make("label","Broadcaster/channel ID (blank = explicit action argument)"),channel,
       make("label","Output variable"),variable);
      if(step.type==="sub_counter.set"){
       const count=make("input");count.type="text";count.maxLength=128;count.value=String(step.config.count??0);
       row.append(make("label","New counter count (integer or %variable%)"),count);
       readStepConfig=()=>({channel_id:channel.value.trim()||undefined,variable_name:variable.value.trim()||"subCounter",count:/^\\d+$/.test(count.value.trim())?Number(count.value):count.value.trim()});
      }else{
       readStepConfig=()=>({channel_id:channel.value.trim()||undefined,variable_name:variable.value.trim()||"subCounter"});
      }
     }else if(step.type==="points.user_multiplier.set"){
      const definition=make("input");definition.maxLength=64;definition.value=step.config.definition_id||"";
      const platform=make("input");platform.maxLength=48;platform.value=step.config.platform||"";
      const user=make("input");user.maxLength=256;user.value=step.config.user_id||"";
      const multiplier=make("input");multiplier.type="text";multiplier.maxLength=128;multiplier.value=String(step.config.multiplier??1);
      row.append(make("label","Points definition ID"),definition,make("label","Platform (blank = event platform)"),platform,
       make("label","Immutable user ID (blank = triggering actor)"),user,make("label","Multiplier (0–1000 or %variable%)"),multiplier);
      readStepConfig=()=>{const numeric=Number(multiplier.value.trim());const result={definition_id:definition.value,multiplier:multiplier.value.trim()!==""&&Number.isFinite(numeric)?numeric:multiplier.value};
       if(platform.value.trim())result.platform=platform.value.trim();if(user.value.trim())result.user_id=user.value.trim();return result};
     }else if(["points.get","points.user_multiplier.get","points.check","points.award","points.spend","points.set","points.update","points.reset","points.delete"].includes(step.type)){
      const definition=make("input");definition.maxLength=64;definition.value=step.config.definition_id||"";
      const platform=make("input");platform.maxLength=48;platform.value=step.config.platform||"";
      const user=make("input");user.maxLength=256;user.value=step.config.user_id||"";
      const amount=make("input");amount.type="text";amount.maxLength=128;amount.value=String(step.config.amount??0);
      const variable=make("input");variable.maxLength=64;variable.value=step.config.variable_name||(step.type==="points.user_multiplier.get"?"userMultiplier":"userPoints");
      row.append(make("label","Points definition ID"),definition,make("label","Platform (blank = event platform)"),platform,
       make("label","Immutable user ID (blank = triggering actor)"),user);
      if(!["points.get","points.user_multiplier.get","points.reset","points.delete"].includes(step.type))row.append(make("label",step.type==="points.check"?"Required amount (integer or %variable%)":"Amount (integer or %variable%)"),amount);
      row.append(make("label","Output variable"),variable);
      const breakOnFailure=make("input");breakOnFailure.type="checkbox";breakOnFailure.checked=step.config.break_on_failure!==false;
      if(["points.check","points.spend"].includes(step.type))row.append(make("label",step.type==="points.spend"?"Break action when points cannot be spent":"Break action when points are insufficient"),breakOnFailure);
      readStepConfig=()=>{const result={definition_id:definition.value,variable_name:variable.value};
       if(platform.value.trim())result.platform=platform.value.trim();if(user.value.trim())result.user_id=user.value.trim();
       if(!["points.get","points.user_multiplier.get","points.reset","points.delete"].includes(step.type))result.amount=/^-?\\d+$/.test(amount.value.trim())?Number(amount.value):amount.value;
       if(["points.check","points.spend"].includes(step.type))result.break_on_failure=breakOnFailure.checked;
       return result};
     }else if(step.type==="points.transfer"){
      const definition=make("input");definition.maxLength=64;definition.value=step.config.definition_id||"";
      const sourcePlatform=make("input");sourcePlatform.maxLength=48;sourcePlatform.value=step.config.source_platform||"";
      const source=make("input");source.maxLength=256;source.value=step.config.source_user_id||"";
      const targetPlatform=make("input");targetPlatform.maxLength=48;targetPlatform.value=step.config.target_platform||"";
      const target=make("input");target.maxLength=256;target.value=step.config.target_user_id||"";
      const amount=make("input");amount.type="text";amount.maxLength=128;amount.value=String(step.config.amount??0);
      const variable=make("input");variable.maxLength=64;variable.value=step.config.variable_name||"userPoints";
      row.append(make("label","Points definition ID"),definition,make("label","Source platform"),sourcePlatform,
       make("label","Source immutable user ID"),source,make("label","Target platform"),targetPlatform,
       make("label","Target immutable user ID"),target,make("label","Amount (integer or %variable%)"),amount,
       make("label","Output base variable (Source/Target suffixes)"),variable);
      readStepConfig=()=>({definition_id:definition.value,source_platform:sourcePlatform.value,source_user_id:source.value,
       target_platform:targetPlatform.value,target_user_id:target.value,
       amount:/^-?\\d+$/.test(amount.value.trim())?Number(amount.value):amount.value,variable_name:variable.value});
     }else if(step.type==="quote.add"){
      const quote=make("textarea");quote.rows=3;quote.maxLength=4000;quote.value=step.config.quote||"";
      row.append(make("label","Quote text (supports ${name} variable/argument interpolation)"),quote);
      readStepConfig=()=>({quote:quote.value});
     }else if(step.type==="quote.delete"){
      const id=make("input");id.type="number";id.min="1";id.step="1";id.value=String(step.config.quote_id??1);
      const confirmation=make("input");confirmation.type="checkbox";confirmation.checked=step.config.confirmation==="DELETE QUOTE";
      row.append(make("label","Quote ID to delete"),id,
       make("p","Destructive: permanently deletes the selected quote from the local quote store. This cannot be undone.","muted"),
       make("label","I understand this permanently deletes the selected quote"),confirmation);
      readStepConfig=()=>({quote_id:Number(id.value),confirmation:confirmation.checked?"DELETE QUOTE":""});
     }else if(step.type==="quote.get"){
      const mode=make("select");mode.innerHTML='<option value="random">Random</option><option value="specific">Specific ID</option>';mode.value=step.config.mode||"random";
      const id=make("input");id.type="number";id.min="1";id.step="1";id.value=String(step.config.quote_id??1);
      row.append(make("label","Retrieval mode"),mode,make("label","Quote ID (specific mode)"),id);
      readStepConfig=()=>mode.value==="specific"?({mode:"specific",quote_id:Number(id.value)}):({mode:"random"});
     }else if(step.type==="quote.count"){
      row.append(make("p","Writes the number of currently stored quotes to quoteCount."));
      readStepConfig=()=>({});
     }else if(step.type==="event.custom"){
      const name=make("input");name.maxLength=128;name.value=step.config.event_name||"";
      const useArgs=make("input");useArgs.type="checkbox";useArgs.checked=step.config.use_args===true;
      row.append(make("label","Custom event name"),name,make("label","Replace %variables% in the event name"),useArgs,
       make("p","Dispatches a local custom event to matching Custom Event triggers. Use Args resolves %name% from execution variables first, then action arguments. Custom-event chains are limited to eight dispatch levels."));
      readStepConfig=()=>({event_name:name.value,use_args:useArgs.checked});
     }else if(step.type==="signal.send"){
      const name=make("input");name.maxLength=128;name.value=step.config.name||"";
      const include=make("input");include.type="checkbox";include.checked=step.config.include_arguments===true;
      const argumentsJson=make("textarea");argumentsJson.rows=3;argumentsJson.value=JSON.stringify(step.config.arguments||{},null,2);
      const queue=make("input");queue.type="checkbox";queue.checked=step.config.queue_signal!==false;
      row.append(make("label","Signal name"),name,make("label","Include all action arguments"),include,
       make("label","Additional arguments (JSON object; always included)"),argumentsJson,make("label","Queue signal until a matching wait exists"),queue);
      readStepConfig=()=>({name:name.value,include_arguments:include.checked,arguments:JSON.parse(argumentsJson.value),queue_signal:queue.checked});
     }else if(step.type==="signal.wait"){
      const name=make("input");name.maxLength=128;name.value=step.config.name||"";
      const timeout=make("input");timeout.type="number";timeout.min="1";timeout.max="30000";timeout.step="1";timeout.value=String(step.config.timeout_ms??30000);
      const overwrite=make("input");overwrite.type="checkbox";overwrite.checked=step.config.overwrite_variables!==false;
      row.append(make("label","Signal name"),name,make("label","Timeout (milliseconds; maximum 30000)"),timeout,make("label","Overwrite existing variables with received arguments"),overwrite,
       make("p","Waits FIFO for the matching signal. Received arguments become execution variables. On timeout, only signalTimeout=true is written; on delivery, hasResult=true and signalName are also written."));
      readStepConfig=()=>({name:name.value,timeout_ms:Number(timeout.value),overwrite_variables:overwrite.checked});
     }else if(step.type==="global.clear_non_persisted"||step.type==="global.clear_non_persisted_user"){
      row.append(make("p",step.type==="global.clear_non_persisted"?"Clears temporary application globals only. Persisted and user globals are unaffected.":"Clears temporary user globals only. Persisted user globals and application globals are unaffected."));
      readStepConfig=()=>({});
     }else if(step.type==="variable.set"){
      const variableName=make("input");variableName.maxLength=64;variableName.value=step.config.name||"value";variableName.setAttribute("aria-label","Variable name");
      const variableValue=make("textarea");variableValue.rows=3;variableValue.value=JSON.stringify(step.config.value??"",null,2);variableValue.setAttribute("aria-label","Variable value as JSON");
      row.append(make("label","Variable name"),variableName,make("label","Value (valid JSON: strings, numbers, booleans, arrays, objects or null)"),variableValue);
      readStepConfig=()=>({name:variableName.value,value:JSON.parse(variableValue.value)});
     }else if(step.type==="variable.increment"){
      const variableName=make("input");variableName.maxLength=64;variableName.value=step.config.name||"counter";variableName.setAttribute("aria-label","Variable name");
      const amount=make("input");amount.type="number";amount.step="any";amount.value=String(step.config.amount??1);amount.setAttribute("aria-label","Increment amount");
      row.append(make("label","Variable name"),variableName,make("label","Increment by"),amount);
      readStepConfig=()=>{if(!amount.value.trim())throw new Error("Enter an increment amount.");return {name:variableName.value,amount:Number(amount.value)}};
     }else if(step.type==="random.number"){
      const mode=make("select");mode.setAttribute("aria-label","Random number mode");
      [["between","Between (inclusive integer)"],["float","Next Float (0 to less than 1)"]].forEach(([value,label])=>{const option=make("option",label);option.value=value;mode.append(option)});
      mode.value=step.config.mode||"between";
      const minimum=make("input");minimum.type="number";minimum.step="1";minimum.min="-1000000000";minimum.max="1000000000";minimum.value=String(step.config.minimum??1);minimum.setAttribute("aria-label","Minimum random number");
      const maximum=make("input");maximum.type="number";maximum.step="1";maximum.min="-1000000000";maximum.max="1000000000";maximum.value=String(step.config.maximum??100);maximum.setAttribute("aria-label","Maximum random number");
      const target=make("input");target.maxLength=64;target.value=step.config.variable||(mode.value==="float"?"randomFloat":"random_number");target.setAttribute("aria-label","Random result variable");
      const bounds=make("div");bounds.append(make("label","Minimum (inclusive)"),minimum,make("label","Maximum (inclusive)"),maximum);
      const note=make("p","Between writes randomNumber and random_number; Next Float writes randomFloat and randomPercent (rounded integer percentage). The optional result variable receives the selected value.");
      note.className="muted";
      const updateMode=()=>{bounds.hidden=mode.value!=="between";if(mode.value==="float"&&!step.config.variable)target.value="randomFloat";else if(mode.value==="between"&&!step.config.variable)target.value="random_number"};
      mode.addEventListener("change",updateMode);
      row.append(make("label","Mode"),mode,bounds,make("label","Optional result variable"),target,note);
      updateMode();
      readStepConfig=()=>{const variable=target.value.trim();if(mode.value==="float")return {mode:"float",...(variable?{variable}:{})};if(!minimum.value.trim()||!maximum.value.trim())throw new Error("Enter both random number bounds.");return {mode:"between",minimum:Number(minimum.value),maximum:Number(maximum.value),...(variable?{variable}:{})}};
     }else if(step.type==="queue.set_blocking_state"){
      const queue=make("input");queue.maxLength=64;queue.value=step.config.queue_id||"default";queue.setAttribute("aria-label","Queue ID");
      const statePicker=make("select");[["Enabled","Enable blocking (single action at a time)"],["Disabled","Disable blocking"],["Toggle","Toggle blocking"]].forEach(([v,label])=>{const option=make("option",label);option.value=v;statePicker.append(option)});statePicker.value=step.config.state||"Enabled";
      row.append(make("label","Existing queue ID"),queue,make("label","Blocking state"),statePicker,
       make("p","When enabled, a queue starts no new action while another action in that queue is running. Pending jobs remain queued; running actions are not interrupted."));
      readStepConfig=()=>({queue_id:queue.value.trim(),state:statePicker.value});
     }else if(["queue.pause","queue.resume","queue.clear"].includes(step.type)){
      const queue=make("input");queue.maxLength=64;queue.value=step.config.queue_id||"default";queue.setAttribute("aria-label","Queue ID (or all)");
      row.append(make("label","Queue ID (use all for every queue)"),queue);
      readStepConfig=()=>{const value=queue.value.trim();if(!/^(?:all|[A-Za-z0-9._-]{1,64})$/.test(value))throw new Error("Enter a valid queue ID or all.");return {queue_id:value}};
     }else if(["action.set_trigger_state","action.set_timer_state","action.set_file_tail_state"].includes(step.type)){
      const actionId=make("select");actionId.setAttribute("aria-label","Parent action");
      state.actions.forEach(action=>{const option=make("option",action.name+" ("+action.id+")");option.value=action.id;actionId.append(option)});
      actionId.value=step.config.action_id||"";
      const triggerId=make("select");triggerId.setAttribute("aria-label","Target trigger");
      const populateTriggers=()=>{triggerId.replaceChildren();const action=state.actions.find(item=>item.id===actionId.value);(action?.triggers||[]).filter(trigger=>!fileTailOnly||trigger.type==="file.tail").forEach(trigger=>{const option=make("option",String(trigger.type||"trigger")+" ("+trigger.id+")");option.value=trigger.id;triggerId.append(option)});triggerId.value=step.config.trigger_id||"";};
      actionId.addEventListener("change",()=>{step.config.trigger_id="";populateTriggers()});populateTriggers();
      const statePicker=make("select");[["Enabled","Enable trigger"],["Disabled","Disable trigger"],["Toggle","Toggle trigger"]].forEach(([v,label])=>{const option=make("option",label);option.value=v;statePicker.append(option)});statePicker.value=step.config.state||"Enabled";
      const timerOnly=step.type==="action.set_timer_state";const fileTailOnly=step.type==="action.set_file_tail_state";
      row.append(make("label","Parent action"),actionId,make("label",fileTailOnly?"File tail":timerOnly?"Interval timer":"Trigger"),triggerId,make("label",fileTailOnly?"File-tail state":timerOnly?"Timer state":"Trigger state"),statePicker,
       make("p",fileTailOnly?"Only file.tail triggers can be changed. Disabling stops the watcher; re-enabling begins at the current end of the file.":timerOnly?"Only timer.interval triggers can be changed. Disabling removes the timer from scheduling; re-enabling starts a fresh full interval.":"Selects a trigger by its stable ID. Changes apply to the saved definition and affect future trigger dispatch."));
      readStepConfig=()=>({action_id:actionId.value,trigger_id:triggerId.value,state:statePicker.value});
     }else if(["action.set_subaction_state","action.set_subaction_weight"].includes(step.type)){
      const parent=make("select");parent.setAttribute("aria-label","Parent action");
      state.actions.forEach(action=>{const option=make("option",action.name+" ("+action.id+")");option.value=action.id;parent.append(option)});
      parent.value=step.config.action_id||"";
      const target=make("select");target.setAttribute("aria-label","Target sub-action");
      const populateTargets=()=>{target.replaceChildren();const action=state.actions.find(item=>item.id===parent.value);const visit=(steps,prefix="")=>{(steps||[]).forEach(item=>{const option=make("option",prefix+item.name+" ("+item.id+")");option.value=item.id;target.append(option);visit(item.children,prefix+"↳ ");visit(item.else_children,prefix+"↳ Else ");})};visit(action?.subactions||[]);target.value=step.config.subaction_id||"";};
      parent.addEventListener("change",populateTargets);populateTargets();
      row.append(make("label","Parent action"),parent,make("label","Sub-action"),target);
      if(step.type==="action.set_subaction_state"){
       const statePicker=make("select");["Enabled","Disabled","Toggle"].forEach(value=>{const option=make("option",value);option.value=value;statePicker.append(option)});statePicker.value=step.config.state||"Enabled";
       row.append(make("label","New state"),statePicker);
       readStepConfig=()=>({action_id:parent.value,subaction_id:target.value,state:statePicker.value});
      }else{
       const weight=make("input");weight.type="number";weight.min="1";weight.max="1000000";weight.step="1";weight.value=String(step.config.weight??1);
       row.append(make("label","Random selection weight (1–1000000)"),weight);
       readStepConfig=()=>({action_id:parent.value,subaction_id:target.value,weight:Number(weight.value)});
      }
     }else if(["action.get_state","action.set_state"].includes(step.type)){
      const target=make("select");target.setAttribute("aria-label","Target action");
      state.actions.forEach(action=>{const option=make("option",action.name+" ("+action.id+")");option.value=action.id;target.append(option)});
      target.value=step.config.action_id||"";
      if(step.type==="action.get_state"){
       const variable=make("input");variable.maxLength=64;variable.value=step.config.variable_name||"actionState";
       row.append(make("label","Action"),target,make("label","Store enabled state in"),variable);
       readStepConfig=()=>({action_id:target.value,variable_name:variable.value});
      }else{
       const statePicker=make("select");["Enabled","Disabled","Toggle"].forEach(value=>{const option=make("option",value);option.value=value;statePicker.append(option)});statePicker.value=step.config.state||"Enabled";
       row.append(make("label","Action"),target,make("label","New state"),statePicker);
       readStepConfig=()=>({action_id:target.value,state:statePicker.value});
      }
     }else if(["action.get_group_state","action.set_group_state"].includes(step.type)){
      const group=make("input");group.maxLength=80;group.value=step.config.group||"";
      if(step.type==="action.get_group_state"){
       const stateVar=make("input"),enabledVar=make("input"),disabledVar=make("input");
       stateVar.value=step.config.state_variable||"actionGroupState";enabledVar.value=step.config.enabled_variable||"actionsEnabled";disabledVar.value=step.config.disabled_variable||"actionsDisabled";
       [stateVar,enabledVar,disabledVar].forEach(input=>input.maxLength=64);
       row.append(make("label","Exact action group"),group,make("label","State variable (0 disabled, 1 enabled, 2 mixed)"),stateVar,make("label","Enabled action IDs variable"),enabledVar,make("label","Disabled action IDs variable"),disabledVar);
       readStepConfig=()=>({group:group.value,state_variable:stateVar.value,enabled_variable:enabledVar.value,disabled_variable:disabledVar.value});
      }else{
       const statePicker=make("select");["Enabled","Disabled","Toggle"].forEach(value=>{const option=make("option",value);option.value=value;statePicker.append(option)});statePicker.value=step.config.state||"Enabled";
       row.append(make("label","Exact action group"),group,make("label","New state"),statePicker);
       readStepConfig=()=>({group:group.value,state:statePicker.value});
      }
     }else if(step.type==="action.run"){
      const target=make("select");target.setAttribute("aria-label","Action to run");
      state.actions.forEach(action=>{const option=make("option",action.name+" ("+action.id+")");option.value=action.id;target.append(option)});
      target.value=step.config.action_id||"";
      const args=make("textarea");args.rows=3;args.value=JSON.stringify(step.config.arguments||{},null,2);args.setAttribute("aria-label","Nested action arguments JSON");
      const immediate=make("input");immediate.type="checkbox";immediate.checked=step.config.run_immediately!==false;immediate.setAttribute("aria-label","Run action immediately");
      const modeHelp=make("p","Enabled: run inline and return child variables. Disabled: enqueue independently; the caller does not wait or receive asynchronous variables.");modeHelp.className="muted";
      row.append(make("label","Action to run"),target,make("label","Arguments (JSON object)"),args,make("label","Run Action Immediately"),immediate,modeHelp);
      readStepConfig=()=>{const parsed=JSON.parse(args.value);if(!parsed||Array.isArray(parsed)||typeof parsed!=="object")throw new Error("Arguments must be a JSON object.");return {action_id:target.value,arguments:parsed,run_immediately:immediate.checked}};
     }else{
      const config=make("textarea");config.rows=3;config.value=JSON.stringify(step.config,null,2);config.setAttribute("aria-label","Sub-action configuration JSON");row.append(config);
      readStepConfig=()=>{const parsed=JSON.parse(config.value);if(!parsed||Array.isArray(parsed)||typeof parsed!=="object")throw new Error("Configuration must be a JSON object.");return parsed};
     }
     const apply=make("button","Apply step config","secondary");apply.type="button";apply.addEventListener("click",()=>{try{step.config=readStepConfig();markDirty();status("Sub-action configuration updated in the draft.")}catch(error){status("Invalid sub-action configuration: "+error.message)}});row.append(apply);
    }
    steps.append(row);if((step.type==="group"||step.type==="condition"||step.type==="logic.switch"||step.type==="logic.case"||step.type==="logic.default")&&step.children)renderSteps(step.children,depth+1);if(step.type==="condition"&&Array.isArray(step.else_children)&&step.else_children.length){const branch=make("p","Else branch · runs when condition does not match");branch.className="muted";branch.style.marginLeft=((depth+1)*14)+"px";steps.append(branch);renderSteps(step.else_children,depth+1)}
   });
  };
  renderSteps(a.subactions);if(!a.subactions.length)steps.append(make("p","No sub-actions yet."));
 };
 const select=id=>{clearInsertionTarget();clearEditorSelections();state.selectedId=id;resetDraftHistory();render();status("Editing a local draft. Changes are not persisted until Save action is selected.")};
 const renderTriggerCatalogue=()=>{
  const picker=byId("actions-trigger-type"),category=byId("actions-trigger-category"),search=byId("actions-trigger-search");
  if(!picker||!category||!search)return;
  const previous=picker.value,query=search.value.trim().toLocaleLowerCase(),selectedCategory=category.value;
  const categories=[...new Set(state.triggerCatalogue.map(item=>item.category))].sort((a,b)=>a.localeCompare(b));
  category.replaceChildren(make("option","All categories"));category.firstChild.value="";
  categories.forEach(name=>{const option=make("option",name);option.value=name;category.append(option)});
  category.value=selectedCategory;
  const filtered=state.triggerCatalogue.filter(item=>(!selectedCategory||item.category===selectedCategory)&&(!query||[item.name,item.type,item.category,item.description].join(" ").toLocaleLowerCase().includes(query)));
  picker.replaceChildren();
  filtered.forEach(item=>{const option=make("option",item.name+" · "+item.status.replaceAll("_"," "));option.value=item.type;option.title=item.description;picker.append(option)});
  if(filtered.some(item=>item.type===previous))picker.value=previous;
  else if(filtered.length)picker.selectedIndex=0;
  const selected=state.triggerCatalogue.find(item=>item.type===picker.value);
  picker.title=selected?selected.description:"No trigger types match this search.";
  byId("actions-add-trigger").disabled=!selected||selected.status==="configuration_only";
  if(selected&&selected.status==="configuration_only")picker.title+=" This trigger is not yet emitted by the native runtime.";
 };
 const loadTriggerCatalogue=async()=>{
  try{const data=await api("/api/v1/actions/definitions/triggers/catalogue",{feedback:false});state.triggerCatalogue=Array.isArray(data.triggers)?data.triggers:[];renderTriggerCatalogue();}
  catch(error){status("Trigger catalogue could not be loaded: "+error.message)}
 };
 const load=async()=>{
  try{const data=await api("/api/v1/actions/definitions",{feedback:false});state.revision=data.revision;state.actions=data.actions;state.dirty=false;clearInsertionTarget();clearEditorSelections();state.selectedId=state.actions[0]?.id||null;resetDraftHistory();render();status("Loaded "+state.actions.length+" saved action definition(s). Definitions are inert and cannot execute.");}
  catch(error){state.loaded=false;status("Could not load native actions: "+error.message)}
  await loadSubactionSets();
  await loadTriggerCatalogue();
 };
 const withSubactionSetWrite=async operation=>{
  if(state.setsWriteInFlight){status("A reusable-set change is already in progress.");return false}
  state.setsWriteInFlight=true;state.setsLoadGeneration++;recoveryInspectionGeneration++;
  try{
   try{renderSubactionSets()}catch(error){console.error("Could not render reusable-set write state.",error)}
   return await operation()
  }finally{
   state.setsWriteInFlight=false;state.setsLoadGeneration++;
   try{renderSubactionSets()}catch(error){console.error("Could not render reusable-set completion state.",error)}
  }
 };
 const renderSubactionSets=()=>{
  const picker=byId("actions-subaction-set-picker");if(!picker)return;
  const previous=picker.value,query=byId("actions-subaction-set-search").value.trim().toLocaleLowerCase(),category=byId("actions-subaction-set-category-filter").value;
  const categoryFilter=byId("actions-subaction-set-category-filter"),oldCategory=categoryFilter.value,categories=[...new Set(state.sets.map(item=>item.category||"General"))].sort((a,b)=>a.localeCompare(b));
  categoryFilter.replaceChildren(make("option","All categories"));categoryFilter.firstChild.value="";
  categories.forEach(value=>{const option=make("option",value);option.value=value;categoryFilter.append(option)});categoryFilter.value=categories.includes(oldCategory)?oldCategory:"";
  picker.replaceChildren();const placeholder=make("option","Choose a reusable set…");placeholder.value="";picker.append(placeholder);
  const visible=state.sets.filter(item=>{
   const haystack=[item.name,item.description,item.category,...(item.tags||[])].join(" ").toLocaleLowerCase();
   return (!query||haystack.includes(query))&&(!categoryFilter.value||(item.category||"General")===categoryFilter.value);
  });
  visible.forEach(item=>{const labels=(item.tags||[]).length?" · "+item.tags.join(", "):"";const option=make("option",item.name+" · "+item.subactions.length+" step(s)"+labels);option.value=item.id;picker.append(option)});
  picker.value=visible.some(item=>item.id===previous)?previous:"";
  const canEditSets=hasDashboardSession()&&!state.setsWriteInFlight;byId("actions-insert-subaction-set").disabled=!canEditSets||!selected()||!picker.value;byId("actions-delete-subaction-set").disabled=!canEditSets||!picker.value;byId("actions-subaction-set-recovery-inspect").disabled=state.setsWriteInFlight;byId("actions-subaction-set-recovery-restore").disabled=state.setsWriteInFlight||!reusableSetRecoveryPreview?.recoverable||!hasDashboardSession();["actions-save-subaction-set","actions-save-selected-subaction-set","actions-update-subaction-set","actions-import-subaction-sets-button","actions-subaction-set-picker","actions-edit-set-name","actions-edit-set-description","actions-edit-set-category","actions-edit-set-tags","actions-import-subaction-sets","actions-import-conflict"].forEach(id=>{const node=byId(id);if(node)node.disabled=!canEditSets});
  const current=state.sets.find(item=>item.id===picker.value);
  byId("actions-edit-set-name").value=current?.name||"";byId("actions-edit-set-description").value=current?.description||"";
  byId("actions-edit-set-category").value=current?.category||"General";byId("actions-edit-set-tags").value=(current?.tags||[]).join(", ");
  ["actions-edit-set-name","actions-edit-set-description","actions-edit-set-category","actions-edit-set-tags"].forEach(id=>byId(id).disabled=!current);
  byId("actions-update-subaction-set").disabled=!current;
 };
 const loadSubactionSets=async({duringWrite=false}={})=>{
  if(state.setsWriteInFlight&&!duringWrite)return false;
  const generation=++state.setsLoadGeneration;
  try{
   const data=await api("/api/v1/actions/subaction-sets",{feedback:false});
   if(generation!==state.setsLoadGeneration||(state.setsWriteInFlight&&!duringWrite))return false;
   if(!Number.isInteger(data.revision)||!Array.isArray(data.sets))throw new Error("Invalid reusable-set response.");
   state.setsRevision=data.revision;state.sets=data.sets;renderSubactionSets();return true;
  }catch(error){
   if(generation===state.setsLoadGeneration&&(!state.setsWriteInFlight||duringWrite))status("Reusable sub-action sets unavailable: "+error.message);
   return false;
  }
 };
 const handleReusableSetMutationError=async(error,operation)=>{
  if(error.status===409){
   const refreshed=await loadSubactionSets({duringWrite:true});
   status("Reusable sets changed elsewhere; this "+operation+" was rejected without applying your stale revision. "+(refreshed?"The latest library has been loaded; review it before trying again.":"The latest library could not be loaded; reload the Actions tab before trying again."));
   return;
  }
  if(!error.status||error.status>=500){
   const refreshed=await loadSubactionSets({duringWrite:true});
   status("Could not confirm whether the reusable-set "+operation+" committed. "+(refreshed?"The library has been refreshed; inspect it before deciding whether to retry.":"The library could not be refreshed; reload the Actions tab before retrying.")+" "+error.message);
   return;
  }
  status("Reusable-set "+operation+" was rejected: "+error.message);
 };
 const regenerateSubactionIds=(items,reservedIds=new Set())=>{
  (items||[]).forEach(node=>{
   let nextId="",attempts=0;
   do{
    nextId="step-"+crypto.randomUUID().replaceAll("-","");
    attempts++;
    if(attempts>32)throw new Error("Could not allocate unique IDs for this reusable set. Nothing was inserted.");
   }while(reservedIds.has(nextId.toLowerCase()));
   node.id=nextId;
   reservedIds.add(nextId.toLowerCase());
   if(Array.isArray(node.children))regenerateSubactionIds(node.children,reservedIds);
   if(Array.isArray(node.else_children))regenerateSubactionIds(node.else_children,reservedIds);
  });
 };
 // Emit only the highest selected node on each path. Selecting a parent
 // includes its complete subtree; selected descendants must not be emitted twice.
 const collectSelectedSetSteps=(items,selectedIds=state.selectedSetStepIds)=>{
  const result=[];
  (items||[]).forEach(step=>{
   if(selectedIds.has(step.id)){result.push(JSON.parse(JSON.stringify(step)));return}
   if(["group","condition","logic.switch","logic.case","logic.default"].includes(step.type)){
    const shell=JSON.parse(JSON.stringify(step));
    shell.children=collectSelectedSetSteps(step.children||[],selectedIds);
    if(step.type==="condition")shell.else_children=collectSelectedSetSteps(step.else_children||[],selectedIds);
    if(shell.children.length||(Array.isArray(shell.else_children)&&shell.else_children.length))result.push(shell);
   }
  });
  return result;
 };
 const saveSelectedStepsAsSet=async()=>{
  const action=selected();if(!action)return;
  const actionId=action.id;
  const steps=collectSelectedSetSteps(action.subactions);
  if(!steps.length){status("Select one or more sub-actions to save.");return}
  const name=window.prompt("Name this selected sub-action set:");if(name===null)return;
  if(!name.trim()){status("A reusable set name is required.");return}
  const value={schema_version:1,id:"set-"+crypto.randomUUID().replaceAll("-","").slice(0,20),name:name.trim(),description:"Selected from action: "+action.name,category:"General",tags:[],subactions:steps};
  try{
   const data=await api("/api/v1/actions/subaction-sets/save",{method:"POST",body:JSON.stringify({set:value,expected_revision:state.setsRevision})});
   state.setsRevision=data.revision;state.sets=data.sets;
   if(state.selectedId===actionId){state.selectedSetStepIds.clear();renderDetail()}
   renderSubactionSets();
   byId("actions-subaction-set-picker").value=value.id;renderSubactionSets();
   status("Selected sub-actions saved as a reusable set, preserving nested group structure."+(data.audit_recorded===false?" Audit logging failed after the save committed. Do not retry; the set is already saved.":""));
  }catch(error){await handleReusableSetMutationError(error,"save")}
 };
 const saveSelectedSubactionSet=async()=>{
  const action=selected();if(!action)return;
  if(!action.subactions.length){status("Add at least one sub-action before saving a reusable set.");return}
  const name=window.prompt("Name this reusable sub-action set:");if(name===null)return;
  if(!name.trim()){status("A reusable set name is required.");return}
  const value={schema_version:1,id:"set-"+crypto.randomUUID().replaceAll("-","").slice(0,20),name:name.trim(),description:"Saved from action: "+action.name,category:"General",tags:[],subactions:JSON.parse(JSON.stringify(action.subactions))};
  try{
   const data=await api("/api/v1/actions/subaction-sets/save",{method:"POST",body:JSON.stringify({set:value,expected_revision:state.setsRevision})});
   state.setsRevision=data.revision;state.sets=data.sets;renderSubactionSets();
   byId("actions-subaction-set-picker").value=value.id;renderSubactionSets();
   status("Reusable set saved. It is a template and is not executed until inserted into an action and explicitly saved."+(data.audit_recorded===false?" Audit logging failed after the save committed. Do not retry; the set is already saved.":""));
  }catch(error){await handleReusableSetMutationError(error,"save")}
 };
 const exportSubactionSets=async()=>{
  try{
   const bundle=await api("/api/v1/actions/subaction-sets/export",{feedback:false});
   const blob=new Blob([JSON.stringify(bundle,null,2)],{type:"application/json"});
   const url=URL.createObjectURL(blob),link=make("a");link.href=url;link.download="native-subaction-sets.json";link.click();
   window.setTimeout(()=>URL.revokeObjectURL(url),1000);
   status("Reusable sub-action templates exported from one validated library snapshot. The package contains definitions only, not executable runtime state.");
  }catch(error){status("Export failed: "+error.message)}
 };
 let reusableSetRecoveryPreview=null,recoveryInspectionGeneration=0;
 const inspectReusableSetRecovery=async()=>{
  const generation=++recoveryInspectionGeneration;
  reusableSetRecoveryPreview=null;
  byId("actions-subaction-set-recovery-restore").disabled=true;
  byId("actions-subaction-set-recovery-report").textContent="Inspecting storage…";
  try{
   const preview=await api("/api/v1/actions/subaction-sets/recovery/preview",{feedback:false});
   if(generation!==recoveryInspectionGeneration||state.setsWriteInFlight)return;
   reusableSetRecoveryPreview=preview;
   byId("actions-subaction-set-recovery-report").textContent=JSON.stringify({preview},null,2);
   byId("actions-subaction-set-recovery-restore").disabled=!preview.recoverable||!hasDashboardSession();
   status(preview.recoverable?"A validated last-good library is available. Review the report before restoring.":"No safe last-good recovery is currently available.");
  }catch(error){
   if(generation!==recoveryInspectionGeneration||state.setsWriteInFlight)return;
   byId("actions-subaction-set-recovery-report").textContent="Storage inspection failed: "+error.message;
   status("Reusable-set recovery inspection failed.");
  }
 };
 const restoreReusableSetRecovery=async()=>{
  const preview=reusableSetRecoveryPreview;
  if(!preview?.recoverable||!preview.active_fingerprint){status("Inspect storage again before recovery.");return}
  if(byId("actions-subaction-set-recovery-confirmation").value!=="RESTORE_LAST_GOOD_REUSABLE_SETS"){status("Enter the exact recovery confirmation phrase.");return}
  if(!window.confirm("Restore the last-known-good reusable-set library? The current damaged file will first be preserved as forensic evidence. This does not modify existing action definitions."))return;
  byId("actions-subaction-set-recovery-restore").disabled=true;
  try{
   const result=await api("/api/v1/actions/subaction-sets/recovery/restore",{method:"POST",body:JSON.stringify({expected_fingerprint:preview.active_fingerprint,confirmation:byId("actions-subaction-set-recovery-confirmation").value})});
   byId("actions-subaction-set-recovery-confirmation").value="";reusableSetRecoveryPreview=null;
   const refreshed=await loadSubactionSets({duringWrite:true});
   if(!refreshed)status("Library restore committed, but the refreshed template list could not be loaded. Reload the Actions tab before editing.");
   else status("Reusable-set library restored. Preserved evidence file: "+(result.evidence_file||"none (active file was missing)")+".");
  }catch(error){reusableSetRecoveryPreview=null;status(error.status===409?"Storage changed since preview. Inspect it again before recovery.":"Recovery failed safely: "+error.message)}
 };
 const importSubactionSets=async()=>{
  const input=byId("actions-import-subaction-sets"),file=input.files?.[0];if(!file){status("Choose a JSON template package first.");return}
  if(file.size>50*1024*1024+128*1024){status("Import package exceeds the reusable-template package limit.");return}
  let bundle;try{bundle=JSON.parse(await file.text())}catch(_){status("Import file is not valid JSON.");return}
  const conflict=byId("actions-import-conflict").value;
  const existingById=new Map(state.sets.map(item=>[String(item.id).toLowerCase(),item]));
  const conflicts=Array.isArray(bundle?.sets)?bundle.sets.filter(item=>item&&typeof item.id==="string"&&existingById.has(item.id.toLowerCase())).map(item=>existingById.get(item.id.toLowerCase())):[];
  const conflictSummary=conflict==="replace"&&conflicts.length
   ?" This will replace "+conflicts.length+" existing template(s): "+conflicts.slice(0,8).map(item=>item.name).join(", ")+(conflicts.length>8?" and "+(conflicts.length-8)+" more.":".")+" Existing library IDs will be preserved."
   :conflicts.length?" "+conflicts.length+" conflicting template(s) will be skipped; existing content will remain unchanged.":" No existing template IDs conflict with this package.";
  if(!window.confirm("Import reusable templates using the '"+conflict+"' conflict policy?"+conflictSummary+" This changes the template library only; existing actions are not modified."))return;
  try{
   const result=await api("/api/v1/actions/subaction-sets/import",{method:"POST",body:JSON.stringify({bundle,expected_revision:state.setsRevision,conflict})});
   state.setsRevision=result.revision;state.sets=result.sets;input.value="";renderSubactionSets();
   status("Import complete: "+result.imported+" added, "+result.replaced+" replaced, "+result.skipped+" skipped. Existing actions remain unchanged."+(result.audit_recorded===false?" Audit logging failed after the import committed. Do not retry; refresh the library.":""));
  }catch(error){await handleReusableSetMutationError(error,"import")}
 };
 const updateSelectedSubactionSet=async()=>{
  const item=state.sets.find(entry=>entry.id===byId("actions-subaction-set-picker").value);
  if(!item){status("Choose a reusable set to edit.");return}
  const action=selected(),actionId=selected()?.id||null;
  const selectedSteps=action?collectSelectedSetSteps(action.subactions):[];
  const subactions=selectedSteps.length?selectedSteps:(action?JSON.parse(JSON.stringify(action.subactions)):JSON.parse(JSON.stringify(item.subactions)));
  const name=byId("actions-edit-set-name").value.trim(),description=byId("actions-edit-set-description").value.trim(),category=byId("actions-edit-set-category").value.trim()||"General",tags=byId("actions-edit-set-tags").value.split(",").map(tag=>tag.trim()).filter(Boolean);
  if(!name){status("A reusable set name is required.");return}
  if(!subactions.length){status("A reusable set must contain at least one sub-action.");return}
  const value={schema_version:1,id:item.id,name,description,category,tags,subactions};
  try{
   const data=await api("/api/v1/actions/subaction-sets/save",{method:"POST",body:JSON.stringify({set:value,expected_revision:state.setsRevision})});
   state.setsRevision=data.revision;state.sets=data.sets;
   if(actionId&&state.selectedId===actionId)state.selectedSetStepIds.clear();
   renderSubactionSets();
   byId("actions-subaction-set-picker").value=item.id;renderSubactionSets();
   status((selectedSteps.length?"Reusable set updated from the selected edited steps.":"Reusable set updated from the current action workflow. Existing action definitions are unchanged.")+(data.audit_recorded===false?" Audit logging failed after the update committed. Do not retry; the updated set is already saved.":""));
  }catch(error){await handleReusableSetMutationError(error,"update")}
 };
 const insertSelectedSubactionSet=()=>{
  const action=selected(),item=state.sets.find(entry=>entry.id===byId("actions-subaction-set-picker").value);
  if(!action||!item)return;
  const destination=consumeInsertionTarget(action);if(!destination)return;
  const copies=JSON.parse(JSON.stringify(item.subactions));
  try{
   regenerateSubactionIds(copies,new Set(collectIds(action.subactions,"subaction",[]).map(id=>String(id).toLowerCase())));
  }catch(error){status(error.message);return}
  destination.push(...copies);markDirty();renderDetail();
  status("Inserted "+copies.length+" sub-action(s) from "+item.name+" with collision-checked IDs at the selected branch. Save the action to persist the insertion.");
 };
 const deleteSelectedSubactionSet=async()=>{
  const item=state.sets.find(entry=>entry.id===byId("actions-subaction-set-picker").value);
  if(!item||!window.confirm("Delete reusable set '"+item.name+"'? Existing actions that already contain copied steps are unaffected."))return;
  try{
   const data=await api("/api/v1/actions/subaction-sets/delete",{method:"POST",body:JSON.stringify({set_id:item.id,expected_revision:state.setsRevision})});
   state.setsRevision=data.revision;state.sets=data.sets;renderSubactionSets();status("Reusable set deleted. Existing action definitions are unchanged."+(data.audit_recorded===false?" Audit logging failed after deletion committed. Do not retry; the set is already deleted.":""));
  }catch(error){await handleReusableSetMutationError(error,"delete")}
 };
 const newAction=()=>{
  if(state.dirty&&!window.confirm("Discard the unsaved action draft?"))return;
  clearInsertionTarget();clearEditorSelections();
  const id="action-"+crypto.randomUUID().replaceAll("-","").slice(0,20);
  state.actions.push({schema_version:1,id,name:"New action",group:"Default",description:"",enabled:false,options:{enabled:false,concurrent:false,always_run:false,exclude_from_history:false,offline_safe:false,random_weight:1,queue:"default"},triggers:[],subactions:[]});
  state.selectedId=id;state.dirty=true;resetDraftHistory();render();status("New unsaved action draft. It remains disabled and cannot execute.");
 };
 const save=async()=>{
  if(state.saveAllInFlight){status("Single-action saving is paused until Save All finishes.");return}
  const a=selected();if(!a)return;
  a.name=byId("actions-name").value.trim();a.group=byId("actions-group").value.trim()||"Default";a.enabled=byId("actions-enabled").checked;
  a.options={enabled:a.enabled,concurrent:byId("actions-concurrent").checked,always_run:byId("actions-always-run").checked,exclude_from_history:byId("actions-exclude-history").checked,offline_safe:byId("actions-offline-safe").checked,random_weight:Number(byId("actions-weight").value),queue:byId("actions-queue").value.trim()||"default"};
  try{const data=await api("/api/v1/actions/definitions/save",{method:"POST",body:JSON.stringify({action:a,expected_revision:state.revision})});state.revision=data.revision;state.actions=data.actions;state.dirty=false;resetDraftHistory();render();status("Action saved. Definitions are stored only; no action was queued or executed.");}
  catch(error){status(error.status===409?"Another edit changed the action store. Reload before continuing.":"Save failed: "+error.message)}
 };
 let pendingActionGroupImport=null;
 const applyActionGroupImport=async()=>{if(state.saveAllInFlight){status("Group import is paused until Save All finishes.");return}const pending=pendingActionGroupImport;if(!pending)return;if(state.dirty){status("Unsaved editor changes block this import.");return}byId("actions-import-preview-apply").disabled=true;try{const backup=await api("/api/v1/actions/definitions/backup");if(backup.format!=="native-action-store-backup"||backup.schema_version!==1||backup.revision!==pending.preview.revision||!backup.integrity||backup.integrity.algorithm!=="sha256"){throw new Error("Could not create a matching pre-import recovery backup. No changes were applied.")}const backupBlob=new Blob([JSON.stringify(backup)],{type:"application/json"}),backupUrl=URL.createObjectURL(backupBlob),backupLink=document.createElement("a");backupLink.href=backupUrl;backupLink.download="native-action-store-backup-before-import-r"+backup.revision+".json";document.body.append(backupLink);backupLink.click();backupLink.remove();setTimeout(()=>URL.revokeObjectURL(backupUrl),1500);status("Recovery backup downloaded. Applying the reviewed import…");const result=await api("/api/v1/actions/definitions/group/import",{method:"POST",body:JSON.stringify({bundle:pending.bundle,expected_revision:pending.preview.revision,conflict:pending.conflict,target_group:pending.target_group})});state.revision=result.revision;state.actions=result.actions;state.selectedId=state.actions[0]?.id||null;state.dirty=false;resetDraftHistory();render();byId("actions-group-filter").value=pending.target_group;render();pendingActionGroupImport=null;byId("actions-import-preview").hidden=true;status("Group import complete: "+result.imported+" added, "+result.replaced+" replaced, "+result.skipped+" skipped.")}catch(error){status(error.status===409?"Action definitions changed after preview. Cancel and preview the package again.":"Group import failed: "+error.message)}finally{byId("actions-import-preview-apply").disabled=false}};
 const exportCurrentActionGroup=async()=>{const group=byId("actions-group-filter").value;if(!group){status("Select a specific group before exporting.");return}try{const bundle=await api("/api/v1/actions/definitions/group/export?group="+encodeURIComponent(group));const blob=new Blob([JSON.stringify(bundle,null,2)],{type:"application/json"}),url=URL.createObjectURL(blob),link=document.createElement("a");link.href=url;link.download="native-action-group-"+group.replace(/[^A-Za-z0-9_-]+/g,"-").slice(0,48)+".json";document.body.append(link);link.click();link.remove();URL.revokeObjectURL(url);status("Exported "+bundle.actions.length+" action(s) from "+group+".")}catch(error){status("Group export failed: "+error.message)}};
 const importActionGroupFile=async file=>{pendingActionGroupImport=null;byId("actions-import-preview").hidden=true;if(!file)return;if(state.dirty){status("Save or discard the current action drafts before importing a group.");return}if(file.size>2*1024*1024){status("Action group package exceeds the 2 MiB limit.");return}let bundle;try{bundle=JSON.parse(await file.text())}catch(_){status("The selected file is not valid JSON.");return}if(!bundle||bundle.format!=="native-action-group"||bundle.schema_version!==1||!Array.isArray(bundle.actions)||!bundle.actions.length){status("The file is not a supported native action group package.");return}const target=window.prompt("Import "+bundle.actions.length+" action(s) from "+String(bundle.group||"unknown group")+" into which group?",String(bundle.group||"Imported"));if(target===null)return;const group=target.trim();if(!group||group.length>80){status("Target group must contain 1–80 characters.");return}const conflict=byId("actions-import-group-conflict").value;try{const preview=await api("/api/v1/actions/definitions/group/preview",{method:"POST",body:JSON.stringify({bundle,conflict,target_group:group})});if(!preview.valid){status("Import preview rejected the package.");return}const panel=byId("actions-import-preview"),summary=byId("actions-import-preview-summary"),list=byId("actions-import-preview-actions");summary.textContent="Source: "+preview.source_group+" · Destination: "+preview.target_group+" · "+preview.action_count+" actions · "+preview.imported+" new · "+preview.replaced+" replacements · "+preview.skipped+" skipped · conflict policy: "+preview.conflict;summary.textContent+=" · "+(preview.integrity_verified?"SHA-256 checksum verified":"Legacy package: no checksum; review source carefully")+" (checksum detects corruption, not publisher identity)";list.replaceChildren();preview.actions.forEach(item=>{const row=document.createElement("li");row.textContent=item.name+" ["+item.id+"] — "+item.outcome+" · "+item.trigger_count+" triggers · "+item.subaction_count+" top-level sub-actions"+(item.enabled?" · enabled":" · disabled");list.append(row)});panel.hidden=false;pendingActionGroupImport={bundle,preview,conflict,target_group:group};status("Review the action-by-action preview, then choose Apply import. Nothing has been changed yet.")}catch(error){pendingActionGroupImport=null;byId("actions-import-preview").hidden=true;status(error.status===409?"Action definitions changed after preview. Preview the package again before importing.":"Group import preview/import failed: "+error.message)}};

 let pendingActionStoreRestore=null;
 const restoreActionStoreBackup=async file=>{pendingActionStoreRestore=null;byId("actions-restore-preview").hidden=true;if(!file)return;if(state.dirty){status("Save or discard current editor drafts before restoring a backup.");return}if(file.size>40*1024*1024){status("Recovery backup exceeds the 40 MiB limit.");return}let bundle;try{bundle=JSON.parse(await file.text())}catch(_){status("The selected recovery file is not valid JSON.");return}if(!bundle||bundle.format!=="native-action-store-backup"||bundle.schema_version!==1||!Array.isArray(bundle.actions)||!bundle.integrity){status("The selected file is not a supported full action-store backup.");return}try{const preview=await api("/api/v1/actions/definitions/restore/preview",{method:"POST",body:JSON.stringify({bundle,expected_revision:state.revision})});pendingActionStoreRestore={bundle,preview};byId("actions-restore-preview-summary").textContent="Verified SHA-256 checksum · backup revision "+preview.backup_revision+" · "+preview.action_count+" actions · "+preview.enabled_count+" enabled · "+preview.disabled_count+" disabled · current store revision "+preview.current_revision;const list=byId("actions-restore-preview-groups");list.replaceChildren();for(const group of preview.groups){const li=document.createElement("li");li.textContent=group.name+" — "+group.count+" action(s)";list.append(li)}byId("actions-restore-preview-warning").textContent=preview.warning;byId("actions-restore-preview").hidden=false;status("Backup validated. Review the complete replacement before confirming.");}catch(error){status(error.status===409?"Action definitions changed elsewhere. Reload before previewing this backup.":"Backup preview rejected: "+error.message)}};
 const applyActionStoreRestore=async()=>{if(state.saveAllInFlight){status("Backup restoration is paused until Save All finishes.");return}const pending=pendingActionStoreRestore;if(!pending)return;if(state.dirty){status("Unsaved editor changes block restoration.");return}if(!window.confirm("Restore "+pending.preview.action_count+" action definitions from backup revision "+pending.preview.backup_revision+"? This replaces the entire saved action collection. No action will execute."))return;byId("actions-restore-preview-apply").disabled=true;try{const result=await api("/api/v1/actions/definitions/restore",{method:"POST",body:JSON.stringify({bundle:pending.bundle,expected_revision:pending.preview.current_revision})});state.revision=result.revision;state.actions=result.actions;state.selectedId=state.actions[0]?.id||null;state.dirty=false;resetDraftHistory();render();pendingActionStoreRestore=null;byId("actions-restore-preview").hidden=true;status("Recovery complete: restored "+result.actions.length+" action definitions. Store revision "+result.revision+".")}catch(error){status(error.status===409?"Action definitions changed since preview. Reload and preview the backup again.":"Recovery rejected. Existing definitions were not changed: "+error.message)}finally{byId("actions-restore-preview-apply").disabled=false}};

 const saveAllDrafts=async()=>{
  if(state.saveAllInFlight){status("Save All is already in progress.");return}
  if(!state.dirty)return;
  const drafts=JSON.parse(JSON.stringify(state.actions));
  const baselineById=new Map(drafts.map(action=>[action.id,JSON.stringify(action)]));
  const selectedAtStart=state.selectedId,savedIds=new Set();
  let serverActions=state.actions.map(action=>JSON.parse(JSON.stringify(action))),saved=0;
  const reconcile=(server,local)=>{
   const localById=new Map(local.map(action=>[action.id,action]));
   const merged=server.map(stored=>{
    const current=localById.get(stored.id),baseline=baselineById.get(stored.id);
    return current&&baseline!==undefined&&JSON.stringify(current)!==baseline?current:stored;
   });
   const mergedIds=new Set(merged.map(action=>action.id));
   local.forEach(action=>{if(!mergedIds.has(action.id)&&!baselineById.has(action.id))merged.push(action)});
   return merged;
  };
  state.saveAllInFlight=true;
  byId("actions-delete").disabled=true;byId("actions-duplicate").disabled=true;
  byId("actions-save-all").disabled=true;
  try{
   for(const draft of drafts){
    const response=await api("/api/v1/actions/definitions/save",{method:"POST",body:JSON.stringify({action:draft,expected_revision:state.revision})});
    state.revision=response.revision;serverActions=response.actions;saved++;savedIds.add(draft.id);
   }
   const localActions=state.actions;
   state.actions=reconcile(serverActions,localActions);
   const selected=state.actions.find(action=>action.id===state.selectedId);
   const selectedUnchanged=selected&&baselineById.get(selected.id)===JSON.stringify(selected);
   const localDiffersFromStore=JSON.stringify(state.actions)!==JSON.stringify(serverActions);
   state.dirty=localDiffersFromStore;
   if(savedIds.has(state.selectedId)&&selectedUnchanged)resetDraftHistory();
   else if(state.selectedId!==selectedAtStart)updateUndoRedo();
   render();
   status(state.dirty?"Saved "+saved+" definition(s). Changes made during Save All remain as unsaved drafts.":"Saved "+saved+" action definition(s). No action was queued or executed.");
  }catch(error){
   const localActions=state.actions;
   state.actions=reconcile(serverActions,localActions);
   const selected=state.actions.find(action=>action.id===state.selectedId);
   const selectedUnchanged=selected&&baselineById.get(selected.id)===JSON.stringify(selected);
   state.dirty=true;
   if(savedIds.has(state.selectedId)&&selectedUnchanged)resetDraftHistory();
   else updateUndoRedo();
   render();
   status("Saved "+saved+" definition(s) before the next save failed: "+error.message+" Concurrent edits and remaining unsaved drafts were preserved.");
  }finally{state.saveAllInFlight=false;byId("actions-save-all").disabled=false;setEnabled(hasDashboardSession())}
 };
 const remove=async()=>{
  if(state.saveAllInFlight){status("Deletion is paused until Save All finishes.");return}
  const a=selected();if(!a||!window.confirm("Delete the saved action definition '"+a.name+"'? This does not execute or affect any external workflow."))return;
  try{const data=await api("/api/v1/actions/definitions/delete",{method:"POST",body:JSON.stringify({action_id:a.id,expected_revision:state.revision})});state.revision=data.revision;state.actions=data.actions;state.selectedId=state.actions[0]?.id||null;state.dirty=false;clearInsertionTarget();clearEditorSelections();resetDraftHistory();render();status("Action definition deleted.");}
  catch(error){status(error.status===409?"Another edit changed the action store. Reload before deleting.":"Delete failed: "+error.message)}
 };
 byId("actions-save-subaction-set").addEventListener("click",()=>void withSubactionSetWrite(saveSelectedSubactionSet));
 byId("actions-save-selected-subaction-set").addEventListener("click",()=>void withSubactionSetWrite(saveSelectedStepsAsSet));
 byId("actions-insert-subaction-set").addEventListener("click",insertSelectedSubactionSet);
 byId("actions-delete-subaction-set").addEventListener("click",()=>void withSubactionSetWrite(deleteSelectedSubactionSet));
 byId("actions-update-subaction-set").addEventListener("click",()=>void withSubactionSetWrite(updateSelectedSubactionSet));
 byId("actions-export-subaction-sets").addEventListener("click",()=>void exportSubactionSets());
 byId("actions-import-subaction-sets-button").addEventListener("click",()=>void withSubactionSetWrite(importSubactionSets));
 byId("actions-subaction-set-recovery-inspect").addEventListener("click",()=>void inspectReusableSetRecovery());
 byId("actions-subaction-set-recovery-restore").addEventListener("click",()=>void withSubactionSetWrite(restoreReusableSetRecovery).then(acquired=>{if(acquired!==false)inspectReusableSetRecovery()}));
 byId("actions-subaction-set-picker").addEventListener("change",renderSubactionSets);
 byId("actions-subaction-set-search").addEventListener("input",renderSubactionSets);
 byId("actions-subaction-set-category-filter").addEventListener("change",renderSubactionSets);
 const duplicate=async()=>{
   if(state.saveAllInFlight){status("Duplication is paused until Save All finishes.");return}
   const action=selected();if(!action||state.dirty)return;
   if(!window.confirm("Create a disabled copy of \""+action.name+"\"? The copy retains its triggers and steps but cannot run until deliberately enabled."))return;
   const newId="action-"+crypto.randomUUID().replaceAll("-","");
   byId("actions-duplicate").disabled=true;
   try{const result=await api("/api/v1/actions/definitions/duplicate",{method:"POST",body:JSON.stringify({action_id:action.id,new_id:newId,expected_revision:state.revision})});state.revision=result.revision;state.actions=result.actions;state.selectedId=result.action_id;clearInsertionTarget();clearEditorSelections();state.dirty=false;resetDraftHistory();render();status("Created a disabled copy. Review its triggers and steps, then enable it deliberately.");}
   catch(error){status(error.status===409?"Action definitions changed elsewhere. Reload before duplicating.":"Action duplication failed: "+error.message)}
   finally{byId("actions-duplicate").disabled=!selected()||state.dirty}
  };
  byId("actions-new").addEventListener("click",newAction);byId("actions-save").addEventListener("click",save);byId("actions-delete").addEventListener("click",remove);byId("actions-duplicate").addEventListener("click",()=>void duplicate());
 byId("actions-undo").addEventListener("click",undoDraft);byId("actions-redo").addEventListener("click",redoDraft);
 bindBulkControls("trigger");bindBulkControls("subaction");
 byId("actions-paste-trigger").addEventListener("click",()=>{const a=selected();if(a&&state.clipboard?.kind==="trigger")pasteEditorItem("trigger",a.triggers,a.triggers.length)});
 byId("actions-paste-subaction").addEventListener("click",()=>{const a=selected();if(!a||state.clipboard?.kind!=="subaction")return;const destination=consumeInsertionTarget(a);if(destination)pasteEditorItem("subaction",destination,destination.length)});
 byId("actions-run").addEventListener("click",async()=>{
  const a=selected();if(!a||state.dirty)return;
  if(!window.confirm("Queue the saved action '"+a.name+"' for execution? Runtime safety checks must pass and the action may perform its configured operations."))return;
  byId("actions-run").disabled=true;
  try{
   const result=await api("/api/v1/actions/native/execute",{method:"POST",body:JSON.stringify({action_id:a.id})});
   status("Action queued. Job ID: "+result.job_id+". Follow its progress in Queues or Pending.");
  }catch(error){status("Action was not queued: "+error.message)}
  finally{byId("actions-run").disabled=state.dirty||!selected()}
 });
 byId("actions-search").addEventListener("input",render);
 byId("actions-group-filter").addEventListener("change",render);
 byId("actions-select-visible").addEventListener("click",()=>{const q=(byId("actions-search").value||"").trim().toLowerCase(),g=byId("actions-group-filter").value;state.actions.filter(a=>(a.name+" "+a.group+" "+a.id).toLowerCase().includes(q)&&(!g||a.group===g)).forEach(a=>state.selectedActionIds.add(a.id));render()});
 byId("actions-clear-selection").addEventListener("click",()=>{state.selectedActionIds.clear();render()});
 byId("actions-enable-selected").addEventListener("click",()=>operateSelectedActions("enable"));
 byId("actions-disable-selected").addEventListener("click",()=>operateSelectedActions("disable"));
 byId("actions-move-selected-group").addEventListener("click",()=>operateSelectedActions("move"));
 byId("actions-rename-group").addEventListener("click",renameCurrentActionGroup);
 byId("actions-duplicate-group").addEventListener("click",duplicateCurrentActionGroup);
 byId("actions-delete-group").addEventListener("click",deleteCurrentActionGroup);
 byId("actions-save-all").addEventListener("click",()=>void saveAllDrafts());
 byId("actions-export-group").addEventListener("click",()=>void exportCurrentActionGroup());
 byId("actions-import-group").addEventListener("click",()=>byId("actions-import-group-file").click());
 byId("actions-import-group-file").addEventListener("change",event=>{const file=event.target.files?.[0];void importActionGroupFile(file);event.target.value="";});
 byId("actions-restore-backup").addEventListener("click",()=>byId("actions-restore-backup-file").click());
 byId("actions-restore-backup-file").addEventListener("change",event=>{const file=event.target.files?.[0];void restoreActionStoreBackup(file);event.target.value="";});
 byId("actions-restore-preview-apply").addEventListener("click",()=>void applyActionStoreRestore());
 byId("actions-restore-preview-cancel").addEventListener("click",()=>{pendingActionStoreRestore=null;byId("actions-restore-preview").hidden=true;status("Backup restore cancelled; no definitions changed.")});
 byId("actions-import-preview-apply").addEventListener("click",()=>void applyActionGroupImport());
 byId("actions-import-preview-cancel").addEventListener("click",()=>{pendingActionGroupImport=null;byId("actions-import-preview").hidden=true;status("Group import cancelled; no definitions changed.")});
 const syncDraftField=event=>{
  const a=selected();if(!a)return;const id=event.currentTarget.id;const value=event.currentTarget.type==="checkbox"?event.currentTarget.checked:event.currentTarget.value;
  if(id==="actions-name")a.name=value;
  else if(id==="actions-group")a.group=value;
  else if(id==="actions-queue")a.options.queue=value;
  else if(id==="actions-enabled"){a.enabled=value;a.options.enabled=value}
  else if(id==="actions-concurrent")a.options.concurrent=value;
  else if(id==="actions-always-run")a.options.always_run=value;
  else if(id==="actions-exclude-history")a.options.exclude_from_history=value;
  else if(id==="actions-offline-safe")a.options.offline_safe=value;
  else if(id==="actions-weight")a.options.random_weight=Number(value);
  markDirty();
 };
 ["actions-name","actions-group","actions-queue","actions-enabled","actions-concurrent","actions-always-run","actions-exclude-history","actions-offline-safe","actions-weight"].forEach(id=>byId(id).addEventListener("input",syncDraftField));
 byId("actions-trigger-search").addEventListener("input",renderTriggerCatalogue);
 byId("actions-trigger-category").addEventListener("change",renderTriggerCatalogue);
 byId("actions-trigger-type").addEventListener("change",renderTriggerCatalogue);
 byId("actions-add-trigger").addEventListener("click",()=>{const a=selected();if(!a)return;a.triggers.push({id:"trigger-"+crypto.randomUUID().replaceAll("-","").slice(0,16),type:byId("actions-trigger-type").value,enabled:true,config:{}});markDirty();renderDetail()});
 const subactionHelp={
  "twitch.user.profile":{purpose:"Looks up one Twitch account using the public Helix Get Users endpoint.",settings:"Enter a Twitch login in Step value. The profile object and ID, login, display name, broadcaster type, description, profile/offline image URLs and creation timestamp are written under the twitchUser variable prefix.",requirements:"Requires Native Twitch viewer lookup to be enabled and valid application credentials. This is a read-only network lookup; it is not available in offline-safe actions. Email and deprecated view counts are never requested."},
  "twitch.channel.info":{purpose:"Looks up public metadata for a Twitch channel using Helix Get Channel Information.",settings:"Optionally enter a numeric broadcaster ID in Step value; otherwise the action uses the broadcaster_id or channel_id execution argument. The channel object and broadcaster, language, category, title, delay, tags and content-classification labels are written under the twitchChannel variable prefix.",requirements:"Requires Native Twitch viewer lookup to be enabled and valid application credentials. This is a read-only network lookup; it is not available in offline-safe actions and does not expose private account data."},
  "twitch.channel.viewer_count":{purpose:"Reads current live-stream statistics and public metadata from Twitch Helix.",settings:"Optionally enter a numeric broadcaster ID in Step value; otherwise the action uses the broadcaster_id or channel_id execution argument. Publishes isLive, viewerCount, streamId, startedAt, userLogin, userName, gameId, gameName, title, language, type, tags and isMature under the twitchViewer prefix, plus twitchViewerCount, twitchStreamLive, twitchStreamTitle, twitchStreamGame, twitchStreamLanguage, twitchStreamStartedAt, twitchStreamTags and twitchStreamMature. An offline channel is explicitly reported as isLive=false and viewerCount=0 with empty metadata.",requirements:"Requires Native Twitch viewer lookup to be enabled and valid application credentials. This is a read-only network lookup; it is not available in offline-safe actions. Values come from the current Helix stream record, never raid viewer counts or stale chat activity."},
  "twitch.channel.subscriber_count":{purpose:"Reads the broadcaster\u2019s current total Twitch subscriber count from Helix Get Broadcaster Subscriptions.",settings:"Optionally enter a numeric broadcaster ID in Step value; otherwise the action uses the broadcaster_id or channel_id execution argument. Writes the integer total to twitchSubscribers, twitchSubscribersCount and twitchSubscriberCount. Only the aggregate total is retained; individual subscriber records are not exposed.",requirements:"Requires Native Twitch viewer lookup to be enabled and a connected broadcaster OAuth grant with channel:read:subscriptions for the same channel. This is a read-only network lookup and is unavailable in offline-safe actions."},
  "twitch.channel.follower_count":{purpose:"Reads the broadcaster\u2019s aggregate follower total from Twitch Helix Get Channel Followers.",settings:"Optionally enter a numeric broadcaster ID in Step value; otherwise the action uses the broadcaster_id or channel_id execution argument. Writes the integer total to twitchFollowers, twitchFollowersCount and twitchFollowerCount. Only the aggregate total is retained; follower identities are never requested or stored.",requirements:"Requires Native Twitch viewer lookup to be enabled and a connected broadcaster OAuth grant for the same channel with moderator:read:followers. This is a read-only network lookup and is unavailable in offline-safe actions."},
  "twitch.channel.latest_follower":{purpose:"Reads the newest follower from Twitch Helix Get Channel Followers.",settings:"Optionally enter a numeric broadcaster ID; otherwise uses broadcaster_id or channel_id. Publishes a minimized twitchLatestFollower object and twitchLatestFollowerUserId, twitchLatestFollowerLogin, twitchLatestFollowerName and twitchLatestFollowerFollowedAt variables.",requirements:"Requires Native Twitch viewer lookup and the matching broadcaster OAuth grant with moderator:read:followers. Read-only network lookup; unavailable in offline-safe actions."},
  "twitch.channel.follow_age":{purpose:"Checks whether a target follows the configured Twitch broadcaster and calculates follow age.",settings:"Choose invoking user, first input token, or a named execution variable as the target source. Optionally enter a numeric broadcaster ID. Publishes followAge.isFollowing, followedAt, long, short, totalDays/totalMinutes/totalSeconds and age.years/months/days/hours/minutes/seconds, plus flattened followAge* variables.",requirements:"Requires Native Twitch viewer lookup and the matching broadcaster OAuth grant with moderator:read:followers. Uses the broadcaster-authorized Get Channel Followers user_id filter; non-following is distinct from lookup or authorization failure. Read-only; unavailable in offline-safe actions."},
  "sub_counter.get":{purpose:"Reads the durable application-owned subscription counter for a broadcaster/channel.",settings:"Optionally enter a broadcaster/channel ID; otherwise the explicit broadcaster_id or channel_id action argument is used. Publishes subCounter.count, subCounter.rollover and subCounter.rolloverCount.",requirements:"This is a local application counter, not Twitch's current subscriber total. It is not incremented automatically from subscription events."},
  "sub_counter.set":{purpose:"Sets the durable application-owned subscription counter count.",settings:"Enter an optional broadcaster/channel ID and a non-negative integer count or %variable% expression.",requirements:"Requires runtime side-effect authorization. Setting the count does not fabricate Twitch subscriber totals or reset rollover history."},
  "comment":{purpose:"Adds an editor-only annotation to explain an action or section.",settings:"Free-form text up to 2,000 characters.",requirements:"Never writes to logs, chat or external systems; excluded from execution budgets, progress and execution history."},
  "input.get":{purpose:"Pauses this action for a bounded operator response in the dashboard.",settings:"Prompt, text/number/boolean/choice input, output variable, success variable, required flag and 1–60 second timeout.",requirements:"Requires an authenticated dashboard operator actively connected. Timeout, dismissal or operator disconnect sets the success variable false; responses are execution-local and never persisted."},
  "chat.send":{purpose:"Sends a public chat message through the active provider adapter.",settings:"Message template; supports the execution argument and variable interpolation.",requirements:"A connected provider with chat.send capability, outbound permission and all runtime safety gates."},
  "chat.reply":{purpose:"Replies to the exact chat message that triggered this action.",settings:"Message template; reply target is taken from the verified triggering event, never entered manually.",requirements:"Native Twitch chat event with a real message ID, connected Twitch adapter and chat.reply capability."},
  "moderation.timeout":{purpose:"Temporarily restricts the triggering user.",settings:"Duration in seconds (1–1,209,600) and optional reason.",requirements:"Verified actor ID from the triggering event and a connected adapter with moderation.timeout capability and moderator authorization."},
  "moderation.ban":{purpose:"Permanently bans the triggering user.",settings:"Optional reason and explicit operator confirmation.",requirements:"Only enabled chat.command triggers are allowed; execution must carry verified chat-command provenance and permanent-ban authorization."},
  "moderation.unban":{purpose:"Removes the triggering user's ban.",settings:"No target field is accepted; target comes from the verified event actor.",requirements:"Verified actor ID, moderation.unban capability and moderator authorization."},
  "delay":{purpose:"Waits for a fixed or randomly selected duration before continuing.",settings:"Minimum delay and optional inclusive random upper bound in milliseconds; both are bounded to one hour.",requirements:"Runs within the action's shared deadline and cancellation budget."},
  "random.number":{purpose:"Generates a random integer for use by later steps.",settings:"Inclusive minimum and maximum values.",requirements:"Minimum must not exceed maximum; result is stored in the execution variable scope."},
  "global.get":{purpose:"Reads a shared application or user global into an execution variable.",settings:"Name, global/user scope, persisted/temporary storage, destination variable, optional found flag and optional create-if-missing default.",requirements:"User scope requires verified platform, broadcaster account ID and immutable actor ID. Persisted values survive restart; temporary values are cleared on restart."},
  "global.set":{purpose:"Atomically creates or updates a shared application or user global.",settings:"Name, global/user scope, persisted/temporary storage, set/increment/decrement mode and value/amount.",requirements:"User scope requires verified platform, broadcaster account ID and immutable actor ID. Persisted updates use a versioned atomic store; temporary values live only until runtime restart."},
  "global.clear_non_persisted":{purpose:"Clears all temporary application-global variables.",settings:"No configuration.",requirements:"Does not delete persisted globals or user-scoped globals."},
  "global.clear_non_persisted_user":{purpose:"Clears all temporary user-global variables.",settings:"No configuration.",requirements:"Does not delete persisted user globals or application globals."},
  "variable.set":{purpose:"Creates or replaces a variable in this execution scope.",settings:"Variable name and JSON-compatible value; later steps can interpolate it.",requirements:"Changes are local to this execution and child scopes inherit parent values read-only."},
  "variable.increment":{purpose:"Adds a numeric amount to an execution variable.",settings:"Variable name and finite numeric increment amount.",requirements:"The existing value must be numeric; writes remain scoped to this execution."},
   "argument.set":{purpose:"Creates or replaces an argument for the current action invocation.",settings:"Argument name and JSON-compatible value; later steps and nested actions can read it.",requirements:"The assignment changes only the current argument frame; nested action frames do not mutate their caller."},
  "log.write":{purpose:"Writes a diagnostic message to the application log.",settings:"Message template and Debug, Information, Warning or Error severity.",requirements:"Writes only to the application logger; arbitrary file paths are not supported."},
  "file.exists":{purpose:"Checks whether a file exists in the native action-files sandbox.",settings:"Relative path under data/action-files and the variable name for the boolean result (default fileExists).",requirements:"Absolute paths, parent traversal and resolved paths outside the sandbox are rejected; no file contents are read."},
  "folder.exists":{purpose:"Checks whether a folder exists in the native action-files sandbox.",settings:"Relative path under data/action-files and the variable name for the boolean result (default folderExists).",requirements:"Absolute paths, parent traversal and resolved paths outside the sandbox are rejected; no file contents are read."},
  "action.run":{purpose:"Runs another saved native action inline as a nested action.",settings:"Select the target action ID and optional validated argument object.",requirements:"Target must exist and be enabled; cycles, nesting depth, shared step budget and deadline are enforced."},
  "group":{purpose:"Organizes steps into a nested sequential or weighted-random group.",settings:"Group name and optional random selection mode; child weights control selection probability.",requirements:"Nested depth and shared execution budgets are bounded; empty or all-disabled random groups have no side effects."},
  "condition":{purpose:"Runs nested steps only when a typed variable or event argument satisfies a condition.",settings:"Choose variable or argument source, exact name, comparison operator and an optional scalar value.",requirements:"Missing values and incompatible comparisons fail closed; nested steps share execution limits and cancellation."},
  "logic.switch":{purpose:"Runs exactly one matching case branch based on a live variable or event argument.",settings:"Choose the source and name, then add typed case values and an optional default branch.",requirements:"Comparison is exact and type-sensitive; only the first matching case executes; duplicate cases and multiple/non-final defaults are rejected."},
  "logic.while":{purpose:"Repeats child steps while a live variable or argument comparison remains true.",settings:"Configure source, name, operator, typed comparison value and a maximum iteration count (1–1,000).",requirements:"The condition is re-evaluated every iteration; cancellation, deadline and shared step budgets apply."},
  "logic.loop-break":{purpose:"Exits the nearest enclosing While loop and continues the parent action.",settings:"No configuration.",requirements:"Must execute inside a While loop; nested loops are isolated."},
  "logic.loop-continue":{purpose:"Skips the rest of the current iteration and re-evaluates the nearest While condition.",settings:"No configuration.",requirements:"Must execute inside a While loop; nested loops are isolated."}
 };
 const renderSubactionHelp=type=>{
  const node=byId("actions-step-help"),help=subactionHelp[type];
  if(!node)return;
  node.replaceChildren();
  if(!help){node.textContent="No native help is available for this type. Reference-catalogue entries are documentation-only and cannot be executed.";return}
  [["Purpose",help.purpose],["Configuration",help.settings],["Requirements",help.requirements]].forEach(([label,value])=>{const line=make("p");line.append(make("strong",label+": "),document.createTextNode(value));node.append(line)});
 };
 const appendStep=(items,type,value)=>{
  let config={};
  if(type==="chat.send"||type==="chat.reply")config={message:value||""};
  else if(type==="moderation.timeout")config={duration_seconds:300,reason:""};
  else if(type==="moderation.ban")config={reason:"",operator_confirmed:false};
  else if(type==="moderation.unban")config={};
  else if(type==="delay")config={milliseconds:Number(value||0)};
  else if(type==="random.number")config={minimum:0,maximum:Number(value||0)};
  else if(type==="variable.set")config={name:value||"value",value:""};
  else if(type==="global.get")config={name:value||"value",scope:"global",persisted:true,variable_name:"globalValue",create_if_missing:false};
  else if(type==="global.set")config={name:value||"value",scope:"global",persisted:true,mode:"set",value:""};
  else if(type==="global.clear_non_persisted"||type==="global.clear_non_persisted_user")config={};
  else if(type==="action.run")config={action_id:value};
  else if(type==="condition")config={source:"variable",name:value||"value",operator:"equals",value:""};
  else if(type==="logic.while")config={source:"variable",name:value||"value",operator:"equals",value:true,max_iterations:100,ignore_case:false};
  else if(type==="logic.switch")config={source:"variable",name:value||"value"};
  else if(type==="logic.loop-break"||type==="logic.loop-continue"||type==="flow.stop"||type==="logic.break")config={};
  else if(type==="comment")config={text:value||""};
  else if(type==="variable.increment")config={name:value||"value",amount:1};
   else if(type==="argument.set")config={name:value||"argument",value:""};
  else if(type==="twitch.user.profile")config={login:value||"",variable_name:"twitchUser"};
  else if(type==="twitch.channel.info")config={...(value?{broadcaster_id:value}:{}),variable_name:"twitchChannel"};
  else if(type==="twitch.channel.viewer_count")config={...(value?{broadcaster_id:value}:{}),variable_name:"twitchViewer"};
  else if(type==="twitch.channel.latest_follower")config={...(value?{broadcaster_id:value}:{}),variable_name:"twitchLatestFollower"};
  else if(type==="file.exists")config={path:value||"",variable_name:"fileExists"};
  else if(type==="folder.exists")config={path:value||"",variable_name:"folderExists"};
  else config={message:value};
  const item={id:"step-"+crypto.randomUUID().replaceAll("-","").slice(0,16),type,enabled:true,name:type,config,weight:1};if(["condition","logic.switch"].includes(type))item.children=[];items.push(item);
  recordRecentType(type);
 };
 const recordRecentType=type=>{state.recentTypes=[type,...state.recentTypes.filter(item=>item!==type)].slice(0,5);saveTypeLists();renderQuickAdd()};
 byId("actions-step-type").addEventListener("change",()=>renderSubactionHelp(byId("actions-step-type").value));
 renderSubactionHelp(byId("actions-step-type").value);
 byId("actions-add-step").addEventListener("click",()=>{
  const a=selected();if(!a)return;const type=byId("actions-step-type").value;const value=byId("actions-step-value").value.trim();
  const destination=consumeInsertionTarget(a);if(!destination)return;
  appendStep(destination,type,value);byId("actions-step-value").value="";markDirty();renderDetail();
 });
 byId("actions-add-group").addEventListener("click",()=>{
  const a=selected();if(!a)return;const group={id:"group-"+crypto.randomUUID().replaceAll("-","").slice(0,16),type:"group",enabled:true,name:"New group",config:{random:false},children:[]};
  const destination=consumeInsertionTarget(a);if(!destination)return;
  destination.push(group);markDirty();renderDetail();
 });
 renderQuickAdd();
 document.querySelector('[data-tab-link="actions"],#tab-actions')?.addEventListener("click",()=>{if(!state.loaded){state.loaded=true;void load()}});
 state.loaded=false;

 // Curated Core reference browser. Catalogue entries remain documentation-only.
 const catalogueState={records:[],category:"all",loaded:false};
 const catalogueRoot=byId("actions-catalogue-results");
 const catalogueSearch=byId("actions-catalogue-search");
 const categoryRoot=byId("actions-catalogue-categories");
 const renderCatalogue=()=>{
  if(!catalogueRoot)return;
  const query=(catalogueSearch?.value||"").trim().toLowerCase();
  const records=catalogueState.records.filter(item=>(catalogueState.category==="all"||item.category===catalogueState.category)&&
   (item.title.toLowerCase().includes(query)||item.key.toLowerCase().includes(query)||item.category.toLowerCase().includes(query)));
  catalogueRoot.replaceChildren();
  if(!records.length){catalogueRoot.textContent="No reference entries match this search.";return;}
  const grouped=new Map();
  for(const item of records){if(!grouped.has(item.category))grouped.set(item.category,[]);grouped.get(item.category).push(item);}
  for(const [category,items] of grouped){
   const heading=document.createElement("h4");heading.textContent=category.replaceAll("-"," ").replace(/\b\w/g,c=>c.toUpperCase());catalogueRoot.append(heading);
   const list=document.createElement("div");list.className="actions-reference-list";
   for(const item of items){
    const row=document.createElement("div");row.className="actions-reference-item";row.setAttribute("role","listitem");
    const title=document.createElement("strong");title.textContent=item.title;
    const key=document.createElement("code");key.textContent=item.key;
    const badge=document.createElement("span");badge.className="muted";badge.textContent="Reference only · not executable";
    row.append(title,key,badge);list.append(row);
   }
   catalogueRoot.append(list);
  }
 };
 const renderCatalogueCategories=()=>{
  if(!categoryRoot)return;
  const categories=[...new Set(catalogueState.records.map(item=>item.category))].sort();
  categoryRoot.replaceChildren();
  const all=document.createElement("button");all.type="button";all.className="secondary";all.textContent="All categories";all.addEventListener("click",()=>{catalogueState.category="all";renderCatalogue()});categoryRoot.append(all);
  for(const category of categories){const button=document.createElement("button");button.type="button";button.className="secondary";button.textContent=category;button.addEventListener("click",()=>{catalogueState.category=category;renderCatalogue()});categoryRoot.append(button)}
 };
 const loadCatalogue=async()=>{
  if(catalogueState.loaded||!catalogueRoot)return;
  catalogueState.loaded=true;
  try{
   const data=await api("/api/v1/actions/catalogue/core");
   catalogueState.records=Array.isArray(data.records)?data.records.filter(item=>item&&typeof item.title==="string"&&typeof item.key==="string"&&typeof item.category==="string"):[];
   renderCatalogueCategories();renderCatalogue();
  }catch(error){catalogueRoot.textContent="Core reference catalogue could not be loaded: "+error.message;catalogueState.loaded=false}
 };
 catalogueSearch?.addEventListener("input",renderCatalogue);
 document.querySelector(".actions-reference-browser")?.addEventListener("toggle",event=>{if(event.currentTarget.open)void loadCatalogue()});

 // Durable native Actions history viewer. History is read-only except for
 // an explicit, revision-checked clear operation; it never requeues work.
 const historyRoot=$("actions-history-list");
 const historyStatus=$("actions-history-status");
 let historyRevision=0;
 const historyText=(value)=>{const node=document.createElement("span");node.textContent=value==null?"":String(value);return node};
 const renderActionHistory=(records)=>{
  if(!historyRoot)return;
  historyRoot.replaceChildren();
  if(!records.length){historyRoot.textContent="No native action executions have been recorded yet.";return}
  for(const record of records){
   const article=document.createElement("details");article.className="card";article.style.margin="10px 0";
   const summary=document.createElement("summary");
   const title=document.createElement("strong");title.textContent=record.action_id||"Unknown action";
   const status=document.createElement("span");status.textContent=" · "+(record.status||"unknown");
   const time=document.createElement("span");time.className="muted";time.textContent=" · "+(record.finished_at||"time unavailable")+" · "+Number(record.duration_seconds||0).toFixed(3)+"s";
   summary.append(title,status,time);article.append(summary);
   const meta=document.createElement("p");meta.className="muted";meta.textContent="Execution "+(record.id||"")+" · "+Number(record.step_count||0)+" recorded steps";article.append(meta);
   if(record.error){const error=document.createElement("p");error.textContent="Result: "+record.error;article.append(error)}
   const list=document.createElement("ol");
   for(const step of Array.isArray(record.steps)?record.steps:[]){
    const item=document.createElement("li");
    const label=document.createElement("strong");label.textContent=(step.step_type||"step")+" — "+(step.status||"unknown");
    const timing=document.createElement("span");timing.className="muted";timing.textContent=" · "+Number(step.duration_seconds||0).toFixed(3)+"s";
    item.append(label,timing);
    if(step.error){const detail=document.createElement("div");detail.textContent=step.error;item.append(detail)}
    list.append(item);
   }
   article.append(list);historyRoot.append(article);
  }
 };
 const refreshActionHistory=async()=>{
  if(!historyRoot)return;
  if(historyStatus)historyStatus.textContent="Loading…";
  try{
   const limit=Number($("actions-history-limit")?.value||100);
   const data=await api("/api/v1/actions/history?limit="+encodeURIComponent(limit));
   historyRevision=data.revision;
   renderActionHistory(Array.isArray(data.records)?data.records:[]);
   if(historyStatus)historyStatus.textContent=(data.retained||0)+" retained · maximum "+(data.retention_limit||500);
  }catch(error){if(historyStatus)historyStatus.textContent="History unavailable: "+error.message}
 };
 $("actions-history-refresh")?.addEventListener("click",()=>void refreshActionHistory());
 $("actions-history-limit")?.addEventListener("change",()=>void refreshActionHistory());
 $("actions-history-clear")?.addEventListener("click",async()=>{
  if(!historyRevision){if(historyStatus)historyStatus.textContent="Refresh history before clearing.";return}
  if(!window.confirm("Clear all retained native action execution history? This cannot be undone."))return;
  try{
   const result=await api("/api/v1/actions/history/clear",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({expected_revision:historyRevision})});
   historyRevision=result.revision;await refreshActionHistory();
  }catch(error){if(historyStatus)historyStatus.textContent="History was not cleared: "+error.message}
 });
 document.querySelector('[data-workspace-panel-link="actions-history"]')?.addEventListener("click",()=>void refreshActionHistory());

 const moderationAuditRoot=$("actions-moderation-audit-list");
 const moderationAuditStatus=$("actions-moderation-audit-status");
 const refreshModerationAudit=async()=>{
  if(!moderationAuditRoot)return;
  if(moderationAuditStatus)moderationAuditStatus.textContent="Loading…";
  try{
   const data=await api("/api/v1/actions/moderation-audit?limit=100");
   moderationAuditRoot.replaceChildren();
   const records=Array.isArray(data.records)?data.records:[];
   if(!records.length){moderationAuditRoot.textContent="No moderation attempts have been recorded."; }
   for(const record of records){
    const row=document.createElement("article");row.className="card";
    const heading=document.createElement("strong");heading.textContent=(record.operation||"Moderation")+" · "+(record.status||"unknown");
    const detail=document.createElement("p");detail.className="muted";
    detail.textContent=(record.timestamp||"")+(record.target_fingerprint?" · target fingerprint "+record.target_fingerprint:"");
    row.append(heading,detail);moderationAuditRoot.append(row);
   }
   if(moderationAuditStatus)moderationAuditStatus.textContent=(data.retained||0)+" retained · maximum "+(data.retention_limit||500);
  }catch(error){if(moderationAuditStatus)moderationAuditStatus.textContent="Audit unavailable: "+error.message}
 };
 const recoveryAuditRoot=$("actions-invocation-recovery-audit-list");
 const recoveryAuditStatus=$("actions-invocation-recovery-audit-status");
 const refreshInvocationRecoveryAudit=async()=>{
  if(!recoveryAuditRoot)return;
  if(recoveryAuditStatus)recoveryAuditStatus.textContent="Loading…";
  try{
   const data=await api("/api/v1/actions/invocations/recovery-audit?limit=50");
   recoveryAuditRoot.replaceChildren();
   const records=Array.isArray(data.records)?data.records:[];
   if(!records.length)recoveryAuditRoot.textContent="No journal recovery transactions have been recorded.";
   for(const record of records){
    const row=document.createElement("article");row.className="card";
    const heading=document.createElement("strong");heading.textContent=(record.event||"Recovery event").replaceAll("_"," ");
    const metadata=record.metadata&&typeof record.metadata==="object"?record.metadata:{};
    const detail=document.createElement("p");detail.className="muted";
    const parts=[record.timestamp||"Time unavailable"];
    for(const key of ["filename","candidate_filename","candidate_sha256","preview_id","active_sha256","backup_filename","backup_sha256","sha256","outcome","error_category"]){if(typeof metadata[key]==="string")parts.push(key.replaceAll("_"," ")+": "+metadata[key]);}
    if(metadata.replayed===false)parts.push("replayed: false");
    detail.textContent=parts.join(" · ");
    row.append(heading,detail);recoveryAuditRoot.append(row);
   }
   if(recoveryAuditStatus)recoveryAuditStatus.textContent=(data.integrity==="verified"?"Integrity verified":"Integrity status unavailable")+" · "+(data.write_state==="degraded"?"writes blocked after persistence error":"writes healthy")+" · "+(data.retained||0)+" retained · head "+(typeof data.head==="string"?data.head.slice(0,16)+"…":"unavailable")+" · latest "+(data.limit||50)+" maximum shown";
  }catch(error){if(recoveryAuditStatus)recoveryAuditStatus.textContent="Recovery audit unavailable: "+error.message}
 };
 const auditArchiveExportButton=$("actions-recovery-audit-archive-export");
 const auditArchiveFile=$("actions-recovery-audit-archive-file");
 const auditArchivePreviewButton=$("actions-recovery-audit-archive-preview");
 const auditArchiveRestoreButton=$("actions-recovery-audit-archive-restore");
 const auditArchiveStatus=$("actions-recovery-audit-archive-status");
 const auditArchivePreviewResult=$("actions-recovery-audit-archive-preview-result");
 let validatedAuditArchivePreview=null;
 auditArchiveFile?.addEventListener("change",()=>{
  validatedAuditArchivePreview=null;
  if(auditArchiveRestoreButton)auditArchiveRestoreButton.disabled=true;
 });
 auditArchiveExportButton?.addEventListener("click",async()=>{
  auditArchiveExportButton.disabled=true;
  if(auditArchiveStatus)auditArchiveStatus.textContent="Exporting archive through the independently pinned checkpoint…";
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/archive?through_anchor=1");
   const blob=new Blob([JSON.stringify(result.archive,null,2)],{type:"application/json"});
   const url=URL.createObjectURL(blob);const link=document.createElement("a");
   link.href=url;link.download="invocation-recovery-audit-archive.json";link.click();
   setTimeout(()=>URL.revokeObjectURL(url),1000);
   if(auditArchiveStatus)auditArchiveStatus.textContent="Trusted recovery archive exported · "+result.archive.record_count+" records · SHA-256 "+result.archive.archive_sha256+". Store it outside the application data directory.";
  }catch(error){if(auditArchiveStatus)auditArchiveStatus.textContent="Archive export failed: "+error.message}
  finally{auditArchiveExportButton.disabled=false}
 });
 auditArchivePreviewButton?.addEventListener("click",async()=>{
  if(!auditArchiveFile?.files?.length||!checkpointInput?.value.trim())return;
  auditArchivePreviewButton.disabled=true;validatedAuditArchivePreview=null;
  if(auditArchiveRestoreButton)auditArchiveRestoreButton.disabled=true;
  if(auditArchiveStatus)auditArchiveStatus.textContent="Validating archive and independently pinned checkpoint…";
  try{
   const archive=JSON.parse(await auditArchiveFile.files[0].text());
   const checkpoint=JSON.parse(checkpointInput.value);
   const result=await api("/api/v1/actions/invocations/recovery-audit/archive/restore/preview",{method:"POST",body:JSON.stringify({archive,checkpoint})});
   validatedAuditArchivePreview={archive,checkpoint,preview:result.preview};
   if(auditArchivePreviewResult)auditArchivePreviewResult.textContent=JSON.stringify(result.preview,null,2);
   if(auditArchiveStatus)auditArchiveStatus.textContent="Preview ready · "+result.preview.record_count+" records · trusted prefix sequence "+result.preview.trusted_sequence+". Existing active audit will be preserved as evidence; backend restart required.";
   if(auditArchiveRestoreButton)auditArchiveRestoreButton.disabled=false;
  }catch(error){if(auditArchiveStatus)auditArchiveStatus.textContent="Archive preview failed: "+error.message}
  finally{auditArchivePreviewButton.disabled=false}
 });
 const coordinatedRecoveryPreviewButton=$("actions-recovery-coordinated-preview");
 const coordinatedRecoveryStatus=$("actions-recovery-coordinated-status");
 const coordinatedRecoveryResult=$("actions-recovery-coordinated-result");
 const coordinatedRecoveryApplyButton=$("actions-recovery-coordinated-apply");
 const coordinatedRecoveryContinuePreviewButton=$("actions-recovery-coordinated-continue-preview");
 const coordinatedRecoveryContinueButton=$("actions-recovery-coordinated-continue");
 const coordinatedRecoveryResolvePreviewButton=$("actions-recovery-coordinated-resolve-preview");
 const coordinatedRecoveryResolveButton=$("actions-recovery-coordinated-resolve");
 let coordinatedRecoveryBundle=null,coordinatedRecoveryPreview=null,coordinatedRecoveryResolution=null,coordinatedRecoveryContinuation=null;
 const invalidateCoordinatedRecoveryPreview=()=>{
  coordinatedRecoveryBundle=null;coordinatedRecoveryPreview=null;coordinatedRecoveryResolution=null;coordinatedRecoveryContinuation=null;
  if(coordinatedRecoveryApplyButton)coordinatedRecoveryApplyButton.disabled=true;
  if(coordinatedRecoveryResolveButton)coordinatedRecoveryResolveButton.disabled=true;
  if(coordinatedRecoveryContinueButton)coordinatedRecoveryContinueButton.disabled=true;
 };
 auditArchiveFile?.addEventListener("change",invalidateCoordinatedRecoveryPreview);
 checkpointInput?.addEventListener("input",invalidateCoordinatedRecoveryPreview);
 outboxInput?.addEventListener("input",invalidateCoordinatedRecoveryPreview);
 coordinatedRecoveryPreviewButton?.addEventListener("click",async()=>{
  invalidateCoordinatedRecoveryPreview();
  if(!auditArchiveFile?.files?.length||!checkpointInput?.value.trim()||!outboxInput?.value.trim()){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Select an audit archive, provide the independently pinned checkpoint, and paste the outbox backup above.";
   return;
  }
  coordinatedRecoveryPreviewButton.disabled=true;
  if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Validating the audit archive, trusted anchor and outbox backup together…";
  if(coordinatedRecoveryResult)coordinatedRecoveryResult.textContent="";
  try{
   const archive=JSON.parse(await auditArchiveFile.files[0].text());
   const checkpoint=JSON.parse(checkpointInput.value);
   const outbox_backup=JSON.parse(outboxInput.value);
   const response=await api("/api/v1/actions/invocations/recovery-audit/coordinated-recovery/preview",{
    method:"POST",body:JSON.stringify({archive,checkpoint,outbox_backup})
   });
   const preview=response.preview;
   coordinatedRecoveryBundle={archive,checkpoint,outbox_backup};
   coordinatedRecoveryPreview=preview;
   if(coordinatedRecoveryApplyButton)coordinatedRecoveryApplyButton.disabled=false;
   if(coordinatedRecoveryResult)coordinatedRecoveryResult.textContent=JSON.stringify(preview,null,2);
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Coordinated preview ready · audit: "+preview.plan.audit_chain+" · anchor: verified and retained · outbox: "+preview.plan.checkpoint_outbox+" · pending: "+preview.plan.pending_checkpoint_reconciliation+". Read-only; no files changed and no actions replayed.";
  }catch(error){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Coordinated recovery preview blocked: "+error.message;
  }finally{coordinatedRecoveryPreviewButton.disabled=false}
 });
 coordinatedRecoveryContinuePreviewButton?.addEventListener("click",async()=>{
  invalidateCoordinatedRecoveryPreview();
  if(!auditArchiveFile?.files?.length||!checkpointInput?.value.trim()||!outboxInput?.value.trim()){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Select the original audit archive, provide the original trusted checkpoint, and paste the original outbox backup.";
   return;
  }
  coordinatedRecoveryContinuePreviewButton.disabled=true;
  if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Checking whether exactly one component can be safely continued…";
  try{
   const archive=JSON.parse(await auditArchiveFile.files[0].text());
   const checkpoint=JSON.parse(checkpointInput.value);
   const outbox_backup=JSON.parse(outboxInput.value);
   const response=await api("/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",{
    method:"POST",body:JSON.stringify({archive,checkpoint,outbox_backup})
   });
   coordinatedRecoveryBundle={archive,checkpoint,outbox_backup};
   coordinatedRecoveryContinuation=response;
   if(coordinatedRecoveryResult)coordinatedRecoveryResult.textContent=JSON.stringify(response,null,2);
   if(coordinatedRecoveryContinueButton)coordinatedRecoveryContinueButton.disabled=response.status!=="ready"||!response.repair_component;
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent=response.status==="ready"
    ?"Continuation ready · only "+response.repair_component+" differs; the other mutable component and trusted anchor are verified. No changes have been made."
    :response.status==="already_complete"
     ?"Both components already match. Use the separate finalization preview; no replacement is needed."
     :"Continuation blocked · more than one component differs or the original target cannot be reconstructed. Preserve evidence and do not retry.";
  }catch(error){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Single-component continuation preview failed: "+error.message;
  }finally{coordinatedRecoveryContinuePreviewButton.disabled=false}
 });
 coordinatedRecoveryContinueButton?.addEventListener("click",async()=>{
  if(!coordinatedRecoveryBundle||!coordinatedRecoveryContinuation||coordinatedRecoveryContinuation.status!=="ready")return;
  const component=coordinatedRecoveryContinuation.repair_component;
  if(!window.confirm("Continue only the "+component+" component? The other component was independently verified and will not be replaced. Runtime and queues must remain stopped. A backend restart and separate finalization are still required."))return;
  const phrase=window.prompt("Type CONTINUE_COORDINATED_RECOVERY to authorize this exact component continuation:");
  if(phrase!=="CONTINUE_COORDINATED_RECOVERY")return;
  coordinatedRecoveryContinueButton.disabled=true;
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",{
    method:"POST",body:JSON.stringify({...coordinatedRecoveryBundle,continuation_id:coordinatedRecoveryContinuation.continuation_id,confirmation:phrase})
   });
   if(coordinatedRecoveryResult)coordinatedRecoveryResult.textContent=JSON.stringify(result,null,2);
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Only "+result.repaired_component+" was restored. Restart the backend, then run the separate finalization preview. No action or checkpoint was replayed.";
   invalidateCoordinatedRecoveryPreview();
  }catch(error){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Component continuation failed or durability is uncertain. Keep runtime stopped and preserve all evidence: "+error.message;
   invalidateCoordinatedRecoveryPreview();
  }
 });
 coordinatedRecoveryResolvePreviewButton?.addEventListener("click",async()=>{
  invalidateCoordinatedRecoveryPreview();
  if(!auditArchiveFile?.files?.length||!checkpointInput?.value.trim()||!outboxInput?.value.trim()){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Select the original audit archive, provide the original trusted checkpoint, and paste the original outbox backup.";
   return;
  }
  coordinatedRecoveryResolvePreviewButton.disabled=true;
  if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Verifying the interrupted transaction against its immutable target fingerprints…";
  try{
   const archive=JSON.parse(await auditArchiveFile.files[0].text());
   const checkpoint=JSON.parse(checkpointInput.value);
   const outbox_backup=JSON.parse(outboxInput.value);
   const response=await api("/api/v1/actions/invocations/recovery-audit/coordinated-recovery/resolve/preview",{
    method:"POST",body:JSON.stringify({archive,checkpoint,outbox_backup})
   });
   coordinatedRecoveryBundle={archive,checkpoint,outbox_backup};
   coordinatedRecoveryResolution=response;
   if(coordinatedRecoveryResult)coordinatedRecoveryResult.textContent=JSON.stringify(response,null,2);
   if(coordinatedRecoveryResolveButton)coordinatedRecoveryResolveButton.disabled=response.status!=="ready"||response.can_finalize_without_replacement!==true;
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent=response.status==="ready"
    ?"Resolution preview ready · both durable components match the original target. Finalization changes only the transaction marker; no files are replaced."
    :"Resolution blocked · one or more components do not match or cannot be verified. Do not retry apply; preserve evidence and investigate.";
  }catch(error){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Interrupted transaction resolution preview failed: "+error.message;
  }finally{coordinatedRecoveryResolvePreviewButton.disabled=false}
 });
 coordinatedRecoveryResolveButton?.addEventListener("click",async()=>{
  if(!coordinatedRecoveryBundle||!coordinatedRecoveryResolution||coordinatedRecoveryResolution.status!=="ready")return;
  const summary="Finalize this interrupted transaction?
The audit chain and outbox have both been verified against the immutable targets recorded before interruption. This operation will NOT replace either file. It only records verified completion and still requires another backend restart.";
  if(!window.confirm(summary))return;
  const phrase=window.prompt("Type FINALIZE_COORDINATED_RECOVERY to authorize this exact resolution preview:");
  if(phrase!=="FINALIZE_COORDINATED_RECOVERY")return;
  coordinatedRecoveryResolveButton.disabled=true;
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/coordinated-recovery/resolve",{
    method:"POST",body:JSON.stringify({...coordinatedRecoveryBundle,resolution_id:coordinatedRecoveryResolution.resolution_id,confirmation:phrase})
   });
   if(coordinatedRecoveryResult)coordinatedRecoveryResult.textContent=JSON.stringify(result,null,2);
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Transaction finalized without replacing either store. Restart the backend again before normal operation.";
   invalidateCoordinatedRecoveryPreview();
  }catch(error){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Transaction finalization was rejected or could not be durably recorded. Keep the backend stopped and preserve all evidence: "+error.message;
   invalidateCoordinatedRecoveryPreview();
  }
 });
 coordinatedRecoveryApplyButton?.addEventListener("click",async()=>{
  if(!coordinatedRecoveryBundle||!coordinatedRecoveryPreview)return;
  const p=coordinatedRecoveryPreview;
  const summary="Apply coordinated recovery?\
Audit chain: "+p.plan.audit_chain+
   "\
Trusted anchor: keep existing verified anchor"+
   "\
Checkpoint outbox: "+p.plan.checkpoint_outbox+
   "\
Pending checkpoint: "+p.plan.pending_checkpoint_reconciliation+
   "\
\
Each component replacement is individually atomic with its own evidence preservation, but the three-file operation is NOT globally atomic. A durable transaction marker blocks checkpoint delivery if the process stops part-way through. A backend restart is required after completion.";
  if(!window.confirm(summary))return;
  const phrase=window.prompt("Type APPLY_COORDINATED_RECOVERY to authorize this exact preview:");
  if(phrase!=="APPLY_COORDINATED_RECOVERY")return;
  coordinatedRecoveryApplyButton.disabled=true;
  if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Applying coordinated recovery. Do not stop or restart the application until the result is reported…";
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/coordinated-recovery/apply",{
    method:"POST",body:JSON.stringify({
     ...coordinatedRecoveryBundle,preview_id:p.preview_id,confirmation:phrase
    })
   });
   if(coordinatedRecoveryResult)coordinatedRecoveryResult.textContent=JSON.stringify(result,null,2);
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Coordinated recovery completed. Both component states are recorded. Restart the backend before resuming normal operation. No actions or checkpoint sends were replayed.";
   invalidateCoordinatedRecoveryPreview();
  }catch(error){
   if(coordinatedRecoveryStatus)coordinatedRecoveryStatus.textContent="Coordinated recovery failed or is incomplete. Keep the application stopped, preserve all stores and evidence, inspect the transaction status, and do not retry blindly: "+error.message;
   invalidateCoordinatedRecoveryPreview();
  }
 });
 auditArchiveRestoreButton?.addEventListener("click",async()=>{
  if(!validatedAuditArchivePreview)return;
  if(!window.confirm("Replace the damaged local recovery audit chain with this archive? The archive must contain the independently pinned checkpoint. The current audit file will first be preserved as forensic evidence. No action will be replayed. The backend MUST be restarted before normal operation."))return;
  auditArchiveRestoreButton.disabled=true;
  if(auditArchiveStatus)auditArchiveStatus.textContent="Preserving current audit evidence and installing validated archive…";
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/archive/restore",{method:"POST",body:JSON.stringify({
    confirmation:"RESTORE_RECOVERY_AUDIT_CHAIN",
    archive:validatedAuditArchivePreview.archive,
    checkpoint:validatedAuditArchivePreview.checkpoint,
    preview_id:validatedAuditArchivePreview.preview.preview_id
   })});
   validatedAuditArchivePreview=null;
   if(auditArchivePreviewResult)auditArchivePreviewResult.textContent=JSON.stringify(result,null,2);
   if(auditArchiveStatus)auditArchiveStatus.textContent="Audit chain restored · "+result.record_count+" records · evidence "+(result.evidence?.filename||"not present")+". Keep the backend stopped and restart it before resuming.";
  }catch(error){if(auditArchiveStatus)auditArchiveStatus.textContent="Audit chain restore failed: "+error.message}
  finally{auditArchiveRestoreButton.disabled=true}
 });
 let preparedRotationRecoveryPreview=null;
 const rotationRecoveryPreviewButton=$("actions-recovery-rotation-preview");
 const rotationRecoveryApplyButton=$("actions-recovery-rotation-apply");
 rotationRecoveryPreviewButton?.addEventListener("click",async()=>{
  const status=$("actions-recovery-checkpoint-export-status");
  rotationRecoveryPreviewButton.disabled=true;
  rotationRecoveryApplyButton&&(rotationRecoveryApplyButton.disabled=true);
  preparedRotationRecoveryPreview=null;
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/rotation/recover/preview",{method:"POST",body:"{}"});
   preparedRotationRecoveryPreview=result.preview;
   if(rotationRecoveryApplyButton)rotationRecoveryApplyButton.disabled=false;
   if(status)status.textContent="Verified prepared rotation · checkpoint sequence "+result.preview.checkpoint_sequence+" · active anchor "+(result.preview.active_anchor_exists?"will be preserved as evidence before replacement":"is missing")+" · preview "+result.preview.preview_id+". Recovery is explicit and requires confirmation.";
  }catch(error){if(status)status.textContent="No safely recoverable interrupted rotation: "+error.message}
  finally{rotationRecoveryPreviewButton.disabled=false}
 });
 rotationRecoveryApplyButton?.addEventListener("click",async()=>{
  const status=$("actions-recovery-checkpoint-export-status");
  if(!preparedRotationRecoveryPreview){if(status)status.textContent="Create a fresh recovery preview first.";return}
  const phrase=prompt('This preserves the existing anchor as evidence, then installs the verified history tail. Type RECOVER_PREPARED_CHECKPOINT_ROTATION to proceed.');
  if(phrase!=="RECOVER_PREPARED_CHECKPOINT_ROTATION"){if(status)status.textContent="Recovery cancelled; no change was requested.";return}
  rotationRecoveryApplyButton.disabled=true;
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/rotation/recover",{method:"POST",body:JSON.stringify({confirmation:phrase,preview_id:preparedRotationRecoveryPreview.preview_id})});
   preparedRotationRecoveryPreview=null;
   if(status)status.textContent="Prepared checkpoint rotation recovered · sequence "+(result.anchor?.sequence??"unknown")+" · original anchor evidence "+(result.evidence?.filename||result.evidence?.status||"not present")+". Restart the backend before resuming.";
   const checkpointResult=$("actions-recovery-checkpoint-result");
   if(checkpointResult)checkpointResult.textContent=JSON.stringify(result,null,2);
  }catch(error){if(status)status.textContent="Checkpoint rotation recovery failed: "+error.message}
  finally{rotationRecoveryApplyButton.disabled=true}
 });
 const checkpointHistoryExportButton=$("actions-recovery-checkpoint-history-export");
 checkpointHistoryExportButton?.addEventListener("click",async()=>{
  checkpointHistoryExportButton.disabled=true;
  const status=$("actions-recovery-checkpoint-export-status");
  try{
   const history=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/history");
   const blob=new Blob([JSON.stringify(history,null,2)],{type:"application/json"});
   const url=URL.createObjectURL(blob),link=document.createElement("a");
   link.href=url;link.download="recovery-checkpoint-history.json";link.click();URL.revokeObjectURL(url);
   if(status)status.textContent="Exported "+history.record_count+" checkpoint history entries · SHA-256 "+history.history_sha256+". Keep a copy outside this application's data directory. Hash-chain integrity is not authenticity.";
  }catch(error){if(status)status.textContent="Checkpoint history export failed: "+error.message}
  finally{checkpointHistoryExportButton.disabled=false}
 });
 const checkpointHistoryVerifyButton=$("actions-recovery-checkpoint-history-verify");
 const checkpointHistoryVerifyFile=$("actions-recovery-checkpoint-history-verify-file");
 checkpointHistoryVerifyButton?.addEventListener("click",async()=>{
  const status=$("actions-recovery-checkpoint-export-status");
  const file=checkpointHistoryVerifyFile?.files?.[0];
  if(!file){if(status)status.textContent="Select a previously exported checkpoint-history JSON file first.";return}
  if(file.size>2*1024*1024){if(status)status.textContent="Checkpoint-history export exceeds the 2 MiB verification limit.";return}
  checkpointHistoryVerifyButton.disabled=true;
  try{
   const history=JSON.parse(await file.text());
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/history/verify",{method:"POST",body:JSON.stringify({history})});
   const comparison=result.local_history_comparison||{};
   const comparisonText={
    matches_local_history:"export exactly matches local history",
    portable_history_extends_local:"export contains a longer matching history prefix",
    local_history_extends_portable:"local history contains a longer matching export prefix",
    conflicting_history:"CONFLICT: portable and local history diverge; preserve both copies",
    local_history_unavailable:"local history unavailable for comparison"
   }[comparison.status]||"local comparison unavailable";
   if(status)status.textContent="Portable history verified · "+result.record_count+" entries · latest checkpoint sequence "+(result.latest_checkpoint_sequence??"none")+" · "+comparisonText+". Hash-chain integrity only; authenticity is not established and nothing was imported.";
  }catch(error){if(status)status.textContent="Portable checkpoint-history verification failed: "+error.message}
  finally{checkpointHistoryVerifyButton.disabled=false}
 });
 const checkpointExportButton=$("actions-recovery-checkpoint-export");
 const checkpointExportStatus=$("actions-recovery-checkpoint-export-status");
 const checkpointInput=$("actions-recovery-checkpoint-input");
 const checkpointVerifyButton=$("actions-recovery-checkpoint-verify");
 const checkpointVerifyStatus=$("actions-recovery-checkpoint-verify-status");
 const checkpointResult=$("actions-recovery-checkpoint-result");
 const checkpointPinButton=$("actions-recovery-checkpoint-pin");
 const anchorRestorePreviewButton=$("actions-recovery-anchor-restore-preview");
 const anchorRestoreButton=$("actions-recovery-anchor-restore");
 let validatedAnchorRestorePreview=null;
 checkpointInput?.addEventListener("input",()=>{
  validatedAnchorRestorePreview=null;
  if(anchorRestoreButton)anchorRestoreButton.disabled=true;
 });
 anchorRestorePreviewButton?.addEventListener("click",async()=>{
  if(!checkpointInput||!checkpointInput.value.trim())return;
  anchorRestorePreviewButton.disabled=true;
  validatedAnchorRestorePreview=null;
  if(anchorRestoreButton)anchorRestoreButton.disabled=true;
  if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Validating external checkpoint and active anchor state…";
  try{
   let checkpoint;
   try{checkpoint=JSON.parse(checkpointInput.value)}catch(_){throw new Error("Checkpoint must be valid JSON.")}
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/anchor/restore/preview",{method:"POST",body:JSON.stringify({checkpoint})});
   validatedAnchorRestorePreview={checkpoint,preview:result.preview};
   if(checkpointResult)checkpointResult.textContent=JSON.stringify(result.preview,null,2);
   if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Restore preview ready · sequence "+result.preview.checkpoint_sequence+" · active anchor "+(result.preview.active_anchor_exists?"will be preserved as evidence":"not present")+". Restart required.";
   if(anchorRestoreButton)anchorRestoreButton.disabled=false;
  }catch(error){if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Anchor restore preview failed: "+error.message}
  finally{anchorRestorePreviewButton.disabled=false}
 });
 anchorRestoreButton?.addEventListener("click",async()=>{
  if(!validatedAnchorRestorePreview)return;
  if(!window.confirm("Restore the local trusted anchor from this independently retained checkpoint? The checkpoint must match the CURRENT local audit head. The existing anchor will be preserved as forensic evidence before replacement. The backend must be restarted afterward; no action or checkpoint delivery is replayed."))return;
  anchorRestoreButton.disabled=true;
  if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Preserving existing anchor and installing the verified checkpoint…";
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/anchor/restore",{method:"POST",body:JSON.stringify({
    confirmation:"RESTORE_TRUSTED_RECOVERY_ANCHOR",
    checkpoint:validatedAnchorRestorePreview.checkpoint,
    preview_id:validatedAnchorRestorePreview.preview.preview_id
   })});
   validatedAnchorRestorePreview=null;
   if(checkpointResult)checkpointResult.textContent=JSON.stringify(result,null,2);
   if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Anchor restored · "+(result.evidence?.filename||"no prior anchor file")+". Restart the backend before resuming delivery.";
   await refreshCheckpointDeliveryStatus();
  }catch(error){if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Anchor restore failed: "+error.message}
  finally{anchorRestoreButton.disabled=true}
 });
 checkpointPinButton?.addEventListener("click",async()=>{
  if(!checkpointInput||!checkpointInput.value.trim())return;
  if(!window.confirm("Pin this independently retained checkpoint as the trusted recovery-chain anchor? Only proceed if this JSON came from a previously trusted external copy or receiver. This prevents the local audit chain from being restored behind this point."))return;
  checkpointPinButton.disabled=true;
  if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Validating and pinning trusted checkpoint…";
  try{
   let checkpoint;
   try{checkpoint=JSON.parse(checkpointInput.value)}catch(_){throw new Error("Checkpoint must be valid JSON.")}
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/anchor",{method:"POST",body:JSON.stringify({confirmation:"PIN_EXTERNAL_RECOVERY_CHECKPOINT",checkpoint})});
   if(checkpointResult)checkpointResult.textContent=JSON.stringify(result,null,2);
   if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Trusted anchor pinned · sequence "+result.anchor.sequence+" · "+result.anchor.head;
   refreshCheckpointDeliveryStatus();
  }catch(error){if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Checkpoint anchor pin failed: "+error.message}
  finally{checkpointPinButton.disabled=false}
 });
 checkpointExportButton?.addEventListener("click",async()=>{
  checkpointExportButton.disabled=true;
  if(checkpointExportStatus)checkpointExportStatus.textContent="Creating checkpoint from verified audit…";
  try{
   const response=await api("/api/v1/actions/invocations/recovery-audit/checkpoint");
   const checkpoint=response.checkpoint;
   if(!checkpoint||typeof checkpoint!=="object")throw new Error("Server returned an invalid checkpoint.");
   const serialized=JSON.stringify(checkpoint,null,2);
   if(checkpointInput)checkpointInput.value=serialized;
   const blob=new Blob([serialized+"\
"],{type:"application/json"});
   const url=URL.createObjectURL(blob);
   const anchor=document.createElement("a");
   anchor.href=url;anchor.download="invocation-recovery-audit-checkpoint-"+checkpoint.sequence+".json";
   document.body.append(anchor);anchor.click();anchor.remove();URL.revokeObjectURL(url);
   if(checkpointExportStatus)checkpointExportStatus.textContent="Checkpoint exported · sequence "+checkpoint.sequence+" · "+checkpoint.head;
  }catch(error){if(checkpointExportStatus)checkpointExportStatus.textContent="Checkpoint export failed: "+error.message}
  finally{checkpointExportButton.disabled=false}
 });
 checkpointVerifyButton?.addEventListener("click",async()=>{
  if(!checkpointInput||!checkpointInput.value.trim())return;
  checkpointVerifyButton.disabled=true;
  if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Verifying external checkpoint…";
  if(checkpointResult)checkpointResult.textContent="";
  try{
   let checkpoint;
   try{checkpoint=JSON.parse(checkpointInput.value)}catch(_){throw new Error("Checkpoint must be valid JSON.")}
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/verify",{method:"POST",body:JSON.stringify({checkpoint})});
   if(checkpointResult)checkpointResult.textContent=JSON.stringify(result,null,2);
   if(checkpointVerifyStatus)checkpointVerifyStatus.textContent=result.matched
    ?(result.checkpoint_is_current?"MATCH · checkpoint is the current chain head":"MATCH · checkpoint prefix is present; newer records exist")
    :"MISMATCH · the local chain does not contain the externally retained checkpoint at its recorded sequence";
  }catch(error){if(checkpointVerifyStatus)checkpointVerifyStatus.textContent="Checkpoint verification failed: "+error.message}
  finally{checkpointVerifyButton.disabled=false}
 });
 const checkpointDeliveryStatus=$("actions-recovery-checkpoint-delivery-status");
 const checkpointDeliveryRetry=$("actions-recovery-checkpoint-delivery-retry");
 const refreshCheckpointDeliveryStatus=async()=>{
  if(!checkpointDeliveryStatus)return;
  try{
   const state=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/delivery");
   const publisher=state.publisher||{},outbox=state.outbox||{};
   const evidenceInventory=state.outbox_evidence||{};
   const anchor=state.anchor||{};
   const anchorVerification=state.anchor_verification||{};
   const anchorHistory=state.anchor_history_reconciliation||{};
   const evidenceRoot=$("actions-recovery-outbox-evidence-inventory");
   if(evidenceRoot){
    evidenceRoot.replaceChildren();
    if(evidenceInventory.status==="detected"){
     const heading=document.createElement("strong");
     heading.textContent="Preserved pre-restore outbox evidence detected ("+(evidenceInventory.count??evidenceInventory.items?.length??0)+")";
     evidenceRoot.append(heading);
     const note=document.createElement("p");note.className="muted";
     note.textContent="These are unverified forensic copies of the outbox that was active before earlier restores. They are not active outboxes or validated backups. Inventory reads metadata only; no file is opened, promoted, deleted or modified. Preserve these files separately before any manual recovery.";
     evidenceRoot.append(note);
     for(const item of evidenceInventory.items||[]){
      const row=document.createElement("p");row.className="muted";
      row.textContent=item.filename+" · "+(item.size_bytes??"unknown")+" bytes · "+(item.modified_at||"timestamp unavailable")+" · "+(item.category||"unverified");
      evidenceRoot.append(row);
     }
     if(evidenceInventory.truncated===true){
      const limit=document.createElement("p");limit.className="muted";
      limit.textContent="Inventory capped at 16 files; additional matching evidence files may exist.";
      evidenceRoot.append(limit);
     }
    }else if(evidenceInventory.status==="unavailable"){
     const note=document.createElement("p");note.className="muted";
     note.textContent="Preserved outbox evidence inventory unavailable ("+(evidenceInventory.category||"unknown")+"). No automatic recovery or cleanup was attempted.";
     evidenceRoot.append(note);
    }else{
     evidenceRoot.textContent="No preserved pre-restore outbox evidence files detected.";
    }
   }
   const restoreTempInventory=state.outbox_restore_temps||{};
   const restoreTempRoot=$("actions-recovery-outbox-temp-inventory");
   if(restoreTempRoot){
    restoreTempRoot.replaceChildren();
    if(restoreTempInventory.status==="detected"){
     const heading=document.createElement("strong");
     heading.textContent="Abandoned outbox restore temporary files detected ("+(restoreTempInventory.count??restoreTempInventory.items?.length??0)+")";
     restoreTempRoot.append(heading);
     const note=document.createElement("p");note.className="muted";
     note.textContent="These exact-name temporary artifacts may be remnants of interrupted restores. Inventory is metadata-only: files are not opened, promoted, deleted or modified. Preserve and inspect them before manual recovery.";
     restoreTempRoot.append(note);
     for(const item of restoreTempInventory.items||[]){
      const row=document.createElement("p");row.className="muted";
      row.textContent=item.filename+" · "+(item.size_bytes??"unknown")+" bytes · "+(item.modified_at||"timestamp unavailable")+" · "+(item.category||"unverified");
      restoreTempRoot.append(row);
     }
     const scanned=document.createElement("p");scanned.className="muted";
     scanned.textContent="Directory entries examined: "+(restoreTempInventory.scanned_entries??"unknown")+".";
     restoreTempRoot.append(scanned);
     if(restoreTempInventory.truncated===true){
      const limit=document.createElement("p");limit.className="muted";
      limit.textContent="Inventory is partial: the "+(restoreTempInventory.display_limit??16)+"-file display limit or "+(restoreTempInventory.scan_limit??4096)+"-entry scan-work limit was reached. Additional matching temporary files may exist.";
      restoreTempRoot.append(limit);
     }
    }else if(restoreTempInventory.status==="clear"&&restoreTempInventory.truncated===true){
     const note=document.createElement("p");note.className="muted";
     note.textContent="No matching files were found in the entries examined ("+(restoreTempInventory.scanned_entries??"unknown")+"), but the "+(restoreTempInventory.scan_limit??4096)+"-entry scan-work limit was reached. Additional files may exist; this is not a complete clean inventory.";
     restoreTempRoot.append(note);
    }else if(restoreTempInventory.status==="unavailable"){
     const note=document.createElement("p");note.className="muted";
     note.textContent="Abandoned restore temporary-file inventory unavailable ("+(restoreTempInventory.category||"unknown")+"). No automatic cleanup or recovery was attempted.";
     restoreTempRoot.append(note);
    }else{
     restoreTempRoot.textContent="No abandoned outbox restore temporary files detected in the scanned directory entries.";
    }
   }
   const anchorEvidence=state.anchor_evidence||{};
   if(evidenceRoot&&anchorEvidence.status!=="not_attempted"){
    const section=document.createElement("section");section.className="card";
    const title=document.createElement("strong");title.textContent="Recovery anchor evidence · "+(anchorEvidence.status||"unknown");section.append(title);
    const explanation=document.createElement("p");explanation.className="muted";
    explanation.textContent=anchorEvidence.status==="preserved"
     ?"A private forensic copy of the damaged anchor was preserved. The original anchor remains untouched. This copy is unverified evidence, not a trusted anchor or a repair candidate. Export and retain it outside the application data directory before any recovery."
     :anchorEvidence.status==="not_preserved"
      ?"The anchor could not be preserved ("+(anchorEvidence.category||"unknown")+"). The original was not intentionally modified. Make a separate filesystem-level copy before attempting repair."
      :"No damaged anchor file was present to preserve.";
    section.append(explanation);
    if(anchorEvidence.filename){
     const detail=document.createElement("p");detail.className="muted";
     detail.textContent=anchorEvidence.filename+" · "+(anchorEvidence.size_bytes??"unknown")+" bytes · SHA-256 "+(anchorEvidence.sha256||"unavailable");
     section.append(detail);
    }
    evidenceRoot.append(section);
   }
   const chainEvidence=state.audit_chain_evidence||{};
   if(evidenceRoot&&chainEvidence.status!=="not_attempted"){
    const section=document.createElement("section");section.className="card";
    const title=document.createElement("strong");title.textContent="Recovery audit-chain evidence · "+(chainEvidence.status||"unknown");section.append(title);
    const explanation=document.createElement("p");explanation.className="muted";
    explanation.textContent=chainEvidence.status==="preserved"
     ?"The damaged active audit chain was copied to private forensic evidence before recovery. The original remains untouched. This evidence is not an executable archive or a trusted chain; restore only from a separately retained archive that contains the independently pinned checkpoint."
     :chainEvidence.status==="not_preserved"
      ?"The active audit chain could not be preserved ("+(chainEvidence.category||"unknown")+"). Keep the application stopped and make a separate filesystem-level copy before attempting recovery."
      :"No damaged audit-chain file was present to preserve.";
    section.append(explanation);
    if(chainEvidence.filename){
     const detail=document.createElement("p");detail.className="muted";
     detail.textContent=chainEvidence.filename+" · "+(chainEvidence.size_bytes??"unknown")+" bytes · SHA-256 "+(chainEvidence.sha256||"unavailable");
     section.append(detail);
    }
    evidenceRoot.append(section);
   }
   const pending=outbox.pending;
   if(outbox.status==="unavailable"&&outbox.process_lock==="unavailable")checkpointDeliveryStatus.textContent="Outbox ownership lock unavailable · another process may already own this data directory, or the lock file is unsafe. Do not start a second writer or attempt restore; stop the other process and inspect the lock file before restarting.";
   else if(outbox.status==="unavailable")checkpointDeliveryStatus.textContent="Outbox unavailable · "+(outbox.category||"unknown")+" · delivery is fail-closed. A verified external backup can now be previewed and restored below; the unreadable active file is preserved as evidence before replacement.";
   else if(outbox.status==="degraded"&&outbox.checkpoint_integrity_degraded===true)checkpointDeliveryStatus.textContent="Checkpoint integrity mismatch · at least one retained outbox checkpoint does not match the active local recovery-audit chain. Delivery and mutations are blocked. Preserve both stores and investigate; do not edit or delete either file to clear this warning.";
   else if(outbox.status==="degraded"&&outbox.storage_degraded===true)checkpointDeliveryStatus.textContent="Outbox storage persistence failed · in-memory and on-disk state may differ. "+(outbox.delivery_outcome_uncertain===true?"The remote receiver may already have accepted the last checkpoint while local acknowledgement was not durably recorded; delivery is at-least-once and the receiver must deduplicate checkpoint IDs. ":"")+"Backup export, restore and delivery are blocked. Keep the process stopped and restart only after inspecting the outbox and filesystem.";
   else if(outbox.status==="degraded")checkpointDeliveryStatus.textContent="Outbox restore durability uncertain · preserve active evidence and restart only after inspecting storage. Mutations and delivery are blocked.";
   else if(outbox.status==="restored_restart_required")checkpointDeliveryStatus.textContent="Verified backup installed over the unavailable outbox. Restart the backend before delivery resumes; no checkpoint was sent or replayed by restore.";
   else if(!publisher.configured)checkpointDeliveryStatus.textContent="Not configured · set the HTTPS receiver URL and HMAC secret in the private environment file.";
   else checkpointDeliveryStatus.textContent=(pending
     ?"Pending · attempt "+pending.attempts+" · next retry "+pending.next_attempt_at
     :"No pending checkpoint")
    +" · retained delivery history "+(outbox.history_retained||0)
    +(publisher.last_sequence!==null&&publisher.last_sequence!==undefined?" · last delivered sequence "+publisher.last_sequence:"")
    +(publisher.last_success_at?" · last success "+publisher.last_success_at:"")
    +(pending?.last_error_category?" · last error "+pending.last_error_category:"")
    +(outbox.in_flight?" · delivery in progress":"")
    +(outbox.restart_required?" · restart required before delivery resumes":"");
   checkpointDeliveryStatus.textContent+=" · Trusted chain anchor: "+(anchor.status==="pinned"?"sequence "+anchor.sequence+" · "+String(anchor.head||"").slice(0,16)+"…":anchor.status==="not_pinned"?"not yet established":anchor.status||"unavailable")
    +(anchorVerification.status==="stale"?" · STALE: "+(anchorVerification.records_since_checkpoint||0)+" newer audit records; rotate checkpoint":anchorVerification.status==="verified"?" · current head verified":anchorVerification.status==="mismatch"?" · CHECKPOINT MISMATCH":"");
   const historySummary={
    synchronized:"rotation history and active anchor agree",
    prepared_rotation_pending_anchor_replace:"INTERRUPTED ROTATION: history contains a newer prepared checkpoint than the active anchor; preserve both files and reconcile before further pinning",
    prepared_rotation_anchor_missing:"history exists but active anchor is missing; inspect recovery evidence and externally retained checkpoints",
    legacy_anchor_not_in_history:"active anchor predates append-only history; no rotation history entry exists for it",
    active_anchor_not_in_history:"active anchor is not represented in rotation history; investigate possible restore or history loss",
    history_tail_behind_active_anchor:"rotation history is behind the active anchor; history may be incomplete",
    audit_chain_mismatch:"one or more historical checkpoints no longer match the active audit chain",
    empty:"no checkpoint history or active anchor exists",
    history_or_anchor_unavailable:"history or active anchor could not be validated"
   }[anchorHistory.status]||"history reconciliation status unavailable";
   checkpointDeliveryStatus.textContent+=" · Checkpoint history: "+historySummary+" ("+(anchorHistory.history_entries??0)+" entries)";
   const coordinatedInspection=$("actions-recovery-coordinated-inspection");
   if(coordinatedInspection){
    const inspection=state.coordinated_recovery_inspection||{};
    coordinatedInspection.textContent=inspection.disposition
     ? JSON.stringify({
        disposition:inspection.disposition,
        transaction:inspection.transaction,
        components:inspection.components,
        automatic_resume:inspection.automatic_resume,
        automatic_repair:inspection.automatic_repair,
        replayed:inspection.replayed,
        guidance:inspection.guidance
       },null,2)
     : "Transaction inspection is unavailable.";
   }
   const coordinated=state.coordinated_recovery||{};
   if(coordinated.status==="applying"||coordinated.status==="failed"||coordinated.status==="unavailable"){
    checkpointDeliveryStatus.textContent+=" · COORDINATED RECOVERY "+coordinated.status.toUpperCase()+" · checkpoint delivery is blocked. Keep the application stopped, preserve all stores and evidence, and resolve the transaction before restarting normal operation.";
   }else if(coordinated.status==="completed"&&coordinated.restart_required===true){
    checkpointDeliveryStatus.textContent+=" · Coordinated recovery completed in this process; backend restart is required before normal operation.";
   }else if(coordinated.status==="completed"){
    checkpointDeliveryStatus.textContent+=" · Last coordinated recovery completed and its restart boundary has been crossed.";
   }

   const outboxIntegrityRestoreAllowed=outbox.status==="degraded"&&outbox.checkpoint_integrity_degraded===true&&outbox.storage_degraded!==true&&outbox.recovery_required!==true;
   const outboxMutationBlocked=(outbox.status==="degraded"&&!outboxIntegrityRestoreAllowed)||outbox.status==="restored_restart_required"||outbox.process_lock==="unavailable";
   if(checkpointDeliveryRetry)checkpointDeliveryRetry.disabled=!publisher.configured||outbox.status!=="healthy"||outbox.restart_required===true;
   if(outboxExportButton)outboxExportButton.disabled=(outbox.status!=="healthy"&&!outboxIntegrityRestoreAllowed)||outbox.process_lock==="unavailable";
   if(outboxPreviewButton)outboxPreviewButton.disabled=outboxMutationBlocked;
   if(outboxRestoreButton)outboxRestoreButton.disabled=outboxMutationBlocked||!validatedOutboxBackup||!validatedOutboxPreview;
   const deadLetterRoot=$("actions-recovery-checkpoint-dead-letter");
   if(deadLetterRoot){
    deadLetterRoot.replaceChildren();
    const exhausted=(outbox.history||[]).filter(item=>item.state==="exhausted");
    if(exhausted.length){
     const heading=document.createElement("strong");heading.textContent="Exhausted deliveries · operator review required";deadLetterRoot.append(heading);
     for(const item of exhausted){
      const row=document.createElement("div");row.className="row";row.style.gap="8px";row.style.margin="6px 0";
      const detail=document.createElement("span");detail.className="muted";
      detail.textContent="Sequence "+item.checkpoint.sequence+" · attempts "+item.attempts+" · "+(item.last_error_category||"unknown error")+" · "+item.checkpoint.checkpoint_id;
      const button=document.createElement("button");button.type="button";button.textContent="Requeue";button.disabled=outbox.status!=="healthy"||outbox.restart_required===true;
      button.addEventListener("click",async()=>{
       if(!window.confirm("Requeue this exhausted checkpoint for a fresh bounded delivery cycle? The checkpoint is unchanged; this does not alter the audit chain."))return;
       button.disabled=true;
       try{
        await api("/api/v1/actions/invocations/recovery-audit/checkpoint/delivery/requeue",{method:"POST",body:JSON.stringify({confirmation:"REQUEUE_EXHAUSTED_RECOVERY_CHECKPOINT",checkpoint_id:item.checkpoint.checkpoint_id})});
        await refreshCheckpointDeliveryStatus();
       }catch(error){detail.textContent+=" · Requeue failed: "+error.message;button.disabled=false}
      });
      row.append(detail,button);deadLetterRoot.append(row);
     }
    }
   }
  }catch(error){checkpointDeliveryStatus.textContent="Delivery status unavailable: "+error.message}
 };
 checkpointDeliveryRetry?.addEventListener("click",async()=>{
  if(!window.confirm("Retry delivery of the latest verified recovery-audit checkpoint to the configured external HTTPS receiver?"))return;
  checkpointDeliveryRetry.disabled=true;
  if(checkpointDeliveryStatus)checkpointDeliveryStatus.textContent="Delivering latest checkpoint…";
  try{
   await api("/api/v1/actions/invocations/recovery-audit/checkpoint/delivery/retry",{
    method:"POST",body:JSON.stringify({confirmation:"RETRY_EXTERNAL_CHECKPOINT_DELIVERY"})
   });
   await refreshCheckpointDeliveryStatus();
  }catch(error){if(checkpointDeliveryStatus)checkpointDeliveryStatus.textContent="Checkpoint delivery retry failed: "+error.message}
  finally{checkpointDeliveryRetry.disabled=false}
 });

 const outboxExportButton=$("actions-recovery-outbox-export");
 const outboxExportStatus=$("actions-recovery-outbox-export-status");
 const outboxInput=$("actions-recovery-outbox-backup-input");
 const outboxPreviewButton=$("actions-recovery-outbox-preview");
 const outboxRestoreButton=$("actions-recovery-outbox-restore");
 const outboxRestoreStatus=$("actions-recovery-outbox-restore-status");
 const outboxPreviewResult=$("actions-recovery-outbox-preview-result");
 let validatedOutboxBackup=null,validatedOutboxPreview=null;
 outboxExportButton?.addEventListener("click",async()=>{
  outboxExportButton.disabled=true;
  if(outboxExportStatus)outboxExportStatus.textContent="Exporting verified outbox…";
  try{
   const backup=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/backup");
   const blob=new Blob([JSON.stringify(backup,null,2)],{type:"application/json"});
   const url=URL.createObjectURL(blob),link=document.createElement("a");
   link.href=url;link.download="recovery-checkpoint-outbox-backup.json";
   document.body.append(link);link.click();link.remove();URL.revokeObjectURL(url);
   if(outboxExportStatus)outboxExportStatus.textContent="Backup exported. Store it separately from the application data volume.";
  }catch(error){if(outboxExportStatus)outboxExportStatus.textContent="Outbox export failed: "+error.message}
  finally{outboxExportButton.disabled=false}
 });
 const clearOutboxRestorePreview=()=>{
  validatedOutboxBackup=null;validatedOutboxPreview=null;
  if(outboxRestoreButton)outboxRestoreButton.disabled=true;
  if(outboxPreviewResult)outboxPreviewResult.textContent="";
 };
 outboxInput?.addEventListener("input",clearOutboxRestorePreview);
 outboxPreviewButton?.addEventListener("click",async()=>{
  outboxPreviewButton.disabled=true;clearOutboxRestorePreview();
  if(outboxRestoreStatus)outboxRestoreStatus.textContent="Validating backup and comparing with active outbox…";
  try{
   let backup;try{backup=JSON.parse(outboxInput.value)}catch(_){throw new Error("Backup must be valid JSON.")}
   const preview=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore/preview",{
    method:"POST",body:JSON.stringify({backup})
   });
   validatedOutboxBackup=backup;validatedOutboxPreview=preview;
   if(outboxPreviewResult)outboxPreviewResult.textContent=JSON.stringify(preview,null,2);
   if(outboxRestoreButton)outboxRestoreButton.disabled=false;
   if(outboxRestoreStatus)outboxRestoreStatus.textContent="Backup integrity and schema verified. Review the preview before restoring.";
  }catch(error){if(outboxRestoreStatus)outboxRestoreStatus.textContent="Outbox restore preview failed: "+error.message}
  finally{outboxPreviewButton.disabled=false}
 });
 outboxRestoreButton?.addEventListener("click",async()=>{
  if(!validatedOutboxBackup||!validatedOutboxPreview)return;
  const preview=validatedOutboxPreview;
  const activeDescription=preview.active_outbox_state==="unavailable"
   ?(preview.active_file_exists?"the unreadable active file (SHA-256 "+preview.active_sha256+")":"no existing active outbox file")
   :("active revision "+preview.active_revision);
  const summary="Restore checkpoint outbox backup revision "+preview.backup_revision+" over "+activeDescription+"?\
"+
   "Backup history entries: "+preview.backup_history_count+". Pending checkpoint in backup: "+(preview.backup_pending?"yes":"no")+".\
"+
   "The current bytes will be preserved as a private evidence file before replacement when a file exists. Restore does not send or replay pending delivery; a backend restart is required.";
  if(!window.confirm(summary))return;
  outboxRestoreButton.disabled=true;
  if(outboxRestoreStatus)outboxRestoreStatus.textContent="Preserving active outbox and installing validated backup…";
  try{
   const result=await api("/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore",{
    method:"POST",body:JSON.stringify({
     backup:validatedOutboxBackup,preview_id:preview.preview_id,
     confirmation:"RESTORE_VALIDATED_CHECKPOINT_OUTBOX"
    })
   });
   if(outboxPreviewResult)outboxPreviewResult.textContent=JSON.stringify(result,null,2);
   const activeBackup=result.active_backup;
   if(outboxRestoreStatus)outboxRestoreStatus.textContent="Restored. "+(activeBackup?("Active outbox evidence: "+activeBackup.filename+" · SHA-256 "+activeBackup.sha256+". "):"There was no pre-existing active outbox file to preserve. " )+"Pending delivery was not replayed; restart required.";
   clearOutboxRestorePreview();
   await refreshCheckpointDeliveryStatus();
  }catch(error){
   if(outboxRestoreStatus)outboxRestoreStatus.textContent="Outbox restore failed: "+error.message;
   outboxRestoreButton.disabled=false;
  }
 });
 void refreshCheckpointDeliveryStatus();
 $("actions-invocation-recovery-audit-refresh")?.addEventListener("click",()=>void refreshInvocationRecoveryAudit());
 $("actions-moderation-audit-refresh")?.addEventListener("click",()=>void refreshModerationAudit());
 document.querySelector('[data-workspace-panel-link="actions-history"]')?.addEventListener("click",()=>void refreshModerationAudit());
 document.querySelector('[data-workspace-panel-link="actions-history"]')?.addEventListener("click",()=>void refreshInvocationRecoveryAudit());
 document.querySelector('[data-workspace-panel-link="actions-history"]')?.addEventListener("click",()=>void refreshCheckpointDeliveryStatus());

 // Native queue and pending-job inspection. Enqueue remains runtime-owned;
 // this UI only controls queues and cancels jobs already submitted internally.
 const queueRoot=$("actions-queue-list"),pendingRoot=$("actions-pending-list");
 const queueStatus=$("actions-queues-status"),pendingStatus=$("actions-pending-status");
 const appendText=(parent,text,className)=>{
  const node=document.createElement("span");node.textContent=text;if(className)node.className=className;parent.append(node);return node;
 };
 const healthRoot=$("actions-runtime-health");
 const refreshNativeHealth=async()=>{
  if(!healthRoot)return;
  healthRoot.textContent="Checking runtime health…";
  try{
   const health=await api("/api/v1/actions/health");
   healthRoot.replaceChildren();
   const scheduler=health.scheduler||{},history=health.history||{};
   const line=(label,value)=>{
    const row=document.createElement("div");row.className="muted";
    const strong=document.createElement("strong");strong.textContent=label+": ";row.append(strong);
    row.append(document.createTextNode(String(value)));healthRoot.append(row);
   };
   line("Scheduler",scheduler.status||"unknown");
   const timers=health.timers||{};
   line("Timer scheduler",timers.status||"unknown");
   line("Timer restart policy",timers.restart_policy||"unknown");
   line("Missed ticks",timers.missed_tick_policy||"unknown");
   line("Persisted deadlines",timers.deadlines_persisted===true?"yes":"no — full interval after start");
   line("Tracked timer triggers",timers.tracked_triggers??0);
   line("Timer ticks skipped (action already active)",timers.skipped_overlaps??0);
   line("Timer polling",timers.poll_seconds??"—");
   if(timers.last_error)line("Last timer error",timers.last_error);
   if(Array.isArray(timers.next_fires)){
    for(const timer of timers.next_fires){
     line("Next timer",String(timer.action_id||"action")+" / "+String(timer.trigger_id||"trigger")+" in "+(timer.next_fire_in_seconds??"—")+"s (jitter "+(timer.jitter_seconds??0)+"s)");
    }
    if(timers.next_fires_truncated)line("Timer diagnostics","Additional timers omitted from this bounded view.");
   }
   if(scheduler.lifecycle&&scheduler.lifecycle!==scheduler.status)line("Scheduler lifecycle",scheduler.lifecycle);
   line("Queues",scheduler.queue_count??0);
   line("Workload",(scheduler.pending_jobs??0)+" pending · "+(scheduler.running_jobs??0)+" running · "+(scheduler.paused_queues??0)+" paused");
   if(Array.isArray(scheduler.queues)){
    for(const queue of scheduler.queues){
     line("Queue "+String(queue.id||"unknown"),
      String(queue.status||"unknown")+" · "+(queue.pending??0)+" pending / "+(queue.capacity??0)+
      " capacity ("+(queue.pending_capacity_percent??0)+"%) · "+(queue.running??0)+" running / "+
      (queue.workers??0)+" workers · oldest pending "+(queue.oldest_pending_age_seconds??0)+"s");
    }
   }
   line("Oldest jobs","pending "+(scheduler.oldest_pending_age_seconds??0)+"s · running "+(scheduler.oldest_running_age_seconds??0)+"s");
   line("Long-running jobs",(scheduler.pending_over_120_seconds??0)+" pending over 120s · "+(scheduler.running_over_300_seconds??0)+" running over 300s");
   line("Worker threads",(scheduler.worker_threads_alive??0)+" / "+(scheduler.worker_threads_expected??0)+" alive");
   line("Shutdown state",scheduler.shutdown_incomplete?"Incomplete — workers still alive":(scheduler.lifecycle==="stopped"?"Stopped":"Active"));
   line("Shutdown wait",scheduler.last_shutdown_wait_timed_out?"A previous wait timed out":"No timeout recorded");
   line("Queue shutdown mode",scheduler.draining?"Draining pending jobs":"Cancel pending jobs on shutdown");
   line("Job retention",(scheduler.retained_job_records??0)+" / "+(scheduler.retention_capacity??2000)+" records");
   line("Invocation journal",scheduler.invocation_journal_enabled===true?(scheduler.invocation_journal_degraded===true?"Degraded — new actions are blocked if durable admission fails":"Enabled and healthy"):"Disabled");
   if(scheduler.invocation_journal_recovery_requires_restart===true){line("Journal recovery","RESTART REQUIRED — repair or restore the journal, then restart the application. New actions remain blocked; interrupted invocations will not be replayed.");const warning=document.createElement("p");warning.className="warning";warning.setAttribute("role","alert");warning.textContent="The invocation journal is unavailable or degraded. A file repair alone does not restore action execution. Restart the application after verifying the journal; pending/running records will be reconciled as interrupted, never replayed.";healthRoot.append(warning);}
   if(Array.isArray(scheduler.degraded_reasons)&&scheduler.degraded_reasons.length)line("Scheduler warnings",scheduler.degraded_reasons.join(", "));
   line("History persistence",history.status||"unknown");
   line("History writes",(history.write_attempts??0)+" attempts · "+(history.write_failures??0)+" failures");
   if(history.last_success_at)line("Last history write",history.last_success_at);
   if(history.last_failure_at)line("Last history failure",history.last_failure_at+" ("+(history.last_failure_category||"unknown")+")");
  }catch(error){healthRoot.textContent="Runtime health unavailable: "+error.message}
 };
 const refreshNativeQueues=async()=>{
  if(!queueRoot)return;
  if(queueStatus)queueStatus.textContent="Loading…";
  void refreshNativeHealth();
  try{
   const data=await api("/api/v1/actions/queues");
   const recoveryNode=document.getElementById("actions-queue-policy-recovery");
   if(recoveryNode){
    try{
     const recovery=await api("/api/v1/actions/queues/policy-health");
     const labels={healthy:"Saved queue policies restored successfully.",not_configured:"No saved queue policies; scheduler defaults are active.",not_checked:"Queue policy recovery has not been checked.",reset_pending_restart:"Saved queue policies reset; restart the runtime to apply defaults.",recovery_error:"Saved queue policies could not be restored ("+(recovery.category||"unknown error")+"). Scheduler defaults may be active."};
     const driftLines=Array.isArray(recovery.drift)?recovery.drift:[];
     const driftLabel=recovery.drift_status==="detected"
      ? "Policy drift detected ("+(recovery.drift_count??driftLines.length)+")."
      : recovery.drift_status==="clear"?"Saved and live queue policies match."
      : recovery.drift_status==="unavailable"?"Policy drift check unavailable; saved policy could not be read safely."
      : recovery.drift_status==="not_checked"?"Policy drift will be checked when the runtime is active.":"";
     const driftDetails=driftLines.map(item=>item.queue_id+": "+item.kind+" ["+(Array.isArray(item.fields)?item.fields.join(", "):"") +"]");
     recoveryNode.textContent=[labels[recovery.status]||"Queue policy recovery status is unknown.",driftLabel,...driftDetails].filter(Boolean).join(" ");
     recoveryNode.dataset.status=recovery.status||"unknown";
     recoveryNode.dataset.driftStatus=recovery.drift_status||"unknown";
     const canRepair=recovery.drift_status==="detected"&&recovery.status!=="recovery_error";
     const applySavedButton=$("actions-queue-policy-apply-saved");
     if(applySavedButton){
      applySavedButton.hidden=!canRepair;
      applySavedButton.onclick=async()=>{
       applySavedButton.disabled=true;
       try{
        const result=await api("/api/v1/actions/queues/policy-preview?direction=saved_to_runtime");
        const plan=result.preview;
        if(result.drift_status!=="detected"||!plan.change_count){recoveryNode.textContent="No queue policy drift remains to repair.";await refreshNativeQueues();return}
        const describe=value=>value===null||value===undefined?"(new)":String(value);
        const lines=plan.changes.map(item=>item.queue_id+" — "+item.operation+": "+item.fields.map(change=>change.field+" "+describe(change.before)+" → "+describe(change.after)).join("; ")+" (pending "+item.pending+", running "+item.running+", paused "+(item.paused?"yes":"no")+")");
        const busy=plan.blocked_queue_ids.length?"
Queues currently busy: "+plan.blocked_queue_ids.join(", "):"";
        const detail="Preview — make SAVED policies authoritative?

"+lines.join("
")+
         "

Affected queues: "+plan.change_count+busy+
         "

This changes the live scheduler only. Saved settings remain unchanged."+
         (plan.requires_idle_queues?"
Every affected queue must be idle before changes can be applied.":"");
        if(!window.confirm(detail))return;
        await api("/api/v1/actions/queues/policy-apply-saved",{method:"POST",body:JSON.stringify({confirmation:"APPLY_SAVED_QUEUE_POLICIES",preview_id:result.preview_id})});
        if(queueStatus)queueStatus.textContent="Saved queue policies applied to the live scheduler.";
        await refreshNativeQueues();
       }catch(error){recoveryNode.textContent="Applying saved policies failed: "+error.message}
       finally{applySavedButton.disabled=false}
      };
     }
     const adoptLiveButton=$("actions-queue-policy-adopt-live");
     if(adoptLiveButton){
      adoptLiveButton.hidden=!canRepair;
      adoptLiveButton.onclick=async()=>{
       adoptLiveButton.disabled=true;
       try{
        const result=await api("/api/v1/actions/queues/policy-preview?direction=live_to_saved");
        const plan=result.preview;
        if(result.drift_status!=="detected"||!plan.change_count){recoveryNode.textContent="No queue policy drift remains to repair.";await refreshNativeQueues();return}
        const describe=value=>value===null||value===undefined?"(removed)":String(value);
        const lines=plan.changes.map(item=>item.queue_id+" — "+item.operation+": "+item.fields.map(change=>change.field+" "+describe(change.before)+" → "+describe(change.after)).join("; ")+" (pending "+item.pending+", running "+item.running+", paused "+(item.paused?"yes":"no")+")");
        const detail="Preview — make LIVE policies authoritative?

"+lines.join("
")+
         "

Affected saved queue policies: "+plan.change_count+
         "

This overwrites saved policies with the live scheduler values. The running scheduler will not change.";
        if(!window.confirm(detail))return;
        await api("/api/v1/actions/queues/policy-adopt-live",{method:"POST",body:JSON.stringify({confirmation:"ADOPT_LIVE_QUEUE_POLICIES",preview_id:result.preview_id})});
        if(queueStatus)queueStatus.textContent="Live queue policies saved as authoritative.";
        await refreshNativeQueues();
       }catch(error){recoveryNode.textContent="Saving live policies failed: "+error.message}
       finally{adoptLiveButton.disabled=false}
      };
     }
     const reconcileButton=$("actions-queue-policy-reconcile");
     if(reconcileButton){
      reconcileButton.hidden=recovery.status!=="recovery_error"||recovery.category!=="live_persistence_mismatch";
      reconcileButton.onclick=async()=>{
       if(!window.confirm("Apply the saved queue policies to the running scheduler without restarting? Every affected queue must be idle. No saved settings will be changed."))return;
       reconcileButton.disabled=true;
       try{
        await api("/api/v1/actions/queues/policy-reconcile",{method:"POST",body:JSON.stringify({confirmation:"RECONCILE_SAVED_QUEUE_POLICIES"})});
        if(queueStatus)queueStatus.textContent="Saved queue policies reconciled with the running scheduler.";
        await refreshNativeQueues();
       }catch(error){recoveryNode.textContent="Queue policy reconciliation failed: "+error.message}
       finally{reconcileButton.disabled=false}
      };
     }
     const resetButton=$("actions-queue-policy-reset");
     if(resetButton){
      resetButton.hidden=recovery.status!=="recovery_error";
      resetButton.onclick=async()=>{
       if(!window.confirm("This replaces the saved queue policy document with an empty, safe default policy. Custom saved queue capacities and shares will be lost. The runtime must be restarted before defaults are guaranteed active. Continue?"))return;
       resetButton.disabled=true;
       try{
        await api("/api/v1/actions/queues/policy-reset",{method:"POST",body:JSON.stringify({confirmation:"RESET_SAVED_QUEUE_POLICIES"})});
        recoveryNode.textContent="Saved queue policies reset. Restart the runtime to apply scheduler defaults.";
        recoveryNode.dataset.status="reset_pending_restart";
        resetButton.hidden=true;
       }catch(error){recoveryNode.textContent="Queue policy reset failed: "+error.message}
       finally{resetButton.disabled=false}
      };
     }
    }catch(error){recoveryNode.textContent="Queue policy recovery diagnostics unavailable: "+error.message}
   }
   queueRoot.replaceChildren();
   for(const queue of Array.isArray(data.queues)?data.queues:[]){
    const card=document.createElement("section");card.className="card";card.style.margin="8px 0";
    const title=document.createElement("strong");title.textContent=queue.id;card.append(title);
    appendText(card," · "+(queue.paused?"Paused":"Running")+" · "+queue.pending+" pending · "+queue.running+" running · capacity "+queue.capacity+" · workers "+queue.workers,"muted");
    const button=document.createElement("button");button.type="button";button.className="secondary";button.textContent=queue.paused?"Resume":"Pause";
    button.addEventListener("click",async()=>{
     button.disabled=true;
     try{await api("/api/v1/actions/queues/"+(queue.paused?"resume":"pause"),{method:"POST",body:JSON.stringify({queue_id:queue.id})});await refreshNativeQueues();await refreshNativePending()}
     catch(error){if(queueStatus)queueStatus.textContent="Queue update failed: "+error.message}
     finally{button.disabled=false}
    });
    const policy=document.createElement("div");policy.className="row";policy.style.gap="8px";policy.style.marginTop="8px";
    appendText(policy,"Action slot share "+(queue.action_capacity_percent??25)+"% · worker share "+(queue.action_worker_percent??50)+"%","muted");
    const configure=document.createElement("button");configure.type="button";configure.className="secondary";configure.textContent="Configure policy";
    configure.addEventListener("click",async()=>{
     const slotRaw=window.prompt("Maximum share of this queue's pending + running slots for one action (1–100%).",String(queue.action_capacity_percent??25));
     if(slotRaw===null)return;
     const workerRaw=window.prompt("Maximum share of this queue's workers for one action (1–100%).",String(queue.action_worker_percent??50));
     if(workerRaw===null)return;
     const slots=Number(slotRaw),workers=Number(workerRaw);
     if(!/^\\d+$/.test(slotRaw.trim())||!/^\\d+$/.test(workerRaw.trim())||!Number.isInteger(slots)||!Number.isInteger(workers)||slots<1||slots>100||workers<1||workers>100){if(queueStatus)queueStatus.textContent="Both shares must be whole percentages from 1 to 100.";return}
     configure.disabled=true;
     try{
      await api("/api/v1/actions/queues/configure",{method:"POST",body:JSON.stringify({queue_id:queue.id,action_capacity_percent:slots,action_worker_percent:workers})});
      if(queueStatus)queueStatus.textContent="Queue policy updated.";
      await refreshNativeQueues();
     }catch(error){if(queueStatus)queueStatus.textContent="Queue policy update failed: "+error.message}
     finally{configure.disabled=false}
    });
    policy.append(configure);card.append(policy);
    card.append(button);queueRoot.append(card);
   }
   if(!queueRoot.childElementCount)queueRoot.textContent="No queues are configured.";
   if(queueStatus)queueStatus.textContent="Queue status refreshed.";
  }catch(error){if(queueStatus)queueStatus.textContent="Queue status unavailable: "+error.message}
 };
 const refreshNativePending=async()=>{
  if(!pendingRoot)return;
  if(pendingStatus)pendingStatus.textContent="Loading…";
  try{
   const data=await api("/api/v1/actions/queues");
   const jobs=Array.isArray(data.jobs)?data.jobs.filter(job=>["pending","running"].includes(job.status)):[];
   pendingRoot.replaceChildren();
   if(!jobs.length)pendingRoot.textContent="No pending or running native action executions.";
   for(const job of jobs){
    const row=document.createElement("section");row.className="card";row.style.margin="8px 0";
    const title=document.createElement("strong");title.textContent=job.action_id||"Unknown action";row.append(title);
    appendText(row," · "+job.status+" · queue "+job.queue_id,"muted");
    if(job.status==="running"&&job.progress){
     const progress=document.createElement("div");progress.className="muted";
     const depth=Number(job.progress.depth||0);
     const elapsed=Number(job.elapsed_seconds||0).toFixed(1);
     const stepElapsed=Number(job.progress.step_elapsed_seconds||0).toFixed(1);
     progress.textContent="Current sub-action: "+(job.progress.step_name||job.progress.step_type||"Unknown")+" · "+job.progress.state+" · step "+stepElapsed+"s · action "+elapsed+"s"+(depth?" · nested depth "+depth:"");
     row.append(progress);
    }
    const id=document.createElement("div");id.className="muted";id.textContent="Job "+job.id;row.append(id);
    if(job.status==="pending"||job.status==="running"){
     const cancel=document.createElement("button");cancel.type="button";cancel.className="danger";cancel.textContent="Cancel";
     cancel.addEventListener("click",async()=>{
      cancel.disabled=true;
      try{await api("/api/v1/actions/pending/cancel",{method:"POST",body:JSON.stringify({job_id:job.id})});await refreshNativePending();await refreshNativeQueues()}
      catch(error){if(pendingStatus)pendingStatus.textContent="Cancellation failed: "+error.message;cancel.disabled=false}
     });
     row.append(cancel);
    }
    pendingRoot.append(row);
   }
   if(pendingStatus)pendingStatus.textContent=jobs.length+" active job(s).";
  }catch(error){if(pendingStatus)pendingStatus.textContent="Pending jobs unavailable: "+error.message}
 };
 const invocationRoot=$("actions-invocations-list"),invocationStatus=$("actions-invocations-status"),acknowledgeInvocationsButton=$("actions-invocations-acknowledge"),restorePreviewButton=$("actions-invocations-restore-preview"),createCandidateButton=$("actions-invocations-create-candidate"),restorePreviewResult=$("actions-invocations-restore-preview-result");
 let restoreEvidenceFilename=null;
 window.addEventListener("journal-candidate-created",event=>{const filename=event.detail?.filename;if(typeof filename!=="string")return;restoreEvidenceFilename=filename;if(createCandidateButton)createCandidateButton.hidden=true;if(restorePreviewButton){restorePreviewButton.hidden=false;restorePreviewButton.disabled=false;restorePreviewButton.textContent="Validate selected backup candidate";}if(restorePreviewResult)restorePreviewResult.textContent="A separate candidate was created from a checksum-verified forensic backup. Validate its schema and review the preview before any installation.";});
 const refreshNativeInvocations=async()=>{
  if(!invocationRoot)return;
  if(invocationStatus)invocationStatus.textContent="Loading durable invocation journal…";
  try{
   const data=await api("/api/v1/actions/invocations");
   invocationRoot.replaceChildren();
   if(data.status==="unavailable"){
    const warning=document.createElement("p");warning.className="muted";
    const labels={storage_unavailable:"Journal storage cannot currently be read or written (permissions, filesystem or I/O failure).",unsafe_or_invalid_document:"Journal file failed safety or integrity validation."};
    warning.textContent=(labels[data.category]||"Journal diagnostics are unavailable.")+" New action admissions are blocked. No automatic replay is performed. The original journal is never automatically replaced or deleted.";
    invocationRoot.append(warning);
    const evidence=data.evidence||{};
    const evidenceNote=document.createElement("p");evidenceNote.className="muted";
    if(evidence.status==="preserved"){
     restoreEvidenceFilename=typeof evidence.filename==="string"?evidence.filename:null;
     if(createCandidateButton)createCandidateButton.hidden=!restoreEvidenceFilename;
     if(restorePreviewButton)restorePreviewButton.hidden=true;
     evidenceNote.textContent="A private evidence copy was preserved as "+evidence.filename+" ("+evidence.size_bytes+" bytes, SHA-256 "+evidence.sha256+"). The original file remains untouched. Back up both before attempting manual repair.";
    }else if(evidence.status==="not_preserved"){
     restoreEvidenceFilename=null;
     if(createCandidateButton)createCandidateButton.hidden=true;
     if(restorePreviewButton)restorePreviewButton.hidden=true;
     evidenceNote.textContent="No evidence copy was created ("+(evidence.category||"reason unavailable")+"). The original file was not intentionally modified; preserve it manually before repair.";
    }else{
     restoreEvidenceFilename=null;
     if(restorePreviewButton)restorePreviewButton.hidden=true;
     evidenceNote.textContent="Evidence preservation was not attempted for this failure category. Do not replace or delete the original journal.";
    }
    warning.after(evidenceNote);
    renderPreRestoreBackupInventory(invocationRoot,data.recovery||{},data.category==="unsafe_or_invalid_document");
    const unavailableArtifacts=data.recovery?.orphaned_restore_temps||{};
    if(unavailableArtifacts.status==="detected"&&Array.isArray(unavailableArtifacts.items)&&unavailableArtifacts.items.length){
     const artifactNotice=document.createElement("div");artifactNotice.className="card";artifactNotice.style.margin="8px 0";
     const artifactTitle=document.createElement("strong");artifactTitle.textContent="Interrupted journal-restore temporary files detected ("+(unavailableArtifacts.count??unavailableArtifacts.items.length)+")";artifactNotice.append(artifactTitle);
     const artifactExplanation=document.createElement("p");artifactExplanation.className="muted";
     artifactExplanation.textContent="These files are unverified restore remnants, not active journals. They were not opened, promoted, deleted or modified. Preserve them for manual inspection; do not rename them into the active journal.";
     artifactNotice.append(artifactExplanation);
     if(unavailableArtifacts.truncated===true){
      const limitNote=document.createElement("p");limitNote.className="muted";
      limitNote.textContent="The inventory is capped at 16 entries; additional matching files may exist.";
      artifactNotice.append(limitNote);
     }
     for(const artifact of unavailableArtifacts.items){
      const detail=document.createElement("p");detail.className="muted";
      detail.textContent=String(artifact.filename||"Unknown file")+" · "+(artifact.size_bytes==null?"size unavailable":artifact.size_bytes+" bytes")+" · "+String(artifact.category||"unverified");
      artifactNotice.append(detail);
     }
     invocationRoot.append(artifactNotice);
    }else if(unavailableArtifacts.status==="unavailable"){
     const artifactNote=document.createElement("p");artifactNote.className="muted";
     artifactNote.textContent="Interrupted restore temporary-file inventory is unavailable. No cleanup or automatic recovery was attempted.";
     invocationRoot.append(artifactNote);
    }
    const unavailableCandidates=data.recovery?.orphaned_candidate_temps||{};
    if(unavailableCandidates.status==="detected"&&Array.isArray(unavailableCandidates.items)&&unavailableCandidates.items.length){
     const notice=document.createElement("div");notice.className="card";notice.style.margin="8px 0";
     const title=document.createElement("strong");title.textContent="Abandoned repair-candidate temporary files detected ("+(unavailableCandidates.count??unavailableCandidates.items.length)+")";notice.append(title);
     const explanation=document.createElement("p");explanation.className="muted";
     explanation.textContent="These hidden files may be incomplete copies from an interrupted candidate-creation operation. They are not valid repair candidates. They were not opened, promoted, deleted or modified. Preserve them for manual inspection; never rename them to a .candidate filename.";
     notice.append(explanation);
     if(unavailableCandidates.truncated===true){const limit=document.createElement("p");limit.className="muted";limit.textContent="The inventory is capped at 16 entries; additional matching files may exist.";notice.append(limit);}
     for(const artifact of unavailableCandidates.items){const detail=document.createElement("p");detail.className="muted";detail.textContent=String(artifact.filename||"Unknown file")+" · "+(artifact.size_bytes==null?"size unavailable":artifact.size_bytes+" bytes")+" · "+String(artifact.category||"unverified");notice.append(detail);}
     invocationRoot.append(notice);
    }else if(unavailableCandidates.status==="unavailable"){
     const note=document.createElement("p");note.className="muted";note.textContent="Abandoned candidate temporary-file inventory is unavailable. No cleanup or automatic recovery was attempted.";invocationRoot.append(note);
    }
    if(invocationStatus)invocationStatus.textContent="Journal unavailable · "+(data.category||"unknown cause");
    if(acknowledgeInvocationsButton)acknowledgeInvocationsButton.disabled=true;
    return;
   }
   const records=Array.isArray(data.records)?data.records:[];
   const interrupted=records.filter(item=>item.status==="interrupted");
   const unacknowledged=interrupted.filter(item=>!item.acknowledged_at);
   const recovery=data.recovery||{};
   const startup=document.createElement("p");startup.className="muted";
   if(recovery.initialization_complete===true){
    startup.textContent="Journal startup reconciliation completed at "+(recovery.initialized_at||"an unreported time")+". "+(recovery.status==="recovered"?(recovery.interrupted_count??0)+" prior invocation(s) were marked interrupted.":"No pending or running invocations required recovery.")+" Automatic replay: disabled.";
   }else{
    startup.textContent="Journal is readable, but startup reconciliation completion could not be verified.";
    startup.setAttribute("role","alert");
   }
   invocationRoot.append(startup);
   const idempotencyArchiveSection=document.createElement("section");
   idempotencyArchiveSection.className="card";
   idempotencyArchiveSection.style.margin="8px 0";
   const archiveHeading=document.createElement("strong");
   archiveHeading.textContent="External file-watcher idempotency archive";
   idempotencyArchiveSection.append(archiveHeading);
   const archiveHelp=document.createElement("p");
   archiveHelp.className="muted";
   archiveHelp.textContent="Export retained delivery identities and store the JSON backup outside this application's data directory. To test a backup, select a copy read back from that external storage and verify it against the current journal. Verification produces a fingerprinted receipt and never deletes identities or replays actions. A checksum is not a signature and this workflow cannot prove that storage is an independent failure domain.";
   idempotencyArchiveSection.append(archiveHelp);
   const archiveStatus=document.createElement("p");
   archiveStatus.className="muted";
   archiveStatus.setAttribute("role","status");
   archiveStatus.setAttribute("aria-live","polite");
   archiveStatus.textContent="Checking configured archive…";
   idempotencyArchiveSection.append(archiveStatus);
   const archiveControls=document.createElement("div");
   archiveControls.className="row";
   archiveControls.style.gap="8px";
   archiveControls.style.flexWrap="wrap";
   const archiveExportButton=document.createElement("button");
   archiveExportButton.type="button";
   archiveExportButton.className="secondary";
   archiveExportButton.textContent="Export idempotency archive";
   const archiveFile=document.createElement("input");
   archiveFile.type="file";
   archiveFile.accept="application/json,.json";
   archiveFile.setAttribute("aria-label","Select an externally stored idempotency archive backup");
   const archiveVerifyButton=document.createElement("button");
   archiveVerifyButton.type="button";
   archiveVerifyButton.className="secondary";
   archiveVerifyButton.textContent="Verify selected backup";
   archiveVerifyButton.disabled=true;
   archiveFile.addEventListener("change",()=>{archiveVerifyButton.disabled=!archiveFile.files?.length;});
   const archiveReceiptButton=document.createElement("button");
   archiveReceiptButton.type="button";
   archiveReceiptButton.className="secondary";
   archiveReceiptButton.textContent="Download verification receipt";
   archiveReceiptButton.disabled=true;
   let verifiedArchiveReceipt=null;
   archiveExportButton.addEventListener("click",async()=>{
    archiveExportButton.disabled=true;
    archiveStatus.textContent="Exporting retained idempotency identities…";
    try{
     const archive=await api("/api/v1/actions/invocations/idempotency-archive");
     const blob=new Blob([JSON.stringify(archive,null,2)+"\n"],{type:"application/json"});
     const url=URL.createObjectURL(blob);const link=document.createElement("a");
     link.href=url;link.download="action-idempotency-archive.json";link.click();
     setTimeout(()=>URL.revokeObjectURL(url),1000);
     archiveStatus.textContent="Exported "+archive.record_count+" identities · SHA-256 "+archive.sha256+". Store this file outside the application data directory.";
    }catch(error){archiveStatus.textContent="Archive export failed: "+error.message;}
    finally{archiveExportButton.disabled=false;}
   });
   archiveVerifyButton.addEventListener("click",async()=>{
    const file=archiveFile.files?.[0];if(!file)return;
    if(file.size>5*1024*1024){archiveStatus.textContent="Selected backup exceeds the 5 MB verification limit.";return;}
    archiveVerifyButton.disabled=true;archiveReceiptButton.disabled=true;verifiedArchiveReceipt=null;
    archiveStatus.textContent="Verifying the selected external backup against current retained identities…";
    try{
     const archiveText=await file.text();
     const result=await api("/api/v1/actions/invocations/idempotency-archive/verify",{method:"POST",body:archiveText});
     verifiedArchiveReceipt=result.verification_receipt||null;
     const receipt=result.verification_receipt||{};
     archiveStatus.textContent=(result.status==="verified"?"Backup verified":"Backup is incomplete")+" · "+(result.archive_records??0)+" archived · "+(result.current_identities??0)+" current · SHA-256 "+(receipt.archive_sha256||"unavailable")+". Retention remains disabled; no identities were removed or replayed.";
     archiveReceiptButton.disabled=!verifiedArchiveReceipt;
    }catch(error){archiveStatus.textContent="Backup verification failed: "+error.message;}
    finally{archiveVerifyButton.disabled=!archiveFile.files?.length;}
   });
   archiveReceiptButton.addEventListener("click",()=>{
    if(!verifiedArchiveReceipt)return;
    const blob=new Blob([JSON.stringify(verifiedArchiveReceipt,null,2)+"\n"],{type:"application/json"});
    const url=URL.createObjectURL(blob);const link=document.createElement("a");
    link.href=url;link.download="action-idempotency-archive-verification-receipt.json";link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
   });
   archiveControls.append(archiveExportButton,archiveFile,archiveVerifyButton,archiveReceiptButton);
   idempotencyArchiveSection.append(archiveControls);
   invocationRoot.append(idempotencyArchiveSection);
   void api("/api/v1/actions/invocations/idempotency-archive/status").then(status=>{
    if(status.status==="verified")archiveStatus.textContent="Configured archive verified · "+(status.archive_records??0)+" archived · "+(status.current_identities??0)+" current · SHA-256 "+(status.archive_sha256||"unavailable")+". Storage independence is not verified; retention remains disabled.";
    else if(status.status==="not_configured")archiveStatus.textContent="No configured external archive. Export a backup and configure ACTION_IDEMPOTENCY_ARCHIVE_PATH before using archive-backed lookup.";
    else archiveStatus.textContent="Configured archive status: "+String(status.status||"unavailable")+". New key lookups fail closed when configured archive integrity cannot be verified.";
   }).catch(error=>{archiveStatus.textContent="Configured archive status unavailable: "+error.message;});
   renderPreRestoreBackupInventory(invocationRoot,recovery);
   const orphaned=recovery.orphaned_restore_temps||{};
   const orphanNotice=document.createElement("div");
   orphanNotice.className="card";
   orphanNotice.style.margin="8px 0";
   if(orphaned.status==="detected"&&Array.isArray(orphaned.items)&&orphaned.items.length){
    const title=document.createElement("strong");
    title.textContent="Interrupted journal-restore temporary files detected ("+(orphaned.count??orphaned.items.length)+")";
    orphanNotice.append(title);
    const explanation=document.createElement("p");
    explanation.className="muted";
    explanation.textContent="These files may be remnants of a restore interrupted before atomic installation. They are unverified and are not active journals. They have not been opened, promoted, deleted or modified. Preserve them for manual inspection; do not rename them into the active journal.";
    orphanNotice.append(explanation);
    if(orphaned.truncated===true){
     const limitNote=document.createElement("p");limitNote.className="muted";
     limitNote.textContent="The inventory is capped at 16 entries; additional matching files may exist.";
     orphanNotice.append(limitNote);
    }
    for(const artifact of orphaned.items){
     const item=document.createElement("p");
     item.className="muted";
     item.textContent=String(artifact.filename||"Unknown file")+" · "+(artifact.size_bytes==null?"size unavailable":artifact.size_bytes+" bytes")+" · "+String(artifact.category||"unverified");
     orphanNotice.append(item);
    }
    invocationRoot.append(orphanNotice);
   }else if(orphaned.status==="unavailable"){
    const note=document.createElement("p");note.className="muted";
    note.textContent="Interrupted restore temporary-file inventory is unavailable. No cleanup or automatic recovery was attempted.";
    invocationRoot.append(note);
   }
   const candidateTemps=recovery.orphaned_candidate_temps||{};
   if(candidateTemps.status==="detected"&&Array.isArray(candidateTemps.items)&&candidateTemps.items.length){
    const notice=document.createElement("div");notice.className="card";notice.style.margin="8px 0";
    const title=document.createElement("strong");title.textContent="Abandoned repair-candidate temporary files detected ("+(candidateTemps.count??candidateTemps.items.length)+")";notice.append(title);
    const explanation=document.createElement("p");explanation.className="muted";
    explanation.textContent="These hidden files may be incomplete copies from an interrupted candidate-creation operation. They are not valid repair candidates. They were not opened, promoted, deleted or modified. Preserve them for manual inspection; never rename them to a .candidate filename.";
    notice.append(explanation);
    if(candidateTemps.truncated===true){const limit=document.createElement("p");limit.className="muted";limit.textContent="The inventory is capped at 16 entries; additional matching files may exist.";notice.append(limit);}
    for(const artifact of candidateTemps.items){const detail=document.createElement("p");detail.className="muted";detail.textContent=String(artifact.filename||"Unknown file")+" · "+(artifact.size_bytes==null?"size unavailable":artifact.size_bytes+" bytes")+" · "+String(artifact.category||"unverified");notice.append(detail);}
    invocationRoot.append(notice);
   }else if(candidateTemps.status==="unavailable"){
    const note=document.createElement("p");note.className="muted";note.textContent="Abandoned candidate temporary-file inventory is unavailable. No cleanup or automatic recovery was attempted.";invocationRoot.append(note);
   }
   const watcherEvents=records.filter(item=>typeof item.idempotency_key==="string"&&item.idempotency_key.startsWith("file-watcher:"));
   const watcherSection=document.createElement("section");watcherSection.className="card";watcherSection.style.margin="8px 0";
   const watcherHeading=document.createElement("strong");watcherHeading.textContent="File watcher delivery identities · "+watcherEvents.length+" retained";watcherSection.append(watcherHeading);
   const watcherExplanation=document.createElement("p");watcherExplanation.className="muted";
   watcherExplanation.textContent="These durable event identities prevent duplicate queue admission while their journal records are retained. An interrupted or pending-at-crash record has an unknown execution outcome and is never automatically replayed. Acknowledgement records review only; it does not retry or clear the identity.";
   watcherSection.append(watcherExplanation);
   for(const event of watcherEvents.slice(-100).reverse()){
    const item=document.createElement("p");item.className="muted";
    const digest=event.idempotency_key.slice("file-watcher:".length);
    item.textContent="Event "+digest.slice(0,16)+"… · "+event.status+" · action "+event.action_id+" · job "+event.job_id+(event.acknowledged_at?" · reviewed "+event.acknowledged_at:"");
    watcherSection.append(item);
   }
   if(watcherEvents.length>100){const cap=document.createElement("p");cap.className="muted";cap.textContent="Showing the latest 100 retained watcher identities; journal retains "+watcherEvents.length+".";watcherSection.append(cap);}
   invocationRoot.append(watcherSection);
   const archiveHistorySection=document.createElement("section");archiveHistorySection.className="card";archiveHistorySection.style.margin="8px 0";
   const archiveHistoryHeading=document.createElement("strong");archiveHistoryHeading.textContent="Archive-only invocation history";archiveHistorySection.append(archiveHistoryHeading);
   const archiveHistoryNote=document.createElement("p");archiveHistoryNote.className="muted";
   archiveHistoryNote.textContent="Read-only historical identities present in the verified external archive but absent from the active journal. Pending/running snapshots are shown as interrupted because their execution outcome is unknown. This view never restores, retries or replays work.";
   archiveHistorySection.append(archiveHistoryNote);
   const archiveReviewButton=document.createElement("button");archiveReviewButton.type="button";archiveReviewButton.textContent="Record review of archive-only history";
   const archiveReviewStatus=document.createElement("p");archiveReviewStatus.className="muted";
   archiveReviewButton.addEventListener("click",async()=>{
    archiveReviewButton.disabled=true;archiveReviewStatus.textContent="Recording review receipt in the recovery audit…";
    try{
     const receipt=await api("/api/v1/actions/invocations/idempotency-archive/review",{method:"POST",body:JSON.stringify({confirmation:"REVIEW_ARCHIVE_ONLY_HISTORY"})});
     archiveReviewStatus.textContent="Review receipt recorded · "+receipt.reviewed_count+" archive-only identities · audit sequence "+receipt.audit_sequence+" · SHA-256 "+receipt.archive_sha256+". No records were changed or replayed.";
    }catch(error){archiveReviewStatus.textContent="Review receipt failed: "+error.message}
    finally{archiveReviewButton.disabled=false}
   });
   archiveHistorySection.append(archiveReviewButton,archiveReviewStatus);
   const archiveExportButton=document.createElement("button");archiveExportButton.type="button";archiveExportButton.textContent="Export filtered review evidence (JSON)";
   const archiveExportStatus=document.createElement("p");archiveExportStatus.className="muted";
   archiveExportButton.addEventListener("click",async()=>{
    archiveExportButton.disabled=true;archiveExportStatus.textContent="Verifying and preparing filtered evidence export…";
    try{
     const params=new URLSearchParams({status:statusFilter.value,assessment:assessmentFilter.value});
     const evidence=await api("/api/v1/actions/invocations/idempotency-archive/history/export?"+params.toString());
     const blob=new Blob([JSON.stringify(evidence,null,2)],{type:"application/json"});
     const objectUrl=URL.createObjectURL(blob);const link=document.createElement("a");
     link.href=objectUrl;link.download="archive-only-review-"+new Date().toISOString().replace(/[:.]/g,"-")+".json";
     document.body.append(link);link.click();link.remove();URL.revokeObjectURL(objectUrl);
     archiveExportStatus.textContent="Exported "+evidence.record_count+" archive-only records and "+evidence.operator_assessments.length+" separate operator assessment(s). Archive and audit evidence remain unchanged.";
    }catch(error){archiveExportStatus.textContent="Export failed: "+error.message;}
    finally{archiveExportButton.disabled=false;}
   });
   archiveHistorySection.append(archiveExportButton,archiveExportStatus);
   const reviewExportFile=document.createElement("input");reviewExportFile.type="file";reviewExportFile.accept="application/json,.json";reviewExportFile.setAttribute("aria-label","Select an archive-only review evidence export to verify");
   const auditEvidenceFile=document.createElement("input");auditEvidenceFile.type="file";auditEvidenceFile.accept="application/json,.json";auditEvidenceFile.setAttribute("aria-label","Select a separately exported recovery audit chain");
   const auditEvidenceExportButton=document.createElement("button");auditEvidenceExportButton.type="button";auditEvidenceExportButton.className="secondary";auditEvidenceExportButton.textContent="Export recovery audit evidence";
   auditEvidenceExportButton.addEventListener("click",async()=>{
    auditEvidenceExportButton.disabled=true;reviewExportVerifyStatus.textContent="Exporting the verified recovery audit chain…";
    try{
     const response=await api("/api/v1/actions/invocations/recovery-audit/archive");
     const archive=response.archive;
     const blob=new Blob([JSON.stringify(archive,null,2)+"\\n"],{type:"application/json"});
     const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download="recovery-audit-chain-evidence.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
     reviewExportVerifyStatus.textContent="Exported "+archive.record_count+" audit records. Keep this file with the review export; it is hash-chain evidence, not a trusted signature.";
    }catch(error){reviewExportVerifyStatus.textContent="Audit evidence export failed: "+error.message;}
    finally{auditEvidenceExportButton.disabled=false;}
   });
   const reviewExportVerifyButton=document.createElement("button");reviewExportVerifyButton.type="button";reviewExportVerifyButton.textContent="Verify review export (preview)";reviewExportVerifyButton.disabled=true;
   const reviewExportVerifyStatus=document.createElement("p");reviewExportVerifyStatus.className="muted";
   reviewExportFile.addEventListener("change",()=>{reviewExportVerifyButton.disabled=!reviewExportFile.files?.length;reviewExportVerifyStatus.textContent="Selected file has not been verified. Verification is read-only and does not import it.";});
   reviewExportVerifyButton.addEventListener("click",async()=>{
    const file=reviewExportFile.files?.[0];if(!file)return;
    if(file.size>4*1024*1024){reviewExportVerifyStatus.textContent="Selected review export exceeds the 4 MB verification limit.";return;}
    reviewExportVerifyButton.disabled=true;reviewExportVerifyStatus.textContent="Checking export checksum, schema, record identities and matching audit assertions…";
    try{
     const raw=await file.text();let document;
     try{document=JSON.parse(raw);}catch(_){throw new Error("Selected file is not valid JSON.");}
     const auditFile=auditEvidenceFile.files?.[0];
     let requestBody=raw;
     if(auditFile){
      if(auditFile.size>4*1024*1024)throw new Error("Recovery audit evidence exceeds the 4 MB limit.");
      let auditArchive;try{auditArchive=JSON.parse(await auditFile.text());}catch(_){throw new Error("Selected audit evidence is not valid JSON.");}
      const checkpointText=typeof checkpointInput!=="undefined"?checkpointInput?.value?.trim():"";
      if(checkpointText){
       if(checkpointText.length>8192)throw new Error("Trusted checkpoint exceeds the 8 KB limit.");
       let trustedCheckpoint;try{trustedCheckpoint=JSON.parse(checkpointText);}catch(_){throw new Error("Trusted checkpoint is not valid JSON.");}
       requestBody=JSON.stringify({review_export:document,audit_archive:auditArchive,trusted_checkpoint:trustedCheckpoint});
      }else{
       requestBody=JSON.stringify({review_export:document,audit_archive:auditArchive});
      }
     }
     const result=await api("/api/v1/actions/invocations/idempotency-archive/history/export/verify",{method:"POST",body:requestBody});
     const trustLabel=result.trusted_checkpoint_matched
      ?"trusted checkpoint matched · sequence "+result.trusted_checkpoint_sequence+" · "+result.trusted_checkpoint_id
      :"no independent checkpoint supplied; hash-chain self-consistency only";
     reviewExportVerifyStatus.textContent="Preview verified · "+result.record_count+" records · "+result.assessment_count+" assessments · export SHA-256 "+result.export_sha256+" · audit evidence: "+result.audit_verification_mode+" · "+trustLabel+". Checkpoint provenance must be independently trusted. This file was not imported; no journal, archive or audit records were changed.";
    }catch(error){reviewExportVerifyStatus.textContent="Review export verification failed: "+error.message+" No import or recovery action was attempted.";}
    finally{reviewExportVerifyButton.disabled=!reviewExportFile.files?.length;}
   });
   archiveHistorySection.append(auditEvidenceExportButton,auditEvidenceFile,reviewExportFile,reviewExportVerifyButton,reviewExportVerifyStatus);


   const archiveFilters=document.createElement("div");archiveFilters.style.display="flex";archiveFilters.style.gap="8px";archiveFilters.style.flexWrap="wrap";
   const statusFilter=document.createElement("select");
   for(const [value,label] of [["all","All execution states"],["ambiguous","Ambiguous (pending/running)"],["terminal","Terminal archive records"]]){const option=document.createElement("option");option.value=value;option.textContent=label;statusFilter.append(option);}
   const assessmentFilter=document.createElement("select");
   for(const [value,label] of [["all","All assessment states"],["assessed","Previously assessed"],["unassessed","Not yet assessed"]]){const option=document.createElement("option");option.value=value;option.textContent=label;assessmentFilter.append(option);}
   archiveFilters.append(statusFilter,assessmentFilter);archiveHistorySection.append(archiveFilters);
   const archivePageSummary=document.createElement("p");archivePageSummary.className="muted";
   const archiveRows=document.createElement("div");
   const archivePager=document.createElement("div");archivePager.style.display="flex";archivePager.style.gap="8px";
   const previousPageButton=document.createElement("button");previousPageButton.type="button";previousPageButton.textContent="Previous";
   const nextPageButton=document.createElement("button");nextPageButton.type="button";nextPageButton.textContent="Next";
   archivePager.append(previousPageButton,nextPageButton);
   archiveHistorySection.append(archivePageSummary,archiveRows,archivePager);
   let archiveOffset=0;let archiveLimit=50;let archiveTotal=0;
   const loadArchiveHistory=async(offset)=>{
    archiveRows.replaceChildren();archivePageSummary.textContent="Loading verified archive history…";
    previousPageButton.disabled=true;nextPageButton.disabled=true;
    const params=new URLSearchParams({limit:String(archiveLimit),offset:String(offset),status:statusFilter.value,assessment:assessmentFilter.value});
    try{
     const archiveHistory=await api("/api/v1/actions/invocations/idempotency-archive/history?"+params.toString());
     if(archiveHistory.status==="not_configured"){archiveHistoryNote.textContent="No external idempotency archive is configured; archive-only history is unavailable.";archivePageSummary.textContent="Not configured.";return;}
     archiveOffset=archiveHistory.offset||0;archiveTotal=archiveHistory.total||0;
     const archiveRecords=Array.isArray(archiveHistory.records)?archiveHistory.records:[];
     archivePageSummary.textContent=archiveTotal+" matching identities · showing "+(archiveRecords.length?archiveOffset+1:0)+"–"+(archiveOffset+archiveRecords.length)+" · verification "+archiveHistory.status+".";
     for(const archived of archiveRecords){
      const row=document.createElement("div");row.className="card";row.style.margin="8px 0";
      const detail=document.createElement("p");detail.className="muted";
      detail.textContent="Event "+String(archived.idempotency_key||"").slice(0,32)+"… · "+archived.status+(archived.archived_status?" (archived "+archived.archived_status+")":"")+" · action "+archived.action_id+" · job "+archived.job_id+" · created "+archived.created_at;
      row.append(detail);
      if(archived.operator_assessment&&typeof archived.operator_assessment==="object"){
       const priorAssessment=document.createElement("p");priorAssessment.className="muted";
       priorAssessment.textContent="Previously assessed: "+String(archived.operator_assessment.assessment||"unknown")+" · audit sequence "+String(archived.operator_assessment.audit_sequence||"unknown")+" · "+String(archived.operator_assessment.recorded_at||"timestamp unavailable")+". Operator assertion; not independently verified. A new assessment is not offered for this identity.";
       row.append(priorAssessment);
      }else if(archived.archived_status==="pending"||archived.archived_status==="running"){
       const assessmentControls=document.createElement("div");assessmentControls.style.display="flex";assessmentControls.style.gap="8px";assessmentControls.style.alignItems="center";assessmentControls.style.flexWrap="wrap";
       const assessmentSelect=document.createElement("select");
       for(const [value,label] of [["outcome_unknown","Outcome still unknown"],["operator_reports_completed","Operator reports completed"],["operator_reports_not_executed","Operator reports not executed"]]){const option=document.createElement("option");option.value=value;option.textContent=label;assessmentSelect.append(option);}
       const assessButton=document.createElement("button");assessButton.type="button";assessButton.textContent="Record assessment";
       const assessmentStatus=document.createElement("span");assessmentStatus.className="muted";
       assessButton.addEventListener("click",async()=>{
        assessButton.disabled=true;assessmentSelect.disabled=true;assessmentStatus.textContent="Recording hash-chained assessment…";
        try{const result=await api("/api/v1/actions/invocations/idempotency-archive/assess",{method:"POST",body:JSON.stringify({confirmation:"ASSESS_ARCHIVE_ONLY_INVOCATION",idempotency_key:archived.idempotency_key,assessment:assessmentSelect.value})});assessmentStatus.textContent="Recorded · audit sequence "+result.audit_sequence+" · identity SHA-256 "+result.identity_sha256+". Operator assertion only; not independently verified. Replay remains disabled.";await loadArchiveHistory(archiveOffset);}
        catch(error){assessmentStatus.textContent="Assessment failed: "+error.message;assessButton.disabled=false;assessmentSelect.disabled=false;}
       });
       assessmentControls.append(assessmentSelect,assessButton,assessmentStatus);row.append(assessmentControls);
      }
      archiveRows.append(row);
     }
     if(!archiveRecords.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No archive-only identities match these filters.";archiveRows.append(empty);}
     previousPageButton.disabled=archiveOffset<=0;nextPageButton.disabled=!archiveHistory.has_more;
     archivePager.hidden=archiveTotal<=archiveLimit&&archiveOffset===0;
    }catch(error){archivePageSummary.textContent="Archive-only history unavailable: "+error.message+" No recovery action was attempted.";}
   };
   statusFilter.addEventListener("change",()=>loadArchiveHistory(0));
   assessmentFilter.addEventListener("change",()=>loadArchiveHistory(0));
   previousPageButton.addEventListener("click",()=>loadArchiveHistory(Math.max(0,archiveOffset-archiveLimit)));
   nextPageButton.addEventListener("click",()=>loadArchiveHistory(archiveOffset+archiveLimit));
   await loadArchiveHistory(0);
   invocationRoot.append(archiveHistorySection);
   const capacity=data.capacity&&typeof data.capacity==="object"?data.capacity:{};
   const summary=document.createElement("p");summary.className="muted";
   summary.textContent=(data.interrupted_count??interrupted.length)+" interrupted · "+(data.unacknowledged_count??unacknowledged.length)+" awaiting operator acknowledgement · "+watcherEvents.length+" watcher identities · "+(data.retained??records.length)+" / "+(capacity.maximum_records??"unknown")+" journal records. Automatic replay: disabled.";
   invocationRoot.append(summary);
   if(Number.isInteger(capacity.idempotency_limit)){
    const quota=document.createElement("p");quota.className="muted";
    quota.textContent="Durable idempotency quota: "+(capacity.idempotency_records??0)+" / "+capacity.idempotency_limit+" protected identities · ordinary-action reserve: "+(capacity.ordinary_available??0)+" free slot(s) of "+(capacity.ordinary_reserved??0)+".";
    invocationRoot.append(quota);
    if(capacity.idempotency_quota_exhausted===true){
     const warning=document.createElement("p");warning.className="warning";warning.setAttribute("role","alert");
     warning.textContent="The idempotency quota is full. New idempotent watcher deliveries are blocked, but reserved journal capacity remains available for ordinary native actions. Existing identities are retained and no event is replayed.";
     invocationRoot.append(warning);
    }
   }
   for(const item of interrupted){
    const row=document.createElement("div");row.className="card";row.style.margin="8px 0";
    const heading=document.createElement("strong");heading.textContent="Action "+item.action_id;row.append(heading);
    const detail=document.createElement("p");detail.className="muted";
    detail.textContent="Queue "+item.queue_id+" · job "+item.job_id+" · created "+item.created_at+" · updated "+item.updated_at;
    row.append(detail);
    const state=document.createElement("p");state.className="muted";
    state.textContent=item.acknowledged_at?"Reviewed by operator at "+item.acknowledged_at:"Unknown outcome — inspect the destination before taking further action.";
    row.append(state);
    if(!item.acknowledged_at){
     const label=document.createElement("label");label.style.display="block";
     const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.dataset.invocationJobId=item.job_id;
     checkbox.addEventListener("change",syncInvocationAcknowledgementButton);
     label.append(checkbox,document.createTextNode(" I have inspected this invocation and acknowledge its unknown outcome."));
     row.append(label);
    }
    invocationRoot.append(row);
   }
   if(!interrupted.length)invocationRoot.append(document.createTextNode("No interrupted invocations are retained in the journal."));
   if(data.recovery?.replayed!==false)invocationRoot.append(document.createTextNode(" Recovery replay status could not be verified."));
   if(invocationStatus)invocationStatus.textContent="Journal revision "+data.revision+" · "+unacknowledged.length+" require review.";
   syncInvocationAcknowledgementButton();
  }catch(error){
   invocationRoot.textContent="Invocation journal unavailable: "+error.message;
   if(invocationStatus)invocationStatus.textContent="Recovery diagnostics unavailable.";
   if(acknowledgeInvocationsButton)acknowledgeInvocationsButton.disabled=true;
  }
 };
 function syncInvocationAcknowledgementButton(){
  if(!acknowledgeInvocationsButton||!invocationRoot)return;
  acknowledgeInvocationsButton.disabled=!invocationRoot.querySelector('input[data-invocation-job-id]:checked');
 }
 createCandidateButton?.addEventListener("click",async()=>{
  if(!restoreEvidenceFilename)return;
  createCandidateButton.disabled=true;
  if(restorePreviewResult)restorePreviewResult.textContent="Creating a separate repair candidate; preserved evidence will remain unchanged…";
  try{
   const result=await api("/api/v1/actions/invocations/restore-candidate",{method:"POST",body:JSON.stringify({confirmation:"CREATE_JOURNAL_REPAIR_CANDIDATE",filename:restoreEvidenceFilename})});
   restoreEvidenceFilename=result.filename;
   createCandidateButton.hidden=true;
   if(restorePreviewButton){restorePreviewButton.hidden=false;restorePreviewButton.textContent="Validate repair candidate";}
   if(restorePreviewResult)restorePreviewResult.textContent="Created "+(result.relative_path||result.filename)+". Edit this candidate file manually to repair its JSON/schema, preserving the original .evidence file. Keep the candidate private (0600). Then select Validate repair candidate. The candidate is not active until a validated preview is explicitly confirmed.";
  }catch(error){
   if(restorePreviewResult)restorePreviewResult.textContent="Could not create repair candidate: "+error.message;
   createCandidateButton.disabled=false;
  }
 });
 restorePreviewButton?.addEventListener("click",async()=>{
  if(!restoreEvidenceFilename)return;
  restorePreviewButton.disabled=true;
  if(restorePreviewResult)restorePreviewResult.textContent="Validating preserved journal evidence…";
  try{
   const previewData=await api("/api/v1/actions/invocations/restore-preview?filename="+encodeURIComponent(restoreEvidenceFilename));
   const preview=previewData.preview;
   const counts=Object.entries(preview.status_counts||{}).map(([state,count])=>state+": "+count).join(", ")||"no records";
   const detail="Validated evidence: "+preview.retained+" record(s), revision "+preview.revision+" ("+counts+"). "+preview.active_outcomes_to_mark_interrupted+" pending/running invocation(s) will be marked interrupted. The original evidence copy remains unchanged. Confirming will stop the application runtime and scheduler before installation. Restart the application process afterward; no action will be replayed.";
   if(restorePreviewResult)restorePreviewResult.textContent=detail;
   if(!window.confirm(detail+"

Install this validated journal and require an application restart?"))return;
   const result=await api("/api/v1/actions/invocations/restore",{method:"POST",body:JSON.stringify({confirmation:"RESTORE_VALIDATED_INVOCATION_JOURNAL",filename:restoreEvidenceFilename,preview_id:preview.preview_id})});
   const backup=result.active_backup;
   const backupNote=backup?" Active journal snapshot preserved as "+backup.filename+" ("+backup.size_bytes+" bytes, SHA-256 "+backup.sha256+").":" No active journal file existed to back up.";
   if(restorePreviewResult)restorePreviewResult.textContent="Validated journal installed. "+result.interrupted_count+" invocation(s) were marked interrupted."+backupNote+" Restart the application to initialize the recovered journal. The current process remains fail-closed.";
   if(invocationStatus)invocationStatus.textContent="Journal restored to disk · restart required · no replay.";
   restorePreviewButton.hidden=true;
  }catch(error){
   if(restorePreviewResult)restorePreviewResult.textContent="Journal restore was not completed: "+error.message;
  }finally{restorePreviewButton.disabled=false}
 });
 $("actions-invocations-refresh")?.addEventListener("click",()=>void refreshNativeInvocations());
 acknowledgeInvocationsButton?.addEventListener("click",async()=>{
  const jobIds=[...invocationRoot.querySelectorAll('input[data-invocation-job-id]:checked')].map(input=>input.dataset.invocationJobId);
  if(!jobIds.length)return;
  if(!window.confirm("Acknowledge "+jobIds.length+" interrupted invocation(s)? This records operator review only. It will NOT retry, resume or replay any action. Inspect external destination state before acknowledging."))return;
  acknowledgeInvocationsButton.disabled=true;
  try{
   await api("/api/v1/actions/invocations/acknowledge",{method:"POST",body:JSON.stringify({confirmation:"ACKNOWLEDGE_INTERRUPTED_INVOCATIONS",job_ids:jobIds})});
   if(invocationStatus)invocationStatus.textContent="Operator acknowledgement durably recorded. No action was replayed.";
   await refreshNativeInvocations();
  }catch(error){
   if(invocationStatus)invocationStatus.textContent="Acknowledgement failed: "+error.message;
   syncInvocationAcknowledgementButton();
  }
 });
 $("actions-queues-refresh")?.addEventListener("click",()=>{void refreshNativeQueues();void refreshNativeHealth()});
 $("actions-pending-refresh")?.addEventListener("click",()=>void refreshNativePending());
 let pendingRefreshTimer=null;
 const pendingPanel=document.getElementById("actions-pending");
 const syncPendingRefresh=()=>{
  if(!pendingPanel)return;
  if(!pendingPanel.hidden){
   if(!pendingRefreshTimer){void refreshNativePending();pendingRefreshTimer=window.setInterval(()=>void refreshNativePending(),2000)}
  }else if(pendingRefreshTimer){window.clearInterval(pendingRefreshTimer);pendingRefreshTimer=null}
 };
 document.querySelectorAll('[data-workspace-panel]').forEach(panel=>{
  if(["actions-queues","actions-pending"].includes(panel.id)){
   const observer=new MutationObserver(()=>{
    if(!panel.hidden){void refreshNativeQueues();void refreshNativePending();if(panel.id==="actions-queues")void refreshNativeInvocations()}
    if(panel.id==="actions-pending")syncPendingRefresh();
   });
   observer.observe(panel,{attributes:true,attributeFilter:["hidden"]});
  }
 });
 syncPendingRefresh();
})();


async function refreshTwitchModerationOAuthStatus(){
 const status=$("twitch-moderation-oauth-status");if(!status)return;
 try{const result=await api("/api/v1/twitch/oauth/moderation/status",{feedback:false});
  status.textContent=result.connected?"Connected as "+result.login+". "+(result.missing_required_scopes?.length?"Missing: "+result.missing_required_scopes.join(", "):"Timeout permission granted; Twitch will verify moderator membership."):(result.configured?"Application credentials ready; separate moderator authorization required.":"Configure Twitch application credentials first.");
  $("twitch-moderation-oauth-connect").disabled=!result.configured||(result.connected&&!(result.missing_required_scopes?.length));
  $("twitch-moderation-oauth-disconnect").disabled=!result.connected;
 }catch(error){status.textContent="Could not load moderation authorization: "+error.message}
}
async function connectTwitchModerationOAuth(){
 const button=$("twitch-moderation-oauth-connect"),status=$("twitch-moderation-oauth-status");button.disabled=true;
 try{const result=await api("/api/v1/twitch/oauth/moderation/connect",{method:"POST",body:"{}"});if(typeof result.authorization_url!=="string"||!result.authorization_url.startsWith("https://id.twitch.tv/oauth2/authorize?"))throw new Error("Invalid authorization URL.");window.location.assign(result.authorization_url);}
 catch(error){status.textContent="Could not start moderator authorization: "+error.message;button.disabled=false}
}
async function disconnectTwitchModerationOAuth(){
 if(!window.confirm("Revoke the dedicated Twitch moderation authorization?"))return;
 const status=$("twitch-moderation-oauth-status");
 try{await api("/api/v1/twitch/oauth/moderation/disconnect",{method:"POST",body:"{}"});status.textContent="Moderation authorization revoked.";await refreshTwitchModerationOAuthStatus();}
 catch(error){status.textContent="Could not disconnect moderation authorization: "+error.message}
}
$("twitch-moderation-oauth-connect")?.addEventListener("click",connectTwitchModerationOAuth);
$("twitch-moderation-oauth-refresh")?.addEventListener("click",refreshTwitchModerationOAuthStatus);
$("twitch-moderation-oauth-disconnect")?.addEventListener("click",disconnectTwitchModerationOAuth);
async function refreshTwitchBroadcasterOAuthStatus(){
 const status=$("twitch-broadcaster-oauth-status");if(!status)return;
 status.textContent="Checking broadcaster authorization…";
 try{
  const result=await api("/api/v1/twitch/oauth/broadcaster/status",{feedback:false});
  if(typeof result.connected!=="boolean"||typeof result.configured!=="boolean")throw new Error("The broadcaster status response is invalid.");
  status.textContent=result.connected
   ?(result.matches_configured_broadcaster===false
     ?"Connected as "+result.login+" (ID "+result.user_id+"), but this does not match the configured channel ID "+(result.configured_broadcaster_user_id||"(not configured)")+". Update the channel ID or connect the correct streamer account. "
     :"Connected as "+result.login+" (ID "+result.user_id+"). ")
     +(result.missing_required_scopes?.length?"Missing required permissions: "+result.missing_required_scopes.join(", ")+". Reauthorize to add them.":"Required broadcaster permissions granted.")
     +(result.missing_optional_scopes?.length?" Optional capabilities unavailable until reauthorized: "+result.missing_optional_scopes.join(", ")+".":"")
   :(result.configured?"Application credentials ready; broadcaster authorization required.":"Configure Twitch application credentials first.");
  $("twitch-broadcaster-oauth-connect").disabled=!result.configured||(result.connected&&!(result.missing_required_scopes?.length));
  $("twitch-broadcaster-oauth-disconnect").disabled=!result.connected;
 }catch(error){status.textContent="Could not load broadcaster authorization: "+error.message}
}
async function connectTwitchBroadcasterOAuth(){
 const button=$("twitch-broadcaster-oauth-connect"),status=$("twitch-broadcaster-oauth-status");
 button.disabled=true;status.textContent="Starting broadcaster authorization…";
 try{
  const result=await api("/api/v1/twitch/oauth/broadcaster/connect",{method:"POST",body:"{}"});
  if(typeof result.authorization_url!=="string"||!result.authorization_url.startsWith("https://id.twitch.tv/oauth2/authorize?"))throw new Error("The authorization URL was invalid.");
  window.location.assign(result.authorization_url);
 }catch(error){status.textContent="Could not start broadcaster authorization: "+error.message;button.disabled=false}
}
async function disconnectTwitchBroadcasterOAuth(){
 if(!window.confirm("Revoke the broadcaster account authorization and disconnect subscription notifications?"))return;
 const button=$("twitch-broadcaster-oauth-disconnect"),status=$("twitch-broadcaster-oauth-status");button.disabled=true;
 try{
  await api("/api/v1/twitch/oauth/broadcaster/disconnect",{method:"POST",body:"{}"});
  status.textContent="Broadcaster authorization revoked and disconnected.";
  await refreshTwitchBroadcasterOAuthStatus();
 }catch(error){status.textContent="Could not disconnect broadcaster authorization: "+error.message;button.disabled=false}
}
$("twitch-broadcaster-oauth-connect")?.addEventListener("click",connectTwitchBroadcasterOAuth);
$("twitch-broadcaster-oauth-refresh")?.addEventListener("click",refreshTwitchBroadcasterOAuthStatus);
 $("twitch-eventsub-refresh")?.addEventListener("click",refreshRuntime);
 $("twitch-eventsub-history-filter")?.addEventListener("change",refreshRuntime);
 $("twitch-eventsub-history-scope")?.addEventListener("change",refreshRuntime);
 $("twitch-eventsub-retry-all")?.addEventListener("click",()=>scheduleNativeEventSubRetry(null,null));
 $("twitch-eventsub-retry-required")?.addEventListener("click",()=>scheduleNativeEventSubRetry(null,null,true));
 $("twitch-eventsub-subscriptions")?.addEventListener("click",event=>{const button=event.target.closest("[data-eventsub-retry]");if(!button)return;void scheduleNativeEventSubRetry(button.dataset.family||null,button.dataset.eventsubRetry==="event"?button.dataset.eventType||null:null)});
 
$("twitch-broadcaster-oauth-disconnect")?.addEventListener("click",disconnectTwitchBroadcasterOAuth);


/* Application-owned subscription counter management workspace. */
(()=>{
 const byId=id=>document.getElementById(id);
 const channel=byId("sub-counter-channel-id"),threshold=byId("sub-counter-rollover-at");
 const status=byId("sub-counter-status");let loadedChannel="";
 const say=value=>{if(status)status.textContent=value};
 const integer=(id,min,max,label)=>{
  const raw=byId(id)?.value??"";
  if(!/^(0|[1-9][0-9]*)$/.test(raw))throw new Error(label+" must be a whole number.");
  const value=Number(raw);if(!Number.isSafeInteger(value)||value<min||value>max)throw new Error(label+" must be between "+min+" and "+max+".");
  return value;
 };
 const channelId=()=>{
  const value=channel?.value.trim()||"";
  if(!value||value.length>128||/[\\u0000-\\u001f\\u007f]/.test(value))throw new Error("Enter a valid broadcaster/channel ID.");
  return value;
 };
 const render=counter=>{
  byId("sub-counter-count").textContent=String(counter.count);
  byId("sub-counter-rollover-count").textContent=String(counter.rollover_count);
  byId("sub-counter-rollover-value").textContent=String(counter.rollover);
  byId("sub-counter-baseline").value=String(counter.count);
 };
 const refresh=async()=>{
  try{
   const id=channelId();say("Loading saved counter…");
   const result=await api("/api/v1/sub-counter?channel_id="+encodeURIComponent(id),{feedback:false});
   if(result?.channel_id!==id||!result.counter||!Number.isInteger(result.counter.count)||!Number.isInteger(result.counter.rollover)||!Number.isInteger(result.counter.rollover_count))throw new Error("The server returned an invalid counter record.");
   loadedChannel=id;localStorage.setItem("localcast.subCounter.channelId",id);render(result.counter);
   say("Loaded counter for channel "+id+".");
  }catch(error){loadedChannel="";say("Could not load counter: "+error.message)}
 };
 const mutate=async(path,payload,success)=>{
  try{
   const id=channelId();if(!loadedChannel||loadedChannel!==id)throw new Error("Load this channel's counter before changing it.");
   const result=await api("/api/v1/sub-counter/"+path,{method:"POST",body:JSON.stringify({channel_id:id,...payload})});
   if(result?.channel_id!==id||!result.counter)throw new Error("The server returned an invalid counter update.");
   render(result.counter);say(success+" Saved count: "+result.counter.count+" · rollovers: "+result.counter.rollover_count+".");
  }catch(error){say("Counter update failed: "+error.message)}
 };
 try{const saved=localStorage.getItem("localcast.subCounter.channelId");if(saved)channel.value=saved}catch(_){}
 byId("sub-counter-refresh")?.addEventListener("click",refresh);
 byId("sub-counter-set")?.addEventListener("click",()=>{
  try{
   const count=integer("sub-counter-baseline",0,2147483647,"Baseline count");
   if(!window.confirm("Set the application-owned counter baseline to "+count+" for channel "+channelId()+"? This changes the local count only."))return;
   void mutate("set",{count,confirmation:"SET SUB COUNTER"},"Baseline updated.");
  }catch(error){say(error.message)}
 });
 byId("sub-counter-add")?.addEventListener("click",()=>{
  try{
   const amount=integer("sub-counter-increment",1,2147483647,"Increment amount");
   const rollover_at=integer("sub-counter-rollover-at",0,2147483647,"Rollover threshold");
   if(rollover_at===1)throw new Error("Rollover threshold must be 0 or at least 2.");
   if(!window.confirm("Add "+amount+" to the application-owned counter for channel "+channelId()+"?"))return;
   void mutate("increment",{amount,rollover_at,confirmation:"INCREMENT SUB COUNTER"},"Counter incremented.");
  }catch(error){say(error.message)}
 });
 const importFile=byId("sub-counter-import-file"),preview=byId("sub-counter-backup-preview");
 let pendingImport=null;
 const validEnvelope=(value,id)=>{
  if(!value||typeof value!=="object"||Array.isArray(value)||Object.keys(value).sort().join(",")!=="channel_id,counter,format,schema_version"||value.format!=="localcast.sub-counter"||value.schema_version!==1||value.channel_id!==id||!value.counter||typeof value.counter!=="object"||Array.isArray(value.counter))throw new Error("Backup format/version or channel ID does not match the selected channel.");
  const counter=value.counter;
  if(Object.keys(counter).sort().join(",")!=="count,rollover,rollover_count"||Object.values(counter).some(v=>!Number.isSafeInteger(v)||v<0||v>2147483647))throw new Error("Backup counter values are invalid.");
  return counter;
 };
 byId("sub-counter-export")?.addEventListener("click",async()=>{
  try{
   const id=channelId();if(loadedChannel!==id)throw new Error("Load this channel's counter before exporting.");
   const backup=await api("/api/v1/sub-counter/export?channel_id="+encodeURIComponent(id),{feedback:false});
   validEnvelope(backup,id);
   const blob=new Blob([JSON.stringify(backup,null,2)+"\
"],{type:"application/json"});
   const url=URL.createObjectURL(blob),link=document.createElement("a");
   link.href=url;link.download="sub-counter-"+id+".json";document.body.append(link);link.click();link.remove();URL.revokeObjectURL(url);
   say("Counter backup exported for channel "+id+".");
  }catch(error){say("Export failed: "+error.message)}
 });
 importFile?.addEventListener("change",async()=>{
  pendingImport=null;
  try{
   const file=importFile.files?.[0];if(!file){preview.textContent="No backup selected.";return}
   if(file.size>32768)throw new Error("Backup file exceeds the 32 KiB limit.");
   const id=channelId(),parsed=JSON.parse(await file.text()),counter=validEnvelope(parsed,id);
   pendingImport=parsed;
   preview.textContent="Ready to import channel "+id+": count "+counter.count+", rollover segment "+counter.rollover+", rollover total "+counter.rollover_count+". Import replaces this channel's entire saved counter state.";
  }catch(error){preview.textContent="Backup rejected: "+error.message}
 });
 byId("sub-counter-import")?.addEventListener("click",()=>{
  try{
   const id=channelId();if(loadedChannel!==id)throw new Error("Load this channel's counter before importing.");
   if(!pendingImport)throw new Error("Choose and validate a backup file first.");
   const counter=validEnvelope(pendingImport,id);
   if(!window.confirm("Replace the complete application counter for channel "+id+" with count "+counter.count+", rollover "+counter.rollover+" and rollover total "+counter.rollover_count+"? This cannot be undone."))return;
   void mutate("import",{snapshot:pendingImport,confirmation:"IMPORT SUB COUNTER"},"Backup imported.");
   pendingImport=null;if(importFile)importFile.value="";preview.textContent="No backup selected.";
  }catch(error){say(error.message)}
 });
 byId("sub-counter-reset")?.addEventListener("click",()=>{
  try{
   const id=channelId();if(loadedChannel!==id)throw new Error("Load this channel's counter before resetting.");
   if(!window.confirm("Permanently reset the application-owned counter and all rollover history for channel "+id+"? This cannot be undone."))return;
   void mutate("reset",{confirmation:"RESET SUB COUNTER"},"Counter and rollover history reset.");
  }catch(error){say(error.message)}
 });
 const panel=byId("sub-counter-workspace");
 if(panel)new MutationObserver(()=>{if(!panel.hidden&&!loadedChannel)void refresh()}).observe(panel,{attributes:true,attributeFilter:["hidden"]});
})();
/* Native viewer membership-group workspace. */
(()=>{
 const $m=id=>document.getElementById(id);let snapshot={schema_version:1,revision:0,groups:[]};let selected="";
 const status=message=>{const node=$m("membership-groups-status");if(node)node.textContent=message};
 const request=async(path,payload)=>api("/api/v1/membership-groups"+path,{method:"POST",body:JSON.stringify(payload)});
 const current=()=>snapshot.groups.find(group=>group.id===selected)||null;
 const render=()=>{
  const select=$m("membership-group-select");if(!select)return;
  select.replaceChildren();snapshot.groups.forEach(group=>{const option=document.createElement("option");option.value=group.id;option.textContent=group.name+" ("+group.members.length+")";select.append(option)});
  if(!snapshot.groups.some(group=>group.id===selected))selected=snapshot.groups[0]?.id||"";
  select.value=selected;
  const group=current();$m("membership-group-rename").value=group?.name||"";
  $m("membership-group-summary").textContent=group?"Revision "+snapshot.revision+" · "+group.members.length+" members · group ID "+group.id:"No groups yet. Create a group to use membership conditions.";
  const list=$m("membership-group-members");list.replaceChildren();
  if(!group){list.textContent="No group selected.";return}
  if(!group.members.length){list.textContent="This group has no members.";return}
  group.members.forEach(member=>{
   const row=document.createElement("div");row.className="card";
   const identity=document.createElement("span");identity.textContent=[member.display_name||member.login||member.user_id,member.provider+"/"+member.platform,"account "+member.account_id,"user "+member.user_id].join(" · ");row.append(identity);
   const remove=document.createElement("button");remove.type="button";remove.className="secondary";remove.textContent="Remove";remove.addEventListener("click",()=>void mutate("/members/remove",{group_id:group.id,member:identityObject(member)}));row.append(remove);list.append(row);
  });
 };
 const identityObject=m=>({provider:m.provider,platform:m.platform,account_id:m.account_id,user_id:m.user_id,login:m.login??null,display_name:m.display_name??null});
 const refresh=async()=>{try{snapshot=await api("/api/v1/membership-groups",{feedback:false});if(!snapshot||!Array.isArray(snapshot.groups)||!Number.isInteger(snapshot.revision))throw new Error("Invalid membership response.");render();status("Loaded "+snapshot.groups.length+" groups · revision "+snapshot.revision)}catch(error){status("Could not load membership groups: "+error.message)}};
 const mutate=async(path,fields)=>{const payload={...fields,expected_revision:snapshot.revision};try{await request(path,payload);await refresh()}catch(error){if(error.status===409){status("Another change was saved. Refreshing the latest revision…");await refresh()}else status("Membership change failed: "+error.message)}};
 $m("membership-groups-refresh")?.addEventListener("click",refresh);
 $m("membership-group-select")?.addEventListener("change",event=>{selected=event.target.value;render()});
 $m("membership-group-create")?.addEventListener("click",()=>{const name=$m("membership-group-new-name").value.trim();if(!name){status("Enter a group name.");return}void (async()=>{try{const result=await request("/create",{name,expected_revision:snapshot.revision});selected=result.group.id;$m("membership-group-new-name").value="";await refresh()}catch(error){status("Could not create group: "+error.message)}})()});
 $m("membership-group-rename-button")?.addEventListener("click",()=>{const group=current();if(group)void mutate("/rename",{group_id:group.id,name:$m("membership-group-rename").value.trim()})});
 $m("membership-group-delete")?.addEventListener("click",()=>{const group=current();if(group&&window.confirm("Delete the group "+group.name+" and all its membership records?"))void mutate("/delete",{group_id:group.id})});
 $m("membership-member-add")?.addEventListener("click",()=>{const group=current();if(!group){status("Create or select a group first.");return}
  const member={provider:$m("membership-member-provider").value.trim(),platform:$m("membership-member-platform").value.trim(),account_id:$m("membership-member-account").value.trim(),user_id:$m("membership-member-user").value.trim(),login:$m("membership-member-login").value.trim()||null,display_name:$m("membership-member-display").value.trim()||null};
  if(!member.provider||!member.platform||!member.account_id||!member.user_id){status("Provider, platform, broadcaster account ID and provider user ID are required.");return}
  void mutate("/members/add",{group_id:group.id,member});
 });
 const panel=$m("membership-groups-workspace");if(panel){new MutationObserver(()=>{if(!panel.hidden)void refresh()}).observe(panel,{attributes:true,attributeFilter:["hidden"]});}
})();


/* Membership group portable backup and guarded replacement import. */
(()=>{
 const byId=id=>document.getElementById(id);let pendingDocument=null;let pendingPreview=null;
 const setStatus=value=>{const node=byId("membership-groups-import-preview");if(node)node.textContent=value};
 const apply=byId("membership-groups-import-apply"),fileInput=byId("membership-groups-import-file");
 const exportButton=byId("membership-groups-export");
 exportButton?.addEventListener("click",async()=>{
  try{
   const documentData=await api("/api/v1/membership-groups",{feedback:false});
   if(!documentData||documentData.schema_version!==1||!Array.isArray(documentData.groups)||!Number.isInteger(documentData.revision))throw new Error("The server returned an invalid membership backup.");
   const blob=new Blob([JSON.stringify(documentData,null,2)+"
"],{type:"application/json"});
   const url=URL.createObjectURL(blob),anchor=document.createElement("a");
   anchor.href=url;anchor.download="localcast-membership-groups-"+new Date().toISOString().replace(/[:.]/g,"-")+".json";
   document.body.append(anchor);anchor.click();anchor.remove();window.setTimeout(()=>URL.revokeObjectURL(url),1000);
   setStatus("Exported "+documentData.groups.length+" groups and "+documentData.groups.reduce((n,g)=>n+g.members.length,0)+" memberships.");
  }catch(error){setStatus("Export failed: "+error.message)}
 });
 const clearPending=()=>{pendingDocument=null;pendingPreview=null;if(apply)apply.disabled=true};
 fileInput?.addEventListener("change",async()=>{
  clearPending();const file=fileInput.files?.[0];if(!file){setStatus("No import file selected.");return}
  if(file.size>32*1024*1024){setStatus("Import rejected: file exceeds the 32 MiB limit.");return}
  try{
   const parsed=JSON.parse(await file.text());
   if(!parsed||typeof parsed!=="object"||Array.isArray(parsed))throw new Error("The file must contain a membership document object.");
   const preview=await api("/api/v1/membership-groups/import/preview",{method:"POST",body:JSON.stringify({document:parsed})});
   if(preview?.valid!==true||preview.replacement_required!==true||!Number.isInteger(preview.group_count)||!Number.isInteger(preview.member_count))throw new Error("The server returned an invalid import preview.");
   pendingDocument=parsed;pendingPreview=preview;
   setStatus("Validated backup: "+preview.group_count+" groups, "+preview.member_count+" memberships. Current revision: "+preview.current_revision+". Applying will replace every current group. Review the file before confirming.");
   if(apply)apply.disabled=false;
  }catch(error){clearPending();setStatus("Import preview failed: "+error.message)}
 });
 apply?.addEventListener("click",async()=>{
  if(!pendingDocument||!pendingPreview)return;
  const message="Replace ALL current viewer membership groups with the validated backup? This cannot be undone unless you first export the current groups.";
  if(!window.confirm(message))return;
  apply.disabled=true;
  try{
   const result=await api("/api/v1/membership-groups/import",{method:"POST",body:JSON.stringify({document:pendingDocument,expected_revision:pendingPreview.current_revision,confirmation:"REPLACE MEMBERSHIP GROUPS"})});
   clearPending();if(fileInput)fileInput.value="";
   setStatus("Restored "+result.group_count+" groups at revision "+result.revision+".");
   await byId("membership-groups-refresh")?.click();
  }catch(error){
   if(error.status===409)setStatus("Import not applied: groups changed after preview. Select the backup again to create a fresh preview.");
   else setStatus("Import failed: "+error.message);
   clearPending();
  }
 });
})();

/* Native Actions Interactive Get Input operator prompt workflow. */
(()=>{
 const dialog=document.getElementById("actions-input-prompt-dialog");
 const form=document.getElementById("actions-input-prompt-form");
 const message=document.getElementById("actions-input-prompt-message");
 const label=document.getElementById("actions-input-prompt-field-label");
 const error=document.getElementById("actions-input-prompt-error");
 const dismiss=document.getElementById("actions-input-prompt-dismiss");
 const submit=document.getElementById("actions-input-prompt-submit");
 if(!dialog||!form||!message||!label||!error||!dismiss||!submit)return;
 let active=null,polling=false,mutating=false,field=null;
 const make=(tag,text)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;return node};
 const clearField=()=>{const existing=label.querySelector("input,select");if(existing)existing.remove();field=null};
 const render=prompt=>{
  if(active?.prompt_id===prompt.prompt_id)return;
  active=prompt;clearField();message.textContent=prompt.prompt;
  if(prompt.input_type==="choice"||prompt.input_type==="boolean"){
   field=make("select");
   if(prompt.input_type==="boolean"){
    [["true","True"],["false","False"]].forEach(([value,text])=>{const option=make("option",text);option.value=value;field.append(option)});
   }else{
    prompt.choices.forEach(value=>{const option=make("option",value);option.value=value;field.append(option)});
   }
  }else{
   field=make("input");field.type=prompt.input_type==="number"?"number":"text";
   field.maxLength=prompt.input_type==="text"?1000:undefined;
   field.placeholder=prompt.placeholder||"";
   field.required=prompt.required===true;
   field.autocomplete="off";
  }
  field.id="actions-input-prompt-value";field.setAttribute("aria-label","Operator response");
  label.append(field);error.textContent="";submit.disabled=false;dismiss.disabled=false;
  if(!dialog.open)dialog.showModal();
  field.focus();
 };
 const close=()=>{active=null;clearField();if(dialog.open)dialog.close()};
 const poll=async()=>{
  if(polling||document.visibilityState==="hidden"||mutating)return;
  polling=true;
  try{
   const result=await api("/api/v1/actions/prompts",{feedback:false});
   if(!result||!Array.isArray(result.prompts))throw new Error("Invalid operator prompt response.");
   if(active){
    const current=result.prompts.find(item=>item.prompt_id===active.prompt_id);
    if(current){submit.disabled=false;dismiss.disabled=false;error.textContent="";return;}
   }
   if(result.prompts.length)render(result.prompts[0]);else close();
  }catch(_){
   if(active){error.textContent="Dashboard connection lost. Reconnect before responding; this prompt will expire safely.";submit.disabled=true;}
  }finally{polling=false}
 };
 const send=async(path,payload)=>{
  if(!active||mutating)return;
  mutating=true;submit.disabled=true;dismiss.disabled=true;
  try{await api(path,{method:"POST",body:JSON.stringify(payload)});close();await poll();}
  catch(failure){error.textContent=failure.message||"The prompt response could not be submitted.";submit.disabled=false;dismiss.disabled=false;}
  finally{mutating=false}
 };
 form.addEventListener("submit",event=>{
  event.preventDefault();if(!active||!field)return;
  let value=field.value;
  if(active.input_type==="number"){if(value.trim()===""){error.textContent="Enter a number.";return}value=Number(value);if(!Number.isFinite(value)){error.textContent="Enter a finite number.";return}}
  else if(active.input_type==="boolean")value=value==="true";
  if(active.required&&typeof value==="string"&&!value.trim()){error.textContent="A response is required.";return}
  void send("/api/v1/actions/prompts/respond",{prompt_id:active.prompt_id,value});
 });
 dismiss.addEventListener("click",()=>{if(active)void send("/api/v1/actions/prompts/cancel",{prompt_id:active.prompt_id})});
 dialog.addEventListener("cancel",event=>{event.preventDefault();if(active)void send("/api/v1/actions/prompts/cancel",{prompt_id:active.prompt_id})});
 window.setInterval(()=>{void poll()},1500);
 document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible")void poll()});
 window.addEventListener("pagehide",()=>{if(active){const body=JSON.stringify({prompt_id:active.prompt_id});try{navigator.sendBeacon("/api/v1/actions/prompts/cancel",new Blob([body],{type:"application/json"}))}catch(_){}}});
 void poll();
})();


/* Shared native file/folder watcher registry workspace. */
(()=>{
 let revision=0,watchers=[],selectedId="";
 const el=id=>document.getElementById(id);
 const status=message=>{if(el("file-watchers-status"))el("file-watchers-status").textContent=message};
 const reset=()=>{
  selectedId="";el("file-watchers-id").value="";el("file-watchers-name").value="";
  el("file-watchers-path").value="";el("file-watchers-filter").value="*";
  el("file-watchers-enabled").checked=true;el("file-watchers-editor-title").textContent="New watcher";
  el("file-watchers-delete").disabled=true;el("file-watchers-save").disabled=false;
 };
 const select=id=>{
  const w=watchers.find(x=>x.id===id);if(!w)return;selectedId=id;
  el("file-watchers-id").value=w.id;el("file-watchers-name").value=w.name;
  el("file-watchers-path").value=w.path;el("file-watchers-filter").value=w.filter;
  el("file-watchers-enabled").checked=w.enabled;el("file-watchers-editor-title").textContent="Edit watcher";
  el("file-watchers-delete").disabled=false;el("file-watchers-save").disabled=false;
 };
 const render=()=>{
  el("file-watchers-revision").textContent="Revision "+revision;
  const root=el("file-watchers-list");root.replaceChildren();
  if(!watchers.length){const p=document.createElement("p");p.className="muted";p.textContent="No shared watchers configured.";root.append(p);return}
  watchers.forEach(w=>{
   const b=document.createElement("button");b.type="button";b.className="secondary";b.setAttribute("role","listitem");
   b.textContent=w.name+" · "+(w.enabled?"Enabled":"Disabled")+" · "+w.path;
   b.setAttribute("aria-pressed",String(w.id===selectedId));b.addEventListener("click",()=>select(w.id));root.append(b);
  });
 };
 let actionRevision=0,references=[];
 const renderRepairs=()=>{
  const root=el("file-watchers-repair-list");if(!root)return;root.replaceChildren();
  if(!references.length){const p=document.createElement("p");p.className="muted";p.textContent="No missing, disabled or mismatched named watcher references.";root.append(p);return}
  references.forEach(ref=>{
   const row=document.createElement("div");row.className="card";
   const title=document.createElement("strong");title.textContent=(ref.action_name||ref.action_id)+" · "+(ref.trigger_type||"file/folder trigger");row.append(title);
   const detail=document.createElement("p");detail.className="muted";detail.textContent="Trigger "+ref.trigger_id+" · selector "+ref.selector+" · "+ref.problem+" · "+ref.path+" ("+ref.filter+")";row.append(detail);
   const controls=document.createElement("div");controls.className="row";controls.style.gap="8px";
   const selectNode=document.createElement("select");selectNode.setAttribute("aria-label","Replacement watcher for "+ref.action_name);
   const placeholder=document.createElement("option");placeholder.value="";placeholder.textContent="Choose enabled watcher…";selectNode.append(placeholder);
   watchers.filter(w=>w.enabled).forEach(w=>{const option=document.createElement("option");option.value=w.id;option.textContent=w.name+" · "+w.path+" · "+w.filter;selectNode.append(option)});
   const button=document.createElement("button");button.type="button";button.textContent="Repair trigger";button.disabled=!watchers.some(w=>w.enabled);button.addEventListener("click",async()=>{
    if(!selectNode.value)return status("Choose an enabled watcher first.");
    button.disabled=true;
    try{await api("/api/v1/actions/file-watchers/repair-reference",{method:"POST",body:JSON.stringify({action_id:ref.action_id,trigger_id:ref.trigger_id,watcher_id:selectNode.value,expected_action_revision:actionRevision})});
     status("Trigger reference repaired. Refreshing diagnostics…");await load();
    }catch(error){status("Reference repair failed: "+error.message+(error.status===409?" Refresh before retrying.":""));button.disabled=false;}
   });
   controls.append(selectNode,button);row.append(controls);root.append(row);
  });
 };
 const load=async()=>{
  status("Loading watcher registry…");
  try{const data=await api("/api/v1/actions/file-watchers");revision=data.revision;watchers=Array.isArray(data.watchers)?data.watchers:[];actionRevision=data.action_revision||0;references=Array.isArray(data.references)?data.references:[];render();renderRepairs();
   const delivery=data.delivery||{};const unknown=Number(delivery.outbox_outcome_unknown||0);const pending=Number(delivery.outbox_pending||0);
   const deliveryText=" Delivery outbox: "+Number(delivery.outbox_records||0)+"/"+Number(delivery.outbox_capacity||0)+" retained; "+Number(delivery.outbox_admitted||0)+" admitted, "+pending+" pending, "+unknown+" outcome unknown.";
   status("Loaded "+watchers.length+" shared watcher(s); "+references.length+" reference(s) need repair."+deliveryText+(unknown?" Review required: unresolved deliveries are never replayed automatically.":delivery.outbox_full?" Outbox full: new watcher events fail closed.":""));}
  catch(error){status("Could not load watcher registry: "+error.message);}
 };
 const save=async()=>{
  const watcher={id:selectedId||("watcher-"+(crypto.randomUUID?crypto.randomUUID():Date.now().toString(36)+Math.random().toString(36).slice(2))),
   name:el("file-watchers-name").value.trim(),path:el("file-watchers-path").value.trim(),
   filter:el("file-watchers-filter").value.trim(),enabled:el("file-watchers-enabled").checked};
  const submit=confirm_references=>api("/api/v1/actions/file-watchers/save",{method:"POST",body:JSON.stringify({watcher,expected_revision:revision,...(confirm_references?{confirm_references:true}:{})})});
  try{let data;
   try{data=await submit(false)}catch(error){
    if(!error.responseData?.requires_confirmation)throw error;
    const refs=Array.isArray(error.responseData.references)?error.responseData.references:[];
    const summary=refs.map(x=>(x.action_name||x.action_id)+" · "+(x.trigger_type||"watcher trigger")+" · "+(x.selector||"named selector")+" · "+(x.trigger_id||"unknown trigger")).join("\n");
    const more=(error.responseData.reference_count||refs.length)>refs.length?"\n…and "+((error.responseData.reference_count||0)-refs.length)+" more reference(s).":"";
    if(!window.confirm("This change may disable or strand the following action triggers:\n\n"+(summary||"Dependent triggers exist.")+more+"\n\nThe action definitions will not be changed. Continue?"))return;
    data=await submit(true);
   }
   revision=data.revision;watchers=data.watchers;selectedId=watcher.id;render();select(selectedId);status("Watcher saved. Review any previously listed dependent action triggers.");}
  catch(error){status("Save failed: "+error.message+(error.status===409&&!error.responseData?.requires_confirmation?" Reload the registry before retrying.":""));}
 };
 const remove=async()=>{
  if(!selectedId||!window.confirm("Delete this shared watcher? Triggers that select it will stop receiving events."))return;
  const submit=confirm_references=>api("/api/v1/actions/file-watchers/delete",{method:"POST",body:JSON.stringify({watcher_id:selectedId,expected_revision:revision,...(confirm_references?{confirm_references:true}:{})})});
  try{let data;
   try{data=await submit(false)}catch(error){
    if(!error.responseData?.requires_confirmation)throw error;
    const refs=Array.isArray(error.responseData.references)?error.responseData.references:[];
    const summary=refs.map(x=>(x.action_name||x.action_id)+" · "+(x.trigger_type||"watcher trigger")+" · "+(x.trigger_id||"unknown trigger")).join("\n");
    const more=(error.responseData.reference_count||refs.length)>refs.length?"\n…and "+((error.responseData.reference_count||0)-refs.length)+" more reference(s).":"";
    if(!window.confirm("Deleting this watcher will stop these action triggers from receiving events:\n\n"+(summary||"Dependent triggers exist.")+more+"\n\nThe action definitions will not be changed. Delete anyway?"))return;
    data=await submit(true);
   }
   revision=data.revision;watchers=data.watchers;reset();render();status("Watcher deleted. Repair the listed action trigger references.");}
  catch(error){status("Delete failed: "+error.message+(error.status===409&&!error.responseData?.requires_confirmation?" Reload the registry before retrying.":""));}
 };
 const init=()=>{
  if(!el("file-watchers-list")||el("file-watchers-list").dataset.bound)return;
  el("file-watchers-list").dataset.bound="1";
  el("file-watchers-new").addEventListener("click",reset);
  el("file-watchers-refresh").addEventListener("click",load);
  el("file-watchers-import").addEventListener("click",async()=>{
   if(!window.confirm("Import enabled legacy file/folder trigger watcher definitions into the shared registry? Existing actions will not be modified. Conflicting names receive a suffix."))return;
   status("Importing legacy watcher definitions…");
   try{const data=await api("/api/v1/actions/file-watchers/import-legacy",{method:"POST",body:JSON.stringify({expected_revision:revision})});
    revision=data.revision;watchers=Array.isArray(data.watchers)?data.watchers:[];render();
    status("Legacy import complete: "+(data.imported||0)+" imported, "+(data.skipped||0)+" already represented. Reload trigger editors to use the imported names.");
   }catch(error){status("Legacy import failed: "+error.message+(error.status===409?" Reload the registry before retrying.":""));}
  });

  el("file-watchers-save").addEventListener("click",save);
  el("file-watchers-delete").addEventListener("click",remove);
  document.querySelectorAll('[data-workspace-panel-link="file-watchers-workspace"]').forEach(b=>b.addEventListener("click",load));
  load();
 };
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();



/* Read-only portable watcher outbox evidence verification. */
(()=>{
 const fileInput=document.getElementById("file-watchers-outbox-file");
 const verifyButton=document.getElementById("file-watchers-outbox-verify");
 const downloadButton=document.getElementById("file-watchers-outbox-download");
 const reconcileButton=document.getElementById("file-watchers-outbox-reconcile");
 const status=document.getElementById("file-watchers-outbox-status");
 const result=document.getElementById("file-watchers-outbox-result");
 if(!fileInput||!verifyButton||!downloadButton||!reconcileButton||!status||!result)return;
 const MAX_BYTES=2_000_000;
 let selectedFile=null,selectedExport=null,busy=false;
 const report=(message,data)=>{
  status.textContent=message;
  result.textContent=data?JSON.stringify(data,null,2):"";
 };
 fileInput.addEventListener("change",()=>{
  selectedFile=fileInput.files&&fileInput.files.length?fileInput.files[0]:null;
  selectedExport=null;verifyButton.disabled=!selectedFile||busy;reconcileButton.disabled=true;
  report(selectedFile?"Selected "+selectedFile.name+" ("+selectedFile.size+" bytes).":"No export selected.",null);
 });
 verifyButton.addEventListener("click",async()=>{
  if(!selectedFile||busy)return;
  if(selectedFile.size<=0||selectedFile.size>MAX_BYTES){
   report("Export file must be non-empty and no larger than "+MAX_BYTES+" bytes.",null);return;
  }
  busy=true;verifyButton.disabled=true;downloadButton.disabled=true;
  report("Reading and verifying export…",null);
  try{
   const text=await selectedFile.text();
   let parsed;
   try{parsed=JSON.parse(text)}catch(_){throw new Error("The selected file is not valid JSON.");}
   const data=await api("/api/v1/actions/file-watchers/outbox/export/verify",{
    method:"POST",body:JSON.stringify({document:parsed})
   });
   selectedExport=parsed;reconcileButton.disabled=false;
   report("Export verified. This confirms schema and checksum only; provenance is not authenticated. No records were imported and no live state changed.",data);
  }catch(error){
   selectedExport=null;reconcileButton.disabled=true;
   report("Export verification failed: "+(error.message||"Unknown error."),error.responseData||null);
  }finally{busy=false;verifyButton.disabled=!selectedFile;downloadButton.disabled=false;reconcileButton.disabled=!selectedExport;}
 });
 reconcileButton.addEventListener("click",async()=>{
  if(!selectedExport||busy)return;
  busy=true;verifyButton.disabled=true;downloadButton.disabled=true;reconcileButton.disabled=true;
  report("Comparing verified export with the current local ledger…",null);
  try{
   const data=await api("/api/v1/actions/file-watchers/outbox/reconcile/preview",{
    method:"POST",body:JSON.stringify({document:selectedExport})
   });
   report("Comparison complete. This is identity/status comparison only, not proof of action execution. No records were imported and no state changed.",data);
  }catch(error){
   report("Comparison failed: "+(error.message||"Unknown error."),error.responseData||null);
  }finally{busy=false;verifyButton.disabled=!selectedFile;downloadButton.disabled=false;reconcileButton.disabled=!selectedExport;}
 });
 downloadButton.addEventListener("click",async()=>{
  if(busy)return;
  busy=true;verifyButton.disabled=true;downloadButton.disabled=true;
  report("Preparing current outbox export…",null);
  try{
   const data=await api("/api/v1/actions/file-watchers/outbox/export");
   const blob=new Blob([JSON.stringify(data,null,2)+"\\n"],{type:"application/json"});
   const url=URL.createObjectURL(blob);
   const link=document.createElement("a");link.href=url;
   link.download="file-watcher-outbox-export-"+String(data.exported_at_ns||Date.now())+".json";
   document.body.append(link);link.click();link.remove();
   window.setTimeout(()=>URL.revokeObjectURL(url),1000);
   report("Current watcher outbox export downloaded. Preserve a copy outside this runtime's storage failure domain.",{
    record_count:data.record_count,source_revision:data.source_revision,sha256:data.sha256,
    imported:false,state_changed:false,replay_authorized:false
   });
  }catch(error){report("Could not export current watcher outbox: "+(error.message||"Unknown error."),null);}
  finally{busy=false;verifyButton.disabled=!selectedFile;downloadButton.disabled=false;}
 });
})();
