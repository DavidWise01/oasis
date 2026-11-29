#!/usr/bin/env python3
"""AETHER-341-RS — pinned trust-root challenge and two custodian answers.

All signatures and times are supplied evidence. A caller-selected trust root
does not establish independent custody or real-world challenge freshness.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"340"))
from dual_custody_highwater import verify as verify340,qualify as qualify340,sha,rawsha,time,public_key
from rotated_key_custody import canon
SCHEMA="AETHER-341/challenge-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"trust_root_signature_matched":False,
      "custodian_challenge_responses_matched":False,
      "trust_root_independently_authenticated":False,
      "custodians_independently_controlled":False,
      "fresh_challenge_externally_verified":False,
      "authenticated_elapsed_time_verified":False,
      "external_custody_verified":False}
def reject(s):raise ValueError(s)
def strict(x,fields,s):
    if not isinstance(x,dict) or set(x)!=set(fields):reject(s)
def decode(v):
    try:return base64.b64decode(v,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
def signed(x,pem,tag):
    payload={k:v for k,v in x.items() if k!="signature_b64"}
    sig=decode(x["signature_b64"])
    if len(sig)!=64:reject(tag+"_SIGNATURE_LENGTH_INVALID")
    try:public_key(pem).verify(sig,canon(payload))
    except InvalidSignature as e:raise ValueError(tag+"_SIGNATURE_INVALID") from e
def validate(plan,pin,p340,r340,challenge,answers):
    strict(plan,{"schema","source340_plan_sha256","source340_receipts_sha256",
      "trust_root_pem","trust_root_key_sha256","trust_root_controller_claim",
      "expected_challenge_id","expected_previous_challenge_sha256",
      "minimum_challenge_sequence","max_window_seconds"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!=SCHEMA or sha(plan)!=pin:reject("PLAN_PIN_CHANGED")
    if plan["source340_plan_sha256"]!=sha(p340) or plan["source340_receipts_sha256"]!=sha(r340):
        reject("FROZEN_340_SOURCE_CHANGED")
    if not isinstance(plan["trust_root_pem"],str) or rawsha(plan["trust_root_pem"].encode())!=plan["trust_root_key_sha256"]:
        reject("TRUST_ROOT_KEY_PIN_CHANGED")
    public_key(plan["trust_root_pem"])
    if plan["trust_root_key_sha256"] in [c["public_key_sha256"] for c in p340["custodians"]]:
        reject("TRUST_ROOT_REUSES_CUSTODIAN_KEY")
    if (not isinstance(plan["trust_root_controller_claim"],str) or
        plan["trust_root_controller_claim"] in [c["controller_claim"] for c in p340["custodians"]]):
        reject("TRUST_ROOT_CONTROLLER_REUSED")
    if type(plan["max_window_seconds"]) is not int or not 1<=plan["max_window_seconds"]<=900:
        reject("CHALLENGE_WINDOW_POLICY_INVALID")
    strict(challenge,{"schema","challenge_id","plan_sha256","receipt_head_sha256",
      "previous_challenge_sha256","sequence","controller_claim",
      "issued_utc_claim","expires_utc_claim","nonce_b64","signature_b64"},
      "CHALLENGE_SCHEMA_INVALID")
    if challenge["schema"]!="AETHER-341/signed-challenge-v1":
        reject("CHALLENGE_VERSION_INVALID")
    signed(challenge,plan["trust_root_pem"],"TRUST_ROOT")
    if (challenge["challenge_id"]!=plan["expected_challenge_id"] or
        challenge["plan_sha256"]!=pin or
        challenge["receipt_head_sha256"]!=sha(r340[-1]) or
        challenge["previous_challenge_sha256"]!=plan["expected_previous_challenge_sha256"] or
        challenge["controller_claim"]!=plan["trust_root_controller_claim"] or
        type(challenge["sequence"]) is not int or
        challenge["sequence"]!=plan["minimum_challenge_sequence"]):
        reject("CHALLENGE_BINDING_OR_REPLAY_CHANGED")
    nonce=decode(challenge["nonce_b64"])
    if len(nonce)!=32:reject("CHALLENGE_NONCE_LENGTH_INVALID")
    issued=time(challenge["issued_utc_claim"]);expires=time(challenge["expires_utc_claim"])
    if (not issued<expires or
        (expires-issued).total_seconds()>plan["max_window_seconds"] or
        issued<time(r340[-1]["observed_utc_claim"])):
        reject("CHALLENGE_TIME_CLAIM_INVALID")
    if not isinstance(answers,list) or len(answers)!=2:
        reject("TWO_CUSTODIAN_ANSWERS_REQUIRED")
    nonces={nonce}
    for i,(custodian,response) in enumerate(zip(p340["custodians"],answers)):
        strict(response,{"schema","challenge_sha256","custodian_id","controller_claim",
            "highwater_head_sha256","response_sequence","response_utc_claim",
            "nonce_b64","signature_b64"},"ANSWER_SCHEMA_INVALID")
        signed(response,custodian["public_key_pem"],"CUSTODIAN_"+str(i))
        if (response["schema"]!="AETHER-341/signed-answer-v1" or
            response["challenge_sha256"]!=sha(challenge) or
            response["custodian_id"]!=custodian["custodian_id"] or
            response["controller_claim"]!=custodian["controller_claim"] or
            response["highwater_head_sha256"]!=sha(r340[-1]) or
            type(response["response_sequence"]) is not int or
            response["response_sequence"]!=challenge["sequence"]+i+1):
            reject("CUSTODIAN_ANSWER_BINDING_CHANGED:"+str(i))
        n=decode(response["nonce_b64"])
        if len(n)!=32 or n in nonces:reject("CUSTODIAN_NONCE_REPLAY_OR_INVALID")
        nonces.add(n)
        timestamp=time(response["response_utc_claim"])
        if not issued<timestamp<=expires:reject("ANSWER_TIME_CLAIM_OUTSIDE_WINDOW")
        if i and timestamp<=time(answers[i-1]["response_utc_claim"]):
            reject("ANSWER_TIME_ORDER_CHANGED")
    return {"challenge_sha256":sha(challenge),"answer_hashes":[sha(x) for x in answers]}
def verify(plan,pin,p340,p339,p338,c338,manifest,prior,checkpoint,r340,
           external_pin,challenge,answers):
    matched=validate(plan,pin,p340,r340,challenge,answers)
    frozen=verify340(p340,sha(p340),p339,p338,c338,manifest,prior,checkpoint,r340,external_pin)
    if frozen["two_custodian_signatures_consistent"] is not True:
        reject("FROZEN_340_REJECTED")
    return {**HOLD,**matched,"trust_root_signature_matched":True,
      "custodian_challenge_responses_matched":True,
      "reasons":["TRUST_ROOT_KEY_AND_PRIOR_CHALLENGE_PIN_ARE_CALLER_SUPPLIED",
         "TWO_CUSTODIAN_KEYS_CAN_BE_HELD_BY_SAME_OPERATOR",
         "CHALLENGE_AND_RESPONSE_CLOCKS_ARE_UNAUTHENTICATED_CLAIMS",
         "NO_INDEPENDENT_RECEIPT_TRANSPORT_OR_KEY_CUSTODY_ATTESTATION"]}
def qualify(plan,pin,p340,p339,p338,c338,manifest,prior,checkpoint,r340,
            external_pin,challenge,answers,bundle,archive,p337):
    ancestor=qualify340(p340,sha(p340),p339,p338,c338,manifest,prior,checkpoint,
                        r340,external_pin,bundle,archive,p337)
    if ancestor["frozen_339_requalified"] is not True:reject("FROZEN_340_QUALIFICATION_FAILED")
    result=verify(plan,pin,p340,p339,p338,c338,manifest,prior,checkpoint,r340,
                  external_pin,challenge,answers)
    return {**result,"frozen_340_requalified":True}
def main():
    p=argparse.ArgumentParser()
    names=("plan341","plan340","plan339","plan338","capture338","rotation339",
           "prior339","checkpoint339","receipts340","challenge341","answers341",
           "bundle312","archive336","plan337")
    for name in names:p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def read(k):return json.loads(getattr(a,k.replace("-","_")).read_bytes())
        x=[read(k) for k in names]
        result=qualify(x[0],a.plan_sha256,*x[1:9],a.external_prior_sha256,
                       x[9],x[10],*x[11:])
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
