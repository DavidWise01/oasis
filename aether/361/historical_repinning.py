#!/usr/bin/env python3
"""AETHER-361-RS — externally pinned historical receipt and repinning challenge.

All evidence is offline. Cryptographic validity of an issuer's key and a saved
receipt does not authenticate real external custody, retrieval, or trusted time.
Operational authority remains HOLD without exception.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"360"))
from dual_custody_receipts import (inspect as inspect360,qualify as qualify360,
    sha,rawsha,canon,utc,public,exact,fail)
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "frozen_360_qualified":False,
 "historical_receipt_signature_valid":False,
 "historical_pin_matches":False,
 "coordinated_repinning_rejected_against_fixed_pin":False,
 "independent_custodian_authenticated":False,
 "independent_historical_retrieval_verified":False,
 "trusted_timestamp_verified":False,
 "independent_beneficial_control_verified":False}
def hex64(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def decode(x):
    try:return base64.b64decode(x,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("RECEIPT_BASE64_INVALID") from e
def check_plan(plan,pin,p360,custody360):
    exact(plan,{"schema","source360_plan_sha256","custody360_sha256",
      "historical_issuer_pem","historical_issuer_key_sha256",
      "historical_issuer_claim","external_receipt_id",
      "external_receipt_sha256","max_historical_utc_claim"},
      "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-361/historical-receipt-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    if plan["source360_plan_sha256"]!=sha(p360) or plan["custody360_sha256"]!=sha(custody360):
        fail("FROZEN_360_SOURCE_CHANGED")
    if (not isinstance(plan["historical_issuer_pem"],str) or
        plan["historical_issuer_key_sha256"]!=rawsha(plan["historical_issuer_pem"].encode())):
        fail("HISTORICAL_ISSUER_KEY_PIN_CHANGED")
    public(plan["historical_issuer_pem"])
    if (not isinstance(plan["historical_issuer_claim"],str) or
        len(plan["historical_issuer_claim"])<4 or
        not isinstance(plan["external_receipt_id"],str) or
        len(plan["external_receipt_id"])<4 or not hex64(plan["external_receipt_sha256"])):
        fail("ISSUER_OR_RECEIPT_PIN_INVALID")
    utc(plan["max_historical_utc_claim"])
    if plan["historical_issuer_key_sha256"] in [
       channel["public_key_sha256"] for channel in p360["channels"]]:
        fail("EXTERNAL_ISSUER_KEY_REUSED")
    if plan["historical_issuer_claim"] in [
       channel["controller_claim"] for channel in p360["channels"]]:
        fail("EXTERNAL_ISSUER_CONTROLLER_CLAIM_REUSED")
def verify_anchor(plan,pin,p360,custody360,record,external_pin):
    check_plan(plan,pin,p360,custody360)
    if (not hex64(external_pin) or
        external_pin!=plan["external_receipt_sha256"] or
        sha(record)!=external_pin):
        fail("EXTERNAL_HISTORY_PIN_CHANGED")
    exact(record,{"schema","receipt_id","issuer_claim","source360_plan_sha256",
      "custody360_sha256","ack_batch_sha256","issued_utc_claim",
      "nonce_b64","signature_b64"},"HISTORICAL_RECEIPT_SCHEMA_INVALID")
    if record["schema"]!="AETHER-361/external-receipt-v1":
        fail("HISTORICAL_RECEIPT_VERSION_INVALID")
    sig=decode(record["signature_b64"])
    if len(sig)!=64 or len(decode(record["nonce_b64"]))!=32:
        fail("HISTORICAL_NONCE_OR_SIGNATURE_INVALID")
    try:public(plan["historical_issuer_pem"]).verify(sig,canon(
        {k:v for k,v in record.items() if k!="signature_b64"}))
    except InvalidSignature as e:raise ValueError("HISTORICAL_SIGNATURE_INVALID") from e
    if (record["receipt_id"]!=plan["external_receipt_id"] or
        record["issuer_claim"]!=plan["historical_issuer_claim"] or
        record["source360_plan_sha256"]!=sha(p360) or
        record["custody360_sha256"]!=sha(custody360) or
        record["ack_batch_sha256"]!=p360["ack_batch_sha256"]):
        fail("HISTORICAL_SOURCE_BINDING_CHANGED")
    issued=utc(record["issued_utc_claim"])
    if issued>utc(plan["max_historical_utc_claim"]):
        fail("HISTORICAL_UTC_CLAIM_AFTER_CUTOFF")
    if issued<max(utc(r["observed_utc_claim"]) for r in custody360["records"]):
        fail("HISTORICAL_UTC_CLAIM_BEFORE_CUSTODY")
    return {"historical_receipt_sha256":sha(record),
      "historical_issued_utc_claim":record["issued_utc_claim"]}
def challenge(plan,pin,p360,custody360,record,external_pin,
    alternate_plan,alternate_custody,alternate_record):
    """Compare a coordinated locally repinned alternative to a fixed anchor.

    This intentionally does NOT authenticate who held that anchor or when.
    """
    original=verify_anchor(plan,pin,p360,custody360,record,external_pin)
    changed=(sha(alternate_plan)!=sha(p360) or
        sha(alternate_custody)!=sha(custody360) or
        sha(alternate_record)!=sha(record))
    if not changed:fail("NO_COORDINATED_REPINNING_VARIANT")
    if (sha(alternate_plan)==record["source360_plan_sha256"] and
        sha(alternate_custody)==record["custody360_sha256"] and
        sha(alternate_record)==external_pin):
        fail("REPINNING_VARIANT_NOT_BOUND_TO_ANCHOR")
    return {**original,"modified_history_detected":True,
        "fixed_external_pin_rejects_variant":sha(alternate_record)!=external_pin or
          sha(alternate_plan)!=record["source360_plan_sha256"] or
          sha(alternate_custody)!=record["custody360_sha256"]}
def qualify(plan,pin,p360,p359,p358,p357,p356,p355,p354,
       bundle,capture354,checkpoint354,prior354,old_head,inclusion355,
       new_head,proof356,observations357,gossip358,acks359,custody360,
       prior_custody,record,external_pin,external_old_root,external_new_root):
    anchored=verify_anchor(plan,pin,p360,custody360,record,external_pin)
    older=qualify360(p360,sha(p360),p359,p358,p357,p356,p355,p354,
       bundle,capture354,checkpoint354,prior354,old_head,inclusion355,
       new_head,proof356,observations357,gossip358,acks359,custody360,
       prior_custody,external_old_root,external_new_root)
    if older["frozen_359_qualified"] is not True:
        fail("FROZEN_360_REJECTED")
    return {**HOLD,"frozen_360_qualified":True,
      "historical_receipt_signature_valid":True,
      "historical_pin_matches":True,**anchored,
      "reasons":["HISTORICAL_RECEIPT_AND_PIN_SUPPLIED_BY_CALLER",
        "SIGNED_UTC_IS_NOT_A_TRUSTED_EXTERNAL_TIME_SOURCE",
        "DECLARED_ISSUER_INDEPENDENCE_IS_NOT_PROVEN",
        "FIXED_PIN_DETECTS_CHANGES_ONLY_IF_RETAINED_OUTSIDE_ATTACKER_CONTROL"]}
def main():
    p=argparse.ArgumentParser()
    paths=("plan361","plan360","plan359","plan358","plan357","plan356",
       "plan355","plan354","bundle312","capture354","checkpoint354",
       "oldhead355","inclusion355","newhead356","consistency356",
       "witnesses357","gossip358","acks359","custody360","receipt361")
    for name in paths:p.add_argument("--"+name,type=Path,required=True)
    for name in ("plan-sha256","prior354-sha256","prior-custody-sha256",
      "external-receipt-sha256","external-old-root","external-new-root"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n).read_bytes())
        d=[load(x) for x in paths]
        out=qualify(d[0],a.plan_sha256,*d[1:11],a.prior354_sha256,
            *d[11:19],a.prior_custody_sha256,d[19],
            a.external_receipt_sha256,a.external_old_root,a.external_new_root)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
