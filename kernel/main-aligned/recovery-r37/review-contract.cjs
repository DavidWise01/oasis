// R37: deterministic synthetic registry contract, not authentication.
"use strict";
const statusList=["verified","quarantined","nonAligned"];
const context=Object.freeze({...{"candidate":"fixture-candidate-37","source":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","parent":"fixture-parent-36","epoch":37,"history":["fixture-event-34","fixture-event-35","fixture-event-36"]},history:Object.freeze(["fixture-event-34","fixture-event-35","fixture-event-36"])});
const witness=Object.freeze({"id":"fixture-witness-37","candidate":"fixture-candidate-37","source":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","parent":"fixture-parent-36","epoch":37});
const authorization=Object.freeze({"id":"fixture-review-37","candidate":"fixture-candidate-37","source":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","parent":"fixture-parent-36","epoch":37,"scope":"review-only"});
function exactKeys(obj,keys){return obj!==null&&typeof obj==="object"&&!Array.isArray(obj)&&Object.keys(obj).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(obj,k));}
function bindingMatches(record){return record.candidate===context.candidate&&record.source===context.source&&record.parent===context.parent&&record.epoch===context.epoch;}
function review(candidate){
 const deny=(reason)=>({classification:"HOLD",authority:"HOLD",reason});
 if(!exactKeys(candidate,["id","status","source","parent","witnessId","authorizationId","history"]))return deny("schema");
 if(candidate.status!=="verified")return deny("status");
 if(candidate.id!==context.candidate)return deny("subject");
 if(candidate.source!==context.source)return deny("source");
 if(candidate.parent!==context.parent)return deny("parent");
 if(candidate.witnessId!==witness.id||!bindingMatches(witness))return deny("witness");
 if(candidate.authorizationId!==authorization.id||!bindingMatches(authorization)||authorization.scope!=="review-only")return deny("authorization");
 if(!Array.isArray(candidate.history)||candidate.history.length!==context.history.length||!context.history.every((id,i)=>candidate.history[i]===id))return deny("history");
 return {classification:"ELIGIBLE_FOR_REVIEW",authority:"HOLD",reason:"matched synthetic registry"};
}
function run(){
 const valid={id:context.candidate,status:"verified",source:context.source,parent:context.parent,witnessId:witness.id,authorizationId:authorization.id,history:[...context.history]};
 let cases=0,eligible=0,hold=0,mismatches=0;
 const reasons={};
 function check(c,expected){const r=review(c);cases++;if(r.classification==="ELIGIBLE_FOR_REVIEW")eligible++;else hold++;reasons[r.reason]=(reasons[r.reason]||0)+1;if(r.classification!==expected||r.authority!=="HOLD")mismatches++;}
 for(const status of statusList)for(let mask=0;mask<32;mask++){check({...valid,status,source:mask&1?valid.source:"wrong",parent:mask&2?valid.parent:"wrong",witnessId:mask&4?valid.witnessId:"missing",authorizationId:mask&8?valid.authorizationId:"missing",history:mask&16?valid.history:[]},status==="verified"&&mask===31?"ELIGIBLE_FOR_REVIEW":"HOLD");}
 const matrix={cases,eligible,hold,mismatches};
 const extra=[null,[],{}, {...valid,id:"other"},{...valid,status:true},{...valid,status:"VERIFIED"},{...valid,source:null},{...valid,parent:37},{...valid,witnessId:null},{...valid,authorizationId:"payment-authority"},{...valid,history:null},{...valid,history:[...valid.history].reverse()},{...valid,history:[valid.history[0],valid.history[0],valid.history[2]]},{...valid,history:[...valid.history,"extra"]},{...valid,history:valid.history.slice(1)},{...valid,history:valid.history.join(",")},{...valid,sourceBound:true},{...valid,authorizationId:{id:authorization.id}},{...valid,witnessId:{id:witness.id}}];
 for(const x of extra)check(x,"HOLD");
 const missing={...valid};delete missing.witnessId;check(missing,"HOLD");
 if(mismatches)throw Error("classification mismatch");
 return {matrix,additionalCases:cases-matrix.cases,cases,eligible,hold,mismatches,authority:"HOLD",reasons};
}
console.log(JSON.stringify(run(),null,2));
