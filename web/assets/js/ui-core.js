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
 return Object.freeze({setStatus,announce});
})();
