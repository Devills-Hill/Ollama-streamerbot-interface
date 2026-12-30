/* Native Twitch event catalog, listening and reaction controls. */
window.LocalCastEventSubscriptions = (() => {
 const NATIVE_TWITCH_EVENTS = Object.freeze(["AdBreakStarting","AutoModMessageHeld","AutoModMessageModerationUpdated","Ban","ChannelUpdate","ChannelWarningAcknowledged","ChannelWarningSent","CharityCampaign","CharityDonation","ChatCleared","ChatMessage","ChatMessageDeleted","ChatMessageHeld","ChatMessageModerationUpdated","ChatMessagesCleared","ChatNotification","ChatSettings","Cheer","Follow","Goal","GuestStarGuestUpdated","GuestStarSessionEnded","GuestStarSessionStarted","GuestStarSettingsUpdated","HypeTrain","ModeratorAdded","ModeratorRemoved","Poll","Prediction","Raid","RewardRedemption","SharedChatParticipantsUpdated","SharedChatSessionEnded","SharedChatSessionStarted","ShieldModeBegin","ShieldModeEnd","Shoutout","StreamMarker","StreamOffline","StreamOnline","Subscription","SuspiciousUserMessage","Unban","UnbanRequestCreated","UnbanRequestResolved","VIPAdded","VIPRemoved"]);
 const LEGACY_DEFAULT_TWITCH_EVENTS = Object.freeze(["ChatMessage","StreamOnline","StreamOffline"]);
 const LEGACY_STREAMERBOT_EVENTS = Object.freeze(["ChatMessage","Cheer","CoinCheer","Follow","GiftBomb","GiftPaidUpgrade","GiftSub","GoalEnd","HypeChat","HypeChatLevel","HypeTrainEnd","HypeTrainLevelUp","HypeTrainStart","HypeTrainUpdate","ModeratorAdded","ModeratorRemoved","Modiversary","Raid","RaidStart","ReSub","StreamOffline","StreamOnline","Sub","UpcomingAd","UserBanned","UserTimedOut","UserUnbanned","UserUntimedOut","VipAdded","WatchStreak"]);
 const LEGACY_ALIASES = Object.freeze({"CoinCheer":"Cheer","GiftBomb":"Subscription","GiftPaidUpgrade":"ChatNotification","GiftSub":"Subscription","GoalEnd":"Goal","HypeChat":"ChatNotification","HypeChatLevel":"ChatNotification","HypeTrainEnd":"HypeTrain","HypeTrainLevelUp":"HypeTrain","HypeTrainStart":"HypeTrain","HypeTrainUpdate":"HypeTrain","Modiversary":"Subscription","RaidStart":"Raid","ReSub":"Subscription","Sub":"Subscription","UpcomingAd":"AdBreakStarting","UserBanned":"Ban","UserTimedOut":"Ban","UserUnbanned":"Unban","UserUntimedOut":"Unban","VipAdded":"VIPAdded"});
 const NATIVE_NAMES = new Set(NATIVE_TWITCH_EVENTS.map(name => name.toLowerCase()));
 const REQUIRED_TWITCH_EVENTS = new Set(["ChatMessage","StreamOnline","StreamOffline"]);
 let $ = id => document.getElementById(id);
 let announceStatus = () => {};
 let announceStatusNode = () => {};
 let filterTimer = null;
 const notify = () => document.dispatchEvent(new Event("localcast-event-settings-changed"));
 const own = (obj,key,value) => Object.defineProperty(obj,key,{value,writable:true,enumerable:true,configurable:true});
 const parseObject = id => { try { const value=JSON.parse($(id).value||"{}"); return value&&typeof value==="object"&&!Array.isArray(value)?value:{}; } catch (_) { return {}; } };
 const categoryKey = obj => Object.keys(obj).find(key=>key.toLowerCase()==="twitch");
 const getNames = obj => { const key=categoryKey(obj); return key&&Array.isArray(obj[key])?obj[key].filter(name=>typeof name==="string"):[]; };
 const migrateNames = names => Array.from(new Set(names.map(name=>LEGACY_ALIASES[name]||name).filter(name=>typeof name==="string"&&NATIVE_NAMES.has(name.toLowerCase()))));
 function configure(dependencies){$=dependencies.getElement;announceStatus=dependencies.announceStatus;announceStatusNode=dependencies.announceStatusNode;}
 function renderCategoryVisibility(){
  const root=$("event-category-visibility");if(!root)return;
  root.replaceChildren();
  const note=document.createElement("p");note.className="muted";note.textContent="Native Twitch event types are managed directly in Stream → Events & reactions. There is no external event catalogue or category discovery step.";
  root.appendChild(note);
  announceStatus("event-category-visibility-status","Native Twitch event inventory is managed in Events & reactions.");
 }
 function saveNames(id,names){
  const next=parseObject(id);const key=categoryKey(next)||"Twitch";
  Object.keys(next).forEach(existing=>{if(existing.toLowerCase()==="twitch")delete next[existing];});
  if(names.length)own(next,key,names);
  $(id).value=JSON.stringify(next);notify();
 }
 function migrateStoredSettings(){
  const saved=parseObject("stream-events-json");const key=categoryKey(saved);const names=key?getNames(saved):[];
  const legacyFull=names.length===LEGACY_STREAMERBOT_EVENTS.length&&LEGACY_STREAMERBOT_EVENTS.every(name=>names.some(item=>item.toLowerCase()===name.toLowerCase()));
  const legacyCore=names.length===3&&LEGACY_DEFAULT_TWITCH_EVENTS.every(name=>names.some(item=>item.toLowerCase()===name.toLowerCase()));
  if(!key||legacyFull||legacyCore){saveNames("stream-events-json",NATIVE_TWITCH_EVENTS.slice());}
  else {const migrated=migrateNames(names.concat(Array.from(REQUIRED_TWITCH_EVENTS)));if(JSON.stringify(names)!==JSON.stringify(migrated))saveNames("stream-events-json",migrated);}
  const responses=parseObject("event-response-events-json");const responseKey=categoryKey(responses);
  if(responseKey){
   const responseNames=getNames(responses);const migrated=migrateNames(responseNames);
   if(JSON.stringify(responseNames)!==JSON.stringify(migrated))saveNames("event-response-events-json",migrated);
  }
 }
 function updateGuidance(source,name,value){
  const next=parseObject("event-reaction-guidance-json");const key=Object.keys(next).find(item=>item.toLowerCase()===source.toLowerCase())||source;
  const events=next[key]&&typeof next[key]==="object"&&!Array.isArray(next[key])?next[key]:{};
  own(events,name,value);own(next,key,events);$("event-reaction-guidance-json").value=JSON.stringify(next);notify();
 }
 function getGuidance(source,name){
  const saved=parseObject("event-reaction-guidance-json");const key=Object.keys(saved).find(item=>item.toLowerCase()===source.toLowerCase());
  const events=key&&saved[key]&&typeof saved[key]==="object"?saved[key]:{};
  const eventKey=Object.keys(events).find(item=>item.toLowerCase()===name.toLowerCase());
  return eventKey&&typeof events[eventKey]==="string"?events[eventKey]:null;
 }
 function getCooldown(source,name){
  const saved=parseObject("event-reaction-cooldowns-json");const key=Object.keys(saved).find(item=>item.toLowerCase()===source.toLowerCase());
  const events=key&&saved[key]&&typeof saved[key]==="object"?saved[key]:{};
  const eventKey=Object.keys(events).find(item=>item.toLowerCase()===name.toLowerCase());
  const value=eventKey?events[eventKey]:0;return Number.isInteger(value)&&value>=0&&value<=86400?value:0;
 }
 function setCooldown(source,name,value){
  const next=parseObject("event-reaction-cooldowns-json");const key=Object.keys(next).find(item=>item.toLowerCase()===source.toLowerCase())||source;
  const events=next[key]&&typeof next[key]==="object"&&!Array.isArray(next[key])?next[key]:{};
  const seconds=Math.max(0,Math.min(86400,Math.trunc(Number(value)||0)));
  if(seconds)own(events,name,seconds);else delete events[name];
  if(Object.keys(events).length)own(next,key,events);else delete next[key];
  $("event-reaction-cooldowns-json").value=JSON.stringify(next);notify();
 }
 function renderSubscriptions(){
  if(filterTimer!==null){clearTimeout(filterTimer);filterTimer=null;}
  const root=$("event-subscription-list");if(!root)return;
  const status=$("event-subscription-status");status.setAttribute("role","status");status.setAttribute("aria-live","polite");
  migrateStoredSettings();
  const listening=new Set(getNames(parseObject("stream-events-json")));
  const reacting=new Set(getNames(parseObject("event-response-events-json")));
  const fragment=document.createDocumentFragment();
  const toolbar=document.createElement("div");toolbar.className="event-catalog-toolbar";toolbar.setAttribute("role","search");toolbar.setAttribute("aria-label","Search native Twitch events");
  const searchLabel=document.createElement("label");searchLabel.className="event-catalog-search";searchLabel.textContent="Search native events";
  const search=document.createElement("input");search.type="search";search.id="native-event-search";search.placeholder="Search event name";search.setAttribute("aria-label","Search native Twitch event names");searchLabel.appendChild(search);
  const enabledLabel=document.createElement("label");enabledLabel.className="event-catalog-enabled";const enabled=document.createElement("input");enabled.type="checkbox";enabled.id="native-event-enabled-only";enabled.setAttribute("aria-label","Show only events enabled under Listen");const enabledText=document.createElement("span");enabledText.textContent="Listen enabled only";enabledLabel.append(enabled,enabledText);
  toolbar.append(searchLabel,enabledLabel);fragment.appendChild(toolbar);
  const card=document.createElement("article");card.className="card event-source-card";card.style.margin="0";card.dataset.source="Twitch";
  const heading=document.createElement("div");heading.className="event-source-heading";const title=document.createElement("h3");title.textContent="Native Twitch";const count=document.createElement("small");count.className="muted";count.textContent=NATIVE_TWITCH_EVENTS.length+" events";
  const actions=document.createElement("div");actions.className="event-source-actions";
  const listenAll=document.createElement("button");listenAll.type="button";listenAll.className="secondary";listenAll.textContent="Listen to all";
  const stopAll=document.createElement("button");stopAll.type="button";stopAll.className="secondary";stopAll.textContent="Stop all";
  actions.append(listenAll,stopAll);heading.append(title,count,actions);card.appendChild(heading);
  const controls=document.createElement("div");controls.className="event-control-head";
  const listenHeading=document.createElement("span");listenHeading.textContent="Listen";listenHeading.title="Allow LocalCast to handle this native Twitch event.";
  const reactHeading=document.createElement("span");reactHeading.textContent="React";reactHeading.title="Allow an AI-generated public response to this event; requires Listen.";
  const eventHeading=document.createElement("span");eventHeading.textContent="Event";
  controls.append(listenHeading,reactHeading,eventHeading);card.appendChild(controls);
  const rows=[];
  NATIVE_TWITCH_EVENTS.forEach((name,index)=>{
   const item=document.createElement("div");item.className="event-item";item.dataset.eventSearch=name.toLowerCase();
   const label=document.createElement("label");label.className="event-option";
   const row=document.createElement("span");row.style.cssText="display:contents";
   const listen=document.createElement("input");listen.type="checkbox";listen.style.cssText="width:auto;margin:4px 0 0";listen.dataset.control="subscription";listen.dataset.source="Twitch";listen.dataset.eventName=name;listen.checked=listening.has(name)||REQUIRED_TWITCH_EVENTS.has(name);listen.disabled=REQUIRED_TWITCH_EVENTS.has(name);listen.title=listen.disabled?"Required for normal chatbot operation; cannot be disabled.":"Enable LocalCast handling for this native Twitch event.";listen.setAttribute("aria-label","Listen for "+name+" from Twitch"+(listen.disabled?" (required)":""));
   const react=document.createElement("input");react.type="checkbox";react.style.cssText="width:auto;margin:4px 0 0";react.dataset.control="response";react.dataset.source="Twitch";react.dataset.eventName=name;react.checked=reacting.has(name);react.disabled=!listen.checked;react.setAttribute("aria-label","Allow an AI reaction to "+name+" from Twitch; requires Listen");
   const textWrap=document.createElement("span");const eventTitle=document.createElement("strong");eventTitle.className="event-name";eventTitle.textContent=name;
   const description=document.createElement("small");description.className="event-description";description.id="native-event-description-"+index;description.textContent=window.LocalCastEventGuidance.describeNativeTwitchEvent(name);
   const dependency=document.createElement("small");dependency.className="event-dependency-help";dependency.textContent="Turn on Listen to enable React for this event.";dependency.hidden=listen.checked;
   listen.setAttribute("aria-describedby",description.id);react.setAttribute("aria-describedby",description.id);
   textWrap.append(eventTitle,description,dependency);row.append(listen,react,textWrap);label.appendChild(row);item.appendChild(label);
   const config=document.createElement("div");config.className="event-reaction-config";config.hidden=!(listen.checked&&react.checked);
   const permission=document.createElement("small");permission.className="muted";permission.textContent="React also requires the master event-reactions permission and outbound chat permission in Safety → Permissions.";
   const cooldownId="native-event-cooldown-"+index;const cooldownLabel=document.createElement("label");cooldownLabel.htmlFor=cooldownId;cooldownLabel.textContent="Reaction cooldown (seconds)";
   const cooldown=document.createElement("input");cooldown.id=cooldownId;cooldown.type="number";cooldown.min="0";cooldown.max="86400";cooldown.step="1";cooldown.value=String(getCooldown("Twitch",name));cooldown.setAttribute("aria-label","Reaction cooldown in seconds for "+name);
   const cooldownHelp=document.createElement("small");cooldownHelp.className="muted";cooldownHelp.textContent="0 means no additional delay. Maximum 86400 seconds.";
   const guidanceId="native-event-guidance-"+index;const guidanceLabel=document.createElement("label");guidanceLabel.htmlFor=guidanceId;guidanceLabel.textContent="How should the bot react to this event?";
   const guidance=document.createElement("textarea");guidance.id=guidanceId;guidance.maxLength=500;guidance.rows=2;guidance.value=getGuidance("Twitch",name)??window.LocalCastEventGuidance.describeEventReaction("Twitch",name);guidance.setAttribute("aria-label","Reaction instructions for "+name);
   const guidanceHelp=document.createElement("small");guidanceHelp.className="muted";guidanceHelp.textContent="Instructions guide the model; event facts and safety rules take priority.";
   cooldown.addEventListener("change",()=>{setCooldown("Twitch",name,cooldown.value);cooldown.value=String(getCooldown("Twitch",name));});
   guidance.addEventListener("input",()=>updateGuidance("Twitch",name,guidance.value));
   config.append(permission,cooldownLabel,cooldown,cooldownHelp,guidanceLabel,guidance,guidanceHelp);item.appendChild(config);
   listen.addEventListener("change",()=>{
    react.disabled=!listen.checked;dependency.hidden=listen.checked;config.hidden=!(listen.checked&&react.checked);
    const names=Array.from(root.querySelectorAll('input[data-control="subscription"]')).filter(input=>input.checked).map(input=>input.dataset.eventName);
    saveNames("stream-events-json",names);
   });
   react.addEventListener("change",()=>{
    config.hidden=!(listen.checked&&react.checked);
    const names=Array.from(root.querySelectorAll('input[data-control="response"]')).filter(input=>input.checked).map(input=>input.dataset.eventName);
    saveNames("event-response-events-json",names);
   });
   rows.push({item,listen});card.appendChild(item);
  });
  const applyFilter=(announce=true)=>{
   const query=search.value.trim().toLowerCase();let visible=0;
   rows.forEach(({item,listen})=>{const show=(!query||item.dataset.eventSearch.includes(query))&&(!enabled.checked||listen.checked);item.hidden=!show;if(show)visible++;});
   const message=visible+" of "+NATIVE_TWITCH_EVENTS.length+" native Twitch events shown. Search affects display only.";
   if(filterTimer!==null){clearTimeout(filterTimer);filterTimer=null;}
   if(announce)announceStatusNode(status,message);else filterTimer=setTimeout(()=>{filterTimer=null;announceStatusNode(status,message);},300);
  };
  search.addEventListener("input",()=>applyFilter(false));enabled.addEventListener("change",()=>applyFilter());
  const bulk=async value=>{
   const changed=rows.filter(({listen})=>!listen.disabled&&listen.checked!==value);
   if(!changed.length)return;
   let confirmed=true;
   if(window.LocalCastUI&&typeof window.LocalCastUI.confirmAction==="function"){
    try{confirmed=await window.LocalCastUI.confirmAction("Change Listen for "+changed.length+" native Twitch events? React selections will be preserved.");}
    catch(error){announceStatusNode(status,"Bulk update could not be confirmed; no changes were made.");return;}
   }
   if(!confirmed)return;
   changed.forEach(({listen})=>{listen.checked=value;listen.dispatchEvent(new Event("change",{bubbles:true}));});
   applyFilter();
  };
  listenAll.addEventListener("click",()=>void bulk(true));stopAll.addEventListener("click",()=>void bulk(false));
  fragment.appendChild(card);root.replaceChildren(fragment);
  announceStatusNode(status,NATIVE_TWITCH_EVENTS.length+" native Twitch events available. Listen is enabled by default; React is off by default. ChatMessage, StreamOnline and StreamOffline are required and stay enabled.");
  applyFilter();
 }
 return Object.freeze({configure,renderCategoryVisibility,renderSubscriptions,setCatalog:renderSubscriptions});
})();
