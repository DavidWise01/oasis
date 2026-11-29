#!/usr/bin/env python3
"""AETHER-329-RS: monotone root receipts with rollback-rejecting prior pin.

A signed receipt is not independent custody or an authenticated timestamp.
Evidence is offline; source AETHER-328 is revalidated; operational HOLD always.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"328"))
from out_of_band_root import qualify as qualify328,sha,canon,digest,strict
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "independent_root_custody_verified":False,
      "independent_administrator_verified":False,
      "externally_authenticated_time_verified":False,
      "provider_origin_verified":False,
      "historical_completeness_verified":False}
SCHEMA="AETHER-329/receipt-history-v1"
def fail(reason):raise ValueError(reason)
def hex64(s):return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None
def parse_key(pem):
    if not isinstance(pem,str):fail("WITNESS_KEY_MISSING")
    try:key=serialization.load_pem_public_key(pem.encode())
    except (TypeError,ValueError) as exc:raise ValueError("WITNESS_KEY_INVALID") from exc
    if not isinstance(key,Ed25519PublicKey):fail("WITNESS_KEY_TYPE_INVALID")
    return key
def signed(st,pem):
    strict(st,{"schema","sequence","root_sha256","prior_receipt_sha256",
               "source328_root_sha256","controller_claim","recorded_utc_claim",
               "nonce","signature_b64"},"RECEIPT_SCHEMA_INVALID")
    if st["schema"]!="AETHER-329/signed-receipt-v1":fail("RECEIPT_SCHEMA_VERSION")
    if not isinstance(st["signature_b64"],str):fail("SIGNATURE_ENCODING_INVALID")
    try:raw=base64.b64decode(st["signature_b64"],validate=True)
    except (TypeError,ValueError) as exc:raise ValueError("SIGNATURE_ENCODING_INVALID") from exc
    try:parse_key(pem).verify(raw,canon({k:v for k,v in st.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError("RECEIPT_SIGNATURE_INVALID") from exc
    if type(st["sequence"]) is not int or st["sequence"]<1:fail("RECEIPT_SEQUENCE_INVALID")
    if not isinstance(st["nonce"],str) or not 16<=len(st["nonce"])<=128:
        fail("RECEIPT_NONCE_INVALID")
    if not isinstance(st["recorded_utc_claim"],str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",st["recorded_utc_claim"]):
        fail("RECEIPT_TIME_CLAIM_INVALID")
    for k in ("root_sha256","prior_receipt_sha256","source328_root_sha256"):
        if not hex64(st[k]):fail("RECEIPT_HASH_INVALID")
def validate(plan,pin,root328,prior):
    strict(plan,{"schema","source328_root_sha256","external_baseline_sha256",
                 "receipt_signer_pem","receipt_signer_sha256","controller_claim",
                 "minimum_sequence","expected_new_root_sha256"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-329/plan-v1" or not hex64(pin) or pin!=sha(plan):
        fail("PLAN_PIN_INVALID")
    if plan["source328_root_sha256"]!=sha(root328):
        fail("SOURCE328_ROOT_CHANGED")
    if not isinstance(plan["receipt_signer_pem"],str) or digest(plan["receipt_signer_pem"].encode())!=plan["receipt_signer_sha256"]:
        fail("RECEIPT_SIGNER_PIN_CHANGED")
    parse_key(plan["receipt_signer_pem"])
    if not isinstance(plan["controller_claim"],str) or not plan["controller_claim"]:
        fail("CONTROLLER_CLAIM_INVALID")
    if not hex64(plan["expected_new_root_sha256"]) or type(plan["minimum_sequence"]) is not int or plan["minimum_sequence"]<2:
        fail("SEQUENCE_OR_ROOT_TARGET_INVALID")
    if sha(prior)!=plan["external_baseline_sha256"]:
        fail("EXTERNAL_BASELINE_CHANGED")
    signed(prior,plan["receipt_signer_pem"])
    if prior["root_sha256"]!=sha(root328) or prior["source328_root_sha256"]!=sha(root328):
        fail("BASELINE_ROOT_DISAGREES")
    if prior["sequence"]>=plan["minimum_sequence"]:
        fail("BASELINE_SEQUENCE_NOT_PRIOR")
    if prior["controller_claim"]!=plan["controller_claim"]:
        fail("BASELINE_CONTROLLER_CHANGED")
def compare(plan,pin,root328,prior,receipts,external_baseline_pin):
    validate(plan,pin,root328,prior)
    if external_baseline_pin!=sha(prior):fail("EXTERNAL_BASELINE_PIN_CHANGED")
    if not isinstance(receipts,list) or not 1<=len(receipts)<=64:fail("RECEIPT_HISTORY_LENGTH")
    previous=prior;seen={prior["nonce"]};digests=[]
    for receipt in receipts:
        signed(receipt,plan["receipt_signer_pem"])
        if (receipt["prior_receipt_sha256"]!=sha(previous) or
            receipt["sequence"]!=previous["sequence"]+1 or
            receipt["source328_root_sha256"]!=plan["source328_root_sha256"] or
            receipt["controller_claim"]!=plan["controller_claim"]):
            fail("RECEIPT_CHAIN_REWRITE_OR_GAP")
        if receipt["nonce"] in seen:fail("RECEIPT_NONCE_REPLAY")
        if receipt["recorded_utc_claim"]<previous["recorded_utc_claim"]:
            fail("RECEIPT_CLOCK_CLAIM_BACKWARDS")
        seen.add(receipt["nonce"]);digests.append(sha(receipt));previous=receipt
    if previous["sequence"]<plan["minimum_sequence"] or previous["root_sha256"]!=plan["expected_new_root_sha256"]:
        fail("HIGHWATER_NOT_REACHED_OR_ROOT_CHANGED")
    return {**HOLD,"signed_receipt_chain_consistent":True,
            "externally_supplied_baseline_pin_matches":True,
            "end_sequence":previous["sequence"],"end_receipt_sha256":sha(previous),
            "receipt_digests":digests,
            "reasons":["ROOT_AND_PRIOR_RECEIPT_ARE_CALLER_SUPPLIED",
                       "DECLARED_CONTROLLER_NOT_AN_INDEPENDENTLY_ATTESTED_ADMINISTRATOR",
                       "CLAIMED_UTC_TIMES_NOT_EXTERNAL_CLOCK_PROOF",
                       "EXTERNAL_BASELINE_PIN_CUSTODY_NOT_VERIFIED"]}
def qualify(plan,pin,root328,root328pin,prior,receipts,external_baseline_pin,
            plan327,plan325,plan326,bundles,capture326,witness327,pub327,
            statements328,pubkeys328):
    check=compare(plan,pin,root328,prior,receipts,external_baseline_pin)
    frozen=qualify328(root328,root328pin,plan327,plan325,plan326,bundles,
                     capture326,witness327,pub327,statements328,pubkeys328)
    if frozen["root_consistent_with_327"] is not True:fail("SOURCE328_NOT_QUALIFIED")
    return {**check,"frozen_root_328_requalified":True}
def main():
    ap=argparse.ArgumentParser()
    for field in ("plan","root328","prior","receipts","plan327","plan325",
                  "plan326","bundles","capture326","witness327","pub327",
                  "statements328","pubkeys328"):
        ap.add_argument("--"+field,type=Path,required=True)
    ap.add_argument("--plan-sha256",required=True)
    ap.add_argument("--root328-sha256",required=True)
    ap.add_argument("--external-baseline-sha256",required=True)
    a=ap.parse_args()
    try:
        def load(name):return json.loads(getattr(a,name).read_bytes())
        public_keys=[Path(p).read_text() for p in load("pubkeys328")]
        result=qualify(load("plan"),a.plan_sha256,load("root328"),a.root328_sha256,
            load("prior"),load("receipts"),a.external_baseline_sha256,
            load("plan327"),load("plan325"),load("plan326"),load("bundles"),
            load("capture326"),load("witness327"),a.pub327.read_text(),
            load("statements328"),public_keys)
    except (ValueError,KeyError,TypeError,OSError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:140]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
