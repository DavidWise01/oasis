#!/usr/bin/env python3
"""AETHER-372-RS — independently pinned *candidate* provenance assertions.
No API, TLS transcript, remote custody or independent controller is authenticated.
Every successful result still HOLD.
"""
import base64,hashlib,json,re
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"trusted_timestamp_verified":False,
      "historical_finality_verified":False,"independent_custody_verified":False,
      "transport_attestation_authenticated":False,
      "independent_key_provenance_authenticated":False}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(canon(x)).hexdigest()
def rawsha(x):return hashlib.sha256(x).hexdigest()
def req(c,m):
 if not c:raise ValueError(m)
def exact(x,keys,m):req(isinstance(x,dict) and set(x)==set(keys),m)
def h64(s):return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None
def key_from_pem(pem):
 req(isinstance(pem,str),"KEY_FORMAT")
 try:key=load_pem_public_key(pem.encode())
 except (ValueError,TypeError) as e:raise ValueError("KEY_PARSE") from e
 req(isinstance(key,Ed25519PublicKey),"KEY_TYPE")
 return key
def verify_signature(record,pem):
 body={k:v for k,v in record.items() if k!="signature_b64"}
 try:
  sig=base64.b64decode(record["signature_b64"],validate=True)
  req(len(sig)==64,"SIGNATURE_LENGTH")
  key_from_pem(pem).verify(sig,canon(body))
 except (InvalidSignature,TypeError,ValueError) as e:raise ValueError("SIGNATURE_INVALID") from e

def qualify(plan,pin,assertion,transport,external_anchor):
 exact(plan,{"schema","log_id","log_key_pem","log_key_sha256",
   "provenance_key_pem","provenance_key_sha256","assertion_sha256",
   "transport_sha256","capture_sha256","source_host","trust_root_claim"},"PLAN_SCHEMA")
 req(plan["schema"]=="AETHER-372/provenance-plan-v1" and sha(plan)==pin,
     "PLAN_PIN_CHANGED")
 for label in ("log_key","provenance_key"):
  pem=plan[label+"_pem"];req(rawsha(pem.encode())==plan[label+"_sha256"],"KEY_PIN_CHANGED")
  key_from_pem(pem)
 req(plan["log_key_sha256"]!=plan["provenance_key_sha256"],"REUSED_KEY")
 req(isinstance(plan["log_id"],str) and len(plan["log_id"])>=4,"LOG_ID")
 req(isinstance(plan["source_host"],str) and
  re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)+",plan["source_host"]) is not None,
  "HOST_FORMAT")
 req(isinstance(plan["trust_root_claim"],str) and len(plan["trust_root_claim"])>=4,
    "TRUST_ROOT_CLAIM")
 for x in ("assertion_sha256","transport_sha256","capture_sha256"):
  req(h64(plan[x]),"HASH_FORMAT")
 req(h64(external_anchor) and sha(assertion)==external_anchor==
     plan["assertion_sha256"],"EXTERNAL_ASSERTION_PIN_CHANGED")
 exact(assertion,{"schema","log_id","log_key_sha256","capture_sha256",
     "issued_utc_claim","issuer_claim","signature_b64"},"ASSERTION_SCHEMA")
 req(assertion["schema"]=="AETHER-372/provenance-assertion-v1" and
     assertion["log_id"]==plan["log_id"] and
     assertion["log_key_sha256"]==plan["log_key_sha256"] and
     assertion["capture_sha256"]==plan["capture_sha256"],
     "ASSERTION_BINDING_CHANGED")
 req(isinstance(assertion["issued_utc_claim"],str) and
     re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
     assertion["issued_utc_claim"]) is not None,"TIME_CLAIM_FORMAT")
 req(isinstance(assertion["issuer_claim"],str) and
     len(assertion["issuer_claim"])>=4,"ISSUER_CLAIM")
 verify_signature(assertion,plan["provenance_key_pem"])
 exact(transport,{"schema","source_host","capture_sha256","tls_status_claim",
   "connection_id","transport_utc_claim","signature_b64"},"TRANSPORT_SCHEMA")
 req(transport["schema"]=="AETHER-372/transport-claim-v1" and
     sha(transport)==plan["transport_sha256"],"TRANSPORT_PIN_CHANGED")
 req(transport["source_host"]==plan["source_host"] and
     transport["capture_sha256"]==plan["capture_sha256"] and
     transport["tls_status_claim"]=="SYSTEM_CA_VALIDATED",
     "TRANSPORT_BINDING_CHANGED")
 req(isinstance(transport["connection_id"],str) and
     len(transport["connection_id"])>=8,"CONNECTION_ID")
 req(isinstance(transport["transport_utc_claim"],str) and
     re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
     transport["transport_utc_claim"]) is not None,"TRANSPORT_TIME_FORMAT")
 verify_signature(transport,plan["provenance_key_pem"])
 return {**HOLD,"synthetic_key_provenance_signature_valid":True,
  "synthetic_transport_claim_signature_valid":True,
  "capture_sha256":plan["capture_sha256"],
  "classification":"SIGNED_PROVENANCE_CLAIMS_HOLD",
  "reasons":["CALLER_SUPPLIED_TRUST_ROOT_AND_EXTERNAL_PIN",
             "TRANSPORT_CLAIM_NOT_VERIFIABLE_TLS_TRANSCRIPT",
             "SAME_PROVENANCE_KEY_SIGNS_BOTH_CLAIMS",
             "NO_INDEPENDENT_CUSTODY_OR_TRUSTED_TIME"]}
def assess(*args):
 try:return qualify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD",
          "reason":type(e).__name__+":"+str(e)[:120]}
