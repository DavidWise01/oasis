#!/usr/bin/env python3
"""AETHER-365-RS: offline signed checkpoint / full-prefix qualification.
All inputs are caller supplied. No live independent custody or timestamp proof.
"""
import base64,hashlib,json,re,sys
from pathlib import Path
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"364"))
from prefix_transparency import node
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
"physical_qualification_percent":0,"independent_publication_verified":False,
"historical_timestamp_verified":False,"historical_finality_verified":False}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(canon(x)).hexdigest()
def h64(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def need(ok,code):
 if not ok:raise ValueError(code)
def exact(x,keys,code):need(isinstance(x,dict) and set(x)==set(keys),code)
def check_signed(checkpoint,key):
 exact(checkpoint,{"schema","log_id","size","root","issued_utc_claim","signature_b64"},"CHECKPOINT_SCHEMA")
 need(checkpoint["schema"]=="AETHER-365/checkpoint-v1","CHECKPOINT_VERSION")
 need(type(checkpoint["size"]) is int and 1<=checkpoint["size"]<=64,"CHECKPOINT_SIZE")
 need(h64(checkpoint["root"]),"CHECKPOINT_ROOT")
 need(isinstance(checkpoint["log_id"],str) and len(checkpoint["log_id"])>=4,"LOG_ID")
 need(isinstance(checkpoint["issued_utc_claim"],str) and
  re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",checkpoint["issued_utc_claim"]) is not None,"TIME_FORMAT_ONLY")
 try:
  signature=base64.b64decode(checkpoint["signature_b64"],validate=True)
  need(len(signature)==64,"SIGNATURE_LENGTH")
  key.verify(signature,canon({k:v for k,v in checkpoint.items() if k!="signature_b64"}))
 except (ValueError,TypeError,InvalidSignature) as e:raise ValueError("CHECKPOINT_SIGNATURE_INVALID") from e
def verify(plan,pin,old_checkpoint,new_checkpoint,old_leaves,new_leaves,
           historical_pin,expected_history,observations):
 exact(plan,{"schema","log_id","log_public_pem","log_key_sha256","old_checkpoint_sha256",
  "new_checkpoint_sha256","observer_ids"},"PLAN_SCHEMA")
 need(plan["schema"]=="AETHER-365/checkpoints-v1" and sha(plan)==pin,"PLAN_PIN_CHANGED")
 need(isinstance(plan["log_public_pem"],str) and
  hashlib.sha256(plan["log_public_pem"].encode()).hexdigest()==plan["log_key_sha256"],"LOG_KEY_PIN")
 try:key=load_pem_public_key(plan["log_public_pem"].encode())
 except (ValueError,TypeError) as e:raise ValueError("LOG_KEY_INVALID") from e
 need(isinstance(key,Ed25519PublicKey),"LOG_KEY_TYPE")
 for checkpoint in (old_checkpoint,new_checkpoint):
  check_signed(checkpoint,key)
  need(checkpoint["log_id"]==plan["log_id"],"LOG_ID_CHANGED")
 need(h64(historical_pin) and historical_pin==plan["old_checkpoint_sha256"]
  and sha(old_checkpoint)==historical_pin,"HISTORICAL_CHECKPOINT_PIN_CHANGED")
 need(h64(plan["new_checkpoint_sha256"]) and
  sha(new_checkpoint)==plan["new_checkpoint_sha256"],"NEW_CHECKPOINT_PIN_CHANGED")
 need(isinstance(old_leaves,list) and isinstance(new_leaves,list) and
  len(old_leaves)==old_checkpoint["size"] and len(new_leaves)==new_checkpoint["size"] and
  len(new_leaves)>=len(old_leaves),"SIZE_OR_ROLLBACK")
 need(new_leaves[:len(old_leaves)]==old_leaves,"PREFIX_REWRITE")
 need(node(old_leaves)==old_checkpoint["root"],"OLD_ROOT_MISMATCH")
 need(node(new_leaves)==new_checkpoint["root"],"NEW_ROOT_MISMATCH")
 need(h64(expected_history) and expected_history in new_leaves,"HISTORY_NOT_INCLUDED")
 ids=plan["observer_ids"]
 need(isinstance(ids,list) and len(ids)==3 and len(set(ids))==3 and
  all(isinstance(s,str) and re.fullmatch(r"[a-z][a-z0-9-]{2,31}",s) for s in ids),"OBSERVER_ROSTER")
 need(isinstance(observations,list) and len(observations)==3,"OBSERVATION_COUNT")
 seen=set()
 for obs in observations:
  exact(obs,{"observer_id","old_checkpoint_sha256","new_checkpoint_sha256"},"OBSERVATION_SCHEMA")
  who=obs["observer_id"]
  need(who in ids and who not in seen,"OBSERVER_ID_REUSED");seen.add(who)
  need(obs["old_checkpoint_sha256"]==historical_pin and
   obs["new_checkpoint_sha256"]==sha(new_checkpoint),"OBSERVER_CHECKPOINT_CONFLICT")
 return {**HOLD,"synthetic_signed_checkpoints_valid":True,
  "synthetic_prefix_consistent":True,"synthetic_observers_agree":True,
  "classification":"OFFLINE_CHECKPOINT_CONSISTENT_HOLD",
  "reasons":["HISTORICAL_PIN_SUPPLIED_BY_CALLER","OBSERVERS_UNAUTHENTICATED",
    "NO_INDEPENDENT_RETRIEVAL_OR_TRUSTED_TIMESTAMP"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError) as e:return {**HOLD,"classification":"QUARANTINE_HOLD",
  "reason":type(e).__name__+":"+str(e)[:120]}
