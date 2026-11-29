#!/usr/bin/env python3
"""AETHER-342-RS: separately signed registration and response-custody evidence.

An offline verifier cannot independently prove when registration happened,
that witness private keys are separately held, or that time is authenticated.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"341"))
from trust_root_challenge import verify as verify341,qualify as qualify341,sha,rawsha,time,public_key
from rotated_key_custody import canon
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "registered_challenge_claims_match":False,
 "two_transport_receipts_match":False,
 "external_registration_independently_authenticated":False,
 "independent_witness_key_custody_verified":False,
 "trusted_challenge_response_chronology_verified":False,
 "beneficial_controller_independence_verified":False,
 "aws_key_origin_independently_authenticated":False}
def fail(reason):raise ValueError(reason)
def strict(value,fields,reason):
    if not isinstance(value,dict) or set(value)!=set(fields):fail(reason)
def decode(value):
    try:return base64.b64decode(value,validate=True)
    except (TypeError,ValueError) as exc:raise ValueError("BASE64_INVALID") from exc
def signature(record,pem,label):
    sig=decode(record["signature_b64"])
    if len(sig)!=64:fail(label+"_SIGNATURE_LENGTH_INVALID")
    try:public_key(pem).verify(sig,canon({k:v for k,v in record.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError(label+"_SIGNATURE_INVALID") from exc
def validate(plan,pin,p341,challenge,answers,p340,r340,registration,transports):
    strict(plan,{"schema","source341_plan_sha256","source341_challenge_sha256",
      "source341_answers_sha256","source340_plan_sha256","source340_receipts_sha256",
      "observer_id","observer_controller_claim","observer_pem","observer_key_sha256",
      "transport_witnesses","expected_registration_sequence",
      "expected_transport_sequences","prior_registration_sha256"},
      "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-342/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for key,obj in (("source341_plan_sha256",p341),("source341_challenge_sha256",challenge),
      ("source341_answers_sha256",answers),("source340_plan_sha256",p340),
      ("source340_receipts_sha256",r340)):
        if plan[key]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+key)
    if not isinstance(plan["observer_pem"],str) or rawsha(plan["observer_pem"].encode())!=plan["observer_key_sha256"]:
        fail("OBSERVER_KEY_PIN_CHANGED")
    public_key(plan["observer_pem"])
    source_keys={p341["trust_root_key_sha256"]}|{x["public_key_sha256"] for x in p340["custodians"]}
    source_controllers={p341["trust_root_controller_claim"]}|{x["controller_claim"] for x in p340["custodians"]}
    if plan["observer_key_sha256"] in source_keys:fail("OBSERVER_REUSES_SOURCE_KEY")
    if plan["observer_controller_claim"] in source_controllers:fail("OBSERVER_CONTROLLER_REUSED")
    witnesses=plan["transport_witnesses"]
    if not isinstance(witnesses,list) or len(witnesses)!=2:fail("TWO_WITNESSES_REQUIRED")
    ids=set();controllers={plan["observer_controller_claim"]};keys=source_keys|{plan["observer_key_sha256"]}
    for w in witnesses:
        strict(w,{"witness_id","controller_claim","public_key_pem","public_key_sha256"},
               "WITNESS_SCHEMA_INVALID")
        for k in ("witness_id","controller_claim"):
            if not isinstance(w[k],str) or re.fullmatch(r"[A-Za-z0-9._:-]{4,128}",w[k]) is None:
                fail("WITNESS_CLAIM_INVALID")
        if w["witness_id"] in ids:fail("WITNESS_ID_REUSED")
        ids.add(w["witness_id"])
        if w["controller_claim"] in controllers|source_controllers:fail("WITNESS_CONTROLLER_REUSED")
        controllers.add(w["controller_claim"])
        if not isinstance(w["public_key_pem"],str) or rawsha(w["public_key_pem"].encode())!=w["public_key_sha256"]:
            fail("WITNESS_KEY_PIN_CHANGED")
        public_key(w["public_key_pem"])
        if w["public_key_sha256"] in keys:fail("WITNESS_KEY_REUSED")
        keys.add(w["public_key_sha256"])
    if (type(plan["expected_registration_sequence"]) is not int or
        plan["expected_registration_sequence"]<=challenge["sequence"] or
        plan["expected_transport_sequences"]!=[
            plan["expected_registration_sequence"]+1,plan["expected_registration_sequence"]+2]):
        fail("SEQUENCE_POLICY_INVALID")
    if not isinstance(plan["prior_registration_sha256"],str) or re.fullmatch("[a-f0-9]{64}",plan["prior_registration_sha256"]) is None:
        fail("PRIOR_REGISTRATION_PIN_INVALID")
    strict(registration,{"schema","observer_id","controller_claim","challenge_sha256",
        "prior_registration_sha256","receipt_head_sha256","sequence",
        "registration_utc_claim","nonce_b64","signature_b64"},
        "REGISTRATION_SCHEMA_INVALID")
    if registration["schema"]!="AETHER-342/signed-registration-v1":fail("REGISTRATION_VERSION_INVALID")
    signature(registration,plan["observer_pem"],"REGISTRATION")
    if (registration["observer_id"]!=plan["observer_id"] or
        registration["controller_claim"]!=plan["observer_controller_claim"] or
        registration["challenge_sha256"]!=sha(challenge) or
        registration["prior_registration_sha256"]!=plan["prior_registration_sha256"] or
        registration["receipt_head_sha256"]!=sha(r340[-1]) or
        type(registration["sequence"]) is not int or
        registration["sequence"]!=plan["expected_registration_sequence"]):
        fail("REGISTRATION_ANCESTRY_OR_REPLAY_CHANGED")
    nonces=set();n=decode(registration["nonce_b64"])
    if len(n)!=32:fail("NONCE_LENGTH_INVALID")
    nonces.add(n)
    registered=time(registration["registration_utc_claim"])
    if not time(challenge["issued_utc_claim"])<=registered<time(answers[0]["response_utc_claim"]):
        fail("REGISTRATION_TIME_ORDER_CLAIM_INVALID")
    if not isinstance(transports,list) or len(transports)!=2:fail("TWO_TRANSPORT_RECEIPTS_REQUIRED")
    predecessor=sha(registration);previous_time=registered
    for i,(w,r) in enumerate(zip(witnesses,transports)):
        strict(r,{"schema","witness_id","controller_claim","challenge_sha256",
            "answer_sha256","registration_sha256","previous_receipt_sha256",
            "sequence","observed_utc_claim","nonce_b64","signature_b64"},
            "TRANSPORT_SCHEMA_INVALID")
        if r["schema"]!="AETHER-342/signed-transport-v1":fail("TRANSPORT_VERSION_INVALID")
        signature(r,w["public_key_pem"],"TRANSPORT_"+str(i))
        if (r["witness_id"]!=w["witness_id"] or r["controller_claim"]!=w["controller_claim"] or
            r["challenge_sha256"]!=sha(challenge) or r["answer_sha256"]!=sha(answers[i]) or
            r["registration_sha256"]!=sha(registration) or
            r["previous_receipt_sha256"]!=predecessor or
            type(r["sequence"]) is not int or r["sequence"]!=plan["expected_transport_sequences"][i]):
            fail("TRANSPORT_ANCESTRY_OR_REPLAY_CHANGED:"+str(i))
        nonce=decode(r["nonce_b64"])
        if len(nonce)!=32 or nonce in nonces:fail("TRANSPORT_NONCE_REUSED_OR_INVALID")
        nonces.add(nonce)
        observed=time(r["observed_utc_claim"])
        if not previous_time<observed<=time(challenge["expires_utc_claim"]):
            fail("TRANSPORT_TIME_ORDER_CLAIM_INVALID")
        if observed<time(answers[i]["response_utc_claim"]):
            fail("TRANSPORT_BEFORE_ANSWER_CLAIM")
        previous_time=observed;predecessor=sha(r)
    return {"registration_sha256":sha(registration),"transport_head_sha256":predecessor}
def verify(plan,pin,p341,p340,p339,p338,c338,manifest,prior,checkpoint,
           r340,external_pin,challenge,answers,registration,transports):
    matched=validate(plan,pin,p341,challenge,answers,p340,r340,registration,transports)
    earlier=verify341(p341,sha(p341),p340,p339,p338,c338,manifest,prior,
                      checkpoint,r340,external_pin,challenge,answers)
    if earlier["custodian_challenge_responses_matched"] is not True:
        fail("FROZEN_341_REJECTED")
    return {**HOLD,**matched,"registered_challenge_claims_match":True,
            "two_transport_receipts_match":True,
            "reasons":["OBSERVER_AND_TRANSPORT_KEYS_ARE_CALLER_SUPPLIED",
              "PRE_RESPONSE_REGISTRATION_TIME_IS_A_SELF_REPORTED_CLAIM",
              "DIFFERENT_KEYS_AND_CONTROLLER_LABELS_DO_NOT_PROVE_INDEPENDENCE",
              "NO_TRUSTED_REMOTE_PRECOMMITMENT_OR_PROVEN_EXTERNAL_CLOCK"]}
def qualify(plan,pin,p341,p340,p339,p338,c338,manifest,prior,checkpoint,
            r340,external_pin,challenge,answers,registration,transports,
            bundle,archive,p337):
    ancestor=qualify341(p341,sha(p341),p340,p339,p338,c338,manifest,prior,
                        checkpoint,r340,external_pin,challenge,answers,bundle,archive,p337)
    if ancestor["frozen_340_requalified"] is not True:fail("FROZEN_341_QUALIFICATION_FAILED")
    result=verify(plan,pin,p341,p340,p339,p338,c338,manifest,prior,checkpoint,
                  r340,external_pin,challenge,answers,registration,transports)
    return {**result,"frozen_341_requalified":True}
def main():
    p=argparse.ArgumentParser()
    names=("plan342","plan341","plan340","plan339","plan338","capture338","rotation339",
           "prior339","checkpoint339","receipts340","challenge341","answers341",
           "registration342","transport342","bundle312","archive336","plan337")
    for n in names:p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def data(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        x=[data(n) for n in names]
        result=qualify(x[0],a.plan_sha256,*x[1:10],a.external_prior_sha256,*x[10:])
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:160]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
