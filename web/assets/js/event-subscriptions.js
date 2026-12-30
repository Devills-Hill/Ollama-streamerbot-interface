/* native Twitch event catalog, subscription and reaction-guidance controls. */
window.LocalCastEventSubscriptions = (() => {
 const BUILTIN_TWITCH_EVENTS = Object.freeze(["ChatMessage","Cheer","CoinCheer","Follow","GiftBomb","GiftPaidUpgrade","GiftSub","GoalEnd","HypeChat","HypeChatLevel","HypeTrainEnd","HypeTrainLevelUp","HypeTrainStart","HypeTrainUpdate","ModeratorAdded","ModeratorRemoved","Modiversary","Raid","RaidStart","ReSub","StreamOffline","StreamOnline","Sub","UpcomingAd","UserBanned","UserTimedOut","UserUnbanned","UserUntimedOut","VipAdded","WatchStreak"]);
 const LEGACY_DEFAULT_TWITCH_EVENTS = Object.freeze(["ChatMessage","StreamOnline","StreamOffline"]);
 let streamerBotEventCatalog = {Twitch: BUILTIN_TWITCH_EVENTS.slice()};
 let $ = id => document.getElementById(id);
 let announceStatus = () => {};
 let announceStatusNode = () => {};
 let eventFilterAnnouncementTimer=null;
 function notifyEventSettingsChanged(){document.dispatchEvent(new Event("localcast-event-settings-changed"));}
 function setOwnValue(target,key,value){Object.defineProperty(target,key,{value,writable:true,enumerable:true,configurable:true})}
 function configure(dependencies) {
  $ = dependencies.getElement;
  announceStatus = dependencies.announceStatus;
  announceStatusNode = dependencies.announceStatusNode;
 }
 function setCatalog(catalog) {
  if(!catalog||typeof catalog!=="object"||Array.isArray(catalog)){
   announceStatus("event-subscription-status","native Twitch returned an invalid event catalog. The previous event list and selections remain displayed; refresh capabilities after checking the connection.");
   return;
  }
  const seenSources=new Set();
  for(const [source,items] of Object.entries(catalog)){
   if(!source.trim()||source!==source.trim()||!Array.isArray(items)){
    announceStatus("event-subscription-status","native Twitch returned a malformed event source in its catalog. The previous event list and selections remain displayed; refresh capabilities after checking the connection.");
    return;
   }
   const sourceIdentity=source.toLowerCase();
   if(seenSources.has(sourceIdentity)){
    announceStatus("event-subscription-status","native Twitch returned source names that differ only by letter case. The previous event list and selections remain displayed; refresh capabilities after correcting the catalog.");
    return;
   }
   seenSources.add(sourceIdentity);
   const seen=new Set();
   for(let index=0;index<items.length;index++){
    const item=items[index];
    const name=typeof item==="string"?item:item&&typeof item==="object"&&!Array.isArray(item)?item.name:null;
    if(typeof name!=="string"||!name.trim()||name!==name.trim()){
     announceStatus("event-subscription-status","native Twitch returned a malformed event name for "+source+" (entry "+(index+1)+"). The previous event list and selections remain displayed; refresh capabilities after checking the connection.");
     return;
    }
    const identity=name.toLowerCase();
    if(seen.has(identity)){
     announceStatus("event-subscription-status","native Twitch returned duplicate event names for "+source+". The previous event list and selections remain displayed; refresh capabilities after checking the connection.");
     return;
    }
    seen.add(identity);
   }
  }
  // Keep the known Twitch event inventory visible even before native Twitch
  // capabilities have been refreshed. Merge discovered events rather than
  // replacing the stable built-in list.
  const normalizedCatalog = Object.assign({}, catalog);
  const twitchKey = Object.keys(normalizedCatalog).find(key => key.toLowerCase() === "twitch") || "Twitch";
  const discovered = Array.isArray(normalizedCatalog[twitchKey]) ? normalizedCatalog[twitchKey] : [];
  const names = new Map(BUILTIN_TWITCH_EVENTS.map(name => [name.toLowerCase(), name]));
  discovered.forEach(item => {
   const name = typeof item === "string" ? item : item && typeof item.name === "string" ? item.name : null;
   if (name && !names.has(name.toLowerCase())) names.set(name.toLowerCase(), item);
  });
  normalizedCatalog[twitchKey] = Array.from(names.values());
  streamerBotEventCatalog = normalizedCatalog;
  renderCategoryVisibility();
  renderSubscriptions();
 }
 const EVENT_CATEGORY_VISIBILITY_KEY="nr5-event-category-visibility-v1";
/* Compact, native disclosure controls for the native Twitch tab. */
function getHiddenEventCategories(){try{const stored=localStorage.getItem(EVENT_CATEGORY_VISIBILITY_KEY);if(stored===null)return new Set();const value=JSON.parse(stored);if(!Array.isArray(value)||value.some(item=>typeof item!=="string")){announceStatus("event-category-visibility-status","Saved event category visibility data is invalid. Categories are shown by default; clear the browser preference for this dashboard and set visibility again.");return new Set()}return new Set(value.map(item=>item.toLowerCase()))}catch(error){announceStatus("event-category-visibility-status","Could not read this browser’s event category visibility preference. Categories are shown by default; check browser storage permissions and reload before changing visibility.");return new Set()}}
function renderCategoryVisibility(){
 const root=$("event-category-visibility");if(!root)return;const fragment=document.createDocumentFragment();
 const categories=Object.keys(streamerBotEventCatalog||{}).filter(category=>Array.isArray(streamerBotEventCatalog[category])&&streamerBotEventCatalog[category].length>0).sort((a,b)=>a.localeCompare(b));
 if(!categories.length){const empty=document.createElement("p");empty.className="muted";empty.textContent="No native event category available yet. Connect native Twitch and refresh capabilities.";fragment.appendChild(empty);root.replaceChildren(fragment);announceStatus("event-category-visibility-status","No native event category available yet. Connect native Twitch and refresh capabilities.");return}
 const hidden=getHiddenEventCategories();
 categories.forEach(function(category){
  const label=document.createElement("label");label.className="card";label.style.cssText="display:flex;align-items:center;gap:10px;margin:0;padding:12px";
  const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.style.cssText="width:auto;margin:0";const categoryKey=category.toLowerCase();checkbox.checked=!hidden.has(categoryKey);checkbox.title="Show or hide this event category in the subscription editor on this browser. This is a local display preference only; it does not change native Twitch listening selections or reaction settings.";checkbox.setAttribute("aria-label",category+" event event category visibility: "+(checkbox.checked?"shown":"hidden"));
  const name=document.createElement("span");name.textContent=category+" — "+(checkbox.checked?"Shown":"Hidden");
  checkbox.addEventListener("change",function(){const wasChecked=!hidden.has(categoryKey);const next=getHiddenEventCategories();if(checkbox.checked)next.delete(categoryKey);else next.add(categoryKey);try{localStorage.setItem(EVENT_CATEGORY_VISIBILITY_KEY,JSON.stringify(Array.from(next)))}catch(error){checkbox.checked=wasChecked;name.textContent=category+" — "+(wasChecked?"Shown":"Hidden");checkbox.setAttribute("aria-label",category+" event event category visibility: "+(wasChecked?"shown":"hidden"));announceStatus("event-category-visibility-status","Could not save this browser preference. The previous visibility setting was restored; check browser storage permissions or available space and try again.");return}name.textContent=category+" — "+(checkbox.checked?"Shown":"Hidden");checkbox.setAttribute("aria-label",category+" event event category visibility: "+(checkbox.checked?"shown":"hidden"));renderSubscriptions();announceStatus("event-category-visibility-status",category+" is now "+(checkbox.checked?"shown":"hidden")+" in this browser’s event native event selector.");});
  label.append(checkbox,name);fragment.appendChild(label);
 });
 root.replaceChildren(fragment);
 announceStatus("event-category-visibility-status",categories.length+" native event category available. Checked categories are shown in the event native event selector.");
}

function renderSubscriptions(){
 if(eventFilterAnnouncementTimer!==null){clearTimeout(eventFilterAnnouncementTimer);eventFilterAnnouncementTimer=null}
 const root=$("event-subscription-list");if(!root)return;
 const status=$("event-subscription-status");status.setAttribute("role","status");status.setAttribute("aria-live","polite");const fragment=document.createDocumentFragment();
 let saved={},responseSaved={},guidanceSaved={};
 try{saved=JSON.parse($("stream-events-json").value||"{}");if(!saved||typeof saved!=="object"||Array.isArray(saved))saved={}}catch(e){saved={}}
 const twitchSavedKey=Object.keys(saved).find(key=>key.toLowerCase()==="twitch");
 const legacySaved=twitchSavedKey&&Array.isArray(saved[twitchSavedKey])&&saved[twitchSavedKey].length===LEGACY_DEFAULT_TWITCH_EVENTS.length&&LEGACY_DEFAULT_TWITCH_EVENTS.every(name=>saved[twitchSavedKey].some(item=>typeof item==="string"&&item.toLowerCase()===name.toLowerCase()));
 if(legacySaved){setOwnValue(saved,twitchSavedKey,BUILTIN_TWITCH_EVENTS.slice());$("stream-events-json").value=JSON.stringify(saved);notifyEventSettingsChanged();}
 try{responseSaved=JSON.parse($("event-response-events-json").value||"{}");if(!responseSaved||typeof responseSaved!=="object"||Array.isArray(responseSaved))responseSaved={}}catch(e){responseSaved={}}
 const responseTwitchKey=Object.keys(responseSaved).find(key=>key.toLowerCase()==="twitch");
 if(responseTwitchKey&&Array.isArray(responseSaved[responseTwitchKey])){const migrated=migrateNames(responseSaved[responseTwitchKey]);if(JSON.stringify(migrated)!==JSON.stringify(responseSaved[responseTwitchKey])){setOwnValue(responseSaved,responseTwitchKey,migrated);$("event-response-events-json").value=JSON.stringify(responseSaved);notifyEventSettingsChanged();}}
 try{guidanceSaved=JSON.parse($("event-reaction-guidance-json").value||"{}");if(!guidanceSaved||typeof guidanceSaved!=="object"||Array.isArray(guidanceSaved))guidanceSaved={}}catch(e){guidanceSaved={}}
 const getReactionGuidance=(source,name)=>{const sourceKey=Object.keys(guidanceSaved).find(key=>key.toLowerCase()===source.toLowerCase());const events=sourceKey&&guidanceSaved[sourceKey]&&typeof guidanceSaved[sourceKey]==="object"&&!Array.isArray(guidanceSaved[sourceKey])?guidanceSaved[sourceKey]:{};const eventKey=Object.keys(events).find(key=>key.toLowerCase()===name.toLowerCase());return eventKey&&typeof events[eventKey]==="string"?events[eventKey]:null};
 const setReactionGuidance=(source,name,value)=>{let next={};try{next=JSON.parse($("event-reaction-guidance-json").value||"{}");if(!next||typeof next!=="object"||Array.isArray(next))next={}}catch(e){next={}};const sourceKey=Object.keys(next).find(key=>key.toLowerCase()===source.toLowerCase())||source;const events=next[sourceKey]&&typeof next[sourceKey]==="object"&&!Array.isArray(next[sourceKey])?next[sourceKey]:{};const eventKey=Object.keys(events).find(key=>key.toLowerCase()===name.toLowerCase())||name;setOwnValue(events,eventKey,value);if(Object.keys(events).length)setOwnValue(next,sourceKey,events);else delete next[sourceKey];$("event-reaction-guidance-json").value=JSON.stringify(next);notifyEventSettingsChanged()};
 let cooldownSaved={};try{cooldownSaved=JSON.parse($("event-reaction-cooldowns-json").value||"{}");if(!cooldownSaved||typeof cooldownSaved!=="object"||Array.isArray(cooldownSaved))cooldownSaved={}}catch(e){cooldownSaved={}}
 const getCooldown=(source,name)=>{const sk=Object.keys(cooldownSaved).find(k=>k.toLowerCase()===source.toLowerCase());const ev=sk&&cooldownSaved[sk]&&typeof cooldownSaved[sk]==="object"&&!Array.isArray(cooldownSaved[sk])?cooldownSaved[sk]:{};const ek=Object.keys(ev).find(k=>k.toLowerCase()===name.toLowerCase());const n=ek?ev[ek]:0;return typeof n==="number"&&Number.isInteger(n)&&n>=0&&n<=86400?n:0};
 const setCooldown=(source,name,value)=>{let next={};try{next=JSON.parse($("event-reaction-cooldowns-json").value||"{}");if(!next||typeof next!=="object"||Array.isArray(next))next={}}catch(e){next={}};const sk=Object.keys(next).find(k=>k.toLowerCase()===source.toLowerCase())||source;const ev=next[sk]&&typeof next[sk]==="object"&&!Array.isArray(next[sk])?next[sk]:{};const ek=Object.keys(ev).find(k=>k.toLowerCase()===name.toLowerCase())||name;const n=Math.max(0,Math.min(86400,Math.trunc(Number(value)||0)));if(n)setOwnValue(ev,ek,n);else delete ev[ek];if(Object.keys(ev).length)setOwnValue(next,sk,ev);else delete next[sk];$("event-reaction-cooldowns-json").value=JSON.stringify(next);cooldownSaved=next;notifyEventSettingsChanged()};
 const selected=Object.create(null),responding=Object.create(null);
 Object.keys(saved).forEach(function(k){selected[k.toLowerCase()]=new Set(Array.isArray(saved[k])?saved[k]:[])});
 Object.keys(responseSaved).forEach(function(k){responding[k.toLowerCase()]=new Set(Array.isArray(responseSaved[k])?responseSaved[k]:[])});
 const hiddenCategories=getHiddenEventCategories();const catalogEntries=Object.entries(streamerBotEventCatalog||{}).filter(function(entry){return Array.isArray(entry[1])&&entry[1].length>0});const categories=catalogEntries.filter(function(entry){return !hiddenCategories.has(entry[0].toLowerCase())}).sort(function(a,b){return a[0].localeCompare(b[0])});
 if(!categories.length){const empty=document.createElement("p");empty.className="muted";const allHidden=catalogEntries.length>0;empty.textContent=allHidden?"All discovered event categories are hidden by this browser\u0027s visibility preferences. Show at least one category in System → Event event category visibility, then return here.":"No event catalog available yet. Connect native Twitch and use Refresh capabilities.";fragment.appendChild(empty);root.replaceChildren(fragment);announceStatusNode(status,allHidden?"All discovered event categories are hidden. Change Event event category visibility to show them.":"No event catalog available yet. Connect native Twitch and use Refresh capabilities.");return}
 const toolbar=document.createElement("div");toolbar.className="event-catalog-toolbar";toolbar.setAttribute("role","search");toolbar.setAttribute("aria-label","Search and filter native Twitch events");
 const searchLabel=document.createElement("label");searchLabel.className="event-catalog-search";searchLabel.textContent="Search events or sources";
 const searchInput=document.createElement("input");searchInput.type="search";searchInput.id="event-catalog-search";searchInput.placeholder="Search event or source name";searchInput.setAttribute("aria-label","Search event names and source names");searchLabel.appendChild(searchInput);
 const sourceLabel=document.createElement("label");sourceLabel.textContent="Source";
 const sourceSelect=document.createElement("select");sourceSelect.id="event-catalog-source";sourceSelect.setAttribute("aria-label","Filter by event source");
 const allSources=document.createElement("option");allSources.value="";allSources.textContent="All sources";sourceSelect.appendChild(allSources);
 categories.forEach(function(entry){const option=document.createElement("option");option.value=entry[0];option.textContent=entry[0];sourceSelect.appendChild(option)});sourceLabel.appendChild(sourceSelect);
 const enabledLabel=document.createElement("label");enabledLabel.className="event-catalog-enabled";const enabledOnly=document.createElement("input");enabledOnly.type="checkbox";enabledOnly.id="event-catalog-enabled-only";enabledOnly.setAttribute("aria-label","Show only events currently enabled under On");const enabledText=document.createElement("span");enabledText.textContent="Enabled only";enabledLabel.append(enabledOnly,enabledText);
 toolbar.append(searchLabel,sourceLabel,enabledLabel);fragment.appendChild(toolbar);
 const applyFilters=function(announceImmediately=true){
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
  const message=visibleEvents+" matching event(s) across "+visibleSources+" source(s). Search and filters affect only this view; they do not change saved listening selections.";
  if(eventFilterAnnouncementTimer!==null){clearTimeout(eventFilterAnnouncementTimer);eventFilterAnnouncementTimer=null}
  if(announceImmediately)announceStatusNode(status,message);
  else eventFilterAnnouncementTimer=setTimeout(function(){eventFilterAnnouncementTimer=null;announceStatusNode(status,message)},350);
 };
 searchInput.addEventListener("input",function(){applyFilters(false)});sourceSelect.addEventListener("change",function(){applyFilters()});enabledOnly.addEventListener("change",function(){applyFilters()});
 let bulkSubscriptionRequest=0;
 const updateSourceSubscriptions=async function(source,enabled){
  const request=++bulkSubscriptionRequest;
  const controls=Array.from(root.querySelectorAll('input[data-control="subscription"]')).filter(function(input){return input.dataset.source===source});
  const snapshot=controls.map(function(input){return {input,checked:input.checked}});
  const changes=controls.filter(function(input){return input.checked!==enabled});
  if(!changes.length){announceStatusNode(status,"All "+controls.length+" events from "+source+" are already "+(enabled?"selected to listen":"selected not to listen")+" in this editor. If these selections are unsaved, use Save event settings to persist them; saved listening changes take effect after the native Twitch runtime restarts.");return}
  let confirmed=false;
  try{confirmed=await window.LocalCastUI.confirmAction("This will update the unsaved listening selections for "+changes.length+" event(s) from "+source+". Save event settings to persist the selections; saved listening changes take effect after the native Twitch runtime restarts. Existing React choices and reaction guidance will not be changed. Continue?")}
  catch(error){announceStatusNode(status,"Bulk subscription confirmation failed: "+error.message+" No selections were changed; review the current editor state and try again.");return}
  if(!confirmed)return;
  if(request!==bulkSubscriptionRequest||snapshot.some(function(item){return !item.input.isConnected||item.input.checked!==item.checked})){announceStatusNode(status,"The event list changed while confirmation was open. No bulk subscription changes were applied; review the current selections and try again.");return}
  changes.forEach(function(input){input.checked=enabled;input.dispatchEvent(new Event("change",{bubbles:true}))});
  announceStatusNode(status,"Updated the unsaved listening selections for "+changes.length+" event(s) from "+source+". Save event settings to persist them; listening changes take effect after the native Twitch runtime restarts. React preferences were left unchanged.");applyFilters();
 };
 let total=0;
 categories.forEach(function(entry){
  const source=entry[0],events=entry[1].map(function(item){return typeof item==="string"?item:(item&&typeof item.name==="string"?item.name:null)}).filter(Boolean).sort(function(a,b){return a.localeCompare(b)});
  const card=document.createElement("article");card.className="card event-source-card";card.style.margin="0";card.dataset.source=source;
  const heading=document.createElement("div");heading.className="event-source-heading";const title=document.createElement("h3");title.textContent=source;const count=document.createElement("small");count.className="muted";count.textContent=events.length+" events";const sourceActions=document.createElement("div");sourceActions.className="event-source-actions";const listenAll=document.createElement("button");listenAll.type="button";listenAll.className="secondary";listenAll.textContent="Listen to all";listenAll.setAttribute("aria-label","Enable listening for all "+source+" events");listenAll.onclick=()=>updateSourceSubscriptions(source,true);const listenNone=document.createElement("button");listenNone.type="button";listenNone.className="secondary";listenNone.textContent="Stop all";listenNone.setAttribute("aria-label","Disable listening for all "+source+" events");listenNone.onclick=()=>updateSourceSubscriptions(source,false);sourceActions.append(listenAll,listenNone);heading.append(title,count,sourceActions);card.appendChild(heading);total+=events.length;
  const controls=document.createElement("div");controls.className="event-control-head";
  const listenHeading=document.createElement("span");listenHeading.textContent="On";listenHeading.title="Listen for and listen to this event.";
  const responseHeading=document.createElement("span");responseHeading.textContent="React";responseHeading.title="Allow an AI response after this event is received. Requires On.";
  const eventHeading=document.createElement("span");eventHeading.textContent="Event";
  controls.append(listenHeading,responseHeading,eventHeading);card.appendChild(controls);
  events.forEach(function(name,eventIndex){
   const eventItem=document.createElement("div");eventItem.className="event-item";eventItem.dataset.eventSearch=(source+" "+name).toLowerCase();const label=document.createElement("label");label.className="event-option";
   const row=document.createElement("span");row.style.cssText="display:contents";
   const checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.title="Listen for "+source+" / "+name;checkbox.style.cssText="width:auto;margin:4px 0 0";checkbox.dataset.control="subscription";checkbox.dataset.source=source;checkbox.dataset.eventName=name;
   checkbox.checked=selected[source.toLowerCase()]?selected[source.toLowerCase()].has(name):false;checkbox.setAttribute("aria-label","Listen for "+name+" from "+source);
   const responseCheckbox=document.createElement("input");responseCheckbox.type="checkbox";responseCheckbox.title="Allow the bot to react to "+source+" / "+name+" after the event is enabled under On";responseCheckbox.style.cssText="width:auto;margin:4px 0 0";responseCheckbox.dataset.control="response";responseCheckbox.dataset.source=source;responseCheckbox.dataset.eventName=name;
   responseCheckbox.checked=responding[source.toLowerCase()]?responding[source.toLowerCase()].has(name):false;responseCheckbox.setAttribute("aria-label","Allow an AI reaction to "+name+" from "+source+"; requires listening to be enabled");
   const textWrap=document.createElement("span");const title=document.createElement("strong");title.className="event-name";title.textContent=name;
   const description=document.createElement("small");description.className="event-description";description.id="event-description-"+total+"-"+eventIndex;description.textContent=window.LocalCastEventGuidance.describeNativeTwitchEvent(name);checkbox.setAttribute("aria-describedby",description.id);
   const dependencyHelp=document.createElement("small");dependencyHelp.className="event-dependency-help";dependencyHelp.id="event-react-dependency-"+total+"-"+eventIndex;dependencyHelp.textContent="Turn on Listen to enable React for this event.";dependencyHelp.hidden=checkbox.checked;responseCheckbox.setAttribute("aria-describedby",checkbox.checked?description.id:description.id+" "+dependencyHelp.id);
   const reactionTooltip=window.LocalCastEventGuidance.describeEventReaction(source,name);title.title=reactionTooltip;description.title=reactionTooltip;
   checkbox.title="Listen for "+source+" / "+name+". "+window.LocalCastEventGuidance.describeNativeTwitchEvent(name);
   responseCheckbox.title="Allow the bot to react to "+source+" / "+name+". "+reactionTooltip;
   textWrap.append(title,description,dependencyHelp);row.append(checkbox,responseCheckbox,textWrap);label.appendChild(row);eventItem.appendChild(label);
   const reactionConfig=document.createElement("div");reactionConfig.className="event-reaction-config";reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked);responseCheckbox.disabled=!checkbox.checked;
   const permissionHelp=document.createElement("small");permissionHelp.className="muted";permissionHelp.textContent="This event-specific React choice is only one part of the permission check. Allow selected event reactions and Allow outbound chat replies must also be enabled in Safety → Permissions; this choice does not override either master permission.";
   const guidanceId="event-reaction-guidance-"+total+"-"+eventIndex;const guidanceHelpId=guidanceId+"-help";const guidanceLabel=document.createElement("label");guidanceLabel.htmlFor=guidanceId;guidanceLabel.textContent="How should the bot react to this event?";
   const suggestedGuidance=window.LocalCastEventGuidance.describeEventReaction(source,name);
   const savedGuidance=getReactionGuidance(source,name);
   const guidance=document.createElement("textarea");guidance.id=guidanceId;guidance.maxLength=500;guidance.rows=2;guidance.value=typeof savedGuidance==="string"?savedGuidance:suggestedGuidance;guidance.setAttribute("aria-label","Reaction instructions for "+source+" / "+name);guidance.setAttribute("aria-describedby",guidanceHelpId);
   const cooldownId="event-reaction-cooldown-"+total+"-"+eventIndex;const cooldownHelpId=cooldownId+"-help";const cooldownLabel=document.createElement("label");cooldownLabel.htmlFor=cooldownId;cooldownLabel.textContent="Reaction cooldown (seconds)";
   const cooldownInput=document.createElement("input");cooldownInput.id=cooldownId;cooldownInput.type="number";cooldownInput.min="0";cooldownInput.max="86400";cooldownInput.step="1";cooldownInput.value=String(getCooldown(source,name));cooldownInput.setAttribute("aria-label","Cooldown in seconds for "+source+" / "+name);cooldownInput.setAttribute("aria-describedby",cooldownHelpId);
   const cooldownHelp=document.createElement("small");cooldownHelp.id=cooldownHelpId;cooldownHelp.className="muted";cooldownHelp.textContent="Enter a delay in seconds between AI reactions to this exact event from this source. 0 adds no event-specific delay; global stream safeguards and Safety → Permissions still apply. The maximum of 86400 seconds is 24 hours.";
   cooldownInput.addEventListener("change",function(){setCooldown(source,name,cooldownInput.value);cooldownInput.value=String(getCooldown(source,name))});
   const guidanceHelp=document.createElement("small");guidanceHelp.id=guidanceHelpId;guidanceHelp.textContent="Suggested instructions are filled into this text box, not shown as placeholder text. Edit or remove the text to customise the event response; the local model still generates a fresh, unique message each time. Event facts and safety rules take priority.";
   guidance.addEventListener("input",function(){setReactionGuidance(source,name,guidance.value)});
   guidanceLabel.appendChild(guidance);const cooldownWrap=document.createElement("div");cooldownWrap.append(cooldownLabel,cooldownInput,cooldownHelp);reactionConfig.append(permissionHelp,cooldownWrap,guidanceLabel,guidanceHelp);eventItem.appendChild(reactionConfig);card.appendChild(eventItem);
   responseCheckbox.addEventListener("change",function(){reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked)});
   checkbox.addEventListener("change",function(){
    responseCheckbox.disabled=!checkbox.checked;dependencyHelp.hidden=checkbox.checked;responseCheckbox.setAttribute("aria-describedby",checkbox.checked?description.id:description.id+" "+dependencyHelp.id);reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked);
    let next={};try{next=JSON.parse($("stream-events-json").value||"{}")}catch(e){next={}}
    const checked=Array.from(root.querySelectorAll('input[data-control="subscription"]')).filter(function(input){return input.dataset.source===source&&input.checked}).map(function(input){return input.dataset.eventName});
    Object.keys(next).forEach(function(key){if(key.toLowerCase()===source.toLowerCase())delete next[key]});if(checked.length)setOwnValue(next,source,checked);
    $("stream-events-json").value=JSON.stringify(next);notifyEventSettingsChanged();applyFilters();
   });
   responseCheckbox.addEventListener("change",function(){
    let next={};try{next=JSON.parse($("event-response-events-json").value||"{}")}catch(e){next={}}
    const checked=Array.from(root.querySelectorAll('input[data-control="response"]')).filter(function(input){return input.dataset.source===source&&input.checked}).map(function(input){return input.dataset.eventName});
    Object.keys(next).forEach(function(key){if(key.toLowerCase()===source.toLowerCase())delete next[key]});if(checked.length)setOwnValue(next,source,checked);
    $("event-response-events-json").value=JSON.stringify(next);notifyEventSettingsChanged();
   });
  });fragment.appendChild(card);
 });
 root.replaceChildren(fragment);
 announceStatusNode(status,total+" events available across "+categories.length+" event sources. Listen enables LocalCast to handle this native event; React allows an AI response and is available only while On is enabled. Source-level bulk actions change On only; existing React choices and guidance are preserved. Save connection and runtime settings to apply changes.");applyFilters();
}
 return Object.freeze({configure,setCatalog,renderCategoryVisibility,renderSubscriptions});
})();
