#!/usr/bin/env python3
"""AETHER-334-RS: pre-issuance registration and transport receipt ordering.

Offline observations only. Registration and response transport times are
claimed, NOT independently authenticated. Never promotes control or authority.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"333"))
from signed_challenge_issuance import check as check333,sha,canon,utc
SCHEMA="AETHER-334/preissued-transport-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"pre_issuance_and_transport_claims_correlate":False,
 "issuer_independently_authenticated":False,"administrator_independence_verified":False,
 "remote_transport_origin_verified":False,"trusted_chronology_verified":False,
 "external_highwater_custody_verified":False}
def fail(message):raise ValueError(message)
def exact(obj,keys,label):
    if not isinstance(obj,dict) or set(obj)!=set(keys):fail(label+"_SCHEMA_INVALID")
def hx(value):return isinstance(value,str) and re.fullmatch("[a-f0-9]{64}",value) is not None
def checked_signature(payload,pem,label):
    if not isinstance(pem,str):fail(label+"_PEM_MISSING")
    try:
        key=serialization.load_pem_public_key(pem.encode())
        sig=base64.b64decode(payload["signature_b64"],validate=True)
    except (TypeError,ValueError,KeyError) as exc:raise ValueError(label+"_KEY_OR_SIGNATURE_INVALID") from exc
    if not isinstance(key,Ed25519PublicKey) or len(sig)!=64:fail(label+"_KEY_OR_SIGNATURE_INVALID")
    try:key.verify(sig,canon({k:v for k,v in payload.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError(label+"_SIGNATURE_INVALID") from exc
def validate(plan,pin,p333,issue,p332,responses,c330,prior):
    exact(plan,{"schema","source333_plan_sha256","source333_issue_sha256",
                "source332_plan_sha256","source332_responses_sha256",
                "source330_capture_sha256","prior_checkpoint_sha256",
                "registration_key_pem","registration_key_sha256",
                "transport_key_pems","transport_key_sha256s",
                "expected_registration_sequence","expected_receipt_sequences"},
          "PLAN")
    if plan["schema"]!="AETHER-334/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for field,obj in (("source333_plan_sha256",p333),("source333_issue_sha256",issue),
                      ("source332_plan_sha256",p332),("source332_responses_sha256",responses),
                      ("source330_capture_sha256",c330),("prior_checkpoint_sha256",prior)):
        if plan[field]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+field)
    if (plan["registration_key_pem"]!=p333["issuer_key_pem"] or
        sha(plan["registration_key_pem"])!=plan["registration_key_sha256"]):
        fail("ISSUER_KEY_PIN_CHANGED")
    pems=plan["transport_key_pems"]; pins=plan["transport_key_sha256s"]
    if not isinstance(pems,list) or len(pems)!=2 or not isinstance(pins,list) or len(pins)!=2:
        fail("TWO_TRANSPORT_KEYS_REQUIRED")
    if [sha(x) for x in pems]!=pins or len(set(pins))!=2 or plan["registration_key_sha256"] in pins:
        fail("TRANSPORT_KEYS_REUSED_OR_REPINNED")
    if type(plan["expected_registration_sequence"]) is not int or plan["expected_registration_sequence"]<1:
        fail("REGISTRATION_SEQUENCE_INVALID")
    if (not isinstance(plan["expected_receipt_sequences"],list) or
        plan["expected_receipt_sequences"]!=[
            plan["expected_registration_sequence"]+1,plan["expected_registration_sequence"]+2]):
        fail("TRANSPORT_SEQUENCES_INVALID")
def check(plan,pin,p333,issue,p332,responses,c330,prior,registration,transport):
    validate(plan,pin,p333,issue,p332,responses,c330,prior)
    check333(p333,sha(p333),p332,responses,c330,issue,prior)
    exact(registration,{"schema","challenge_id","issuer_nonce_b64",
                        "challenge_batch_sha256","source330_capture_sha256",
                        "prior_checkpoint_sha256","issued_utc_claim","expires_utc_claim",
                        "sequence","registration_utc_claim","response_hashes_sha256",
                        "signature_b64"},"REGISTRATION")
    if registration["schema"]!="AETHER-334/signed-registration-v1":fail("REGISTRATION_VERSION")
    checked_signature(registration,plan["registration_key_pem"],"REGISTRATION")
    if (registration["challenge_id"]!=issue["challenge_id"] or
        registration["issuer_nonce_b64"]!=issue["issuer_nonce_b64"] or
        registration["challenge_batch_sha256"]!=p332["challenge_batch_sha256"] or
        registration["source330_capture_sha256"]!=sha(c330) or
        registration["prior_checkpoint_sha256"]!=sha(prior) or
        registration["issued_utc_claim"]!=issue["issued_utc_claim"] or
        registration["expires_utc_claim"]!=issue["expires_utc_claim"] or
        registration["sequence"]!=plan["expected_registration_sequence"] or
        registration["response_hashes_sha256"]!=sha(responses["signed_responses"])):
        fail("REGISTRATION_ANCESTRY_CHANGED")
    issued=utc(issue["issued_utc_claim"]); expires=utc(issue["expires_utc_claim"])
    when=utc(registration["registration_utc_claim"])
    if not issued<=when<expires:fail("REGISTRATION_OUTSIDE_WINDOW")
    if not isinstance(transport,list) or len(transport)!=2:fail("TWO_RECEIPTS_REQUIRED")
    prior_hash=sha(registration);prev_time=when
    for i,row in enumerate(transport):
        exact(row,{"schema","challenge_id","account","response_sha256",
                   "registration_sha256","previous_transport_sha256",
                   "transport_sequence","observed_utc_claim","storage_version_claim",
                   "signature_b64"},"TRANSPORT")
        checked_signature(row,plan["transport_key_pems"][i],"TRANSPORT_"+str(i))
        if (row["schema"]!="AETHER-334/signed-transport-v1" or
            row["challenge_id"]!=issue["challenge_id"] or
            row["account"]!=p332["targets"][i]["account"] or
            row["response_sha256"]!=sha(responses["signed_responses"][i]) or
            row["registration_sha256"]!=sha(registration) or
            row["previous_transport_sha256"]!=prior_hash or
            row["transport_sequence"]!=plan["expected_receipt_sequences"][i]):
            fail("TRANSPORT_ANCESTRY_OR_REPLAY_CHANGED:"+str(i))
        observed=utc(row["observed_utc_claim"])
        if not prev_time<observed<=expires:fail("TRANSPORT_ORDER_OR_EXPIRY_CLAIM_CHANGED")
        if not isinstance(row["storage_version_claim"],str) or row["storage_version_claim"] in ("","null"):
            fail("VERSIONED_STORAGE_CLAIM_MISSING")
        prior_hash=sha(row);prev_time=observed
    return {**HOLD,"pre_issuance_and_transport_claims_correlate":True,
            "registration_sha256":sha(registration),"transport_head_sha256":prior_hash,
            "reasons":["REGISTRATION_AND_TRANSPORT_TIMESTAMPS_NOT_AUTHENTICATED",
                       "SIGNED_333_ENVELOPE_STILL_CONTAINS_RESPONSE_HASHES",
                       "PROTOCOL_CANNOT_PROVE_ISSUANCE_PRECEDED_RESPONSES",
                       "TWO_TRANSPORT_KEYS_COULD_SHARE_OPERATOR_CONTROL"]}
def main():
    p=argparse.ArgumentParser()
    for name in ("plan","source333-plan","issue333","source332-plan",
                 "responses332","capture330","prior333","registration334",
                 "transport334"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    args=p.parse_args()
    try:
        def read(name):return json.loads(getattr(args,name.replace("-","_")).read_bytes())
        result=check(read("plan"),args.plan_sha256,read("source333-plan"),
                     read("issue333"),read("source332-plan"),read("responses332"),
                     read("capture330"),read("prior333"),read("registration334"),
                     read("transport334"))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:140]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
