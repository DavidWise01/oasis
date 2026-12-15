'use strict';
// Synthetic Ed25519 qualification. No real authority, payments or custody.
const {generateKeyPairSync, sign, verify, createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const pin = Object.freeze({id:'fixture-38',source:'822153ca94170a82e34b99905bd94b10bd2065c6f80ac8420b47a3c121353e2c',parent:'0c009f7d9ebf89da91d5d05fb834ef80e849c688',epoch:38,history:Object.freeze(['r36','r37'])});
const keys = ['witness','review','untrusted'].map(()=>generateKeyPairSync('ed25519'));
const hex = /^[0-9a-f]{128}$/;
function message(c, role) {
  return Buffer.from(JSON.stringify(['OASIS/R38',role,c.id,c.status,c.source,c.parent,c.epoch,c.history]),'utf8');
}
function review(c, witnessKey, reviewKey) {
  const hold = 'HOLD';
  const fields = ['id','status','source','parent','epoch','history','witness','authorization'];
  if (!c || typeof c !== 'object' || Array.isArray(c) || Object.keys(c).length !== fields.length || !fields.every(k=>Object.hasOwn(c,k))) return hold;
  if (c.status !== 'verified' || c.id !== pin.id || c.source !== pin.source || c.parent !== pin.parent || c.epoch !== pin.epoch) return hold;
  if (!Array.isArray(c.history) || c.history.length !== pin.history.length || !pin.history.every((v,i)=>c.history[i]===v)) return hold;
  if (typeof c.witness !== 'string' || typeof c.authorization !== 'string' || !hex.test(c.witness) || !hex.test(c.authorization)) return hold;
  if (witnessKey.export({type:'spki',format:'der'}).equals(reviewKey.export({type:'spki',format:'der'}))) return hold;
  if (!verify(null,message(c,'witness'),witnessKey,Buffer.from(c.witness,'hex'))) return hold;
  if (!verify(null,message(c,'review-only'),reviewKey,Buffer.from(c.authorization,'hex'))) return hold;
  return 'ELIGIBLE_FOR_REVIEW';
}
const good = {...pin,status:'verified',history:[...pin.history]};
good.witness=sign(null,message(good,'witness'),keys[0].privateKey).toString('hex');
good.authorization=sign(null,message(good,'review-only'),keys[1].privateKey).toString('hex');
let cases=0,eligible=0,held=0;
function check(c, expected, wk=keys[0].publicKey, ak=keys[1].publicKey) {
  const actual=review(c,wk,ak); assert.equal(actual,expected); cases++;
  if(actual==='ELIGIBLE_FOR_REVIEW')eligible++;else held++;
}
for(const status of ['verified','quarantined','nonAligned']) for(let m=0;m<32;m++) {
  check({...good,status,source:m&1?good.source:'wrong',parent:m&2?good.parent:'wrong',witness:m&4?good.witness:'',authorization:m&8?good.authorization:'',history:m&16?good.history:[]}, status==='verified'&&m===31?'ELIGIBLE_FOR_REVIEW':'HOLD');
}
const matrix=cases;
for(const c of [null,{},[],{...good,id:'other'},{...good,epoch:37},{...good,epoch:'38'},{...good,history:[...good.history].reverse()},{...good,history:[...good.history,'extra']},{...good,witness:'z'.repeat(128)},{...good,authorization:null},{...good,witness:good.authorization},{...good,authorization:good.witness},{...good,extra:true}]) check(c,'HOLD');
check(good,'HOLD',keys[2].publicKey,keys[1].publicKey);
check(good,'HOLD',keys[0].publicKey,keys[2].publicKey);
check(good,'HOLD',keys[0].publicKey,keys[0].publicKey);
const missing={...good};delete missing.witness;check(missing,'HOLD');
console.log(JSON.stringify({matrix,additional:cases-matrix,cases,eligible,held,mismatches:0,authority:'HOLD',algorithm:'Ed25519',keyScope:'ephemeral synthetic keys'},null,2));
