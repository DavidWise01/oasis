#!/usr/bin/env python3
"""AETHER-382-RS — bind 381 raw captured checkpoint bytes to 380 signed inclusion.
Offline verification only. Caller-supplied pins do not prove historical custody.
"""
import base64,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"380"))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"381"))
import signed_inclusion as proof380
import public_checkpoint as capture381

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "external_root_authenticated":False}

def require(ok,code):
 if not ok:raise ValueError(code)

def exact(obj,keys,code):
 require(isinstance(obj,dict) and set(obj)==set(keys),code)

def verify(bundle):
 exact(bundle,{"schema","trust","fixed_trust_sha256","proof_record","acquisition_plan",
               "acquisition_pin","capture","publication","fixed_publication_sha256"},"BUNDLE_SCHEMA")
 require(bundle["schema"]=="AETHER-382/unified-v1","BUNDLE_VERSION")
 # Run the underlying fail-closed verifiers, never copying their authority claims.
 signed=proof380.verify(bundle["trust"],bundle["fixed_trust_sha256"],bundle["proof_record"])
 captured=capture381.verify(bundle["acquisition_plan"],bundle["acquisition_pin"],
                            bundle["capture"],bundle["publication"],bundle["fixed_publication_sha256"])
 require(signed["classification"]=="SIGNED_INCLUSION_CONSISTENT_HOLD" and
         captured["classification"]=="CAPTURE_AND_PUBLICATION_CLAIM_MATCH_HOLD","DOWNSTREAM_STATE")
 checkpoint=bundle["proof_record"]["checkpoint"]
 try:
  raw=base64.b64decode(bundle["capture"]["raw_base64"],validate=True)
  parsed=json.loads(raw)
 except (ValueError,TypeError,UnicodeError) as e:raise ValueError("CHECKPOINT_CAPTURE_JSON") from e
 require(isinstance(parsed,dict) and parsed==checkpoint and
         capture381.canonical(checkpoint)==raw,"SIGNED_CHECKPOINT_BYTES_DIVERGE")
 require(bundle["acquisition_plan"]["checkpoint_sha256"]==capture381.digest(raw),
         "CHECKPOINT_DIGEST_LINK")
 require(bundle["publication"]["checkpoint_sha256"]==capture381.digest(raw),
         "PUBLICATION_CAPTURE_LINK")
 # 'historical_root_sha256' is deliberately only a caller-supplied root expectation.
 return {**HOLD,"classification":"SIGNED_CAPTURE_COMPOSED_HOLD",
         "checkpoint_byte_binding_verified":True,
         "signed_inclusion_verified_against_supplied_key":True,
         "publication_claim_consistent_with_capture":True,
         "reasons":["EXTERNAL_KEY_PROVENANCE_NOT_AUTHENTICATED",
                    "PUBLICATION_PIN_AND_TIME_CALLER_SUPPLIED",
                    "BENEFICIAL_CUSTODY_NOT_VERIFIED"]}

def assess(bundle):
 try:return verify(bundle)
 except (ValueError,TypeError,KeyError,AttributeError) as ex:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(ex)[:120]}
