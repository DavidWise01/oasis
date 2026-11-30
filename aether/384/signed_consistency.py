#!/usr/bin/env python3
"""AETHER-384-RS: compose signed checkpoints with RFC6962 consistency.
Offline caller-supplied proof; NEVER claims independently published history.
"""
import base64,hashlib,json,re,sys
from pathlib import Path
from datetime import datetime,timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"367"))
import consistency as c367
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False,
 "operator_identity_authenticated":False,"external_root_authenticated":False}
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def need(cond,reason):
 if not cond:raise ValueError(reason)
def exact(v,keys,reason):need(isinstance(v,dict) and set(v)==set(keys),reason)
def hex64(v):return isinstance(v,str) and re.fullmatch("[a-f0-9]{64}",v) is not None
def utc(v):
 need(isinstance(v,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",v) is not None,"TIME_FORMAT")
 try:return datetime.strptime(v,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
 except ValueError as e:raise ValueError("TIME_INVALID") from e
def verify_signature(checkpoint,key):
 try:
  encoded=checkpoint["signature_b64"]
  need(isinstance(encoded,str) and len(encoded)<=88,"SIGNATURE_FORMAT")
  sig=base64.b64decode(encoded,validate=True)
  need(len(sig)==64 and base64.b64encode(sig).decode()==encoded,"SIGNATURE_FORMAT")
  key.verify(sig,canonical({k:v for k,v in checkpoint.items() if k!="signature_b64"}))
 except (ValueError,TypeError,InvalidSignature,KeyError) as e:raise ValueError("SIGNATURE_INVALID") from e
def verify(trust,independently_fixed_trust_sha,old,new,proof,challenge_utc_claim):
 exact(trust,{"schema","log_id","public_key_pem","key_sha256",
               "old_checkpoint_sha256","maximum_size"},"TRUST_SCHEMA")
 need(trust["schema"]=="AETHER-384/consistency-trust-v1" and hex64(independently_fixed_trust_sha)
      and sha(canonical(trust))==independently_fixed_trust_sha,"FROZEN_TRUST_CHANGED")
 need(isinstance(trust["log_id"],str) and len(trust["log_id"])>=4,"LOG_ID")
 need(isinstance(trust["public_key_pem"],str) and
      sha(trust["public_key_pem"].encode())==trust["key_sha256"],"KEY_PIN_CHANGED")
 try:key=load_pem_public_key(trust["public_key_pem"].encode())
 except (ValueError,TypeError) as e:raise ValueError("KEY_PARSE") from e
 need(isinstance(key,Ed25519PublicKey),"KEY_TYPE")
 limit=trust["maximum_size"]
 need(type(limit) is int and 1<=limit<=64,"SIZE_BOUND")
 need(hex64(trust["old_checkpoint_sha256"]) and
      sha(canonical(old))==trust["old_checkpoint_sha256"],"OLD_CHECKPOINT_PIN_CHANGED")
 for checkpoint in (old,new):
  exact(checkpoint,{"schema","log_id","tree_size","root_sha256",
                    "issued_utc_claim","signature_b64"},"CHECKPOINT_SCHEMA")
  need(checkpoint["schema"]=="AETHER-384/signed-root-v1" and
       checkpoint["log_id"]==trust["log_id"],"CHECKPOINT_LOG_ID")
  need(type(checkpoint["tree_size"]) is int and
       1<=checkpoint["tree_size"]<=limit,"CHECKPOINT_SIZE")
  need(hex64(checkpoint["root_sha256"]),"ROOT_FORMAT")
  utc(checkpoint["issued_utc_claim"])
  verify_signature(checkpoint,key)
 need(utc(old["issued_utc_claim"])<=utc(new["issued_utc_claim"])<
      utc(challenge_utc_claim),"CLAIMED_TIME_ORDER")
 need(c367.verify_consistency(old["tree_size"],new["tree_size"],
      old["root_sha256"],new["root_sha256"],proof),"CONSISTENCY_REJECTED")
 return {**HOLD,"classification":"SIGNED_APPEND_ONLY_CONSISTENT_HOLD",
         "signed_root_consistency_valid":True,
         "old_checkpoint_bound_to_caller_pin":True,
         "reasons":["OLD_PIN_CUSTODY_NOT_AUTHENTICATED",
                    "PUBLIC_LOG_KEY_PROVENANCE_NOT_VERIFIED",
                    "SIGNED_ISSUANCE_TIMES_ARE_NOT_TRUSTED_TIMESTAMPS"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
