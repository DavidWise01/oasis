#!/usr/bin/env python3
"""AETHER-343-RS — externally recorded, version-pinned pre-response registration.

Offline verification of supplied observations. Does not establish external
provider origin, immutable independent custody, or authenticated elapsed time.
Always HOLD; never authorizes physical actions.
"""
import argparse,base64,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"342"))
from external_registration_gate import verify as verify342,sha,rawsha,time,strict,fail
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "pre_response_provider_claims_consistent":False,
      "immutable_external_precommitment_verified":False,
      "provider_origin_independently_authenticated":False,
      "authenticated_event_chronology_verified":False,
      "independent_custodian_control_verified":False,
      "posthoc_fabrication_excluded":False}
MAX_BYTES=65536
def b64(s):
    try:return base64.b64decode(s,validate=True)
    except (TypeError,ValueError) as e:raise ValueError("BASE64_INVALID") from e
def validate(plan,pin,p342,registration,answers,transport,observations):
    strict(plan,{"schema","source342_plan_sha256","registration342_sha256",
      "answers341_sha256","transport342_sha256","account","region","objects",
      "prior_provider_checkpoint_sha256","max_gap_seconds"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-343/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for field,obj in (("source342_plan_sha256",p342),("registration342_sha256",registration),
        ("answers341_sha256",answers),("transport342_sha256",transport)):
        if plan[field]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+field)
    if not isinstance(plan["account"],str) or re.fullmatch(r"[0-9]{12}",plan["account"]) is None:
        fail("ACCOUNT_INVALID")
    if not isinstance(plan["region"],str) or not re.fullmatch("[a-z0-9-]{3,32}",plan["region"]):
        fail("REGION_INVALID")
    if type(plan["max_gap_seconds"]) is not int or not 1<=plan["max_gap_seconds"]<=900:
        fail("GAP_POLICY_INVALID")
    if not isinstance(plan["prior_provider_checkpoint_sha256"],str) or re.fullmatch("[a-f0-9]{64}",plan["prior_provider_checkpoint_sha256"]) is None:
        fail("PRIOR_CHECKPOINT_PIN_INVALID")
    expected=[registration]+answers
    targets=plan["objects"]
    if not isinstance(targets,list) or len(targets)!=3:fail("THREE_OBJECT_SELECTORS_REQUIRED")
    keys=set()
    for i,(target,original) in enumerate(zip(targets,expected)):
        strict(target,{"role","bucket","key","version","bytes_sha256",
                       "byte_length"},"OBJECT_SELECTOR_SCHEMA_INVALID")
        if target["role"]!=("registration" if i==0 else "answer-"+str(i-1)):
            fail("OBJECT_ROLE_CHANGED")
        for field in ("bucket","key","version"):
            if not isinstance(target[field],str) or not target[field] or len(target[field])>1024:
                fail("OBJECT_SELECTOR_INVALID")
        if target["version"]=="null":fail("OBJECT_VERSION_UNPINNED")
        if (target["bytes_sha256"]!=rawsha(__import__("rotated_key_custody").canon(original)) or
            type(target["byte_length"]) is not int or
            target["byte_length"]!=len(__import__("rotated_key_custody").canon(original)) or
            not 1<=target["byte_length"]<=MAX_BYTES):
            fail("FROZEN_OBJECT_BYTES_CHANGED")
        sel=(target["bucket"],target["key"],target["version"])
        if sel in keys:fail("DUPLICATE_VERSION_SELECTOR")
        keys.add(sel)
    strict(observations,{"schema","plan_sha256","source_provider_checkpoint_sha256",
                         "rows"},"CAPTURE_SCHEMA_INVALID")
    if (observations["schema"]!="AETHER-343/provider-capture-v1" or
        observations["plan_sha256"]!=pin or
        observations["source_provider_checkpoint_sha256"]!=plan["prior_provider_checkpoint_sha256"]):
        fail("CAPTURE_ANCESTRY_CHANGED")
    rows=observations["rows"]
    if not isinstance(rows,list) or len(rows)!=3:fail("THREE_OBSERVATIONS_REQUIRED")
    previous=None
    for i,(row,target,original) in enumerate(zip(rows,targets,expected)):
        strict(row,{"role","account","bucket","key","version","body_b64",
                   "last_modified_utc_claim","request_id"},"OBSERVATION_SCHEMA_INVALID")
        payload=b64(row["body_b64"])
        if (row["role"]!=target["role"] or row["account"]!=plan["account"] or
            row["bucket"]!=target["bucket"] or row["key"]!=target["key"] or
            row["version"]!=target["version"] or
            payload!=__import__("rotated_key_custody").canon(original) or
            rawsha(payload)!=target["bytes_sha256"]):
            fail("PROVIDER_VERSION_OR_BYTES_SUBSTITUTED")
        stamp=time(row["last_modified_utc_claim"])
        if previous is not None:
            if stamp<=previous:fail("PROVIDER_ORDER_CLAIM_CHANGED")
            if (stamp-previous).total_seconds()>plan["max_gap_seconds"]:
                fail("PROVIDER_GAP_CLAIM_EXCESSIVE")
        previous=stamp
    if not time(rows[0]["last_modified_utc_claim"])<time(answers[0]["response_utc_claim"]):
        fail("REGISTRATION_NOT_BEFORE_FIRST_ANSWER_CLAIM")
    for i in range(2):
        if time(rows[i+1]["last_modified_utc_claim"])<time(answers[i]["response_utc_claim"]):
            fail("PROVIDER_ANSWER_BEFORE_SIGNED_ANSWER_CLAIM")
    return {"capture_sha256":sha(observations),"provider_order_claims_checked":3}
def verify(plan,pin,p342,p341,p340,p339,p338,c338,rotation,prior,checkpoint,
           receipts340,external_pin,challenge,answers,registration,transport,observations):
    checked=validate(plan,pin,p342,registration,answers,transport,observations)
    earlier=verify342(p342,sha(p342),p341,p340,p339,p338,c338,rotation,prior,
                      checkpoint,receipts340,external_pin,challenge,answers,registration,transport)
    if earlier["registered_challenge_claims_match"] is not True:fail("FROZEN_342_REJECTED")
    return {**HOLD,**checked,"pre_response_provider_claims_consistent":True,
        "reasons":["PROVIDER_CAPTURE_IS_CALLER_SUPPLIED_NOT_AUTHENTICATED",
          "S3_LAST_MODIFIED_CLAIMS_ARE_NOT_INDEPENDENT_TIMESTAMP_ATTESTATIONS",
          "A_COMMON_CONTROLLER_CAN_REGENERATE_ALL_SIGNS_AND_VERSIONS",
          "SOURCE_342_ANCESTRY_VERIFIED_OFFLINE_NOT_REAL_WORLD_CUSTODY"]}
def main():
    p=argparse.ArgumentParser()
    names=("plan343","plan342","plan341","plan340","plan339","plan338","capture338",
           "rotation339","prior339","checkpoint339","receipts340",
           "challenge341","answers341","registration342","transport342","capture343")
    for n in names:p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True);p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        x=[load(n) for n in names]
        out=verify(x[0],a.plan_sha256,*x[1:11],a.external_prior_sha256,*x[11:])
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
