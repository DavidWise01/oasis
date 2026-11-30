#!/usr/bin/env python3
"""AETHER-363-RS: offline exported publication/capture proof validation.
Matching exports do not prove independent network retrieval, historical time
or separate beneficial control. Authority remains HOLD.
"""
import base64,hashlib,json,re
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
"physical_qualification_percent":0,"live_retrieval_verified":False,
"independent_control_verified":False,"trusted_publication_time_verified":False,
"historical_finality_verified":False}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(canon(x)).hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def require(ok,code):
 if not ok:raise ValueError(code)
def h64(x):return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) is not None
def exact(d,keys,code):require(isinstance(d,dict) and set(d)==set(keys),code)
def verify(plan,plan_pin,publication,capture_a,capture_b,expected_history):
 exact(plan,{"schema","service_public_pem","service_key_sha256","publication_sha256",
 "publication_id","minimum_sequence","channels"},"PLAN_SCHEMA")
 require(plan["schema"]=="AETHER-363/export-plan-v1" and sha(plan)==plan_pin,"PLAN_PIN_CHANGED")
 require(h64(expected_history) and h64(plan["publication_sha256"]),"DIGEST_FORMAT")
 require(type(plan["minimum_sequence"]) is int and plan["minimum_sequence"]>=1,"SEQUENCE_POLICY")
 require(isinstance(plan["service_public_pem"],str) and
 digest(plan["service_public_pem"].encode())==plan["service_key_sha256"],"SERVICE_KEY_PIN_CHANGED")
 try:key=load_pem_public_key(plan["service_public_pem"].encode())
 except (TypeError,ValueError) as e:raise ValueError("BAD_SERVICE_KEY") from e
 require(isinstance(key,Ed25519PublicKey),"SERVICE_KEY_TYPE")
 require(isinstance(plan["publication_id"],str) and len(plan["publication_id"])>=4,"PUBLICATION_ID")
 channels=plan["channels"]
 require(isinstance(channels,list) and len(channels)==2 and len(set(channels))==2 and
 all(isinstance(x,str) and re.fullmatch("[a-z][a-z0-9-]{2,31}",x) for x in channels),"CHANNEL_POLICY")
 exact(publication,{"schema","publication_id","sequence","previous_sha256",
 "history_sha256","issued_utc_claim","signature_b64"},"PUBLICATION_SCHEMA")
 require(publication["schema"]=="AETHER-363/publication-v1" and
 publication["publication_id"]==plan["publication_id"],"PUBLICATION_ID_MISMATCH")
 require(type(publication["sequence"]) is int and
 publication["sequence"]>=plan["minimum_sequence"],"PUBLICATION_SEQUENCE")
 require(h64(publication["previous_sha256"]) and
 publication["history_sha256"]==expected_history,"ANCESTRY_OR_HISTORY_MISMATCH")
 require(isinstance(publication["issued_utc_claim"],str) and
 re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",publication["issued_utc_claim"])
 is not None,"PUBLICATION_TIME_FORMAT")
 try:
  sig=base64.b64decode(publication["signature_b64"],validate=True)
  require(len(sig)==64,"SIGNATURE_LENGTH")
  key.verify(sig,canon({k:v for k,v in publication.items() if k!="signature_b64"}))
 except (ValueError,TypeError,InvalidSignature) as e:raise ValueError("PUBLICATION_SIGNATURE_INVALID") from e
 require(sha(publication)==plan["publication_sha256"],"PUBLICATION_PIN_CHANGED")
 for channel,capture in zip(channels,(capture_a,capture_b)):
  exact(capture,{"schema","channel","publication_sha256","publication_bytes_b64",
  "retrieved_utc_claim","source_claim"},"CAPTURE_SCHEMA")
  require(capture["schema"]=="AETHER-363/capture-v1" and
  capture["channel"]==channel,"CAPTURE_CHANNEL")
  require(capture["publication_sha256"]==sha(publication),"CAPTURE_DIGEST_MISMATCH")
  try:raw=base64.b64decode(capture["publication_bytes_b64"],validate=True)
  except (ValueError,TypeError) as e:raise ValueError("CAPTURE_BASE64_INVALID") from e
  require(len(raw)<=32768 and raw==canon(publication),"CAPTURE_BYTES_MISMATCH")
  require(isinstance(capture["retrieved_utc_claim"],str) and
  re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",capture["retrieved_utc_claim"])
  is not None,"CAPTURE_TIME_FORMAT")
  require(isinstance(capture["source_claim"],str) and
  len(capture["source_claim"])>=4,"CAPTURE_SOURCE_CLAIM")
 require(capture_a["source_claim"]!=capture_b["source_claim"],"REUSED_SOURCE_CLAIM")
 return {**HOLD,"offline_signature_valid":True,"publication_pin_matches":True,
 "capture_bytes_match":True,"distinct_channel_claims":True,
 "publication_sequence":publication["sequence"],"publication_sha256":sha(publication),
 "classification":"OFFLINE_EXPORT_CONSISTENT_HOLD",
 "reasons":["EXPORTS_SUPPLIED_BY_CALLER","NO_AUTHENTICATED_LIVE_RETRIEVAL",
 "NO_TRUSTED_PUBLICATION_TIME","NO_PROVEN_INDEPENDENT_OPERATORS"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,OverflowError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD",
  "reason":type(e).__name__+":"+str(e)[:100]}
