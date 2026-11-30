#!/usr/bin/env python3
"""AETHER-374-RS: bounded chronological custody evidence qualification.
Caller-controlled claims and pins are NOT independently authenticated. HOLD.
"""
import hashlib,json,re
from datetime import datetime,timezone
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(canon(x)).hexdigest()
def req(ok,why):
 if not ok:raise ValueError(why)
def exact(obj,keys,why):req(isinstance(obj,dict) and set(obj)==set(keys),why)
def h64(v):return isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) is not None
def instant(value):
 req(isinstance(value,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",value) is not None,"TIME_FORMAT")
 try:return datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
 except ValueError as e:raise ValueError("IMPOSSIBLE_TIME") from e
def qualify(plan,pin,checkpoint,records,challenge):
 exact(plan,{"schema","checkpoint_sha256","log_key_sha256","source_ids",
   "earliest_acceptable_utc_claim","challenge_sha256"},"PLAN_SCHEMA")
 req(plan["schema"]=="AETHER-374/chronology-v1" and h64(pin) and sha(plan)==pin,"PLAN_PIN_CHANGED")
 req(h64(plan["checkpoint_sha256"]) and h64(plan["log_key_sha256"]) and
     h64(plan["challenge_sha256"]),"PLAN_DIGEST")
 floor=instant(plan["earliest_acceptable_utc_claim"])
 names=plan["source_ids"]
 req(isinstance(names,list) and len(names)==3 and len(set(names))==3 and
     all(isinstance(s,str) and re.fullmatch(r"[a-z][a-z0-9-]{2,31}",s) for s in names),"SOURCE_ROSTER")
 exact(checkpoint,{"schema","checkpoint_sha256","log_key_sha256","canonical_body_sha256",
    "published_utc_claim"},"CHECKPOINT_SCHEMA")
 req(checkpoint["schema"]=="AETHER-374/checkpoint-v1","CHECKPOINT_VERSION")
 req(checkpoint["checkpoint_sha256"]==plan["checkpoint_sha256"] and
     checkpoint["log_key_sha256"]==plan["log_key_sha256"] and
     h64(checkpoint["canonical_body_sha256"]),"CHECKPOINT_BINDING")
 published=instant(checkpoint["published_utc_claim"])
 exact(challenge,{"schema","event_id","event_utc_claim","checkpoint_sha256"},"CHALLENGE_SCHEMA")
 req(challenge["schema"]=="AETHER-374/challenge-v1" and
    h64(plan["challenge_sha256"]) and sha(challenge)==plan["challenge_sha256"],"CHALLENGE_PIN_CHANGED")
 req(isinstance(challenge["event_id"],str) and len(challenge["event_id"])>=4 and
    challenge["checkpoint_sha256"]==plan["checkpoint_sha256"],"CHALLENGE_BINDING")
 event=instant(challenge["event_utc_claim"])
 req(floor<=published<event,"CHECKPOINT_NOT_PRE_EVENT")
 req(isinstance(records,list) and len(records)==3,"THREE_CUSTODY_RECORDS")
 seen=set();dates=[]
 for r in records:
  exact(r,{"source_id","checkpoint_sha256","log_key_sha256","body_sha256",
    "observed_utc_claim","custodian_claim","receipt_sha256"},"RECORD_SCHEMA")
  name=r["source_id"]
  req(name in names and name not in seen,"SOURCE_DUPLICATE_OR_UNKNOWN");seen.add(name)
  req(r["checkpoint_sha256"]==plan["checkpoint_sha256"] and
    r["log_key_sha256"]==plan["log_key_sha256"] and
    r["body_sha256"]==checkpoint["canonical_body_sha256"],"CUSTODY_FORK")
  req(h64(r["receipt_sha256"]),"RECEIPT_DIGEST")
  req(isinstance(r["custodian_claim"],str) and len(r["custodian_claim"])>=4,"CUSTODIAN_CLAIM")
  t=instant(r["observed_utc_claim"])
  req(published<=t<event,"OBSERVATION_NOT_PRE_EVENT")
  dates.append(t)
 return {**HOLD,"synthetic_chronology_consistent":True,
    "synthetic_cross_source_agreement":True,
    "claimed_pre_event_receipts":len(dates),
    "classification":"CLAIMED_PRE_EVENT_CONSISTENT_HOLD",
    "reasons":["CLOCK_FIELDS_CALLER_SUPPLIED","RECEIPT_HASHES_NOT_EXTERNALLY_RETRIEVED",
     "CUSTODIAN_IDENTITIES_NOT_AUTHENTICATED","NO_TRUSTED_TIMESTAMP"]}
def assess(*args):
 try:return qualify(*args)
 except (ValueError,TypeError,KeyError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
