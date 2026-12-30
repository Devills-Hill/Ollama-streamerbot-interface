/* Native Commands & Redeems profile editor. All writes use the authenticated app API. */
(function(){
"use strict";
const $=id=>document.getElementById(id);
const sameProfileIdentity=(left,right)=>typeof left==="string"&&typeof right==="string"&&left.toLowerCase()===right.toLowerCase();
let pageLoadToken=0, selectionToken=0, previewLoadToken=0, historyLoadToken=0, revision=0, migrationRevision=0, migrationPreviewToken=0, migrationPreview=null, migrationCheckpoint="", nativeRewardId="", profiles=[], commands=[], redeems=[], diagnostics=[], dispatchHealth=null, profileReadiness=[], historyRecords=[], historyRevision=0, historyOffset=0, historyOutcome="", nativeBroadcasterId="", selected=null, busy=false, redemptionRewardId="", redemptionCursors=[null], redemptionPageIndex=0, redemptionStatus="UNFULFILLED", redemptionSyncRevision=null, redemptionSyncState="", redemptionSyncTimer=null, redemptionEventRefreshTimer=null, redemptionStatusTimer=null, redemptionLoadToken=0, redemptionStatusLoadToken=0, redemptionLastListAt=0, activeView="all", activeState="all";
const status=(message)=>{const node=$("commands-redeems-status");if(node)node.textContent=message};
function renderDispatchHealth(snapshot){
 const node=$("commands-redeems-dispatch-health");if(!node)return;
 if(!snapshot||typeof snapshot!=="object"){node.textContent="Dispatch health unavailable; live dispatch readiness must be treated as unknown.";return;}
 const allowed=(value,values)=>values.includes(value)?value:"unknown";
 const count=value=>Number.isSafeInteger(value)&&value>=0?String(value):"unknown";
 const worker=allowed(snapshot.worker_status,["running","stopped","stopping"]);
 const health=allowed(snapshot.worker_health,["healthy","degraded"]);
 const history=allowed(snapshot.history_status,["enabled","disabled","degraded"]);
 const dedupe=allowed(snapshot.dedupe_status,["healthy","degraded","disabled"]);
 const errors=count(snapshot.worker_error_count),depth=count(snapshot.queue_depth);
 const capacity=count(snapshot.queue_capacity),dropped=count(snapshot.queue_dropped);
 const profiles=Array.isArray(snapshot.profiles)?snapshot.profiles:[];
 const blocked=profiles.reduce((total,item)=>total+(Number.isSafeInteger(item?.output_blocked)&&item.output_blocked>=0?item.output_blocked:0),0);
 const warnings=[];
 if(worker!=="running")warnings.push("workers "+worker);
 const queueDepth=Number.isSafeInteger(snapshot.queue_depth)&&snapshot.queue_depth>=0?snapshot.queue_depth:null;
 if(worker==="stopped"&&queueDepth!==null&&queueDepth>0)
  warnings.push("workers stopped with "+queueDepth+" pending event(s); restart dispatch workers to resume processing");
 else if(worker==="stopping"&&queueDepth!==null&&queueDepth>0)
  warnings.push(queueDepth+" event(s) waiting for workers to finish draining");
 if(health!=="healthy")warnings.push("worker health "+health);
 if(history!=="enabled")warnings.push("history "+history);
 if(dedupe!=="healthy")warnings.push("dedupe "+dedupe);
 if(errors!=="0"&&errors!=="unknown")warnings.push(errors+" worker error(s)");
 if(dropped!=="0"&&dropped!=="unknown")warnings.push(dropped+" queue drop(s)");
 const queuePressure=Number.isSafeInteger(snapshot.queue_depth)&&Number.isSafeInteger(snapshot.queue_capacity)&&snapshot.queue_capacity>0&&snapshot.queue_depth/snapshot.queue_capacity>=0.8;
 if(queuePressure)warnings.push("queue near capacity");
 const retryCount=count(snapshot.safe_retry_grants),retryExpiring=count(snapshot.safe_retry_expiring_within_60s);
 const retryExpired=count(snapshot.safe_retry_expired_total),retryEvicted=count(snapshot.safe_retry_evicted_total);
 const retryNext=typeof snapshot.safe_retry_next_expiry_seconds==="number"&&Number.isFinite(snapshot.safe_retry_next_expiry_seconds)&&snapshot.safe_retry_next_expiry_seconds>=0?Math.ceil(snapshot.safe_retry_next_expiry_seconds)+"s":"none";
 const retrySummary="safe retries "+retryCount+" active (next expiry "+retryNext+", "+retryExpiring+" expiring within 60s; "+retryExpired+" expired, "+retryEvicted+" evicted)";
 if(retryExpiring!=="0"&&retryExpiring!=="unknown")warnings.push(retryExpiring+" safe retry grant(s) expiring soon");
 node.textContent="Dispatch runtime: workers "+worker+" ("+health+") · queue "+depth+"/"+capacity+" pending · dropped "+dropped+" · worker errors "+errors+" · output blocked "+blocked+" · history "+history+" · durable dedupe "+dedupe+" · "+retrySummary+(warnings.length?" · Attention: "+warnings.join(", "):" · operational dependencies available");
 node.dataset.health=warnings.length?"degraded":"healthy";
}
function renderSafeRetryCandidates(candidates){
 const root=$("commands-redeems-safe-retries");if(!root)return;
 root.replaceChildren();
 const items=Array.isArray(candidates)?candidates.slice(0,100):[];
 const heading=document.createElement("h3");heading.textContent="Recoverable dispatch failures ("+items.length+")";root.append(heading);
 const help=document.createElement("p");help.className="muted";help.textContent="These deliveries failed before the output handler ran. Retry becomes available only after the underlying issue is repaired; grants expire automatically.";root.append(help);
 if(!items.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No safe retries are currently waiting.";root.append(empty);return;}
 for(const item of items){
  if(!item||typeof item.provider_event_id!=="string"||!["command","redeem"].includes(item.kind)||typeof item.profile_id!=="string")continue;
  const row=document.createElement("div");row.className="row";row.style.cssText="align-items:center;justify-content:space-between;margin:6px 0";
  const reasonLabels={rng_failed:"Random-value storage failed",rng_unavailable:"Random-value store unavailable",pre_delivery_failure:"Failed before output handler"};const reason=typeof item.reason==="string"&&Object.prototype.hasOwnProperty.call(reasonLabels,item.reason)?reasonLabels[item.reason]:"Pre-delivery failure";const label=document.createElement("span");label.textContent=(item.kind==="command"?"Command":"Redeem")+" · "+String(item.display_name||item.profile_id).slice(0,100)+" · "+reason+" · expires in "+(Number.isSafeInteger(item.expires_in_seconds)?item.expires_in_seconds:"?")+"s";
  const retrying=item.in_progress===true;
  const button=document.createElement("button");button.type="button";button.className="secondary";button.textContent=retrying?"Retry in progress…":"Retry safely";button.disabled=busy||retrying;
  button.onclick=async()=>{if(busy)return;busy=true;button.disabled=true;try{
   const result=await api("/api/v1/commands-redeems/retry-safe-delivery",{method:"POST",body:JSON.stringify({provider_event_id:item.provider_event_id})});
   status("Safe retry queued ("+result.outcome+")."+(result.audit_recorded===false?" Activity audit could not be recorded.":""));await load();
  }catch(error){status("Safe retry was not queued. "+error.message);button.disabled=false;}
  finally{busy=false;await refreshSafeRetryCandidates();}};
  row.append(label,button);root.append(row);
 }
}
async function refreshSafeRetryCandidates(expectedLoadToken=pageLoadToken){
 try{
  const result=await api("/api/v1/commands-redeems/safe-retries",{feedback:false,timeoutMs:8000});
  if(!result||typeof result.available!=="boolean"||!Array.isArray(result.items)||result.items.length>100||
     !result.items.every(item=>item&&typeof item.provider_event_id==="string"&&item.provider_event_id.length<=256&&
      ["command","redeem"].includes(item.kind)&&typeof item.profile_id==="string"&&item.profile_id.length<=200&&
      typeof item.display_name==="string"&&item.display_name.length<=100&&
      Number.isSafeInteger(item.expires_in_seconds)&&item.expires_in_seconds>=0&&item.expires_in_seconds<=600&&
      ["pre_delivery_failure","rng_failed","rng_unavailable"].includes(item.reason)&&
      typeof item.in_progress==="boolean"))throw new Error("Invalid safe-retry response");
  if(expectedLoadToken!==pageLoadToken)return;
  dispatchHealth={...(dispatchHealth||{}),safe_retry_candidates:result.available?result.items:[]};
  renderSafeRetryCandidates(dispatchHealth.safe_retry_candidates);
 }catch(_error){
  if(expectedLoadToken!==pageLoadToken)return;
  dispatchHealth={...(dispatchHealth||{}),safe_retry_candidates:[]};
  const root=$("commands-redeems-safe-retries");
  if(root)root.textContent="Safe recovery list unavailable; refresh dispatch health before retrying.";
 }
}
function redemptionRecoveryIsCurrent(result){
 return result&&result.confirmed===true&&result.state_current!==false&&result.stale!==true&&result.unordered!==true;
}
function renderRedemptionReconciliationHealth(snapshot){
 const node=$("commands-redeems-reconciliation-health");if(!node)return;
 if(!snapshot||typeof snapshot!=="object"||Array.isArray(snapshot)){node.textContent="Twitch redemption reconciliation health unavailable.";node.dataset.health="degraded";node.setAttribute("aria-label","Twitch redemption reconciliation health unavailable");return;}
 const states=["unavailable","stopped","waiting","syncing","healthy","degraded","stopping"];
 const state=typeof snapshot.state==="string"&&states.includes(snapshot.state)?snapshot.state:"unknown";
 const isRecord=value=>value!==null&&typeof value==="object"&&!Array.isArray(value);
 const count=value=>Number.isSafeInteger(value)&&value>=0?String(value):"unknown";
 const result=isRecord(snapshot.last_result)?snapshot.last_result:{};
 const checked=count(result.checked),changed=count(result.reconciled),refreshed=count(result.refreshed);
 const stale=count(result.stale_ignored),unordered=count(result.unordered),misses=count(result.not_in_status_filter);
 const failures=count(snapshot.consecutive_failures),runs=count(snapshot.runs_completed);
 const formatTimestamp=value=>{
  if(typeof value!=="string"||value.length>80)return "unknown";
  const date=new Date(value);
  return Number.isNaN(date.getTime())?"unknown":new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"}).format(date);
 };
 const next=snapshot.next_run_at?formatTimestamp(snapshot.next_run_at):"not scheduled";
 const lastRun=snapshot.last_run?formatTimestamp(snapshot.last_run):"not run yet";
 const detail=state==="healthy"||state==="degraded"||state==="syncing"
  ?" · last pass: "+checked+" checked, "+changed+" changed, "+refreshed+" refreshed, "+stale+" stale, "+unordered+" unordered, "+misses+" outside current status filter":"";
 const issueLabels={overflow_recovery:"overflow recovery",pending_delivery_recovery:"pending EventSub delivery recovery",helix_reconciliation:"Helix reconciliation"};
 const issues=Array.isArray(result.recovery_issues)
  ?result.recovery_issues.filter(item=>Object.prototype.hasOwnProperty.call(issueLabels,item)).map(item=>issueLabels[item]):[];
 const recovery=[];
 [["overflow_recovery","overflow"],["pending_delivery_recovery","pending deliveries"]].forEach(([key,label])=>{
  const item=result[key];
  if(!item||typeof item!=="object")return;
  const reasons={completed:"completed",no_recoverable_overflow:"no recoverable overflow",drained:"drained",recovery_failed:"failed",invalid_recovery_result:"invalid result",invalid_recovery_reason:"invalid reason",shutdown_requested:"stopped for shutdown",backpressured:"consumer backpressured",callback_error:"consumer callback failed",retry_in_progress:"retry already in progress",batch_limit:"batch limit reached",pending:"deliveries remain pending"};
  const reason=Object.prototype.hasOwnProperty.call(reasons,item.reason)?reasons[item.reason]:"unknown";
  const progress=key==="overflow_recovery"
   ?" · "+count(item.recovered)+" recovered / "+count(item.checked)+" checked"
   :" · "+count(item.retried)+" retried / "+count(item.pending)+" pending";
  const partial=item.partial===true?" · partial": "";
  const partialLabels={history_window_limited:"history window limited",reward_scan_limited:"reward scan limited",page_limit_reached:"page limit reached",time_budget_exhausted:"time budget exhausted",api_unavailable:"API unavailable"};
  const partialReasons=Array.isArray(item.partial_reasons)
   ?item.partial_reasons.filter(code=>typeof code==="string"&&Object.prototype.hasOwnProperty.call(partialLabels,code)).map(code=>partialLabels[code]):[];
  const partialDetail=partialReasons.length?" ("+partialReasons.join(", ")+")":"";
  recovery.push(label+" "+reason+progress+partial+partialDetail);
 });
 const warning=issues.length?" · attention: "+issues.join(", "):"";
 const recoveryDetail=recovery.length?" · repair: "+recovery.join("; "):"";
 node.textContent="Twitch redemption reconciliation: "+state+" · runs "+runs+" · consecutive failures "+failures+" · last run: "+lastRun+detail+recoveryDetail+warning+" · next run: "+next;
 node.dataset.health=state==="degraded"||state==="unavailable"||state==="unknown"?"degraded":state==="healthy"?"healthy":state==="stopped"?"stopped":state==="stopping"?"degraded":"pending";
 node.setAttribute("aria-label",node.textContent);
}
const api=window.api;
function profileId(item){
 if(typeof item.identity==="string"&&item.identity)return item.identity;
 const name=String(item.name||"").trim();
 // Keep the stable local identity within the backend's ASCII ID contract.
 // The readable prefix helps diagnostics; the hash distinguishes names that
 // collapse to the same slug (for example "!hello" and "hello").
 const canonicalName=name.toLowerCase();
 let hash=2166136261;
 for(let index=0;index<canonicalName.length;index++){hash^=canonicalName.charCodeAt(index);hash=Math.imul(hash,16777619)>>>0;}
 const slug=canonicalName.replace(/[^a-z0-9_-]+/g,"-").replace(/^-+|-+$/g,"").slice(0,120)||"command";
 if(nativeBroadcasterId&&/^[a-z0-9_-]{1,120}$/.test(slug)){
  // Match the same account-scoped identity used by the native command
  // creation flow; unscoped legacy IDs are deliberately not active profiles.
  return "twitch:"+nativeBroadcasterId+":command:"+slug;
 }
 return "legacy:command-name:"+slug+"-"+hash.toString(16).padStart(8,"0");
}
function renderList(){
 const root=$("commands-redeems-list");if(!root)return;root.replaceChildren();
 const query=($("commands-redeems-search")?.value||"").trim().toLowerCase();
 const rows=[
  ...commands.map(item=>({kind:"command",id:profileId(item),name:item.name,discovered:true})),
  ...redeems.map(item=>({kind:"redeem",id:item.profile_id,name:item.title,discovered:true,reward:item})),
  ...profiles.filter(p=>p.kind==="redeem"&&!redeems.some(r=>r.profile_id.toLowerCase()===p.id.toLowerCase())).map(p=>({kind:"redeem",id:p.id,name:p.display_name,profile:p,observed:true})),
  ...profiles.filter(p=>p.kind==="command"&&!commands.some(c=>profileId(c).toLowerCase()===p.id.toLowerCase())).map(p=>({kind:"command",id:p.id,name:p.display_name,profile:p}))
 ];
 const scoped=rows.filter(x=>activeView==="all"||x.kind===activeView);
 const stateScoped=scoped.filter(x=>activeState==="all"||(activeState==="enabled"?!!x.profile?.enabled:!x.profile?.enabled));
 const filtered=stateScoped.filter(x=>(x.kind+" "+x.name+" "+x.id).toLowerCase().includes(query));
 const scopeLabel=$("commands-redeems-search-scope");
 if(scopeLabel)scopeLabel.textContent=(activeView==="all"?"commands and redeems":activeView==="command"?"commands":"redeems")+(activeState==="all"?"":" · "+(activeState==="enabled"?"enabled":"disabled / drafts"));
 for(const [state,id] of [["all","commands-redeems-state-all"],["enabled","commands-redeems-state-enabled"],["disabled","commands-redeems-state-disabled"]]){const button=$(id);if(button){button.setAttribute("aria-pressed",String(activeState===state));button.classList.toggle("secondary",activeState!==state);}}
 for(const [view,id] of [["all","commands-redeems-view-all"],["command","commands-redeems-view-commands"],["redeem","commands-redeems-view-redeems"]]){
  const button=$(id);if(button){button.setAttribute("aria-pressed",String(activeView===view));button.classList.toggle("secondary",activeView!==view);}
 }
 if(!filtered.length){const p=document.createElement("p");p.className="muted";p.textContent=query?"No matching items in this view.":"No "+(activeView==="all"?"commands or redeems":activeView==="command"?"commands":"redeems")+" found. Refresh discovery or create a local profile.";root.append(p);return}
 for(const item of filtered){
  const button=document.createElement("button");button.type="button";button.className="secondary";button.style.cssText="display:block;width:100%;text-align:left;margin:4px 0";
  const profile=profiles.find(p=>p.kind===item.kind&&p.id.toLowerCase()===item.id.toLowerCase());
  const diagnostic=diagnostics.find(d=>d.kind===item.kind&&d.profile_id===item.id);
  const readiness=profileReadiness.find(d=>d.kind===item.kind&&d.profile_id===item.id);
  const readinessLabel=readiness?" · readiness: "+readiness.status:"";
  const outcomeLabels={output_blocked:"Output blocked",dispatched_to_handler:"Dispatched",handler_failed:"Handler failed",rng_failed:"RNG failed",rng_unavailable:"RNG unavailable",suppressed:"Suppressed",queue_full:"Queue full",duplicate:"Duplicate",invalid_profile:"Invalid profile",unmatched_or_ambiguous:"Unmatched / ambiguous"};
  const retrySafetyLabels={safe_after_repair:"safe to retry after repair",manual_review:"manual review before retry",not_applicable:"no retry required"};
  const retrySafety=diagnostic&&Object.prototype.hasOwnProperty.call(retrySafetyLabels,diagnostic.retry_safety)
   ?retrySafetyLabels[diagnostic.retry_safety]:"retry safety unknown";
  const diagnosticLabel=diagnostic?" · "+diagnostic.dispatched+" dispatched / "+(Number.isSafeInteger(diagnostic.output_blocked)?diagnostic.output_blocked:0)+" output blocked / "+diagnostic.suppressed+" suppressed / "+diagnostic.failed+" failed · last: "+(outcomeLabels[diagnostic.last_outcome]||diagnostic.last_outcome)+" · "+retrySafety:" · no runtime activity";
  if(diagnostic&&typeof diagnostic.last_outcome_guidance==="string"){
   button.title=diagnostic.last_outcome_guidance.slice(0,320);
  }
  button.textContent=(item.kind==="command"?"COMMAND · ":"REDEEM · ")+item.name+" — "+(profile?(profile.enabled?"Enabled":"Disabled"):"Not configured")+readinessLabel+diagnosticLabel;
  button.onclick=()=>selectItem(item,profile);root.append(button);
  if(profile){
   const stateButton=document.createElement("button");stateButton.type="button";stateButton.className="secondary";
   stateButton.style.cssText="margin:0 0 8px 8px;padding:4px 10px";
   stateButton.textContent=profile.enabled?"Disable profile":"Enable profile";
   stateButton.disabled=busy||(!profile.enabled&&profile.identity_scope==="legacy_unscoped");
   stateButton.title=profile.identity_scope==="legacy_unscoped"?"Migrate to a provider/account identity before enabling.":"Change only this local response profile; provider command/reward state is not modified.";
   stateButton.onclick=async event=>{
    event.stopPropagation();if(busy)return;
    const operationSelection=selectionToken;
    const targetKind=profile.kind,targetId=profile.id,targetWasEnabled=profile.enabled;
    busy=true;stateButton.disabled=true;
    try{
     const result=await api("/api/v1/commands-redeems/profile/state",{method:"POST",body:JSON.stringify({
      kind:targetKind,id:targetId,state:targetWasEnabled?"Disabled":"Enabled",expected_revision:revision
     })});
     revision=result.revision;profiles=result.profiles||[];renderList();
     if(operationSelection===selectionToken){
      if(selected?.kind===targetKind&&selected?.id?.toLowerCase()===targetId.toLowerCase()){
       const enabledEditor=$("commands-redeems-enabled");
       if(enabledEditor)enabledEditor.checked=!targetWasEnabled;
      }
      status("Local profile "+(targetWasEnabled?"disabled":"enabled")+". Provider command/reward state was not changed.");
     }
    }catch(error){
     if(operationSelection===selectionToken)status("Profile state was not changed. "+error.message);
    }
    finally{busy=false;renderList();}
   };
   root.append(stateButton);
  }
 }
}
function initNativeRewardEditor(){
 const workspace=$("commands-redeems-workspace"),list=$("commands-redeems-list");
 if(!workspace||!list||$("commands-redeems-reward-manager"))return;
 let rewardEditorToken=0,rewardDraftDirty=false;
 const section=document.createElement("section");section.id="commands-redeems-reward-manager";section.className="card";section.style.marginTop="12px";
 const heading=document.createElement("h3");heading.textContent="Native Twitch Channel Points reward manager";
 const help=document.createElement("p");help.className="muted";help.textContent="Create a new reward or edit a reward owned by this application. Changes are sent directly to Twitch and require the broadcaster channel:manage:redemptions grant. New rewards are disabled by default.";
 const grid=document.createElement("div");grid.className="grid";
 const addField=(id,label,type,value)=>{
  const wrap=document.createElement("div"),caption=document.createElement("label"),input=document.createElement("input");
  caption.htmlFor=id;caption.textContent=label;input.id=id;input.type=type;input.value=value??"";
  if(type==="checkbox"){input.checked=Boolean(value);input.style.width="auto";caption.prepend(input);wrap.append(caption);}
  else wrap.append(caption,input);
  grid.append(wrap);return input;
 };
 const title=addField("native-reward-title","Reward title","text","");title.maxLength=45;
 const cost=addField("native-reward-cost","Channel Points cost","number",100);cost.min="1";cost.max="1000000000";cost.step="1";
 const promptWrap=document.createElement("div"),promptLabel=document.createElement("label"),prompt=document.createElement("textarea");
 promptLabel.htmlFor="native-reward-prompt";promptLabel.textContent="Viewer prompt";prompt.id="native-reward-prompt";prompt.maxLength=200;prompt.rows=2;promptWrap.append(promptLabel,prompt);grid.append(promptWrap);
 const color=addField("native-reward-color","Background color","text","#9147FF");color.pattern="#[0-9A-Fa-f]{6}";
 const enabled=addField("native-reward-enabled","Reward enabled","checkbox",false);
 const inputRequired=addField("native-reward-input-required","Require viewer input","checkbox",false);
 const paused=addField("native-reward-paused","Pause reward","checkbox",false);
 const skip=addField("native-reward-skip-queue","Automatically fulfil redemptions","checkbox",false);
 const maxStreamEnabled=addField("native-reward-max-stream-enabled","Limit redemptions per stream","checkbox",false);
 const maxStream=addField("native-reward-max-stream","Maximum per stream","number",1);maxStream.min="1";maxStream.max="1000000000";
 const maxUserEnabled=addField("native-reward-max-user-enabled","Limit per viewer per stream","checkbox",false);
 const maxUser=addField("native-reward-max-user","Maximum per viewer per stream","number",1);maxUser.min="1";maxUser.max="1000000000";
 const cooldownEnabled=addField("native-reward-cooldown-enabled","Enable global cooldown","checkbox",false);
 const cooldown=addField("native-reward-cooldown","Global cooldown seconds","number",60);cooldown.min="1";cooldown.max="1000000000";
 const actions=document.createElement("div");actions.className="row";
 const create=document.createElement("button");create.type="button";create.id="native-reward-create";create.textContent="Create Twitch reward";
 const update=document.createElement("button");update.type="button";update.className="secondary";update.id="native-reward-update";update.textContent="Update selected reward";update.disabled=true;
 const clear=document.createElement("button");clear.type="button";clear.className="secondary";clear.textContent="New reward draft";
 const remove=document.createElement("button");remove.type="button";remove.className="secondary";remove.textContent="Delete selected app reward";remove.disabled=true;
 const state=document.createElement("p");state.id="native-reward-manager-status";state.className="muted";state.setAttribute("role","status");state.setAttribute("aria-live","polite");state.textContent="Connect the native broadcaster account to manage rewards.";
 actions.append(create,update,clear,remove);section.append(heading,help,grid,actions,state);
 list.parentElement.parentElement.parentElement.insertBefore(section,list.parentElement.parentElement);
 const setFields=(reward,force=false)=>{
  if(rewardDraftDirty&&!force&&!confirm("Discard unsaved Twitch reward changes?"))return false;
  rewardDraftDirty=false;
  rewardEditorToken++;
  nativeRewardId=reward?.id||"";
  title.value=reward?.title||"";cost.value=reward?.cost??100;prompt.value=reward?.prompt||"";
  color.value=reward?.background_color||"#9147FF";enabled.checked=reward?.is_enabled===true;
  inputRequired.checked=reward?.is_user_input_required===true;paused.checked=reward?.is_paused===true;
  skip.checked=reward?.should_redemptions_skip_request_queue===true;
  const streamSetting=reward?.max_per_stream_setting||{},userSetting=reward?.max_per_user_per_stream_setting||{},cooldownSetting=reward?.global_cooldown_setting||{};
  maxStreamEnabled.checked=streamSetting.is_enabled===true;maxStream.value=streamSetting.max_per_stream||1;
  maxUserEnabled.checked=userSetting.is_enabled===true;maxUser.value=userSetting.max_per_user_per_stream||1;
  cooldownEnabled.checked=cooldownSetting.is_enabled===true;cooldown.value=cooldownSetting.global_cooldown_seconds||60;
  update.disabled=!nativeRewardId;
  create.disabled=!nativeBroadcasterId;update.disabled=!nativeBroadcasterId||!nativeRewardId;
  remove.disabled=!nativeBroadcasterId||!nativeRewardId;
  return true;
 };
 grid.addEventListener("input",()=>{rewardDraftDirty=true;});
 grid.addEventListener("change",()=>{rewardDraftDirty=true;});
 const rewardMatchesFields=(reward,fields)=>{
  if(!reward||typeof reward!=="object")return false;
  const stream=reward.max_per_stream_setting||{},perUser=reward.max_per_user_per_stream_setting||{},cooldown=reward.global_cooldown_setting||{};
  return reward.title===fields.title&&reward.cost===fields.cost&&reward.prompt===fields.prompt
   &&reward.background_color?.toLowerCase()===fields.background_color.toLowerCase()
   &&reward.is_enabled===fields.is_enabled
   &&reward.is_user_input_required===fields.is_user_input_required
   &&reward.should_redemptions_skip_request_queue===fields.should_redemptions_skip_request_queue
   &&reward.is_paused===(fields.is_paused===true)
   &&stream.is_enabled===fields.is_max_per_stream_enabled
   &&stream.max_per_stream===fields.max_per_stream
   &&perUser.is_enabled===fields.is_max_per_user_per_stream_enabled
   &&perUser.max_per_user_per_stream===fields.max_per_user_per_stream
   &&cooldown.is_enabled===fields.is_global_cooldown_enabled
   &&cooldown.global_cooldown_seconds===fields.global_cooldown_seconds;
 };
 const submit=async action=>{
  if(busy)return;
  if(!nativeBroadcasterId){state.textContent="Connect the native Twitch broadcaster account first.";return;}
  if(action==="update"&&!nativeRewardId){state.textContent="Select a discovered native Twitch reward before updating.";return;}
  const fields={title:title.value.trim(),cost:Number(cost.value),prompt:prompt.value,
   background_color:color.value,is_enabled:enabled.checked,is_user_input_required:inputRequired.checked,
   should_redemptions_skip_request_queue:skip.checked,
   is_max_per_stream_enabled:maxStreamEnabled.checked,max_per_stream:Number(maxStream.value),
   is_max_per_user_per_stream_enabled:maxUserEnabled.checked,max_per_user_per_stream:Number(maxUser.value),
   is_global_cooldown_enabled:cooldownEnabled.checked,global_cooldown_seconds:Number(cooldown.value)};
  if(action==="update")fields.is_paused=paused.checked;
  if(!title.value.trim()||!Number.isSafeInteger(fields.cost)||fields.cost<1||fields.cost>1000000000){
   state.textContent="Enter a reward title and a whole-number cost from 1 to 1,000,000,000.";return;
  }
  if(inputRequired.checked&&!prompt.value.trim()){state.textContent="Enter a viewer prompt when viewer input is required.";return;}
  if(!/^#[0-9A-Fa-f]{6}$/.test(color.value)){state.textContent="Background color must use #RRGGBB format.";return;}
  if(!Number.isSafeInteger(fields.max_per_stream)||fields.max_per_stream<1||!Number.isSafeInteger(fields.max_per_user_per_stream)||fields.max_per_user_per_stream<1||!Number.isSafeInteger(fields.global_cooldown_seconds)||fields.global_cooldown_seconds<1){state.textContent="Reward limits and cooldown must be positive whole numbers.";return;}
  const verb=action==="create"?"Create a new Twitch reward?":"Update this Twitch reward?";
  const editorToken=rewardEditorToken,broadcasterId=nativeBroadcasterId,rewardId=nativeRewardId;
  const editorIsCurrent=()=>editorToken===rewardEditorToken
   &&broadcasterId===nativeBroadcasterId
   &&(action!=="update"||nativeRewardId===rewardId);
  const knownRewardIds=new Set(redeems.map(item=>item.id));
  if(!confirm(verb+" This change is applied directly to the connected channel."))return;
  busy=true;create.disabled=update.disabled=clear.disabled=remove.disabled=true;
  state.textContent="Waiting for Twitch confirmation…";
  try{
   const body={action,fields};if(action==="update")body.reward_id=rewardId;
   const result=await api("/api/v1/commands-redeems/rewards",{method:"POST",body:JSON.stringify(body)});
   if(!editorIsCurrent())return;
   const reward=result?.reward;
   if(!reward||typeof reward.id!=="string"||!reward.id||!rewardMatchesFields(reward,fields)){
    throw new Error("Twitch response did not contain the complete requested reward configuration.");
   }
   await load(true);
   if(!editorIsCurrent())return;
   rewardDraftDirty=false;
   state.textContent=(action==="create"?"Created ":"Updated ")+reward.title+" ("+reward.id+")."+(result.audit_recorded===false?" Twitch confirmed the change, but the local audit log could not be recorded.":"");
   setFields(reward,true);
  }catch(error){
   if(editorIsCurrent()){
    state.textContent="Reward change acknowledgement was not confirmed. Checking Twitch's reward catalog…";
    try{
     await load(true);
     if(editorToken!==rewardEditorToken||broadcasterId!==nativeBroadcasterId)return;
     const matches=action==="create"?redeems.filter(item=>!knownRewardIds.has(item.id)
       &&rewardMatchesFields(item,fields)):[];
     const observed=action==="update"?redeems.find(item=>item.id===rewardId):matches.length===1?matches[0]:null;
     const confirmed=action==="update"&&rewardMatchesFields(observed,fields);
     if(confirmed||(action==="create"&&matches.length===1)){
      setFields(observed,true);state.textContent=action==="create"
       ?"Twitch shows one newly discovered reward matching this creation request; verify its settings before proceeding."
       :"Twitch confirms the reward update despite the missing acknowledgement.";
     }else{
      state.textContent="Twitch's refreshed catalog does not uniquely confirm this change. Review the reward before attempting another update. "+error.message;
      if(observed)setFields(observed,true);
     }
    }catch(recoveryError){state.textContent="Reward change outcome remains unknown; catalog verification failed. Do not retry blindly. "+recoveryError.message;}
   }
  }
  finally{
   busy=false;
   create.disabled=!nativeBroadcasterId;update.disabled=!nativeBroadcasterId||!nativeRewardId;
   clear.disabled=false;remove.disabled=!nativeBroadcasterId||!nativeRewardId;
  }
 };
 create.onclick=()=>submit("create");update.onclick=()=>submit("update");clear.onclick=()=>setFields(null);
 remove.onclick=async()=>{
  if(busy||!nativeBroadcasterId||!nativeRewardId)return;
  const rewardId=nativeRewardId,rewardTitle=title.value,broadcasterId=nativeBroadcasterId;
  const editorToken=rewardEditorToken;
  if(!confirm("Permanently delete the selected app-managed Twitch reward '"+rewardTitle+"'? This cannot be undone."))return;
  busy=true;remove.disabled=true;state.textContent="Waiting for Twitch deletion confirmation…";
  const editorIsCurrent=()=>editorToken===rewardEditorToken&&broadcasterId===nativeBroadcasterId&&nativeRewardId===rewardId;
  try{
   const result=await api("/api/v1/commands-redeems/rewards",{method:"POST",body:JSON.stringify({action:"delete",reward_id:rewardId})});
   if(!editorIsCurrent())return;
   await load(true);
   if(editorIsCurrent()){
    rewardDraftDirty=false;nativeRewardId="";
    setFields(null,true);state.textContent="Deleted Twitch reward "+rewardTitle+"."+(result.audit_recorded===false?" Twitch confirmed deletion, but the local audit log could not be recorded.":"");
   }
  }catch(error){
   if(editorIsCurrent()){
    state.textContent="Deletion acknowledgement was not confirmed. Checking Twitch's reward catalog…";
    try{
     await load(true);
     if(!editorIsCurrent())return;
     const remaining=redeems.find(item=>item.id===rewardId);
     if(remaining){setFields(remaining,true);state.textContent="Twitch still lists this reward. It was not confirmed deleted; review its current state before retrying. "+error.message;}
     else{nativeRewardId="";rewardDraftDirty=false;setFields(null,true);state.textContent="Twitch no longer lists reward "+rewardTitle+". Deletion is confirmed despite the missing acknowledgement.";}
    }catch(recoveryError){
     if(editorIsCurrent())state.textContent="Reward deletion outcome remains unknown; catalog verification failed. Do not retry blindly. "+recoveryError.message;
    }
   }
  }
  finally{
   busy=false;
   create.disabled=!nativeBroadcasterId;update.disabled=!nativeBroadcasterId||!nativeRewardId;
   remove.disabled=!nativeBroadcasterId||!nativeRewardId;
  }
 };
 section._setReward=setFields;
 section._canLeave=()=>{if(!rewardDraftDirty)return true;if(!confirm("Discard unsaved Twitch reward changes?"))return false;rewardDraftDirty=false;return true;};
}
async function selectItem(item,existing){
 const rewardManager=$("commands-redeems-reward-manager");
 if(rewardManager&&rewardManager._canLeave&&!rewardManager._canLeave())return;
 const currentSelection=++selectionToken;
 // A preview belongs to the profile that initiated it; selection changes invalidate it.
 previewLoadToken++;
 // Invalidate an in-flight history response immediately, before profile detail
 // loading can yield and let the previous selection repaint the shared panel.
 const previousHistoryPanel=$("commands-redeems-history");
 historyLoadToken++;
 if(previousHistoryPanel)previousHistoryPanel.textContent="Loading selected profile history…";
 const nextRedemptionRewardId=item.kind==="redeem"?(item.reward?.id||item.id.split(":").pop()):"";
 if(redemptionRewardId!==nextRedemptionRewardId){
  redemptionRewardId="";redemptionLoadToken++;redemptionCursors=[null];redemptionPageIndex=0;
  redemptionSyncRevision=null;redemptionSyncState="";redemptionLastListAt=0;
  if(redemptionEventRefreshTimer){clearTimeout(redemptionEventRefreshTimer);redemptionEventRefreshTimer=null;}
  if(redemptionSyncTimer){clearInterval(redemptionSyncTimer);redemptionSyncTimer=null;}
 }
 selected={kind:item.kind,id:item.id,name:item.name};
 if(rewardManager)rewardManager._setReward(item.kind==="redeem"?item.reward||null:null);
 if(existing){
  try{
   const detail=await api("/api/v1/commands-redeems/profile?"+new URLSearchParams({kind:item.kind,id:item.id}).toString());
   if(currentSelection!==selectionToken)return;
   existing=detail.profile||existing;
  }catch(error){if(currentSelection===selectionToken)status("Could not load the selected profile details: "+error.message);return;}
  if(currentSelection!==selectionToken)return;
 }
 const profile=existing||{schema_version:1,id:item.id,kind:item.kind,display_name:item.name,enabled:false,mode:"observe_only",prompt:"",template:"",handler:"",cooldown_seconds:0,per_user_cooldown_seconds:0,rate_limit_per_minute:1,permission:"everyone",output_destination:"default",random_values:[]};
 $("commands-redeems-editor").hidden=false;
 $("commands-redeems-delete").hidden=!existing;
 $("commands-redeems-id").value=profile.id;$("commands-redeems-kind").value=profile.kind;$("commands-redeems-name").value=profile.display_name;
 $("commands-redeems-enabled").checked=profile.enabled;$("commands-redeems-mode").value=profile.mode;
 $("commands-redeems-prompt").value=profile.prompt;$("commands-redeems-template").value=profile.template;
 $("commands-redeems-handler").value=profile.handler||"greet_user";
 $("commands-redeems-handler-wrap").hidden=profile.mode!=="built_in";
 renderRandomSources(profile.random_values||[]);
 $("commands-redeems-cooldown").value=profile.cooldown_seconds;$("commands-redeems-per-user-cooldown").value=profile.per_user_cooldown_seconds;$("commands-redeems-rate-limit").value=profile.rate_limit_per_minute;
 $("commands-redeems-permission").value=profile.permission;
 $("commands-redeems-editor-title").textContent=item.kind==="command"?"Command profile":"Redeem profile";
 let identity=$("commands-redeems-identity");
 if(!identity){identity=document.createElement("p");identity.id="commands-redeems-identity";identity.className="muted";$("commands-redeems-editor-title").insertAdjacentElement("afterend",identity);}
 const accountId=profile.account_id||(nativeBroadcasterId&&item.id.startsWith("twitch:"+nativeBroadcasterId+":")?nativeBroadcasterId:"");
 const provider=profile.identity_provider||(item.id.startsWith("twitch:")?"twitch":"legacy");
 const scope=profile.identity_scope||(accountId?"account_scoped":"legacy_unscoped");
 identity.textContent="Identity · "+provider+" · "+(accountId?"account "+accountId:"unscoped legacy identity")+" · "+scope;
 identity.dataset.scope=scope;
 const readiness=profileReadiness.find(item=>item.kind===profile.kind&&item.profile_id===profile.id);
 if(readiness){
  const explain=[...(readiness.blockers||[]),...(readiness.warnings||[])];
  identity.textContent+=" · Readiness: "+readiness.status+(explain.length?" · "+explain.join(", "):"");
  identity.dataset.readiness=readiness.status;
 }else{
  identity.textContent+=" · Readiness: not evaluated";
  identity.dataset.readiness="unknown";
 }
 $("commands-redeems-preview-result").textContent="Preview has not been run.";
 loadHistory(profile.id,0);
 if(item.kind==="redeem"&&nativeBroadcasterId)loadRedemptions(item.reward?.id||item.id.split(":").pop());
}
function refreshVisibleRedemptionQueue(){
 if(document.hidden||!redemptionRewardId||busy||Date.now()-redemptionLastListAt<30000)return;
 const panel=$("commands-redeems-redemptions");
 if(panel&&redemptionStatus==="UNFULFILLED")loadRedemptions(redemptionRewardId);
}
document.addEventListener("visibilitychange",()=>{
 if(!document.hidden)refreshVisibleRedemptionQueue();
});
window.addEventListener("focus",refreshVisibleRedemptionQueue);
function startRedemptionReconciliation(rewardId){
 if(redemptionSyncTimer)clearInterval(redemptionSyncTimer);
 redemptionSyncTimer=setInterval(async()=>{
  if(redemptionRewardId!==rewardId||document.hidden||redemptionStatus!=="UNFULFILLED")return;
  const syncRewardId=rewardId,syncLoadToken=redemptionLoadToken;
  try{
   const state=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify({action:"sync_status",after_revision:redemptionSyncRevision===null?0:redemptionSyncRevision})});
   if(redemptionRewardId!==syncRewardId||redemptionLoadToken!==syncLoadToken)return;
   const stateKey=String(state.provider_state||"unknown");
   const revision=Number.isSafeInteger(state.revision)?state.revision:0;
   const changed=redemptionSyncRevision!==null&&revision!==redemptionSyncRevision;
   const reconnected=redemptionSyncState!==""&&redemptionSyncState!=="connected"&&stateKey==="connected";
   const previousRevision=redemptionSyncRevision||0;
   const eventMarkers=Array.isArray(state.events)?state.events:[state.last_event].filter(item=>item&&typeof item==="object");
   const eventMatchesReward=eventMarkers.some(event=>event&&event.reward_id===rewardId
    &&Number.isSafeInteger(event.revision)&&event.revision>previousRevision);
   const eventHistoryGap=state.history_gap===true||(eventMarkers.length>0
    &&Number.isSafeInteger(eventMarkers[0].revision)&&eventMarkers[0].revision>previousRevision+1);
   redemptionSyncRevision=revision;redemptionSyncState=stateKey;
   if(state.redemption_reconciliation&&typeof state.redemption_reconciliation==="object"){
    renderRedemptionReconciliationHealth(state.redemption_reconciliation);
   }
   const periodicReconcile=Date.now()-redemptionLastListAt>=60000;
   if(changed&&(eventMatchesReward||eventHistoryGap)){
    if(redemptionEventRefreshTimer)clearTimeout(redemptionEventRefreshTimer);
    redemptionEventRefreshTimer=setTimeout(()=>{
     redemptionEventRefreshTimer=null;
     if(redemptionRewardId===rewardId&&!document.hidden&&!busy)loadRedemptions(rewardId);
    },750);
   }else if(reconnected||periodicReconcile){
    if(redemptionEventRefreshTimer){clearTimeout(redemptionEventRefreshTimer);redemptionEventRefreshTimer=null;}
    if(!document.hidden&&!busy)await loadRedemptions(rewardId);
   }
  }catch(_error){/* Retry on the next poll; Helix list remains authoritative. */}
 },10000);
}
async function loadRedemptions(rewardId, requestedCursor){
 const anchor=$("commands-redeems-history");if(!anchor||!rewardId)return;
 if(redemptionRewardId!==rewardId){
  redemptionRewardId=rewardId;redemptionCursors=[null];redemptionPageIndex=0;
  redemptionSyncRevision=null;redemptionSyncState="";redemptionLastListAt=0;
  if(redemptionSyncTimer){clearInterval(redemptionSyncTimer);redemptionSyncTimer=null;}
  startRedemptionReconciliation(rewardId);
 }
 const loadToken=++redemptionLoadToken;
 const cursor=arguments.length>1?requestedCursor:redemptionCursors[redemptionPageIndex];
 let panel=$("commands-redeems-redemptions");
 if(!panel){panel=document.createElement("section");panel.id="commands-redeems-redemptions";panel.className="card";panel.style.marginTop="12px";anchor.parentElement.append(panel);}
 panel.textContent="Loading "+redemptionStatus.toLowerCase()+" redemptions…";
 try{
  const request={action:"list",reward_id:rewardId,status:redemptionStatus,first:50};if(cursor)request.after=cursor;
  const data=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify(request)});
  if(loadToken!==redemptionLoadToken||redemptionRewardId!==rewardId)return;
  if(!data||!Array.isArray(data.redemptions)
      ||(data.next_cursor!==null&&data.next_cursor!==undefined
        &&(typeof data.next_cursor!=="string"||!data.next_cursor||data.next_cursor.length>512))){
   throw new Error("The redemption queue returned an invalid page.");
  }
  redemptionLastListAt=Date.now();
  panel.replaceChildren();const heading=document.createElement("h3");heading.textContent=redemptionStatus.charAt(0)+redemptionStatus.slice(1).toLowerCase()+" reward redemptions";panel.append(heading);
  const items=data.redemptions||[];
  const filterWrap=document.createElement("div");filterWrap.className="grid";
  const filterLabel=document.createElement("label");filterLabel.textContent="Status ";
  const filter=document.createElement("select");
  [["UNFULFILLED","Unfulfilled"],["FULFILLED","Fulfilled"],["CANCELED","Canceled"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=value;option.textContent=label;filter.append(option);});
  filter.value=redemptionStatus;filter.onchange=()=>{redemptionStatus=filter.value;redemptionCursors=[null];redemptionPageIndex=0;loadRedemptions(rewardId,null);};
  filterLabel.append(filter);filterWrap.append(filterLabel);
  const refresh=document.createElement("button");refresh.type="button";refresh.className="secondary";refresh.textContent="Refresh queue";
  refresh.onclick=()=>{if(!busy){refresh.disabled=true;loadRedemptions(rewardId).finally(()=>{refresh.disabled=false;});}};
  const exportPage=document.createElement("button");exportPage.type="button";exportPage.className="secondary";exportPage.textContent="Export this page (CSV)";
  exportPage.disabled=!Array.isArray(data.redemptions)||data.redemptions.length===0;
  exportPage.onclick=()=>{
   const columns=["reward_id","redemption_id","status","user_name","user_login","user_input","redeemed_at"];
   const cell=value=>{
    let text=String(value??"");
    const first=text.trimStart()[0];if(["=","+","@","-"].includes(first))text="'"+text;
    return '"'+text.replace(/"/g,'""')+'"';
   };
   const csv="\uFEFF"+[columns.join(","),...items.map(item=>[
    rewardId,item.id,redemptionStatus,item.user_name,item.user_login,item.user_input,item.redeemed_at
   ].map(cell).join(","))].join("\r\n");
   const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
   const link=document.createElement("a");link.href=url;
   link.download="twitch-redemptions-"+rewardId.replace(/[^a-zA-Z0-9_-]/g,"_")+"-"+redemptionStatus.toLowerCase()+"-page-"+(redemptionPageIndex+1)+".csv";
   document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  const refreshed=document.createElement("span");refreshed.className="muted";refreshed.setAttribute("aria-live","polite");
  refreshed.textContent="Updated "+new Date(redemptionLastListAt).toLocaleTimeString();
  const exportAll=document.createElement("button");exportAll.type="button";exportAll.className="secondary";exportAll.textContent="Export all results (CSV)";
  exportAll.title="Fetch every page of the selected redemption status from Twitch and export one CSV.";
  exportAll.onclick=async()=>{
   if(busy||loadToken!==redemptionLoadToken)return;
   const exportToken=redemptionLoadToken,exportRewardId=redemptionRewardId;
   const exportBroadcasterId=nativeBroadcasterId,exportStatus=redemptionStatus;
   const exportIsCurrent=()=>loadToken===exportToken&&redemptionLoadToken===exportToken
    &&exportRewardId===redemptionRewardId&&exportBroadcasterId===nativeBroadcasterId
    &&exportStatus===redemptionStatus;
   exportAll.disabled=true;exportPage.disabled=true;
   const all=[],seen=new Set(),cursors=new Set();let next=null,pages=0;
   try{
    do{
     if(!exportIsCurrent())return;
     const request={action:"list",reward_id:exportRewardId,status:exportStatus,first:50};if(next)request.after=next;
     const page=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify(request)});
     if(!exportIsCurrent())return;
     if(!page||!Array.isArray(page.redemptions)||(page.next_cursor!==null&&page.next_cursor!==undefined&&(typeof page.next_cursor!=="string"||!page.next_cursor||page.next_cursor.length>512)))throw new Error("Twitch returned an invalid redemption page.");
     page.redemptions.forEach(item=>{if(item&&typeof item.id==="string"&&item.id&&!seen.has(item.id)){seen.add(item.id);all.push(item);}});
     pages++;next=page.next_cursor||null;
     if(next&&cursors.has(next))throw new Error("Twitch repeated a pagination cursor; export stopped to avoid a loop.");
     if(next)cursors.add(next);
     exportAll.textContent="Fetching page "+(pages+1)+"…";
    }while(next&&pages<100);
    if(!exportIsCurrent())return;
    if(next)throw new Error("The 100-page safety limit was reached. No partial CSV was downloaded; narrow the export or export a smaller status range.");
    const columns=["reward_id","redemption_id","status","user_name","user_login","user_input","redeemed_at"];
    const cell=value=>{let text=String(value??"");if(["=","+","@","-"].includes(text.trimStart()[0]))text="'"+text;return '"'+text.replace(/"/g,'""')+'"';};
    const csv="\uFEFF"+[columns,...all.map(item=>[exportRewardId,item.id,exportStatus,item.user_name,item.user_login,item.user_input,item.redeemed_at])].map(row=>row.map(cell).join(",")).join("\r\n");
    const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
    const link=document.createElement("a");link.href=url;
    link.download="twitch-redemptions-"+exportRewardId.replace(/[^a-zA-Z0-9_-]/g,"_")+"-"+exportStatus.toLowerCase()+"-all.csv";
    document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    status("Exported "+all.length+" unique redemption(s) across "+pages+" page(s).");
   }catch(error){if(exportIsCurrent())status("Full redemption export stopped: "+error.message);}
   finally{
    if(exportIsCurrent()){exportAll.disabled=false;exportPage.disabled=false;exportAll.textContent="Export all results (CSV)";}
   }
  };
  filterWrap.append(refresh,exportPage,exportAll,refreshed);panel.append(filterWrap);
  const selected=new Set();
  const toolbar=document.createElement("div");toolbar.className="grid";toolbar.style.margin="8px 0";
  const searchWrap=document.createElement("label");searchWrap.textContent="Search current page ";
  const search=document.createElement("input");search.type="search";search.placeholder="Username, login or redemption text";search.autocomplete="off";
  search.setAttribute("aria-label","Search redemptions on the current page");searchWrap.append(search);
  const searchCount=document.createElement("span");searchCount.className="muted";searchCount.setAttribute("aria-live","polite");searchCount.textContent=items.length+" redemptions on this page";
  const clearSearch=document.createElement("button");clearSearch.type="button";clearSearch.className="secondary";clearSearch.textContent="Clear search";clearSearch.disabled=true;
  clearSearch.onclick=()=>{search.value="";applySearch();search.focus();};
  const selectVisible=document.createElement("button");selectVisible.type="button";selectVisible.className="secondary";selectVisible.textContent="Select visible";
  const fulfilSelected=document.createElement("button");fulfilSelected.type="button";fulfilSelected.className="secondary";fulfilSelected.textContent="Fulfil selected";fulfilSelected.disabled=redemptionStatus!=="UNFULFILLED";
  const cancelSelected=document.createElement("button");cancelSelected.type="button";cancelSelected.className="secondary";cancelSelected.textContent="Cancel selected";cancelSelected.disabled=redemptionStatus!=="UNFULFILLED";
  const selectionLabel=document.createElement("span");selectionLabel.textContent="0 selected";
  toolbar.append(searchWrap,selectVisible,fulfilSelected,cancelSelected,selectionLabel);panel.append(toolbar);
  const rows=[];
  const updateSelection=()=>{selectionLabel.textContent=selected.size+" selected";const enabled=redemptionStatus==="UNFULFILLED"&&selected.size>0&&!busy;fulfilSelected.disabled=!enabled;cancelSelected.disabled=!enabled;};
  const applySearch=()=>{
   const query=search.value.trim().toLowerCase();let visible=0;
   rows.forEach(({row,item})=>{
    const haystack=[item.user_name,item.user_login,item.user_input,item.redeemed_at].map(value=>String(value??"")).join(" ").toLowerCase();
    const matches=!query||haystack.includes(query);row.hidden=!matches;if(matches)visible++;
   });
   searchCount.textContent=query?visible+" of "+items.length+" redemptions on this page":items.length+" redemptions on this page";
   clearSearch.disabled=!query;selectVisible.disabled=visible===0||redemptionStatus!=="UNFULFILLED";
  };
  search.addEventListener("input",applySearch);
  toolbar.append(searchWrap,searchCount,clearSearch);
  selectVisible.onclick=()=>{const visible=rows.filter(entry=>!entry.row.hidden);const allSelected=visible.length>0&&visible.every(entry=>selected.has(entry.item.id));visible.forEach(({item,check})=>{check.checked=!allSelected;if(allSelected)selected.delete(item.id);else selected.add(item.id);});updateSelection();};
  const runBulk=async targetStatus=>{
   const ids=Array.from(selected);if(!ids.length||busy)return;
   const operationToken=redemptionLoadToken,operationRewardId=redemptionRewardId;
   const operationQueueStatus=redemptionStatus;
   const operationIsCurrent=()=>redemptionLoadToken===operationToken
    &&redemptionRewardId===operationRewardId&&operationRewardId===rewardId
    &&redemptionStatus===operationQueueStatus;
   const label=targetStatus==="FULFILLED"?"fulfil":"cancel";
   if(!confirm(label.charAt(0).toUpperCase()+label.slice(1)+" "+ids.length+" selected Twitch redemptions?"))return;
   busy=true;fulfilSelected.disabled=true;cancelSelected.disabled=true;selectVisible.disabled=true;
   let succeeded=0;let recovered=0;let auditWarnings=0;const different=[];const stale=[];const unknown=[];
   try{
    for(let index=0;index<ids.length;index++){
     if(!operationIsCurrent())return;
     const id=ids[index];
     try{
      const updateResult=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify({action:"update",reward_id:rewardId,redemption_id:id,status:targetStatus})});
      if(!operationIsCurrent())return;
      succeeded++;if(updateResult.audit_recorded===false)auditWarnings++;
     }catch(updateError){
      if(!operationIsCurrent())return;
      try{
       const result=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify({action:"recover",reward_id:rewardId,redemption_id:id})});
       if(!operationIsCurrent())return;
       if(result.confirmed&&result.status===targetStatus){
        if(result.audit_recorded===false)auditWarnings++;
        if(redemptionRecoveryIsCurrent(result))recovered++;else stale.push(id);
       }else if(result.confirmed)different.push(id);
       else unknown.push(id);
      }catch(recoveryError){
       if(!operationIsCurrent())return;
       unknown.push(id);
      }
     }
     if(!operationIsCurrent())return;
     status("Bulk "+label+" in progress: "+(index+1)+" of "+ids.length+" processed · "+succeeded+" acknowledged · "+recovered+" recovered · "+different.length+" different state · "+unknown.length+" unresolved.");
    }
    if(operationIsCurrent()){
     selected.clear();
     status("Bulk "+label+": "+succeeded+" acknowledged, "+recovered+" confirmed by recovery, "+different.length+" in a different confirmed state, "+stale.length+" confirmed remotely but superseded locally, "+unknown.length+" unresolved. "+(auditWarnings?auditWarnings+" confirmed operation(s) could not be written to the local audit log. ":"")+((unknown.length||stale.length)?"Inspect these redemptions individually; do not blindly retry.":""));
     await loadRedemptions(rewardId);
    }
   }catch(error){
    if(operationIsCurrent())status("Bulk "+label+" stopped unexpectedly after "+(succeeded+recovered+different.length+stale.length+unknown.length)+" of "+ids.length+" items. Inspect remote redemption state before retrying. "+(error&&error.message?error.message:"Unexpected client error."));
   }finally{
    busy=false;
    if(operationIsCurrent()){selectVisible.disabled=false;updateSelection();}
   }
  };
  fulfilSelected.onclick=()=>runBulk("FULFILLED");cancelSelected.onclick=()=>runBulk("CANCELED");
  if(!items.length){const empty=document.createElement("p");empty.textContent="No "+redemptionStatus.toLowerCase()+" redemptions on this page.";panel.append(empty);}
  items.forEach(item=>{
   const row=document.createElement("div");row.className="card";row.style.margin="8px 0";
   if(redemptionStatus==="UNFULFILLED"){
    const check=document.createElement("input");check.type="checkbox";check.setAttribute("aria-label","Select redemption from "+item.user_name);check.addEventListener("change",()=>{if(check.checked)selected.add(item.id);else selected.delete(item.id);updateSelection();});row.append(check);rows.push({row,item,check});
   }
   const detail=document.createElement("p");detail.textContent=item.user_name+" · "+item.redeemed_at+(item.user_input?" · "+item.user_input:"");row.append(detail);
   if(redemptionStatus==="UNFULFILLED"){
    const verify=document.createElement("button");verify.type="button";verify.className="secondary";verify.textContent="Verify status";
    verify.title="Check Twitch's authoritative status after an update could not be confirmed.";
    verify.onclick=async()=>{
     if(busy)return;
     const operationToken=redemptionLoadToken,operationRewardId=redemptionRewardId,operationStatus=redemptionStatus;
     const operationIsCurrent=()=>redemptionLoadToken===operationToken
      &&redemptionRewardId===operationRewardId&&operationRewardId===rewardId
      &&redemptionStatus===operationStatus;
     busy=true;verify.disabled=true;
     try{
      const recovered=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify({action:"recover",reward_id:rewardId,redemption_id:item.id})});
      if(!operationIsCurrent())return;
      const verificationMessage=recovered.confirmed
       ?(redemptionRecoveryIsCurrent(recovered)
        ?"Twitch confirms this redemption is "+recovered.status.toLowerCase()+". The local status ledger has been synchronized."
        :"Twitch reports "+recovered.status.toLowerCase()+", but a newer or unordered local event remains authoritative; refresh before acting.")
       :"Twitch did not return this redemption in any status category. Its state remains unconfirmed.";
      status(verificationMessage+(recovered.audit_recorded===false?" Local audit log could not record this verification.":""));
      await loadRedemptions(rewardId);
     }catch(error){if(operationIsCurrent())status("Could not verify redemption status: "+error.message);}
     finally{busy=false;if(operationIsCurrent())verify.disabled=false;}
    };row.append(verify);
    [["FULFILLED","Fulfil"],["CANCELED","Cancel"]].forEach(([value,label])=>{
     const button=document.createElement("button");button.type="button";button.className="secondary";button.textContent=label;
     button.onclick=async()=>{
      if(busy)return;
      if(!confirm(label+" this Twitch reward redemption?"))return;
      const operationToken=redemptionLoadToken,operationRewardId=redemptionRewardId;
      const operationIsCurrent=()=>redemptionLoadToken===operationToken
       &&redemptionRewardId===operationRewardId&&operationRewardId===rewardId;
      busy=true;button.disabled=true;
      try{
       const updateResult=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify({action:"update",reward_id:rewardId,redemption_id:item.id,status:value})});
       if(!operationIsCurrent())return;
       status("Redemption "+label.toLowerCase()+" acknowledged. "+(updateResult.audit_recorded===false?"Twitch confirmed the change, but the local audit log could not be recorded. ":"")+"Refreshing Twitch queue…");
       await loadRedemptions(rewardId);
      }catch(error){
       if(!operationIsCurrent())return;
       status("Update acknowledgement was not confirmed. Checking Twitch's authoritative status…");
       try{
        const recovered=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify({action:"recover",reward_id:rewardId,redemption_id:item.id})});
        if(!operationIsCurrent())return;
        if(recovered.confirmed&&recovered.status===value){
         status((redemptionRecoveryIsCurrent(recovered)
          ?"Twitch confirms the redemption is "+value.toLowerCase()+". Local status synchronized."
          :"Twitch confirms "+value.toLowerCase()+" remotely, but a newer or unordered local event remains authoritative. Refreshing the queue.")+(recovered.audit_recorded===false?" Local audit log could not record this verification.":""));
         await loadRedemptions(rewardId);
        }else if(recovered.confirmed){
         status("Twitch reports "+recovered.status.toLowerCase()+". The redemption state differs from the requested update.");
         await loadRedemptions(rewardId);
        }else{
         status("Twitch could not confirm the redemption's current state. Do not retry until it can be verified.");
         button.disabled=false;
        }
       }catch(recoveryError){
        if(operationIsCurrent()){
         status("Update outcome remains unknown; status recovery also failed. Do not retry blindly. "+recoveryError.message);
         button.disabled=false;
        }
       }
      }finally{busy=false;}
     };row.append(button);
    });
   }else{const state=document.createElement("span");state.textContent=" "+redemptionStatus.toLowerCase();row.append(state);}
   panel.append(row);
  });
  applySearch();updateSelection();
  const paging=document.createElement("div");paging.style.marginTop="8px";
  const previous=document.createElement("button");previous.type="button";previous.className="secondary";previous.textContent="Previous page";previous.disabled=redemptionPageIndex<=0;previous.onclick=()=>{if(redemptionPageIndex>0){redemptionPageIndex--;loadRedemptions(rewardId,redemptionCursors[redemptionPageIndex]);}};
  const cursorLoop=!!data.next_cursor&&redemptionCursors.includes(data.next_cursor);
  const next=document.createElement("button");next.type="button";next.className="secondary";next.textContent="Next page";next.disabled=!data.next_cursor||cursorLoop;next.onclick=()=>{if(data.next_cursor&&!cursorLoop){redemptionCursors=redemptionCursors.slice(0,redemptionPageIndex+1);redemptionCursors.push(data.next_cursor);redemptionPageIndex++;loadRedemptions(rewardId,data.next_cursor);}};
  const page=document.createElement("span");page.textContent=" Page "+(redemptionPageIndex+1)+" ";paging.append(previous,page,next);panel.append(paging);
  if(cursorLoop){const warning=document.createElement("p");warning.className="muted";warning.textContent="Twitch returned a repeated page cursor. Pagination stopped to prevent a loop; refresh the queue to retry.";panel.append(warning);}
 }catch(error){if(loadToken===redemptionLoadToken)panel.textContent="Could not load redemptions: "+error.message;}
}
async function loadHistory(profileId,offset=0){
 const currentLoad=++historyLoadToken;
 const anchor=$("commands-redeems-preview-result");if(!anchor)return;
 historyOffset=offset;
 const operationProfileId=profileId,operationOutcome=historyOutcome;
 const historyIsCurrent=()=>currentLoad===historyLoadToken
  &&operationProfileId===profileId&&operationOutcome===historyOutcome;
 let panel=$("commands-redeems-history");
 if(!panel){panel=document.createElement("section");panel.id="commands-redeems-history";panel.className="card";panel.style.marginTop="12px";anchor.parentElement.append(panel);}
 panel.replaceChildren();
 const heading=document.createElement("h3");heading.textContent="Dispatch history";panel.append(heading);
 const controls=document.createElement("div");controls.className="grid";
 const filterWrap=document.createElement("label");filterWrap.textContent="Outcome ";
 const filter=document.createElement("select");
 [["","All outcomes"],["admitted","Admitted"],["dispatched_to_handler","Dispatched"],["output_blocked","Output blocked"],["suppressed","Suppressed"],["handler_failed","Handler failed"],["rng_failed","RNG failed"],["rng_unavailable","RNG unavailable"],["reservation_lost","Reservation lost"],["queue_full","Queue full"],["duplicate","Duplicate"],["invalid_profile","Invalid profile"],["unmatched_or_ambiguous","Unmatched / ambiguous"]].forEach(([value,label])=>{const option=document.createElement("option");option.value=value;option.textContent=label;filter.append(option)});
 filter.value=historyOutcome;filter.onchange=()=>{historyOutcome=filter.value;loadHistory(profileId,0)};filterWrap.append(filter);controls.append(filterWrap);
 const clear=document.createElement("button");clear.type="button";clear.className="secondary";clear.textContent="Delete this profile's history";
 clear.onclick=async()=>{
  if(busy||!historyIsCurrent()||!confirm("Permanently delete retained dispatch history for this profile?"))return;
  busy=true;clear.disabled=true;
  try{
   const result=await api("/api/v1/commands-redeems/history/delete",{method:"POST",body:JSON.stringify({profile_id:operationProfileId,expected_revision:historyRevision})});
   if(!historyIsCurrent())return;
   historyRevision=result.revision;status("Deleted "+result.removed+" history record(s).");await loadHistory(operationProfileId,0);
  }catch(error){if(historyIsCurrent()){status("History was not deleted. Refresh and retry if appropriate. "+error.message);clear.disabled=false;}}
  finally{busy=false;}
 };controls.append(clear);
 const clearAll=document.createElement("button");clearAll.type="button";clearAll.className="secondary";clearAll.textContent="Delete all retained history";
 clearAll.onclick=async()=>{
  if(busy||!historyIsCurrent()||!confirm("Permanently delete ALL retained Commands & Redeems dispatch history? This cannot be undone."))return;
  busy=true;clearAll.disabled=true;
  try{
   const result=await api("/api/v1/commands-redeems/history/delete",{method:"POST",body:JSON.stringify({expected_revision:historyRevision})});
   if(!historyIsCurrent())return;
   historyRevision=result.revision;status("Deleted all "+result.removed+" retained history record(s).");await loadHistory(operationProfileId,0);
  }catch(error){if(historyIsCurrent()){status("History was not deleted. Refresh and retry if appropriate. "+error.message);clearAll.disabled=false;}}
  finally{busy=false;}
 };controls.append(clearAll);
 const exportCsv=document.createElement("button");exportCsv.type="button";exportCsv.className="secondary";exportCsv.textContent="Export matching history (CSV)";
 exportCsv.title="Export all retained records matching this profile and outcome filter.";
 exportCsv.onclick=async()=>{
  if(busy||!historyIsCurrent())return;const exportToken=historyLoadToken;exportCsv.disabled=true;
  try{
   const records=[];let exportOffset=0,exportRevision=null,exportMatching=null;
   // Page through the retained result set rather than assuming the API accepts
   // the entire retention limit in one request. A revision change means pages
   // may describe different snapshots, so abort instead of producing a mixed CSV.
   while(records.length<2000){
    const exportQuery=new URLSearchParams({profile_id:profileId,limit:"200",offset:String(exportOffset)});
    if(historyOutcome)exportQuery.set("outcome",historyOutcome);
    const exported=await api("/api/v1/commands-redeems/history?"+exportQuery.toString());
    if(exportToken!==historyLoadToken||!historyIsCurrent())return;
    if(!Array.isArray(exported.records))throw new Error("The history response did not contain a record list.");
    if(exportRevision===null){exportRevision=exported.revision;exportMatching=exported.matching;}
    else if(exported.revision!==exportRevision||exported.matching!==exportMatching)
     throw new Error("History changed during export. Retry to capture a consistent snapshot.");
    records.push(...exported.records);
    if(!exported.has_more)break;
    if(exported.records.length===0)throw new Error("History pagination made no progress.");
    exportOffset+=exported.records.length;
   }
   if(exportMatching!==null&&records.length<exportMatching)
    throw new Error("Export stopped before all matching retained records were retrieved.");
   const columns=["occurred_at","outcome","event_fingerprint"];
   // History values may originate from provider events or persisted profiles.
   // Neutralize spreadsheet formulas before CSV quoting, just like redemption exports.
   const cell=value=>{
    let text=String(value??"");
    if(["=","+","@","-"].includes(text.trimStart()[0]))text="'"+text;
    return '"'+text.replace(/"/g,'""')+'"';
   };
   const csv="\uFEFF"+[columns,...records.map(record=>columns.map(key=>record[key]??""))].map(row=>row.map(cell).join(",")).join("\r\n");
   const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
   const link=document.createElement("a");link.href=url;link.download="commands-redeems-history-"+new Date().toISOString().replace(/[:.]/g,"-")+".csv";
   document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
   status("Exported "+records.length+" of "+(Number.isSafeInteger(exportMatching)?exportMatching:records.length)+" matching history record(s).");
  }catch(error){if(exportToken===historyLoadToken&&historyIsCurrent())status("History export failed: "+error.message);}
  finally{if(exportToken===historyLoadToken&&historyIsCurrent())exportCsv.disabled=false;}
 };controls.append(exportCsv);panel.append(controls);
 const historySearchWrap=document.createElement("label");historySearchWrap.textContent="Search this history page ";
 const historySearch=document.createElement("input");historySearch.type="search";historySearch.placeholder="Outcome, timestamp or event fingerprint";historySearch.autocomplete="off";
 historySearch.setAttribute("aria-label","Search dispatch history on the current page");historySearchWrap.append(historySearch);
 const historySearchCount=document.createElement("span");historySearchCount.className="muted";historySearchCount.setAttribute("aria-live","polite");historySearchCount.textContent="Loading history…";
 const historySearchClear=document.createElement("button");historySearchClear.type="button";historySearchClear.className="secondary";historySearchClear.textContent="Clear search";historySearchClear.disabled=true;
 historySearchClear.onclick=()=>{historySearch.value="";applyHistorySearch();historySearch.focus();};
 const historySearchToolbar=document.createElement("div");historySearchToolbar.className="grid";
 historySearchToolbar.append(historySearchWrap,historySearchCount,historySearchClear);panel.append(historySearchToolbar);
 const list=document.createElement("ol");
 const applyHistorySearch=()=>{
  const query=historySearch.value.trim().toLowerCase();let visible=0;
  Array.from(list.children).forEach(row=>{const matches=!query||row.textContent.toLowerCase().includes(query);row.hidden=!matches;if(matches)visible++;});
  const total=list.children.length;
  historySearchCount.textContent=query?visible+" of "+total+" records on this page":total+" records on this page";
  historySearchClear.disabled=!query;
 };
 historySearch.addEventListener("input",applyHistorySearch);
 try{
  const query=new URLSearchParams({profile_id:profileId,limit:"20",offset:String(offset)});if(historyOutcome)query.set("outcome",historyOutcome);
  const data=await api("/api/v1/commands-redeems/history?"+query.toString());
  if(currentLoad!==historyLoadToken)return;
  historyRevision=data.revision;
  const retentionWrap=document.createElement("label");retentionWrap.textContent="Retain most recent ";
  const retention=document.createElement("select");
  [250,500,1000,2000].forEach(value=>{const option=document.createElement("option");option.value=String(value);option.textContent=String(value)+" records";retention.append(option)});
  retention.value=String(data.retention_limit||2000);
  retention.onchange=async()=>{
   if(busy||!historyIsCurrent())return;
   const value=Number(retention.value);
   if(!confirm("Set history retention to "+value+" records? Older retained records may be permanently deleted.")){retention.value=String(data.retention_limit||2000);return;}
   busy=true;retention.disabled=true;
   try{
    const result=await api("/api/v1/commands-redeems/history/retention",{method:"POST",body:JSON.stringify({retention_limit:value,expected_revision:historyRevision})});
    if(!historyIsCurrent())return;
    historyRevision=result.revision;status("History retention set to "+result.retention_limit+" records; "+result.removed+" older record(s) removed.");await loadHistory(operationProfileId,0);
   }catch(error){if(historyIsCurrent()){status("Retention was not changed. Refresh history before retrying. "+error.message);retention.disabled=false;retention.value=String(data.retention_limit||2000);}}
   finally{busy=false;}
  };
  retentionWrap.append(retention);panel.insertBefore(retentionWrap,controls);
  (data.records||[]).forEach(item=>{const row=document.createElement("li");const labels={admitted:"Admitted",dispatched_to_handler:"Dispatched to handler",output_blocked:"Output blocked",suppressed:"Suppressed",handler_failed:"Handler failed",rng_failed:"RNG failed",rng_unavailable:"RNG unavailable",reservation_lost:"Reservation lost",queue_full:"Queue full",duplicate:"Duplicate",invalid_profile:"Invalid profile",unmatched_or_ambiguous:"Unmatched / ambiguous"};const guidance={admitted:"Accepted into the dispatch pipeline. Check the downstream handler and output logs for completion.",dispatched_to_handler:"The output handler was invoked. Do not retry automatically; inspect the handler result first.",output_blocked:"Output was blocked by profile or provider readiness. Repair the reported configuration before replaying.",suppressed:"The event was intentionally suppressed by dispatch rules; no retry is expected.",handler_failed:"The handler ran but reported a failure. Review side effects before any manual replay to avoid duplicate output.",rng_failed:"Random selection failed before output. Review the configured response set and runtime diagnostics.",rng_unavailable:"Random selection was unavailable. Check runtime readiness and response configuration.",reservation_lost:"The dispatch reservation was lost; inspect deduplication and dispatch health before taking action.",queue_full:"The dispatch queue was full. Check worker health and queue pressure; retry only if a live safe-retry grant is present.",duplicate:"This event was already seen and was deduplicated; no retry is required.",invalid_profile:"The selected profile is invalid. Repair the profile and inspect whether the event is eligible for safe recovery.",unmatched_or_ambiguous:"No unique profile matched this event. Correct the matching rules; do not replay until the target is unambiguous."};const outcome=typeof item.outcome==="string"&&Object.prototype.hasOwnProperty.call(labels,item.outcome)?item.outcome:"unknown";const candidate=(dispatchHealth?.safe_retry_candidates||[]).find(entry=>entry&&entry.event_fingerprint===item.event_fingerprint&&sameProfileIdentity(entry.profile_id,profileId));row.textContent=String(item.occurred_at||"Unknown time")+" · "+(labels[outcome]||"Unknown outcome")+" · event "+String(item.event_fingerprint||"Unavailable fingerprint")+" · "+(candidate?"Safe retry available":outcome==="dispatched_to_handler"||outcome==="handler_failed"?"Manual review required":outcome==="suppressed"||outcome==="duplicate"?"No retry required":"Review dispatch diagnostics");if(guidance[outcome])row.title=guidance[outcome];if(candidate){const retry=document.createElement("button");retry.type="button";retry.className="secondary";retry.textContent="Retry this delivery safely";retry.disabled=busy;retry.onclick=async()=>{if(busy||!historyIsCurrent())return;busy=true;retry.disabled=true;try{const result=await api("/api/v1/commands-redeems/retry-safe-delivery",{method:"POST",body:JSON.stringify({provider_event_id:candidate.provider_event_id})});status("Safe retry queued ("+result.outcome+")."+(result.audit_recorded===false?" Activity audit could not be recorded.":""));await load();if(historyIsCurrent())await loadHistory(operationProfileId,offset);}catch(error){if(historyIsCurrent()){status("Safe retry was not queued. "+error.message);retry.disabled=false;}}finally{busy=false;}};row.append(document.createTextNode(" "),retry);}list.append(row);});
  applyHistorySearch();
  if(!list.children.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No retained history matches this filter.";panel.append(empty);}else panel.append(list);
  const pageSize=20;
  const matching=Number.isSafeInteger(data.matching)&&data.matching>=0?data.matching:0;
  const pageCount=Math.max(1,Math.ceil(matching/pageSize));
  const currentPage=Math.min(pageCount,Math.floor(offset/pageSize)+1);
  const lastOffset=Math.max(0,(pageCount-1)*pageSize);
  const paging=document.createElement("div");paging.className="grid";paging.style.marginTop="8px";
  const first=document.createElement("button");first.type="button";first.className="secondary";first.textContent="First";first.disabled=offset<=0;first.onclick=()=>loadHistory(profileId,0);
  const previous=document.createElement("button");previous.type="button";previous.className="secondary";previous.textContent="Previous";previous.disabled=offset<=0;previous.onclick=()=>loadHistory(profileId,Math.max(0,offset-pageSize));
  const page=document.createElement("span");page.setAttribute("aria-live","polite");page.textContent=" Page "+currentPage+" of "+pageCount+" · "+matching+" matching / "+(Number.isSafeInteger(data.retained)?data.retained:0)+" retained ";
  const jumpWrap=document.createElement("label");jumpWrap.textContent="Go to page ";
  const jump=document.createElement("input");jump.type="number";jump.min="1";jump.max=String(pageCount);jump.step="1";jump.value=String(currentPage);jump.inputMode="numeric";jump.style.maxWidth="5em";
  const go=document.createElement("button");go.type="button";go.className="secondary";go.textContent="Go";
  const goToPage=()=>{const requested=Number(jump.value);if(!Number.isSafeInteger(requested)||requested<1||requested>pageCount){jump.setCustomValidity("Enter a page from 1 to "+pageCount+".");jump.reportValidity();return;}jump.setCustomValidity("");loadHistory(profileId,(requested-1)*pageSize);};
  go.onclick=goToPage;jump.addEventListener("keydown",event=>{if(event.key==="Enter"){event.preventDefault();goToPage();}});
  jumpWrap.append(jump);const next=document.createElement("button");next.type="button";next.className="secondary";next.textContent="Next";next.disabled=!data.has_more;next.onclick=()=>loadHistory(profileId,offset+pageSize);
  const last=document.createElement("button");last.type="button";last.className="secondary";last.textContent="Last";last.disabled=offset>=lastOffset||matching===0;last.onclick=()=>loadHistory(profileId,lastOffset);
  paging.append(first,previous,page,jumpWrap,go,next,last);panel.append(paging);
 }catch(error){if(currentLoad!==historyLoadToken)return;const failure=document.createElement("p");failure.textContent="History unavailable: "+error.message;panel.append(failure);}
}
async function refreshRedemptionStatus(){
 const node=$("commands-redeems-discovery-status");if(!node)return;
 const statusToken=++redemptionStatusLoadToken;
 try{
  const sync=await api("/api/v1/commands-redeems/redemptions",{method:"POST",body:JSON.stringify({action:"sync_status"})});
  if(statusToken!==redemptionStatusLoadToken)return;
  const state=sync.provider_state==="connected"?"connected":sync.provider_state==="disconnected"?"disconnected":"unavailable";
  const event=sync.last_event&&typeof sync.last_event==="object"?sync.last_event:{};
  const eventLabel=event.event_type==="channel.reward_redemption_update"?"redemption status update":event.event_type==="channel.reward_redemption"?"new redemption":"no reward event observed";
  const eventTime=typeof event.occurred_at==="string"&&event.occurred_at.length<=80?" · last event: "+eventLabel+" at "+event.occurred_at:" · "+eventLabel;
  node.textContent=node.dataset.discoveryText+" · Reward event connection: "+state+eventTime;
 }catch(_error){if(statusToken===redemptionStatusLoadToken)node.textContent=node.dataset.discoveryText+" · Reward event connection: status unavailable";}
}
function startRedemptionStatusPolling(){
 if(redemptionStatusTimer)clearInterval(redemptionStatusTimer);
 refreshRedemptionStatus();
 redemptionStatusTimer=setInterval(refreshRedemptionStatus,10000);
}
async function load(forceRewardRefresh=false){
 const currentLoad=++pageLoadToken;
 try{
  const data=await api("/api/v1/commands-redeems"+(forceRewardRefresh?"?refresh_rewards=1":""));
  // A slower earlier refresh must never overwrite a newer discovery/profile snapshot.
  if(currentLoad!==pageLoadToken)return;
  revision=data.revision;profiles=data.profiles||[];commands=data.discovery?.commands||[];redeems=data.discovery?.redeems||[];dispatchHealth=data.dispatch_diagnostics||null;diagnostics=dispatchHealth?.profiles||[];profileReadiness=data.profile_readiness||[];historyRecords=data.dispatch_history?.records||[];nativeBroadcasterId=data.discovery?.native_broadcaster_id||"";
  const discoveryText="Discovery: "+(data.discovery?.status||"unavailable")+" · "+commands.length+" commands · "+redeems.length+" app-manageable channel-point rewards"+(data.discovery?.redeem_note?" · "+data.discovery.redeem_note:"");
  $("commands-redeems-discovery-status").dataset.discoveryText=discoveryText;
  $("commands-redeems-discovery-status").textContent=discoveryText;
  startRedemptionStatusPolling();
  await refreshSafeRetryCandidates(currentLoad);
  if(currentLoad!==pageLoadToken)return;
  const exportButton=$("commands-redeems-export-profiles"),importButton=$("commands-redeems-import-profiles"),importFile=$("commands-redeems-import-file");
 if(exportButton)exportButton.onclick=exportProfileBackup;
 if(importButton&&importFile){importButton.onclick=()=>importFile.click();importFile.onchange=()=>{const file=importFile.files?.[0];importFile.value="";if(file)importProfileBackup(file);};}
 const stateControls=$("commands-redeems-state-all")?.parentElement;
 if(stateControls&&!stateControls.dataset.stateControlsBound){stateControls.dataset.stateControlsBound="true";for(const [state,id] of [["all","commands-redeems-state-all"],["enabled","commands-redeems-state-enabled"],["disabled","commands-redeems-state-disabled"]]){const button=$(id);if(button)button.addEventListener("click",()=>{activeState=state;renderList();});}}
 initNativeRewardEditor();
  const manager=$("commands-redeems-reward-manager");if(manager){manager.hidden=!nativeBroadcasterId;manager._setReward(null);}
  renderDispatchHealth(dispatchHealth);renderSafeRetryCandidates(dispatchHealth?.safe_retry_candidates);renderRedemptionReconciliationHealth(data.redemption_reconciliation);renderList();await loadMigrationInventory();
  if(currentLoad===pageLoadToken)status("Loaded "+profiles.length+" saved profile(s). New profiles remain disabled.");
 }catch(error){if(currentLoad===pageLoadToken)status("Could not load profiles: "+error.message)}
}
async function loadMigrationInventory(){
 const inventoryLoad=++migrationPreviewToken;
 migrationPreview=null;$("commands-redeems-migration-apply").disabled=true;
 const panel=$("commands-redeems-migration");if(!panel)return;
 try{
  const data=await api("/api/v1/commands-redeems/migration");
  if(inventoryLoad!==migrationPreviewToken)return;
  migrationRevision=data.revision;
  const legacy=data.legacy_profiles||[],targets=data.targets||[],checkpoints=data.checkpoints||[];
  const root=$("commands-redeems-migration-rows");root.replaceChildren();
  legacy.forEach(profile=>{
   const row=document.createElement("div");row.className="grid";row.style.cssText="grid-template-columns:minmax(180px,1fr) minmax(220px,1.5fr);gap:8px;align-items:end";
   row.dataset.kind=profile.kind;row.dataset.oldId=profile.id;
   const description=document.createElement("div"),name=document.createElement("strong"),identity=document.createElement("small");
   name.textContent=(profile.kind==="command"?"COMMAND · ":"REDEEM · ")+profile.display_name;
   identity.className="muted";identity.textContent=profile.id+" · "+profile.mode+" · imported profiles always remain disabled";
   description.append(name,document.createElement("br"),identity);
   const label=document.createElement("label");label.textContent="Migrate to discovered resource";
   const select=document.createElement("select");select.setAttribute("aria-label","Destination for "+profile.display_name);
   const empty=document.createElement("option");empty.value="";empty.textContent="Choose a discovered "+profile.kind;select.append(empty);
   targets.filter(target=>target.kind===profile.kind).forEach(target=>{
    const option=document.createElement("option");option.value=target.id;option.textContent=target.provider+" · "+target.name+" · "+target.id;select.append(option);
   });
   label.append(select);row.append(description,label);root.append(row);
  });
  const mappingRows=$("commands-redeems-migration-rows");
 if(!mappingRows.dataset.previewChangeBound){mappingRows.dataset.previewChangeBound="true";mappingRows.addEventListener("change",event=>{if(event.target.matches("select"))invalidateMigrationPreview();});}
 const result=$("commands-redeems-migration-result");
  if(legacy.length){panel.hidden=false;result.textContent=legacy.length+" unscoped legacy profile(s) need an explicit destination. Only currently discovered resources can be selected.";}
  else if(checkpoints.length){panel.hidden=false;result.textContent="No unscoped legacy profiles remain. A migration checkpoint is available for profile-only rollback.";}
  else{panel.hidden=true;result.textContent="No unscoped legacy profiles or migration checkpoints.";}
  const select=$("commands-redeems-migration-checkpoint");select.replaceChildren();
  checkpoints.forEach(item=>{const option=document.createElement("option");option.value=item.filename;option.textContent=item.filename+" · "+item.size_bytes+" bytes";select.append(option);});
  $("commands-redeems-migration-rollback-row").hidden=!checkpoints.length;
  $("commands-redeems-migration-apply").disabled=true;migrationPreview=null;
 }catch(error){if(inventoryLoad===migrationPreviewToken){panel.hidden=false;$("commands-redeems-migration-result").textContent="Migration inventory unavailable: "+error.message;}}
}
function selectedMigrationMappings(){
 return Array.from($("commands-redeems-migration-rows").children).map(row=>({
  kind:row.dataset.kind,old_id:row.dataset.oldId,new_id:row.querySelector("select").value
 })).filter(item=>item.new_id);
}
function invalidateMigrationPreview(){
 migrationPreviewToken++;migrationPreview=null;
 $("commands-redeems-migration-apply").disabled=true;
 $("commands-redeems-migration-result").textContent="Destination mapping changed. Preview the migration again before importing.";
}
async function previewMigration(){
 if(busy)return;
 const mappings=selectedMigrationMappings();
 if(!mappings.length){invalidateMigrationPreview();$("commands-redeems-migration-result").textContent="Choose at least one discovered destination before previewing.";return;}
 const currentPreview=++migrationPreviewToken;
 const expectedRevision=migrationRevision;
 const fingerprint=JSON.stringify(mappings);
 $("commands-redeems-migration-apply").disabled=true;
 $("commands-redeems-migration-result").textContent="Validating migration destinations…";
 try{
  const result=await api("/api/v1/commands-redeems/migration/preview",{method:"POST",body:JSON.stringify({mappings,expected_revision:expectedRevision})});
  if(currentPreview!==migrationPreviewToken||expectedRevision!==migrationRevision||fingerprint!==JSON.stringify(selectedMigrationMappings()))return;
  migrationPreview={mappings,revision:expectedRevision};
  $("commands-redeems-migration-result").textContent=JSON.stringify(result,null,2)+"\n\nNo data has been changed. Import requires a full application backup and explicit confirmation.";
  $("commands-redeems-migration-apply").disabled=false;
 }catch(error){
  if(currentPreview!==migrationPreviewToken)return;
  migrationPreview=null;$("commands-redeems-migration-apply").disabled=true;
  $("commands-redeems-migration-result").textContent="Migration preview rejected: "+error.message;
 }
}
async function applyMigration(){
 if(busy||!migrationPreview)return;
 // Freeze the exact reviewed plan before confirmation; never read mutable preview state after an await.
 const plan={mappings:migrationPreview.mappings.map(item=>({...item})),revision:migrationPreview.revision};
 const planFingerprint=JSON.stringify(plan.mappings);
 if(plan.revision!==migrationRevision||planFingerprint!==JSON.stringify(selectedMigrationMappings())){
  invalidateMigrationPreview();$("commands-redeems-migration-result").textContent="The reviewed migration plan is no longer current. Refresh the preview before importing.";return;
 }
 if(!confirm("Create an application backup and import "+plan.mappings.length+" profile(s) as DISABLED drafts? Existing profile settings are preserved. No provider resources will be changed."))return;
 busy=true;
 const refresh=$("commands-redeems-migration-refresh"),preview=$("commands-redeems-migration-preview"),apply=$("commands-redeems-migration-apply"),rollback=$("commands-redeems-migration-rollback");
 [refresh,preview,apply,rollback].forEach(button=>{if(button)button.disabled=true;});
 try{
  const result=await api("/api/v1/commands-redeems/migration/apply",{method:"POST",body:JSON.stringify({
   mappings:plan.mappings,expected_revision:plan.revision,confirmation:"IMPORT DISABLED PROFILES"
  })});
  migrationCheckpoint=result.checkpoint;migrationPreview=null;migrationPreviewToken++;
  const summary="Imported "+result.imported+" disabled draft(s).\nApplication backup: "+result.application_backup+"\nProfile rollback checkpoint: "+result.checkpoint+"\nPost-migration comparison:\n"+JSON.stringify(result.comparison,null,2)+"\n\n"+JSON.stringify(result.warnings,null,2);
  await load();
  $("commands-redeems-migration-result").textContent=summary;
 }catch(error){$("commands-redeems-migration-result").textContent="Migration was not confirmed: "+error.message+" Refresh the inventory before retrying.";}
 finally{busy=false;[refresh,preview,apply,rollback].forEach(button=>{if(button)button.disabled=false;});if(!migrationPreview)apply.disabled=true;}
}
async function rollbackMigration(){
 if(busy)return;
 const checkpoint=$("commands-redeems-migration-checkpoint").value;
 const expectedRevision=migrationRevision;
 if(!checkpoint){$("commands-redeems-migration-result").textContent="Choose a migration checkpoint to roll back.";return;}
 if(!confirm("Restore the Commands & Redeems profile store from "+checkpoint+"? This replaces current profile definitions with the checkpoint contents; unrelated application data is not changed."))return;
 busy=true;
 const refresh=$("commands-redeems-migration-refresh"),preview=$("commands-redeems-migration-preview"),apply=$("commands-redeems-migration-apply"),rollback=$("commands-redeems-migration-rollback");
 [refresh,preview,apply,rollback].forEach(button=>{if(button)button.disabled=true;});
 try{
  const result=await api("/api/v1/commands-redeems/migration/rollback",{method:"POST",body:JSON.stringify({
   checkpoint,expected_revision:expectedRevision,confirmation:"ROLL BACK COMMANDS REDEEMS MIGRATION"
  })});
  migrationPreview=null;migrationPreviewToken++;
  await load();
  $("commands-redeems-migration-result").textContent="Profile migration rolled back. Restored "+result.profile_count+" profiles. Revision "+result.revision+". The rollback checkpoint remains available for audit.";
 }catch(error){$("commands-redeems-migration-result").textContent="Rollback was not applied: "+error.message+" Refresh inventory and review profile changes.";}
 finally{busy=false;[refresh,preview,apply,rollback].forEach(button=>{if(button)button.disabled=false;});if(!migrationPreview)apply.disabled=true;}
}
function renderRandomSources(sources){
 const root=$("commands-redeems-rng-sources");if(!root)return;root.replaceChildren();
 (Array.isArray(sources)?sources:[]).slice(0,16).forEach((source,index)=>addRandomSourceRow(source,index));
}
function addRandomSourceRow(source={},index){
 const root=$("commands-redeems-rng-sources");if(!root||root.children.length>=16)return;
 const row=document.createElement("div");row.className="card";row.style.cssText="margin:6px 0;padding:10px";
 const grid=document.createElement("div");grid.className="grid";
 const field=(label,type,value,step)=>{
  const wrap=document.createElement("div"),caption=document.createElement("label"),input=document.createElement("input");
  caption.append(document.createTextNode(label+" "));input.type=type;input.value=value??"";
  if(type==="number"){input.step=step||"1";input.required=true;input.min="-1000000000";input.max="1000000000";}
  wrap.append(caption);caption.append(input);grid.append(wrap);return input;
 };
 const name=field("Variable name","text",source.name||("result"+(index+1)));
 name.maxLength=32;name.required=true;name.pattern="[A-Za-z][A-Za-z0-9_]{0,31}";
 name.title="Start with a letter; use only letters, numbers and underscores (max 32).";
 const kindWrap=document.createElement("div"),kindLabel=document.createElement("label"),kind=document.createElement("select");
 kindLabel.textContent="Number type";[["integer","Integer"],["decimal","Decimal"]].forEach(([v,t])=>{const o=document.createElement("option");o.value=v;o.textContent=t;kind.append(o)});kind.value=source.type||"integer";kindWrap.append(kindLabel,kind);grid.append(kindWrap);
 const min=field("Minimum (inclusive)","number",source.minimum??1,kind.value==="integer"?"1":"any");
 const max=field("Maximum (inclusive)","number",source.maximum??30,kind.value==="integer"?"1":"any");
 const precision=field("Decimal places","number",source.precision??2,"1");precision.min="0";precision.max="6";
 const remove=document.createElement("button");remove.type="button";remove.className="secondary";remove.textContent="Remove value";
 const sync=()=>{min.step=max.step=kind.value==="integer"?"1":"any";precision.parentElement.hidden=kind.value!=="decimal";};
 kind.addEventListener("change",sync);sync();
 remove.addEventListener("click",()=>row.remove());
 row.append(grid,remove);root.append(row);
}
function readRandomSources(){
 const root=$("commands-redeems-rng-sources");if(!root)return[];
 const sources=Array.from(root.children).map(row=>{
  const inputs=row.querySelectorAll("input"),kind=row.querySelector("select").value;
  const name=inputs[0].value.trim(),minimum=Number(inputs[1].value),maximum=Number(inputs[2].value);
  if(!/^[A-Za-z][A-Za-z0-9_]{0,31}$/.test(name))throw new Error("Random variable names must start with a letter and contain only letters, numbers or underscores (max 32).");
  if(!Number.isFinite(minimum)||!Number.isFinite(maximum)||minimum < -1000000000||maximum > 1000000000||minimum>maximum)
   throw new Error("Each random value needs finite bounds between -1,000,000,000 and 1,000,000,000, with minimum no greater than maximum.");
  if(kind==="integer"&&(!Number.isSafeInteger(minimum)||!Number.isSafeInteger(maximum)))
   throw new Error("Integer random values require whole-number bounds.");
  if(kind==="decimal"){
   const precision=Number(inputs[3].value);
   if(!Number.isInteger(precision)||precision<0||precision>6)throw new Error("Decimal precision must be between 0 and 6.");
   return {name,minimum,maximum,type:kind,precision};
  }
  return {name,minimum,maximum,type:kind};
 });
 const names=new Set();for(const source of sources){const key=source.name.toLowerCase();if(names.has(key))throw new Error("Random variable names must be unique, ignoring case.");names.add(key);}
 return sources;
}
function currentProfile(){
 const random_values=readRandomSources();
 return {schema_version:1,id:$("commands-redeems-id").value,kind:$("commands-redeems-kind").value,
  display_name:$("commands-redeems-name").value,enabled:$("commands-redeems-enabled").checked,
  mode:$("commands-redeems-mode").value,prompt:$("commands-redeems-prompt").value,
  template:$("commands-redeems-template").value,handler:$("commands-redeems-mode").value==="built_in"?$("commands-redeems-handler").value:"",cooldown_seconds:Number($("commands-redeems-cooldown").value),
  per_user_cooldown_seconds:Number($("commands-redeems-per-user-cooldown").value),rate_limit_per_minute:Number($("commands-redeems-rate-limit").value),permission:$("commands-redeems-permission").value,
  output_destination:"default",random_values};
}
async function save(){
 if(busy)return;
 if($("commands-redeems-enabled").checked&&$("commands-redeems-identity")?.dataset.scope==="legacy_unscoped"){
  status("This legacy profile has no stable account identity. Keep it disabled and recreate/review it under a provider-scoped identity before enabling.");
  return;
 }
 const currentSelection=selectionToken;
 const profileIdAtSave=$("commands-redeems-id").value;
 const profileKindAtSave=$("commands-redeems-kind").value;
 busy=true;
 try{
  const data=await api("/api/v1/commands-redeems/profile/save",{method:"POST",body:JSON.stringify({profile:currentProfile(),expected_revision:revision})});
  revision=data.revision;profiles=data.profiles||[];renderList();
  if(currentSelection===selectionToken&&selected?.kind===profileKindAtSave&&selected?.id===profileIdAtSave){
   $("commands-redeems-delete").hidden=false;
   status("Profile saved. New profiles remain disabled until you explicitly enable them.");
  }
 }catch(error){if(currentSelection===selectionToken)status("Save failed; your editor draft remains visible. "+error.message)}
 finally{busy=false}
}
async function removeProfile(){
 if(busy||!selected)return;
 const target={kind:selected.kind,id:selected.id};
 const profile=profiles.find(p=>p.kind===target.kind&&p.id.toLowerCase()===target.id.toLowerCase());
 if(!profile){status("This profile has not been saved yet.");return;}
 if(!confirm("Delete only this local response profile? Twitch commands and rewards are managed separately."))return;
 const currentSelection=selectionToken;
 busy=true;
 try{
  const data=await api("/api/v1/commands-redeems/profile/delete",{method:"POST",body:JSON.stringify({kind:profile.kind,id:profile.id,expected_revision:revision})});
  revision=data.revision;profiles=data.profiles||[];renderList();
  if(currentSelection===selectionToken&&selected?.kind===target.kind&&selected?.id===target.id){
   selected=null;$("commands-redeems-editor").hidden=true;
   status("Local profile deleted. The provider command/reward was not changed.");
  }
 }catch(error){if(currentSelection===selectionToken)status("Delete failed; saved profile was not removed. "+error.message)}
 finally{busy=false}
}
async function preview(){
 const currentPreview=++previewLoadToken;
 const currentSelection=selectionToken;
 try{
  const roles=Array.from($("commands-redeems-preview-roles").selectedOptions).map(option=>option.value);
  const context={
   user:$("commands-redeems-preview-user").value.trim(),
   user_id:$("commands-redeems-preview-user-id").value.trim(),
   redeemer_user_id:$("commands-redeems-preview-user-id").value.trim(),
   redeemer_login:$("commands-redeems-preview-user").value.trim(),
   redeemer_display_name:$("commands-redeems-preview-user").value.trim(),
   redemption_id:"preview-redemption",redeemed_at:"",
   input:$("commands-redeems-preview-input").value,
   roles,command:selected?.kind==="command"?(selected?.name||""):"",
   reward:selected?.kind==="redeem"?(selected?.name||""):"",
   reward_cost:0,channel:"preview"
  };
  const data=await api("/api/v1/commands-redeems/preview",{method:"POST",body:JSON.stringify({profile:currentProfile(),context})});
  if(currentPreview!==previewLoadToken||currentSelection!==selectionToken)return;
  $("commands-redeems-preview-result").textContent=
   "Eligibility (read-only): "+JSON.stringify(data.eligibility,null,2)+
   "\n\nGenerated response: "+JSON.stringify(data.result,null,2)+
   "\n\nSimulated random values: "+JSON.stringify(data.simulated_random_values)+
   "\nNothing was sent; preview does not reserve cooldown or rate-limit capacity.";
 }catch(error){if(currentPreview===previewLoadToken&&currentSelection===selectionToken)$("commands-redeems-preview-result").textContent="Preview failed: "+error.message}
}
async function exportProfileBackup(){
 const button=$("commands-redeems-export-profiles");
 if(busy)return;
 if(button)button.disabled=true;
 try{
  // Export from the authoritative store rather than the possibly stale dashboard snapshot.
  const snapshot=await api("/api/v1/commands-redeems/profiles/export");
  if(!snapshot||snapshot.schema_version!==1||!Array.isArray(snapshot.profiles)
      ||snapshot.profile_count!==snapshot.profiles.length||snapshot.profiles.length>500)
   throw new Error("The server returned an invalid profile backup.");
  const safeProfiles=snapshot.profiles.map(profile=>({...profile,enabled:false}));
  const digest=await StreamerbotProfileBackup.digestProfiles(safeProfiles);
  const payload={format:"streamerbot-ai.commands-redeems",schema_version:2,
   exported_at:new Date().toISOString(),integrity:{algorithm:"SHA-256",scope:"canonical-profiles-json",digest},profiles:safeProfiles};
  const blob=new Blob([JSON.stringify(payload,null,2)],{type:"application/json;charset=utf-8"});
  const url=URL.createObjectURL(blob),link=document.createElement("a");
  link.href=url;link.download="commands-redeems-profile-backup.json";link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  status("Exported "+payload.profiles.length+" disabled profile draft(s) from the latest server snapshot. The backup does not include Twitch rewards or secrets.");
 }catch(error){status("Profile export failed: "+error.message);}
 finally{if(button)button.disabled=false;}
}
async function importProfileBackup(file){
 if(busy||!file)return;
 if(file.size>2*1024*1024){status("Profile backup exceeds the 2 MB import limit.");return;}
 let payload;
 try{payload=JSON.parse(await file.text());}catch(_){status("Import failed: the selected file is not valid JSON.");return;}
 if(!payload||payload.format!=="streamerbot-ai.commands-redeems"
     ||![1,2].includes(payload.schema_version)||!Array.isArray(payload.profiles)||payload.profiles.length>500){
  status("Import failed: unsupported backup format or profile count (maximum 500).");return;
 }
 const drafts=payload.profiles;
 if(payload.schema_version===2){
  if(!payload.integrity||payload.integrity.algorithm!=="SHA-256"
      ||payload.integrity.scope!=="canonical-profiles-json"
      ||typeof payload.integrity.digest!=="string"||!/^[a-f0-9]{64}$/.test(payload.integrity.digest)){
   status("Import failed: the backup integrity record is missing or malformed.");return;
  }
  try{
   if(!await StreamerbotProfileBackup.verifyProfiles(drafts,payload.integrity)){
    status("Import failed: the backup checksum does not match. The file may be damaged or modified.");return;
   }
  }catch(_error){status("Import failed: this browser cannot verify SHA-256 backups.");return;}
 }
 if(!drafts.length){status("The backup contains no profiles.");return;}
 const allowedKinds=new Set(["command","redeem"]),identities=new Set();
 const invalid=drafts.find(profile=>{
  if(!profile||typeof profile!=="object"||Array.isArray(profile)||!allowedKinds.has(profile.kind)
      ||typeof profile.id!=="string"||!profile.id.trim()||profile.id!==profile.id.trim()||profile.id.length>200
      ||typeof profile.display_name!=="string"||!profile.display_name.trim()||profile.display_name.length>160)return true;
  const identity=profile.kind+":"+profile.id.toLowerCase();
  if(identities.has(identity))return true;
  identities.add(identity);return false;
 });
 if(invalid){status("Import failed: profiles must have supported kinds, non-empty trimmed identities, display names and no duplicate identities.");return;}
 if(!confirm("Import "+drafts.length+" profile(s) as disabled drafts? Existing profiles with matching identities will be replaced. Twitch rewards and chat commands are managed separately."))return;
 busy=true;const button=$("commands-redeems-import-profiles");if(button)button.disabled=true;
 try{
  const result=await api("/api/v1/commands-redeems/profile/import",{method:"POST",body:JSON.stringify({profiles:drafts.map(profile=>({...profile,enabled:false})),expected_revision:revision})});
  revision=result.revision;profiles=result.profiles||profiles;renderList();
  status("Imported "+drafts.length+" disabled profile draft(s) atomically. Review each profile before enabling it.");
 }catch(error){status("Import was not applied; no profiles were changed. Refresh before retrying. "+error.message);}
 finally{busy=false;if(button)button.disabled=false;}
}
function init(){
 if(!$("commands-redeems-workspace")||typeof api!=="function")return;
 for(const [view,id] of [["all","commands-redeems-view-all"],["command","commands-redeems-view-commands"],["redeem","commands-redeems-view-redeems"]]){
  const button=$(id);if(button)button.addEventListener("click",()=>{activeView=view;renderList();});
 }
 initNativeRewardEditor();
 $("commands-redeems-disable-all").onclick=async()=>{
  if(busy)return;
  const enabledCount=profiles.filter(profile=>profile.enabled).length;
  if(!enabledCount){status("All local response profiles are already disabled.");return;}
  if(!confirm("Disable all "+enabledCount+" enabled local response profile(s)? This stops their automated responses after subscription reconciliation. Native Twitch rewards and chat commands are managed separately."))return;
  busy=true;$("commands-redeems-disable-all").disabled=true;
  try{
   const result=await api("/api/v1/commands-redeems/profile/disable-all",{method:"POST",body:JSON.stringify({expected_revision:revision})});
   revision=result.revision;profiles=result.profiles||[];
   if(selected){const active=profiles.find(profile=>profile.kind===selected.kind&&profile.id.toLowerCase()===selected.id.toLowerCase());if(active)$("commands-redeems-enabled").checked=active.enabled;}
   renderList();
   status("Disabled "+result.disabled_count+" local response profile(s). Provider commands and rewards were not changed.");
  }catch(error){status("No profiles were changed. Refresh and review the current profile state. "+error.message);}
  finally{busy=false;$("commands-redeems-disable-all").disabled=false;renderList();}
 };
 $("commands-redeems-refresh").onclick=()=>load(true);$("commands-redeems-search").oninput=renderList;
 $("commands-redeems-migration-refresh").onclick=loadMigrationInventory;$("commands-redeems-migration-preview").onclick=previewMigration;
 $("commands-redeems-migration-apply").onclick=applyMigration;$("commands-redeems-migration-rollback").onclick=rollbackMigration;
 $("commands-redeems-save").onclick=save;$("commands-redeems-preview").onclick=preview;
 $("commands-redeems-mode").addEventListener("change",()=>{$("commands-redeems-handler-wrap").hidden=$("commands-redeems-mode").value!=="built_in";});$("commands-redeems-delete").onclick=removeProfile;
 $("commands-redeems-rng-add").onclick=()=>addRandomSourceRow({name:"result",minimum:1,maximum:30,type:"integer"});
 $("commands-redeems-new-command").onclick=()=>{if(!nativeBroadcasterId){status("Connect the Twitch broadcaster account before creating a Twitch-scoped command profile.");return;}let name=prompt("Enter a native Twitch chat command (for example !hello):");if(!name?.trim())return;name=name.trim();if(!name.startsWith("!"))name="!"+name;const slug=name.slice(1).toLowerCase();if(!/^[a-z0-9_-]{1,120}$/.test(slug)){status("Twitch command names may contain letters, numbers, underscores and hyphens.");return;}selectItem({kind:"command",id:"twitch:"+nativeBroadcasterId+":command:"+slug,name});};
 load();
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
