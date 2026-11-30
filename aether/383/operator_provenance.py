#!/usr/bin/env python3
"""AETHER-383-RS: public log identity claims against a caller-pinned trust bundle.
Three signatures are NOT independent custody or historically authenticated identity.
"""
import base64,hashlib,json,re
from datetime import datetime,timezone
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "operator_identity_authenticated":False,"external_root_authenticated":False}
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
def need(ok,msg):
 if not ok:raise ValueError(msg)
def exact(obj,keys,msg):need(isinstance(obj,dict) and set(obj)==set(keys),msg)
def h64(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def utc(x):
 need(isinstance(x,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",x) is not None,"UTC_FORMAT")
 try:return datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
 except ValueError as e:raise ValueError("UTC_CALENDAR") from e
def verify_key(pem,pin):
 need(isinstance(pem,str) and h64(pin) and digest(pem.encode())==pin,"KEY_PIN_CHANGED")
 try:key=load_pem_public_key(pem.encode())
 except (TypeError,ValueError) as e:raise ValueError("KEY_PARSE") from e
 need(isinstance(key,Ed25519PublicKey),"KEY_TYPE")
 return key
def signed(obj,key):
 try:
  b64=obj["signature_b64"]
  need(isinstance(b64,str) and len(b64)<=88,"SIGNATURE_FORMAT")
  sig=base64.b64decode(b64,validate=True)
  need(len(sig)==64 and base64.b64encode(sig).decode()==b64,"SIGNATURE_FORMAT")
  key.verify(sig,canonical({k:v for k,v in obj.items() if k!="signature_b64"}))
 except (TypeError,ValueError,InvalidSignature,KeyError) as e:
  raise ValueError("SIGNATURE_INVALID") from e

def verify(trust,fixed_trust_sha,identity,observations,challenge_utc_claim):
 exact(trust,{"schema","operator_id","operator_domain","identity_key_pem",
  "identity_key_sha256","log_key_pem","log_key_sha256",
  "checkpoint_sha256","observers"},"TRUST_SCHEMA")
 need(trust["schema"]=="AETHER-383/trust-v1" and h64(fixed_trust_sha)
      and digest(canonical(trust))==fixed_trust_sha,"FROZEN_TRUST_CHANGED")
 need(isinstance(trust["operator_id"],str) and re.fullmatch(r"[a-z][a-z0-9-]{3,31}",trust["operator_id"]),"OPERATOR_ID")
 domain=trust["operator_domain"]
 need(isinstance(domain,str) and re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)+",domain) and
      not domain.endswith((".local",".internal",".localhost")),"DOMAIN_CLAIM")
 need(h64(trust["checkpoint_sha256"]),"CHECKPOINT_HASH")
 key=verify_key(trust["identity_key_pem"],trust["identity_key_sha256"])
 verify_key(trust["log_key_pem"],trust["log_key_sha256"])
 need(trust["identity_key_sha256"]!=trust["log_key_sha256"],"REUSED_IDENTITY_LOG_KEY")
 observers=trust["observers"]
 need(isinstance(observers,list) and len(observers)==2,"OBSERVER_COUNT")
 names=set();key_hashes={trust["identity_key_sha256"],trust["log_key_sha256"]}
 keys={}
 for entry in observers:
  exact(entry,{"source_id","key_pem","key_sha256"},"OBSERVER_KEY_SCHEMA")
  name=entry["source_id"]
  need(isinstance(name,str) and re.fullmatch(r"[a-z][a-z0-9-]{2,31}",name) and name not in names,"OBSERVER_ID")
  names.add(name)
  k=verify_key(entry["key_pem"],entry["key_sha256"])
  need(entry["key_sha256"] not in key_hashes,"REUSED_OBSERVER_KEY")
  key_hashes.add(entry["key_sha256"]);keys[name]=k
 exact(identity,{"schema","operator_id","operator_domain","log_key_sha256",
                 "checkpoint_sha256","published_utc_claim","record_id","signature_b64"},"IDENTITY_SCHEMA")
 need(identity["schema"]=="AETHER-383/identity-v1" and identity["operator_id"]==trust["operator_id"]
 and identity["operator_domain"]==domain and identity["log_key_sha256"]==trust["log_key_sha256"]
 and identity["checkpoint_sha256"]==trust["checkpoint_sha256"],"IDENTITY_BINDING")
 need(isinstance(identity["record_id"],str) and len(identity["record_id"])>=8,"RECORD_ID")
 published=utc(identity["published_utc_claim"])
 need(published<utc(challenge_utc_claim),"PUBLICATION_NOT_PRE_CHALLENGE")
 signed(identity,key)
 need(isinstance(observations,list) and len(observations)==2,"OBSERVATION_COUNT")
 ref=digest(canonical(identity));seen=set()
 for item in observations:
  exact(item,{"schema","source_id","identity_sha256","checkpoint_sha256",
              "observed_utc_claim","signature_b64"},"OBSERVATION_SCHEMA")
  name=item["source_id"]
  need(name in keys and name not in seen,"OBSERVER_DUPLICATE_OR_UNKNOWN")
  seen.add(name)
  need(item["schema"]=="AETHER-383/observation-v1" and item["identity_sha256"]==ref
       and item["checkpoint_sha256"]==trust["checkpoint_sha256"],"OBSERVATION_BINDING")
  observed=utc(item["observed_utc_claim"])
  need(published<=observed<utc(challenge_utc_claim),"OBSERVATION_TIME_ORDER")
  signed(item,keys[name])
 return {**HOLD,"classification":"SIGNED_IDENTITY_CLAIMS_HOLD",
         "operator_signature_valid_against_caller_pin":True,
         "signed_observer_claims_valid":2,
         "reasons":["OPERATOR_KEY_IS_CALLER_SUPPLIED","NO_PUBLIC_HISTORICAL_PIN",
                    "OBSERVERS_NOT_PROVEN_SEPARATE_CONTROLLERS",
                    "CLAIMED_TIMES_NOT_INDEPENDENTLY_AUTHENTICATED"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
