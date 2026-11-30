#!/usr/bin/env python3
"""AETHER-371-RS — capture bytes bound to signed checkpoint. Fail-closed HOLD."""
import base64,hashlib,json,re,sys
from pathlib import Path
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"370"))
from acquisition import validate_capture,canonical,digest

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
"physical_qualification_percent":0,"independent_custody_verified":False,
"trusted_timestamp_verified":False,"historical_finality_verified":False,
"remote_source_identity_authenticated":False}
def require(ok,reason):
 if not ok:raise ValueError(reason)
def exact(record,keys,why):
 require(isinstance(record,dict) and set(record)==set(keys),why)
def h64(v):return isinstance(v,str) and re.fullmatch("[a-f0-9]{64}",v) is not None

def verify(acquisition_plan,acquisition_pin,capture,trust_plan,trust_pin,expected_history):
 """Validate exact captured JSON bytes and Ed25519 signature against caller-pinned key."""
 acq=validate_capture(acquisition_plan,acquisition_pin,capture)
 require(acq["capture_status"]=="PRESENT","CAPTURE_NOT_PRESENT")
 require(capture["transport_tls_policy"]=="SYSTEM_CA_HTTPS","UNATTESTED_TRANSPORT")
 exact(trust_plan,{"schema","service_key_pem","service_key_sha256",
       "checkpoint_sha256","log_id","minimum_sequence"},"TRUST_PLAN_SCHEMA")
 require(trust_plan["schema"]=="AETHER-371/trust-plan-v1" and
  h64(trust_pin) and digest(canonical(trust_plan))==trust_pin,"TRUST_PLAN_PIN_CHANGED")
 pem=trust_plan["service_key_pem"]
 require(isinstance(pem,str) and digest(pem.encode())==trust_plan["service_key_sha256"],"SERVICE_KEY_PIN_CHANGED")
 try:key=load_pem_public_key(pem.encode())
 except (ValueError,TypeError) as e:raise ValueError("SERVICE_KEY_PARSE") from e
 require(isinstance(key,Ed25519PublicKey),"SERVICE_KEY_TYPE")
 require(type(trust_plan["minimum_sequence"]) is int and trust_plan["minimum_sequence"]>=1,"SEQUENCE_POLICY")
 require(h64(trust_plan["checkpoint_sha256"]) and h64(expected_history),"HISTORY_OR_CHECKPOINT_HASH")
 try:
  body=base64.b64decode(capture["body_b64"],validate=True)
  checkpoint=json.loads(body)
 except (ValueError,TypeError,UnicodeError) as e:raise ValueError("CAPTURE_JSON_INVALID") from e
 require(canonical(checkpoint)==body,"NONCANONICAL_CAPTURE")
 exact(checkpoint,{"schema","log_id","sequence","history_sha256","issued_utc_claim","signature_b64"},"CHECKPOINT_SCHEMA")
 require(checkpoint["schema"]=="AETHER-371/signed-checkpoint-v1" and
  checkpoint["log_id"]==trust_plan["log_id"],"LOG_ID_MISMATCH")
 require(type(checkpoint["sequence"]) is int and checkpoint["sequence"]>=trust_plan["minimum_sequence"],"SEQUENCE_ROLLBACK")
 require(checkpoint["history_sha256"]==expected_history,"HISTORY_MISMATCH")
 require(isinstance(checkpoint["issued_utc_claim"],str) and
  re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",checkpoint["issued_utc_claim"]) is not None,"ISSUED_TIME_FORMAT")
 require(digest(body)==trust_plan["checkpoint_sha256"],"CHECKPOINT_PIN_CHANGED")
 try:
  sig=base64.b64decode(checkpoint["signature_b64"],validate=True)
  require(len(sig)==64,"SIGNATURE_LENGTH")
  key.verify(sig,canonical({k:v for k,v in checkpoint.items() if k!="signature_b64"}))
 except (ValueError,TypeError,InvalidSignature) as e:raise ValueError("SIGNATURE_INVALID") from e
 return {**HOLD,"captured_body_sha256":digest(body),
  "signature_valid_against_caller_pinned_key":True,
  "checkpoint_pin_matches":True,"transport_capture_consistent":True,
  "classification":"SIGNED_CAPTURE_CONSISTENT_HOLD",
  "reasons":["TRUST_ROOT_CALLER_SUPPLIED","NO_INDEPENDENT_KEY_PROVENANCE",
   "NO_TRUSTED_TIMESTAMP","NO_INDEPENDENT_HISTORICAL_CUSTODY"]}

def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,ImportError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
