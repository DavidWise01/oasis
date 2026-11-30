#!/usr/bin/env python3
"""AETHER-367: RFC6962 compact consistency proofs, offline only; HOLD."""
import hashlib,json,re
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
"physical_qualification_percent":0,"independent_custody_verified":False,
"trusted_timestamp_verified":False,"historical_finality_verified":False}
def need(ok,why):
 if not ok:raise ValueError(why)
def h64(x):return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) is not None
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(canon(x)).hexdigest()
def leaf(x):
 need(h64(x),"INVALID_LEAF")
 return hashlib.sha256(b'\x00'+bytes.fromhex(x)).digest()
def merge(a,b):return hashlib.sha256(b'\x01'+a+b).digest()
def split(n):return 1<<((n-1).bit_length()-1)
def root(xs):
 need(isinstance(xs,list) and 1<=len(xs)<=64,"LEAF_BOUND")
 if len(xs)==1:return leaf(xs[0])
 k=split(len(xs));return merge(root(xs[:k]),root(xs[k:]))
def consistency_proof(xs,m):
 need(isinstance(xs,list) and 1<=len(xs)<=64,"LEAF_BOUND")
 need(type(m) is int and 1<=m<=len(xs),"OLD_SIZE_BOUND")
 root(xs)
 if m==len(xs):return []
 def sub(items,m,complete):
  n=len(items)
  if m==n:return [] if complete else [root(items).hex()]
  k=split(n)
  if m<=k:return sub(items[:k],m,complete)+[root(items[k:]).hex()]
  return sub(items[k:],m-k,False)+[root(items[:k]).hex()]
 return sub(xs,m,True)
def verify_consistency(m,n,old_root,new_root,proof):
 need(type(m) is int and type(n) is int and 1<=m<=n<=64,"TREE_SIZE_BOUND")
 need(h64(old_root) and h64(new_root),"ROOT_FORMAT")
 need(isinstance(proof,list) and len(proof)<=12 and all(h64(p) for p in proof),"PROOF_FORMAT")
 if m==n:
  need(not proof and old_root==new_root,"EQUAL_SIZE_CONFLICT")
  return True
 need(len(proof)>0,"PROOF_MISSING")
 fn,sn=m-1,n-1
 while fn&1:fn>>=1;sn>>=1
 if fn==0:fr=sr=bytes.fromhex(old_root);pos=0
 else:fr=sr=bytes.fromhex(proof[0]);pos=1
 while pos<len(proof):
  need(sn!=0,"EXTRA_PROOF_NODE")
  p=bytes.fromhex(proof[pos])
  if (fn&1) or fn==sn:
   fr=merge(p,fr);sr=merge(p,sr)
   while fn!=0 and (fn&1)==0:fn>>=1;sn>>=1
  else:sr=merge(sr,p)
  fn>>=1;sn>>=1;pos+=1
 need(sn==0,"TRUNCATED_PROOF")
 need(fr.hex()==old_root and sr.hex()==new_root,"CONSISTENCY_MISMATCH")
 return True
def verify_bound(plan,pin,old,new,external_pin,proof,observers):
 need(isinstance(plan,dict) and set(plan)=={"schema","old_checkpoint_sha256",
  "new_checkpoint_sha256","observer_ids"},"PLAN_SCHEMA")
 need(plan["schema"]=="AETHER-367/consistency-v1" and sha(plan)==pin,"PLAN_PIN_CHANGED")
 for c in (old,new):
  need(isinstance(c,dict) and set(c)=={"size","root","log_id"},"CHECKPOINT_SCHEMA")
  need(isinstance(c["log_id"],str) and len(c["log_id"])>=4,"LOG_ID_INVALID")
 need(old["log_id"]==new["log_id"],"LOG_ID_CHANGED")
 need(h64(external_pin) and external_pin==plan["old_checkpoint_sha256"]
  and sha(old)==external_pin,"EXTERNAL_PIN_CHANGED")
 need(h64(plan["new_checkpoint_sha256"]) and sha(new)==plan["new_checkpoint_sha256"],"NEW_CHECKPOINT_CHANGED")
 verify_consistency(old["size"],new["size"],old["root"],new["root"],proof)
 ids=plan["observer_ids"]
 need(isinstance(ids,list) and len(ids)==3 and len(set(ids))==3 and all(
  isinstance(i,str) and re.fullmatch("[a-z][a-z0-9-]{2,31}",i) for i in ids),"OBSERVER_ROSTER")
 need(isinstance(observers,list) and len(observers)==3,"OBSERVER_COUNT")
 seen=set()
 for r in observers:
  need(isinstance(r,dict) and set(r)=={"observer_id","old_checkpoint_sha256",
   "new_checkpoint_sha256"},"OBSERVER_SCHEMA")
  who=r["observer_id"];need(who in ids and who not in seen,"OBSERVER_ID_CONFLICT");seen.add(who)
  need(r["old_checkpoint_sha256"]==external_pin and
   r["new_checkpoint_sha256"]==sha(new),"OBSERVER_FORK")
 return {**HOLD,"compact_consistency_valid":True,"synthetic_observers_agree":True,
  "classification":"OFFLINE_CONSISTENCY_HOLD",
  "reasons":["CALLER_SUPPLIED_EXTERNAL_PIN","UNAUTHENTICATED_OBSERVER_CLAIMS",
             "NO_LIVE_PUBLICATION_OR_TRUSTED_TIME"]}
def assess(*args):
 try:return verify_bound(*args)
 except (ValueError,TypeError,KeyError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
