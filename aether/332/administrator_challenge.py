#!/usr/bin/env python3
"""AETHER-332-RS — distinct administrator challenge/response evidence.

Offline, fail-closed. Two signed responses to separately pinned challenge
nonces DO NOT prove independent humans, key custody, nonce source or time.
Every path preserves HOLD and zero physical authority.
"""
import argparse,base64,hashlib,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"331"))
from organizational_control_ancestry import qualify as qualify331,verify_saved as verify331,sha,canon
SCHEMA="AETHER-332/admin-challenge-v1"
RESPONSE_SCHEMA="AETHER-332/signed-response-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"two_challenge_signatures_match":False,
 "challenge_issuer_independently_authenticated":False,
 "administrators_independently_verified":False,
 "credential_custody_independently_verified":False,
 "freshness_independently_verified":False,
 "external_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def strict(obj,fields,reason):
    if not isinstance(obj,dict) or set(obj)!=set(fields):fail(reason)
def hex64(v):return isinstance(v,str) and re.fullmatch("[a-f0-9]{64}",v) is not None
def digest(raw):return hashlib.sha256(raw).hexdigest()
def b64(v):
    try:return base64.b64decode(v,validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("BASE64_INVALID") from exc
def ed25519(pem):
    if not isinstance(pem,str):fail("KEY_PEM_INVALID")
    try:key=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError) as exc:raise ValueError("KEY_PEM_INVALID") from exc
    if not isinstance(key,Ed25519PublicKey):fail("KEY_TYPE_INVALID")
    return key
def validate(plan,pin,p331,c331,p330,c330):
    strict(plan,{"schema","source331_plan_sha256","source331_record_sha256",
                "source330_plan_sha256","source330_capture_sha256",
                "challenge_issuer_claim","challenge_batch_sha256",
                "targets"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-332/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for name,source in (("source331_plan_sha256",p331),("source331_record_sha256",c331),
                        ("source330_plan_sha256",p330),("source330_capture_sha256",c330)):
        if plan[name]!=sha(source):fail("FROZEN_SOURCE_CHANGED:"+name)
    if not isinstance(plan["challenge_issuer_claim"],str) or not plan["challenge_issuer_claim"]:
        fail("ISSUER_CLAIM_INVALID")
    if not hex64(plan["challenge_batch_sha256"]):fail("BATCH_PIN_INVALID")
    targets=plan["targets"]
    if not isinstance(targets,list) or len(targets)!=2:fail("TWO_CHALLENGE_TARGETS_REQUIRED")
    if not isinstance(c331.get("observations"),list) or len(c331["observations"])!=2:
        fail("SOURCE331_OBSERVATIONS_MISSING")
    keys=set();nonces=set();controllers=set();accounts=set()
    for i,t in enumerate(targets):
        strict(t,{"account","organization_id","controller_claim","public_key_pem",
                   "public_key_sha256","challenge_nonce_b64","highwater_sha256",
                   "issuer_claim"},"TARGET_SCHEMA_INVALID")
        prior=p331["targets"][i]
        if (t["account"],t["organization_id"],t["controller_claim"])!=(
             prior["account"],prior["organization_id"],prior["management_account_id"]):
            fail("ADMIN_ANCESTRY_MISMATCH")
        if t["issuer_claim"]!=plan["challenge_issuer_claim"]:fail("ISSUER_MISMATCH")
        if not isinstance(t["public_key_pem"],str) or digest(t["public_key_pem"].encode())!=t["public_key_sha256"]:
            fail("ADMIN_PUBLIC_KEY_PIN_CHANGED")
        ed25519(t["public_key_pem"])
        nonce=b64(t["challenge_nonce_b64"])
        if len(nonce)!=32:fail("CHALLENGE_NONCE_NOT_256_BITS")
        if not hex64(t["highwater_sha256"]) or t["highwater_sha256"]!=sha(c330):
            fail("HIGHWATER_CAPTURE_CHANGED")
        if t["public_key_sha256"] in keys:fail("ADMIN_KEY_REUSED")
        if nonce in nonces:fail("CHALLENGE_NONCE_REUSED")
        if t["controller_claim"] in controllers or t["account"] in accounts:
            fail("CONTROLLER_OR_ACCOUNT_REUSED")
        keys.add(t["public_key_sha256"]);nonces.add(nonce)
        controllers.add(t["controller_claim"]);accounts.add(t["account"])
    # The batch SHA is supplied and pinned separately. Its issuer's independence
    # is not established merely by a hash or signature.
    body=[{"account":t["account"],"nonce_b64":t["challenge_nonce_b64"],
           "highwater_sha256":t["highwater_sha256"]} for t in targets]
    if sha(body)!=plan["challenge_batch_sha256"]:fail("CHALLENGE_BATCH_CHANGED")
def verify_response(plan,pin,index,response):
    t=plan["targets"][index]
    strict(response,{"schema","plan_sha256","account","organization_id",
                     "controller_claim","issuer_claim","challenge_nonce_b64",
                     "highwater_sha256","challenge_batch_sha256",
                     "signature_b64"},"RESPONSE_SCHEMA_INVALID")
    if (response["schema"]!=RESPONSE_SCHEMA or response["plan_sha256"]!=pin or
        response["account"]!=t["account"] or response["organization_id"]!=t["organization_id"] or
        response["controller_claim"]!=t["controller_claim"] or
        response["issuer_claim"]!=t["issuer_claim"] or
        response["challenge_nonce_b64"]!=t["challenge_nonce_b64"] or
        response["highwater_sha256"]!=t["highwater_sha256"] or
        response["challenge_batch_sha256"]!=plan["challenge_batch_sha256"]):
        fail("SIGNED_RESPONSE_BINDING_CHANGED:"+str(index))
    body={k:v for k,v in response.items() if k!="signature_b64"}
    signature=b64(response["signature_b64"])
    if len(signature)!=64:fail("ADMIN_SIGNATURE_LENGTH_INVALID")
    try:ed25519(t["public_key_pem"]).verify(signature,canon(body))
    except InvalidSignature as exc:raise ValueError("ADMIN_SIGNATURE_INVALID:"+str(index)) from exc
def verify_saved(plan,pin,p331,c331,p330,c330,responses):
    validate(plan,pin,p331,c331,p330,c330)
    checked331=verify331(p331,sha(p331),p330,c330,c331)
    if checked331["organization_claims_nonoverlapping"] is not True:
        fail("SOURCE331_ORGANIZATION_PARITY_FAILED")
    strict(responses,{"schema","plan_sha256","signed_responses"},"CAPTURE_SCHEMA_INVALID")
    if responses["schema"]!=SCHEMA or responses["plan_sha256"]!=pin:
        fail("CAPTURE_PLAN_CHANGED")
    rows=responses["signed_responses"]
    if not isinstance(rows,list) or len(rows)!=2:fail("TWO_SIGNED_RESPONSES_REQUIRED")
    for i,r in enumerate(rows):verify_response(plan,pin,i,r)
    return {**HOLD,"two_challenge_signatures_match":True,
            "source331_organizational_claims_match":True,
            "response_hashes":[sha(r) for r in rows],
            "reasons":["CHALLENGE_NONCES_HAVE_NO_AUTHENTICATED_ISSUANCE_TIME",
                       "TWO_KEYS_MAY_BE_CONTROLLED_BY_ONE_OPERATOR",
                       "MANAGER_ACCOUNT_IDS_NOT_BENEFICIAL_CONTROL_EVIDENCE",
                       "SAVED_RESPONSES_NOT_INDEPENDENT_PROVIDER_CUSTODY"]}
def qualify(plan,pin,p331,c331,p330,c330,responses,p329,root328,prior,receipts,
            baseline_pin,root328pin,p327,p325,p326,bundles,capture326,
            witness327,pub327,statements328,pubkeys328):
    checked=verify_saved(plan,pin,p331,c331,p330,c330,responses)
    source=qualify331(p331,sha(p331),p330,c330,c331,p329,root328,prior,receipts,
                      baseline_pin,root328pin,p327,p325,p326,bundles,capture326,
                      witness327,pub327,statements328,pubkeys328)
    if source["frozen_330_chain_requalified"] is not True:
        fail("FROZEN_331_CHAIN_FAILED")
    return {**checked,"frozen_331_chain_requalified":True}
def main():
    p=argparse.ArgumentParser()
    names=("plan","source331-plan","record331","source330-plan","capture330","responses",
           "source329-plan","root328","prior","receipts","plan327","plan325","plan326",
           "bundles","capture326","witness327","pub327","statements328","pubkeys328")
    for name in names:p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-baseline-sha256",required=True)
    p.add_argument("--root328-sha256",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        public_keys=[Path(v).read_text() for v in load("pubkeys328")]
        outcome=qualify(load("plan"),a.plan_sha256,load("source331-plan"),load("record331"),
                        load("source330-plan"),load("capture330"),load("responses"),
                        load("source329-plan"),load("root328"),load("prior"),load("receipts"),
                        a.external_baseline_sha256,a.root328_sha256,load("plan327"),
                        load("plan325"),load("plan326"),load("bundles"),load("capture326"),
                        load("witness327"),a.pub327.read_text(),load("statements328"),public_keys)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        outcome={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:140]]}
    print(json.dumps(outcome,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
