"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const {webcrypto}=require("node:crypto");
const {canonicalJson,digestProfiles,verifyProfiles}=require("../web/assets/js/profile-backup.js");

test("canonical JSON ignores object insertion order recursively",()=>{
 const left=[{z:1,nested:{b:true,a:"x"},a:2}];
 const right=[{a:2,nested:{a:"x",b:true},z:1}];
 assert.equal(canonicalJson(left),canonicalJson(right));
});

test("canonical JSON preserves array order and JSON value types",()=>{
 assert.notEqual(canonicalJson([1,2]),canonicalJson([2,1]));
 assert.notEqual(canonicalJson([{value:1}]),canonicalJson([{value:"1"}]));
});

test("SHA-256 verifies unchanged profiles and rejects changed profiles",async()=>{
 const profiles=[{id:"twitch:123:command:hello",enabled:false,settings:{b:2,a:1}}];
 const digest=await digestProfiles(profiles,webcrypto);
 const integrity={algorithm:"SHA-256",scope:"canonical-profiles-json",digest};
 assert.equal(await verifyProfiles(profiles,integrity,webcrypto),true);
 assert.equal(await verifyProfiles([{...profiles[0],enabled:true}],integrity,webcrypto),false);
});

test("verification rejects malformed or unsupported integrity metadata",async()=>{
 const profiles=[{id:"profile"}];
 for(const integrity of [null,{}, {algorithm:"MD5",scope:"canonical-profiles-json",digest:"0".repeat(64)},
  {algorithm:"SHA-256",scope:"unknown",digest:"0".repeat(64)},
  {algorithm:"SHA-256",scope:"canonical-profiles-json",digest:"bad"}]){
  assert.equal(await verifyProfiles(profiles,integrity,webcrypto),false);
 }
});
