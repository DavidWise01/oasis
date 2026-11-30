#!/usr/bin/env python3
"""AETHER-373: offline separately pinned historical anchor; always HOLD."""
import base64,hashlib,json,re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,"physical_qualification_percent":0,"independent_custody_verified":False,"trusted_timestamp_verified":False,"historical_finality_verified":False,"outside_anchor_provenance_verified":False}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(canon(x)).hexdigest()
def rawsha(x):return hashlib.sha256(x).hexdigest()
def need(ok,code):
 if not ok:raise ValueError(code)
def exact(x,fields,code):need(isinstance(x,dict) and set(x)==set(fields),code)
def h64(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def pub(pem):
 need(isinstance(pem,str),"KEY_FORMAT")
 try:key=load_pem_public_key(pem.encode())
 except (ValueError,TypeError) as e:raise ValueError("KEY_PARSE") from e
 need(isinstance(key,Ed25519PublicKey),"KEY_TYPE")
 return key
def signed(record,pem):
 try:
  sig=base64.b64decode(record["signature_b64"],validate=True)
  need(len(sig)==64,"SIGNATURE_LENGTH")
  pub(pem).verify(sig,canon({k:v for k,v in record.items() if k!="signature_b64"}))
 except (ValueError,TypeError,InvalidSignature,KeyError) as e:raise ValueError("SIGNATURE_INVALID") from e
def qualify(trust,fixed_trust_sha,receipt,mirrors,expected_checkpoint_sha):
 """The caller supplies trust bytes and separately frozen SHA; never upgrades HOLD."""
 exact(trust,{"schema","anchor_id","anchor_key_pem","anchor_key_sha256","mirror_keys","minimum_sequence"},"TRUST_SCHEMA")
 need(trust["schema"]=="AETHER-373/trust-v1" and h64(fixed_trust_sha) and sha(trust)==fixed_trust_sha,"FIXED_TRUST_PIN_CHANGED")
 need(isinstance(trust["anchor_id"],str) and len(trust["anchor_id"])>=4,"ANCHOR_ID")
 need(type(trust["minimum_sequence"]) is int and trust["minimum_sequence"]>=1,"SEQUENCE_POLICY")
 need(rawsha(trust["anchor_key_pem"].encode())==trust["anchor_key_sha256"],"ANCHOR_KEY_PIN")
 pub(trust["anchor_key_pem"])
 keys=trust["mirror_keys"]
 need(isinstance(keys,list) and len(keys)==2,"MIRROR_COUNT")
 names=set();fingerprints={trust["anchor_key_sha256"]}
 for entry in keys:
  exact(entry,{"id","public_pem","key_sha256"},"MIRROR_KEY_SCHEMA")
  need(isinstance(entry["id"],str) and re.fullmatch(r"[a-z][a-z0-9-]{2,31}",entry["id"]),"MIRROR_ID")
  need(entry["id"] not in names,"DUPLICATE_MIRROR_ID");names.add(entry["id"])
  need(rawsha(entry["public_pem"].encode())==entry["key_sha256"],"MIRROR_KEY_PIN")
  pub(entry["public_pem"])
  need(entry["key_sha256"] not in fingerprints,"REUSED_MIRROR_KEY")
  fingerprints.add(entry["key_sha256"])
 exact(receipt,{"schema","anchor_id","checkpoint_sha256","log_key_sha256","sequence","published_utc_claim","nonce_b64","signature_b64"},"RECEIPT_SCHEMA")
 need(receipt["schema"]=="AETHER-373/historical-receipt-v1" and receipt["anchor_id"]==trust["anchor_id"],"RECEIPT_ANCHOR_ID")
 need(h64(expected_checkpoint_sha) and receipt["checkpoint_sha256"]==expected_checkpoint_sha and h64(receipt["log_key_sha256"]),"CHECKPOINT_OR_LOG_BINDING")
 need(type(receipt["sequence"]) is int and receipt["sequence"]>=trust["minimum_sequence"],"RECEIPT_SEQUENCE")
 need(isinstance(receipt["published_utc_claim"],str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",receipt["published_utc_claim"]),"TIME_FORMAT")
 try:nonce=base64.b64decode(receipt["nonce_b64"],validate=True)
 except (ValueError,TypeError) as e:raise ValueError("NONCE_FORMAT") from e
 need(len(nonce)==32,"NONCE_LENGTH")
 signed(receipt,trust["anchor_key_pem"])
 receipt_hash=sha(receipt)
 need(isinstance(mirrors,list) and len(mirrors)==2,"MIRROR_EVIDENCE_COUNT")
 by_id={entry["id"]:entry for entry in keys};seen=set()
 for m in mirrors:
  exact(m,{"schema","mirror_id","receipt_sha256","checkpoint_sha256","observed_utc_claim","signature_b64"},"MIRROR_SCHEMA")
  identity=m["mirror_id"]
  need(identity in by_id and identity not in seen,"MIRROR_DUPLICATE_OR_UNKNOWN");seen.add(identity)
  need(m["schema"]=="AETHER-373/mirror-v1" and m["receipt_sha256"]==receipt_hash and m["checkpoint_sha256"]==expected_checkpoint_sha,"MIRROR_BINDING_CHANGED")
  need(isinstance(m["observed_utc_claim"],str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",m["observed_utc_claim"]),"MIRROR_TIME_FORMAT")
  signed(m,by_id[identity]["public_pem"])
 return {**HOLD,"signature_chain_valid_against_supplied_trust_pin":True,"signed_mirror_claims_valid":2,"historical_receipt_sha256":receipt_hash,"classification":"FIXED_PIN_SYNTHETIC_PROVENANCE_HOLD","reasons":["FIXED_TRUST_ROOT_NOT_AUTHENTICATED_OUTSIDE_CALLER","NO_LIVE_MIRROR_RETRIEVAL","CLAIMED_TIMES_NOT_TRUSTED","KEY_DIVERSITY_NOT_BENEFICIAL_CONTROL"]}
def assess(*args):
 try:return qualify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
