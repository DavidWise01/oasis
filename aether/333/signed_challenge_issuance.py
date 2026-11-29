#!/usr/bin/env python3
"""AETHER-333-RS: signed issuer challenge window, prior high-water and replay gate.

All input timestamps and provenance are caller-supplied claims. Signature
validation and monotonicity cannot establish independent issuers or real time.
Frozen AETHER-332 and its ancestors are checked without mutation. HOLD.
"""
import argparse,base64,datetime,hashlib,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"332"))
from administrator_challenge import qualify as qualify332,verify_saved as verify332,sha,canon
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "issuer_signature_matches_pinned_key":False,
      "challenge_window_claims_consistent":False,
      "challenge_issuer_independently_authenticated":False,
      "challenge_freshness_independently_verified":False,
      "administrator_custody_independently_verified":False,
      "external_clock_authenticated":False,
      "external_highwater_custody_verified":False}
def fail(reason):raise ValueError(reason)
def strict(x,fields,reason):
    if not isinstance(x,dict) or set(x)!=set(fields):fail(reason)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def hex64(s):return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None
def utc(x):
    if not isinstance(x,str) or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",x) is None:
        fail("UTC_CLAIM_FORMAT_INVALID")
    try:return datetime.datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError as ex:raise ValueError("UTC_CLAIM_INVALID") from ex
def public(pem):
    try:key=serialization.load_pem_public_key(pem.encode())
    except (AttributeError,TypeError,ValueError) as ex:raise ValueError("ISSUER_KEY_INVALID") from ex
    if not isinstance(key,Ed25519PublicKey):fail("ISSUER_KEY_TYPE_INVALID")
    return key
def signature(pub,st):
    body={k:v for k,v in st.items() if k!="signature_b64"}
    try:
        raw=base64.b64decode(st["signature_b64"],validate=True)
        if len(raw)!=64:fail("ISSUER_SIGNATURE_LENGTH_INVALID")
        pub.verify(raw,canon(body))
    except (ValueError,TypeError,InvalidSignature) as ex:
        raise ValueError("ISSUER_SIGNATURE_INVALID") from ex
def check(plan,pin,p332,c332,c330,issue,prior):
    strict(plan,{"schema","source332_plan_sha256","source332_response_sha256",
                 "source330_capture_sha256","issuer_key_pem","issuer_key_sha256",
                 "issuer_identity_claim","prior_checkpoint_sha256",
                 "expected_challenge_id","max_window_seconds"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-333/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    if (plan["source332_plan_sha256"]!=sha(p332) or
        plan["source332_response_sha256"]!=sha(c332) or
        plan["source330_capture_sha256"]!=sha(c330)):
        fail("FROZEN_332_OR_330_CHANGED")
    if not isinstance(plan["issuer_key_pem"],str) or digest(plan["issuer_key_pem"].encode())!=plan["issuer_key_sha256"]:
        fail("ISSUER_KEY_PIN_CHANGED")
    pub=public(plan["issuer_key_pem"])
    if plan["issuer_key_sha256"] in [t["public_key_sha256"] for t in p332["targets"]]:
        fail("ISSUER_IS_RESPONDER_KEY")
    if not isinstance(plan["issuer_identity_claim"],str) or plan["issuer_identity_claim"]!=p332["challenge_issuer_claim"]:
        fail("ISSUER_IDENTITY_CHANGED")
    if type(plan["max_window_seconds"]) is not int or not 1<=plan["max_window_seconds"]<=900:
        fail("ISSUER_WINDOW_POLICY_INVALID")
    strict(prior,{"schema","sequence","challenge_id","challenge_batch_sha256",
                  "source330_capture_sha256","observed_utc_claim"},"PRIOR_SCHEMA_INVALID")
    if prior["schema"]!="AETHER-333/prior-highwater-v1" or sha(prior)!=plan["prior_checkpoint_sha256"]:
        fail("PRIOR_HIGHWATER_PIN_CHANGED")
    if prior["source330_capture_sha256"]!=sha(p330):fail("PRIOR_HIGHWATER_SOURCE_CHANGED")
    if type(prior["sequence"]) is not int or prior["sequence"]<1:fail("PRIOR_SEQUENCE_INVALID")
    utc(prior["observed_utc_claim"])
    strict(issue,{"schema","challenge_id","issuer_identity_claim",
                  "source332_plan_sha256","response_hashes_sha256",
                  "challenge_batch_sha256","source330_capture_sha256",
                  "prior_checkpoint_sha256","prior_sequence","sequence",
                  "issued_utc_claim","expires_utc_claim","issuer_nonce_b64",
                  "signature_b64"},"ISSUE_SCHEMA_INVALID")
    if issue["schema"]!="AETHER-333/signed-issuance-v1":fail("ISSUE_SCHEMA_VERSION")
    signature(pub,issue)
    if (issue["challenge_id"]!=plan["expected_challenge_id"] or
        issue["challenge_id"]==prior["challenge_id"] or
        issue["issuer_identity_claim"]!=plan["issuer_identity_claim"] or
        issue["source332_plan_sha256"]!=sha(p332) or
        issue["response_hashes_sha256"]!=sha(c332["signed_responses"]) or
        issue["challenge_batch_sha256"]!=p332["challenge_batch_sha256"] or
        issue["source330_capture_sha256"]!=sha(p330) or
        issue["prior_checkpoint_sha256"]!=sha(prior) or
        issue["prior_sequence"]!=prior["sequence"] or
        issue["sequence"]!=prior["sequence"]+1):
        fail("ISSUER_ANCESTRY_OR_REPLAY_CHANGED")
    if not isinstance(issue["challenge_id"],str) or not re.fullmatch("[A-Za-z0-9_-]{12,128}",issue["challenge_id"]):
        fail("CHALLENGE_ID_INVALID")
    try:nonce=base64.b64decode(issue["issuer_nonce_b64"],validate=True)
    except (ValueError,TypeError) as ex:raise ValueError("ISSUER_NONCE_INVALID") from ex
    if len(nonce)!=32 or nonce in [
        base64.b64decode(t["challenge_nonce_b64"],validate=True) for t in p332["targets"]]:
        fail("ISSUER_NONCE_REUSED_OR_INVALID")
    issued=utc(issue["issued_utc_claim"]);expiry=utc(issue["expires_utc_claim"])
    if not utc(prior["observed_utc_claim"])<=issued<expiry:
        fail("ISSUE_TIME_ORDER_CLAIMS_INVALID")
    if (expiry-issued).total_seconds()>plan["max_window_seconds"]:
        fail("CHALLENGE_WINDOW_EXCESSIVE")
    # Explicitly do not call the wall clock or claim expiry is externally verified.
    return {**HOLD,"issuer_signature_matches_pinned_key":True,
            "challenge_window_claims_consistent":True,
            "challenge_sequence":issue["sequence"],
            "issuance_sha256":sha(issue),
            "reasons":["ISSUER_KEY_AND_PRIOR_RECEIPT_ARE_CALLER_SUPPLIED",
                       "SIGNED_ISSUE_EXPIRY_TIMES_HAVE_NO_EXTERNAL_CLOCK_ATTESTATION",
                       "ADMINISTRATOR_KEYS_MAY_SHARE_A_COMMON_CONTROLLER",
                       "ISSUANCE_SIGNED_AFTER_RESPONSES_DOES_NOT_PROVE_CHALLENGE_ORDER"]}
def qualify(plan,pin,p332,c332,p330,c330,prior,issue,p331,c331,p329,root328,
            baseline,receipts,baseline_pin,rootpin,p327,p325,p326,bundles,
            capture326,witness327,pub327,statements328,pubkeys328):
    checked=check(plan,pin,p332,c332,c330,issue,prior)
    frozen=qualify332(p332,sha(p332),p331,c331,p330,c330,c332,p329,
                      root328,baseline,receipts,baseline_pin,rootpin,p327,p325,
                      p326,bundles,capture326,witness327,pub327,statements328,pubkeys328)
    if frozen["frozen_331_chain_requalified"] is not True:fail("FROZEN_332_CHAIN_FAILED")
    return {**checked,"frozen_332_chain_requalified":True}
def main():
    ap=argparse.ArgumentParser()
    names=("plan","source332-plan","responses332","source330-plan","capture330","prior333","issuance333",
           "source331-plan","record331","source329-plan","root328","prior329",
           "receipts329","plan327","plan325","plan326","bundles","capture326",
           "witness327","pub327","statements328","pubkeys328")
    for n in names:ap.add_argument("--"+n,type=Path,required=True)
    for n in ("plan-sha256","external-baseline-sha256","root328-sha256"):
        ap.add_argument("--"+n,required=True)
    a=ap.parse_args()
    try:
        def j(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        result=qualify(j("plan"),a.plan_sha256,j("source332-plan"),j("responses332"),
             j("source330-plan"),j("capture330"),j("prior333"),j("issuance333"),j("source331-plan"),
             j("record331"),j("source329-plan"),j("root328"),j("prior329"),
             j("receipts329"),a.external_baseline_sha256,a.root328_sha256,
             j("plan327"),j("plan325"),j("plan326"),j("bundles"),j("capture326"),
             j("witness327"),a.pub327.read_text(),j("statements328"),
             [Path(v).read_text() for v in j("pubkeys328")])
    except (OSError,ValueError,KeyError,TypeError) as ex:
        result={**HOLD,"reasons":["REJECTED:"+type(ex).__name__+":"+str(ex)[:140]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
