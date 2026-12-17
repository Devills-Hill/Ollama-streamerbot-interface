/* Shared dashboard interaction helpers. */
window.LocalCastUI = (() => {
 function setStatus(id,message,tone="neutral"){
  const node=document.getElementById(id);if(!node)return;
  node.textContent=message;node.className="status"+(tone&&tone!=="neutral"?" "+tone:"");
  node.setAttribute("role","status");node.setAttribute("aria-live","polite");node.setAttribute("aria-atomic","true");
 }
 function announce(nodeOrId,message){
  const node=typeof nodeOrId==="string"?document.getElementById(nodeOrId):nodeOrId;if(!node)return;
  node.textContent=message;node.setAttribute("role","status");node.setAttribute("aria-live","polite");node.setAttribute("aria-atomic","true");
 }
 function confirmAction(message,options={}){
  const dialog=document.getElementById("action-confirmation-dialog");
  if(!dialog||typeof dialog.showModal!=="function")return Promise.resolve(window.confirm(message));
  const title=dialog.querySelector("#action-confirmation-title");
  const description=dialog.querySelector("#action-confirmation-message");
  const cancel=dialog.querySelector("[data-confirm-cancel]");
  const accept=dialog.querySelector("[data-confirm-accept]");
  title.textContent=options.title||"Confirm action";
  description.textContent=String(message||"Are you sure you want to continue?");
  cancel.textContent=options.cancelText||"Cancel";
  accept.textContent=options.confirmText||"Continue";
  accept.classList.toggle("danger",options.danger===true);
  return new Promise(resolve=>{
   let settled=false;
   const finish=()=>{if(settled)return;settled=true;resolve(dialog.returnValue==="confirm")};
   const cancelAction=()=>dialog.close("cancel");
   const acceptAction=()=>dialog.close("confirm");
   cancel.addEventListener("click",cancelAction,{once:true});
   accept.addEventListener("click",acceptAction,{once:true});
   dialog.addEventListener("close",finish,{once:true});
   dialog.showModal();
  });
 }
 return Object.freeze({setStatus,announce,confirmAction});
})();
