#!/usr/bin/env python3
"""AETHER-369: provenance evidence classification; no live claims, always HOLD."""
import hashlib,json,re
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}
STATES={"PRESENT","MISSING","REMOTE_UNAVAILABLE","INVALID"}
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(value):return hashlib.sha256(canonical(value)).hexdigest()
def hash64(value):return isinstance(value,str) and re.fullmatch("[0-9a-f]{64}",value) is not None
def require(condition,code):
 if not condition:raise ValueError(code)
def exact(record,keys,code):require(isinstance(record,dict) and set(record)==set(keys),code)
def classify(manifest,anchor_pin,records):
 """Only caller-supplied artifacts are examined. No network, trusted timestamps, or PKI."""
 exact(manifest,{"schema","checkpoint_sha256","log_key_sha256","anchor_id",
  "sources","cutoff_utc_claim"},"MANIFEST_SCHEMA")
 require(manifest["schema"]=="AETHER-369/provenance-v1","MANIFEST_VERSION")
 require(hash64(anchor_pin) and sha(manifest)==anchor_pin,"ANCHOR_PIN_CHANGED")
 require(hash64(manifest["checkpoint_sha256"]) and hash64(manifest["log_key_sha256"]),"MANIFEST_DIGEST")
 require(isinstance(manifest["anchor_id"],str) and len(manifest["anchor_id"])>=4,"ANCHOR_ID")
 require(isinstance(manifest["cutoff_utc_claim"],str) and re.fullmatch(
  r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",manifest["cutoff_utc_claim"]) is not None,"CUTOFF_FORMAT")
 sources=manifest["sources"]
 require(isinstance(sources,list) and len(sources)==3 and len(set(sources))==3 and
  all(isinstance(s,str) and re.fullmatch("[a-z][a-z0-9-]{2,31}",s) for s in sources),"SOURCE_ROSTER")
 require(isinstance(records,list) and len(records)<=3,"RECORD_BOUND")
 seen=set();out=[];valid=0
 for r in records:
  exact(r,{"source_id","status","checkpoint_sha256","log_key_sha256",
    "retrieved_utc_claim","receipt_sha256","operator_claim"},"RECORD_SCHEMA")
  source=r["source_id"]
  require(source in sources and source not in seen,"SOURCE_REUSED_OR_UNKNOWN");seen.add(source)
  status=r["status"];require(status in STATES,"STATUS_UNKNOWN")
  if status=="PRESENT":
   require(r["checkpoint_sha256"]==manifest["checkpoint_sha256"] and
      r["log_key_sha256"]==manifest["log_key_sha256"],"PRESENT_DIGEST_CONFLICT")
   require(hash64(r["receipt_sha256"]),"RECEIPT_DIGEST")
   require(isinstance(r["operator_claim"],str) and len(r["operator_claim"])>=4,"OPERATOR_CLAIM")
   require(isinstance(r["retrieved_utc_claim"],str) and re.fullmatch(
    r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",r["retrieved_utc_claim"]) is not None,"RETRIEVAL_FORMAT")
   valid+=1
  else:
   require(all(r[k] is None for k in ("checkpoint_sha256","log_key_sha256",
    "retrieved_utc_claim","receipt_sha256","operator_claim")),"NONPRESENT_PAYLOAD")
  out.append({"source_id":source,"status":status})
 for s in sources:
  if s not in seen:out.append({"source_id":s,"status":"MISSING"})
 out.sort(key=lambda x:sources.index(x["source_id"]))
 statuses={x["status"] for x in out}
 if "INVALID" in statuses:classification="EVIDENCE_INVALID_HOLD"
 elif "REMOTE_UNAVAILABLE" in statuses:classification="REMOTE_UNAVAILABLE_HOLD"
 elif "MISSING" in statuses:classification="EVIDENCE_MISSING_HOLD"
 elif valid==3:classification="SELF_REPORTED_MATCH_HOLD"
 else:classification="EVIDENCE_INCOMPLETE_HOLD"
 return {**HOLD,"classification":classification,"source_statuses":out,
  "matching_export_claims":valid,"export_consistency_only":valid==3,
  "reasons":["INPUTS_CALLER_SUPPLIED","SOURCE_LABELS_NOT_OPERATOR_AUTHENTICATION",
   "RETRIEVAL_TIME_IS_A_CLAIM","NO_LIVE_EXTERNAL_RETRIEVAL"]}
def assess(*args):
 try:return classify(*args)
 except (TypeError,ValueError,KeyError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
