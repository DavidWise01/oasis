#!/usr/bin/env python3
"""AETHER-364-RS: bounded prefix-disclosure Merkle transparency simulation.
Not a live transparency log, trusted timestamp or independent publication.
"""
import hashlib,json,re

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_publication_verified":False,
 "historical_timestamp_verified":False,"historical_finality_verified":False}
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(canonical(x)).hexdigest()
def h64(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def req(condition,code):
 if not condition:raise ValueError(code)
def node(leaves):
 """RFC6962-style leaf/node domain separation, full disclosed leaf list."""
 req(isinstance(leaves,list) and 1<=len(leaves)<=64,"LEAF_COUNT_BOUND")
 req(all(h64(x) for x in leaves),"INVALID_LEAF_DIGEST")
 def digest(start,end):
  n=end-start
  if n==1:return hashlib.sha256(b"\x00"+bytes.fromhex(leaves[start])).digest()
  k=1<<((n-1).bit_length()-1)
  return hashlib.sha256(b"\x01"+digest(start,start+k)+digest(start+k,end)).digest()
 return digest(0,len(leaves)).hex()
def verify(plan,pin,old_leaves,new_leaves,observers,expected_history):
 req(isinstance(plan,dict) and set(plan)=={"schema","old_size","old_root",
     "new_root","history_sha256","observers"},"PLAN_SCHEMA")
 req(plan["schema"]=="AETHER-364/prefix-v1" and sha(plan)==pin,"PLAN_PIN_CHANGED")
 old_n=plan["old_size"]
 req(type(old_n) is int and old_n>=1 and old_n<=64,"OLD_SIZE_BOUND")
 req(h64(expected_history) and plan["history_sha256"]==expected_history,"HISTORY_COMMITMENT")
 req(isinstance(old_leaves,list) and isinstance(new_leaves,list)
   and 1<=len(old_leaves)<=64 and old_n==len(old_leaves)
   and len(new_leaves)>=old_n and len(new_leaves)<=64,"PREFIX_SIZE_BOUND")
 req(new_leaves[:old_n]==old_leaves,"APPEND_ONLY_PREFIX_CHANGED")
 old_root=node(old_leaves);new_root=node(new_leaves)
 req(plan["old_root"]==old_root,"FROZEN_OLD_ROOT_MISMATCH")
 req(plan["new_root"]==new_root,"NEW_ROOT_MISMATCH")
 req(expected_history in new_leaves,"HISTORY_NOT_INCLUDED")
 names=plan["observers"]
 req(isinstance(names,list) and len(names)==3 and
     all(isinstance(x,str) and re.fullmatch(r"[a-z][a-z0-9-]{2,31}",x) for x in names)
     and len(set(names))==3,"OBSERVER_ROSTER")
 req(isinstance(observers,list) and len(observers)==3,"THREE_OBSERVATIONS_REQUIRED")
 seen=set()
 for record in observers:
  req(isinstance(record,dict) and set(record)=={"observer","old_root","new_root",
      "old_size","new_size","retrieved_utc_claim"},"OBSERVATION_SCHEMA")
  who=record["observer"]
  req(who in names and who not in seen,"DUPLICATE_OR_UNKNOWN_OBSERVER");seen.add(who)
  req(record["old_root"]==old_root and record["new_root"]==new_root,"CROSS_OBSERVER_FORK")
  req(type(record["old_size"]) is int and record["old_size"]==old_n
      and type(record["new_size"]) is int and record["new_size"]==len(new_leaves),
      "OBSERVER_SIZE_MISMATCH")
  req(isinstance(record["retrieved_utc_claim"],str) and
      re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
       record["retrieved_utc_claim"]) is not None,"OBSERVATION_TIME_FORMAT")
 return {**HOLD,"synthetic_prefix_valid":True,
   "synthetic_cross_observer_agreement":True,"old_root":old_root,
   "new_root":new_root,"leaf_count":len(new_leaves),
   "classification":"OFFLINE_PREFIX_CONSISTENT_HOLD",
   "reasons":["CALLER_SUPPLIED_PREFIX_AND_ROSTER","NO_LIVE_INDEPENDENT_RETRIEVAL",
    "NO_AUTHENTICATED_PUBLICATION_HISTORY","NO_TRUSTED_TIME"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,OverflowError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD",
          "reason":type(e).__name__+":"+str(e)[:120]}
