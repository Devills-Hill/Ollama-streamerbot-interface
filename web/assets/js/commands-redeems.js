/* Native Commands & Redeems profile editor. All writes use the authenticated app API. */
(function(){
"use strict";
const $=id=>document.getElementById(id);
let revision=0, profiles=[], commands=[], selected=null, busy=false;
const status=(message)=>{const node=$("commands-redeems-status");if(node)node.textContent=message};
const api=window.api;
function profileId(item){return item.identity||("streamerbot:command-name:"+item.name)}
function renderList(){
 const root=$("commands-redeems-list");if(!root)return;root.replaceChildren();
 const query=($("commands-redeems-search")?.value||"").trim().toLowerCase();
 const rows=[
  ...commands.map(item=>({kind:"command",id:profileId(item),name:item.name,discovered:true})),
  ...profiles.filter(p=>p.kind==="redeem").map(p=>({kind:"redeem",id:p.id,name:p.display_name,profile:p,observed:true})),
  ...profiles.filter(p=>p.kind==="command"&&!commands.some(c=>profileId(c).toLowerCase()===p.id.toLowerCase())).map(p=>({kind:"command",id:p.id,name:p.display_name,profile:p}))
 ];
 const filtered=rows.filter(x=>(x.kind+" "+x.name+" "+x.id).toLowerCase().includes(query));
 if(!filtered.length){const p=document.createElement("p");p.className="muted";p.textContent="No matching commands or observed redeem profiles. Connect Streamer.bot and refresh capabilities to discover commands. Rewards are only listed after a validated redemption has been observed.";root.append(p);return}
 for(const item of filtered){
  const button=document.createElement("button");button.type="button";button.className="secondary";button.style.cssText="display:block;width:100%;text-align:left;margin:4px 0";
  const profile=profiles.find(p=>p.kind===item.kind&&p.id.toLowerCase()===item.id.toLowerCase());
  button.textContent=(item.kind==="command"?"COMMAND · ":"REDEEM · ")+item.name+" — "+(profile?(profile.enabled?"Enabled":"Disabled"):"Not configured");
  button.onclick=()=>selectItem(item,profile);root.append(button);
 }
}
function selectItem(item,existing){
 selected={kind:item.kind,id:item.id,name:item.name};
 const profile=existing||{schema_version:1,id:item.id,kind:item.kind,display_name:item.name,enabled:false,mode:"observe_only",prompt:"",template:"",handler:"",cooldown_seconds:0,per_user_cooldown_seconds:0,rate_limit_per_minute:1,permission:"everyone",output_destination:"default",random_values:[]};
 $("commands-redeems-editor").hidden=false;
 $("commands-redeems-id").value=profile.id;$("commands-redeems-kind").value=profile.kind;$("commands-redeems-name").value=profile.display_name;
 $("commands-redeems-enabled").checked=profile.enabled;$("commands-redeems-mode").value=profile.mode;
 $("commands-redeems-prompt").value=profile.prompt;$("commands-redeems-template").value=profile.template;
 const rng=(profile.random_values||[])[0]||{name:"result",minimum:1,maximum:30,type:"integer",precision:0};
 $("commands-redeems-rng-enabled").checked=(profile.random_values||[]).length>0;
 $("commands-redeems-rng-name").value=rng.name;$("commands-redeems-rng-min").value=rng.minimum;$("commands-redeems-rng-max").value=rng.maximum;
 $("commands-redeems-cooldown").value=profile.cooldown_seconds;
 $("commands-redeems-permission").value=profile.permission;
 $("commands-redeems-editor-title").textContent=item.kind==="command"?"Command profile":"Redeem profile";
 $("commands-redeems-preview-result").textContent="Preview has not been run.";
}
async function load(){
 try{
  const data=await api("/api/v1/commands-redeems");revision=data.revision;profiles=data.profiles||[];commands=data.discovery?.commands||[];
  $("commands-redeems-discovery-status").textContent="Discovery: "+(data.discovery?.status||"unavailable")+" · "+commands.length+" commands · rewards: observed only";
  renderList();status("Loaded "+profiles.length+" saved profile(s). New profiles remain disabled.");
 }catch(error){status("Could not load profiles: "+error.message)}
}
function currentProfile(){
 const random_values=$("commands-redeems-rng-enabled").checked?[{
  name:$("commands-redeems-rng-name").value,minimum:Number($("commands-redeems-rng-min").value),
  maximum:Number($("commands-redeems-rng-max").value),type:"integer"
 }]:[];
 return {schema_version:1,id:$("commands-redeems-id").value,kind:$("commands-redeems-kind").value,
  display_name:$("commands-redeems-name").value,enabled:$("commands-redeems-enabled").checked,
  mode:$("commands-redeems-mode").value,prompt:$("commands-redeems-prompt").value,
  template:$("commands-redeems-template").value,handler:"",cooldown_seconds:Number($("commands-redeems-cooldown").value),
  per_user_cooldown_seconds:0,rate_limit_per_minute:1,permission:$("commands-redeems-permission").value,
  output_destination:"default",random_values};
}
async function save(){
 if(busy)return;busy=true;
 try{const data=await api("/api/v1/commands-redeems/profile/save",{method:"POST",body:JSON.stringify({profile:currentProfile(),expected_revision:revision})});
 revision=data.revision;profiles=data.profiles||[];renderList();status("Profile saved. Note: live event dispatch is not enabled in this build yet; this setting cannot trigger public output.");}
 catch(error){status("Save failed; your editor draft remains visible. "+error.message)}
 finally{busy=false}
}
async function preview(){
 try{const data=await api("/api/v1/commands-redeems/preview",{method:"POST",body:JSON.stringify({profile:currentProfile(),context:{user:"preview_viewer",command:selected?.name||"",reward:selected?.kind==="redeem"?selected.name:"",channel:"preview"}})});
 $("commands-redeems-preview-result").textContent=JSON.stringify(data.result,null,2)+"\n\nSimulated random values: "+JSON.stringify(data.simulated_random_values)+"\nNothing was sent.";
 }catch(error){$("commands-redeems-preview-result").textContent="Preview failed: "+error.message}
}
function init(){
 if(!$("commands-redeems-workspace")||typeof api!=="function")return;
 $("commands-redeems-refresh").onclick=load;$("commands-redeems-search").oninput=renderList;
 $("commands-redeems-save").onclick=save;$("commands-redeems-preview").onclick=preview;
 $("commands-redeems-new-command").onclick=()=>{const name=prompt("Enter the exact Streamer.bot command name/trigger:");if(!name?.trim())return;selectItem({kind:"command",id:"streamerbot:command-name:"+name.trim(),name:name.trim()})};
 $("commands-redeems-new-redeem").onclick=()=>{const name=prompt("Enter the observed reward title and provider identity (only after you have seen a real redemption):");if(!name?.trim())return;selectItem({kind:"redeem",id:"twitch:redeem:"+name.trim().toLowerCase().replace(/[^a-z0-9_-]+/g,"-"),name:name.trim()})};
 load();
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
