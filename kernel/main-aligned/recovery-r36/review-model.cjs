// OASIS R36: synthetic review classification; never grants authority.
const statuses = ["verified","quarantined","nonAligned"];
const fields = ["sourceBound","parentBound","witnessChecked","authorizationPresent","historyComplete"];
function review(status, flags) {
  return status === "verified" && flags.length === 5 && flags.every(x => x === true) ? "eligibleForReview" : "hold";
}
let cases=0, eligible=0, hold=0;
for (const status of statuses) for(let mask=0;mask<32;mask++) {
  const flags=fields.map((_,i)=>Boolean(mask & (1<<i)));
  const result=review(status,flags);
  if ((result==="eligibleForReview") !== (status==="verified" && mask===31)) throw Error("mismatch");
  cases++; if(result==="eligibleForReview") eligible++; else hold++;
}
console.log(JSON.stringify({cases,eligible,hold,authority:"HOLD"}));
