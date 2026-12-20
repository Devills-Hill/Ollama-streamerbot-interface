/* Shared dashboard interaction helpers. */
window.LocalCastUI = (() => {
 let confirmationQueue=Promise.resolve();
 function setStatus(id,message,tone="neutral"){
  const node=document.getElementById(id);if(!node)return;
  const nextMessage=String(message??"");const nextClass="status"+(tone&&tone!=="neutral"?" "+tone:"");
  node.setAttribute("role","status");node.setAttribute("aria-live","polite");node.setAttribute("aria-atomic","true");
  if(node.textContent===nextMessage&&node.className===nextClass)return;
  node.textContent=nextMessage;node.className=nextClass;
 }
 function announce(nodeOrId,message){
  const node=typeof nodeOrId==="string"?document.getElementById(nodeOrId):nodeOrId;if(!node)return;
  const next=String(message??"");node.setAttribute("role","status");node.setAttribute("aria-live","polite");node.setAttribute("aria-atomic","true");
  if(node.textContent===next)return;
  node.textContent=next;
 }
 function confirmAction(message,options={}){
  const text=String(message||"Are you sure you want to continue?");
  const request=confirmationQueue.then(()=>new Promise(resolve=>{
   const dialog=document.getElementById("action-confirmation-dialog");
   if(!dialog||typeof dialog.showModal!=="function"){resolve(window.confirm(text));return;}
   const title=dialog.querySelector("#action-confirmation-title");
   const description=dialog.querySelector("#action-confirmation-message");
   const cancel=dialog.querySelector("[data-confirm-cancel]");
   const accept=dialog.querySelector("[data-confirm-accept]");
   if(!title||!description||!cancel||!accept){resolve(window.confirm(text));return;}
   if(dialog.open){resolve(false);return;}
   const destructive=/\b(delete|remove|clear|restore|activate|stop|reset|rotate|block|discard|replace|overwrite|apply|restart)\b/i.test(text);
   title.textContent=options.title||"Confirm action";
   description.textContent=text;
   cancel.textContent=options.cancelText||"Cancel";
   accept.textContent=options.confirmText||"Continue";
   accept.classList.toggle("danger",options.danger===true||(!("danger" in options)&&destructive));
   dialog.returnValue="";
   const cleanup=()=>{
    cancel.removeEventListener("click",cancelAction);
    accept.removeEventListener("click",acceptAction);
    dialog.removeEventListener("close",finish);
   };
   const finish=()=>{cleanup();resolve(dialog.returnValue==="confirm")};
   const cancelAction=()=>dialog.close("cancel");
   const acceptAction=()=>dialog.close("confirm");
   cancel.addEventListener("click",cancelAction);
   accept.addEventListener("click",acceptAction);
   dialog.addEventListener("close",finish,{once:true});
   try{dialog.showModal()}catch(error){cleanup();if(dialog.open){try{dialog.close("cancel")}catch(closeError){}}resolve(window.confirm(text))}
  }));
  confirmationQueue=request.catch(()=>false);
  return request;
 }
 return Object.freeze({setStatus,announce,confirmAction});
})();
