/* Portable profile-backup integrity helpers shared by browser UI and Node tests. */
(function(root,factory){
 const api=factory();
 if(typeof module==="object"&&module.exports)module.exports=api;
 if(root)root.StreamerbotProfileBackup=api;
})(typeof globalThis!=="undefined"?globalThis:this,function(){
 "use strict";
 function canonicalJson(value){
  if(value===null||typeof value==="string"||typeof value==="boolean")return JSON.stringify(value);
  if(typeof value==="number")return Number.isFinite(value)?JSON.stringify(value):"null";
  if(Array.isArray(value))return "["+value.map(item=>item===undefined||typeof item==="function"?"null":canonicalJson(item)).join(",")+"]";
  if(value&&typeof value==="object"){
   return "{"+Object.keys(value).filter(key=>value[key]!==undefined&&typeof value[key]!=="function")
    .sort().map(key=>JSON.stringify(key)+":"+canonicalJson(value[key])).join(",")+"}";
  }
  throw new TypeError("Profile backup contains a value that cannot be represented as JSON.");
 }
 async function digestProfiles(profiles,cryptoProvider,TextEncoderClass){
  const cryptoApi=cryptoProvider||(typeof globalThis!=="undefined"?globalThis.crypto:null);
  const Encoder=TextEncoderClass||(typeof TextEncoder!=="undefined"?TextEncoder:null);
  if(!cryptoApi||!cryptoApi.subtle||!Encoder)throw new Error("SHA-256 is unavailable in this environment.");
  const bytes=new Encoder().encode(canonicalJson(profiles));
  const digest=await cryptoApi.subtle.digest("SHA-256",bytes);
  return Array.from(new Uint8Array(digest),byte=>byte.toString(16).padStart(2,"0")).join("");
 }
 async function verifyProfiles(profiles,integrity,cryptoProvider,TextEncoderClass){
  if(!integrity||integrity.algorithm!=="SHA-256"||integrity.scope!=="canonical-profiles-json"
      ||typeof integrity.digest!=="string"||!/^[a-f0-9]{64}$/.test(integrity.digest))return false;
  return (await digestProfiles(profiles,cryptoProvider,TextEncoderClass))===integrity.digest;
 }
 return Object.freeze({canonicalJson,digestProfiles,verifyProfiles});
});
