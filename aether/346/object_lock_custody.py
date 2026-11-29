#!/usr/bin/env python3
"""AETHER-346-RS: exact S3 Object Lock retention/legal hold qualification.

Read-only AWS capture, frozen signed CloudTrail matching and strict offline
version retention. Does not authenticate an independent clock or custodian.
"""
import argparse,datetime,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"345"))
from signed_event_coverage import verify as verify345,sha,rawsha,time,exact,fail
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "signed_event_source_requalified":False,
 "object_lock_readback_consistent":False,
 "retention_claims_match_policy":False,
 "independent_aws_origin_verified":False,
 "retention_history_independently_authenticated":False,
 "external_time_attestation_verified":False,
 "independent_custody_verified":False,
 "posthoc_fabrication_excluded":False}
def stamp(dt):
    if not isinstance(dt,datetime.datetime) or dt.tzinfo is None:fail("AWARE_RETENTION_TIME_REQUIRED")
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def validate(plan,pin,p345,p344,readback,bundle):
    exact(plan,{"schema","source345_plan_sha256","source344_plan_sha256",
      "source344_readback_sha256","native_bundle_sha256",
      "expected_account","expected_minimum_retain_until_utc","require_legal_hold_on",
      "require_compliance_mode","profile"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-346/object-lock-v1" or pin!=sha(plan):fail("PLAN_PIN_CHANGED")
    for k,v in (("source345_plan_sha256",p345),("source344_plan_sha256",p344),
        ("source344_readback_sha256",readback),("native_bundle_sha256",bundle)):
        if plan[k]!=sha(v):fail("FROZEN_SOURCE_CHANGED:"+k)
    if plan["expected_account"]!=readback["sts_account"]:fail("ACCOUNT_CHANGED")
    if not isinstance(plan["profile"],str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}",plan["profile"]):
        fail("PROFILE_INVALID")
    if type(plan["require_legal_hold_on"]) is not bool or type(plan["require_compliance_mode"]) is not bool:
        fail("RETENTION_POLICY_TYPE_INVALID")
    time(plan["expected_minimum_retain_until_utc"])
def read_one(target,s3,account):
    kw={"Bucket":target["bucket"],"Key":target["key"],"VersionId":target["version"],
        "ExpectedBucketOwner":account}
    retention=s3.get_object_retention(**kw)
    hold=s3.get_object_legal_hold(**kw)
    r=retention.get("Retention",{})
    h=hold.get("LegalHold",{})
    if r.get("Mode") not in ("COMPLIANCE","GOVERNANCE"):fail("RETENTION_MODE_UNAVAILABLE")
    if h.get("Status") not in ("ON","OFF"):fail("LEGAL_HOLD_STATUS_UNAVAILABLE")
    return {"role":target["role"],"version":target["version"],
      "retention_mode":r["Mode"],"retain_until_utc_claim":stamp(r.get("RetainUntilDate")),
      "legal_hold_status":h["Status"],
      "retention_request_id":retention.get("ResponseMetadata",{}).get("RequestId",""),
      "hold_request_id":hold.get("ResponseMetadata",{}).get("RequestId","")}
def capture(plan,pin,p345,p344,readback,bundle,p343,sts,s3):
    validate(plan,pin,p345,p344,readback,bundle)
    if sts.get_caller_identity().get("Account")!=plan["expected_account"]:
        fail("STS_ACCOUNT_CHANGED")
    return {"schema":"AETHER-346/retention-capture-v1","plan_sha256":pin,
      "account":plan["expected_account"],
      "records":[read_one(x,s3,plan["expected_account"]) for x in p343["objects"]]}
def verify_saved(plan,pin,p345,p344,readback,bundle,p343,saved):
    validate(plan,pin,p345,p344,readback,bundle)
    exact(saved,{"schema","plan_sha256","account","records"},"CAPTURE_SCHEMA_INVALID")
    if (saved["schema"]!="AETHER-346/retention-capture-v1" or saved["plan_sha256"]!=pin
        or saved["account"]!=plan["expected_account"]):fail("CAPTURE_ANCESTRY_CHANGED")
    rows=saved["records"]
    if not isinstance(rows,list) or len(rows)!=3:fail("THREE_RETENTION_RECORDS_REQUIRED")
    min_time=time(plan["expected_minimum_retain_until_utc"])
    for i,(obj,target) in enumerate(zip(rows,p343["objects"])):
        exact(obj,{"role","version","retention_mode","retain_until_utc_claim",
           "legal_hold_status","retention_request_id","hold_request_id"},
           "RETENTION_RECORD_SCHEMA_INVALID")
        if (obj["role"]!=target["role"] or obj["version"]!=target["version"]):
            fail("RETENTION_VERSION_SUBSTITUTED:"+str(i))
        if obj["retention_mode"] not in ("COMPLIANCE","GOVERNANCE"):
            fail("RETENTION_MODE_INVALID:"+str(i))
        if plan["require_compliance_mode"] and obj["retention_mode"]!="COMPLIANCE":
            fail("COMPLIANCE_RETENTION_REQUIRED:"+str(i))
        if obj["legal_hold_status"] not in ("ON","OFF"):fail("LEGAL_HOLD_INVALID:"+str(i))
        if plan["require_legal_hold_on"] and obj["legal_hold_status"]!="ON":
            fail("LEGAL_HOLD_REQUIRED:"+str(i))
        if time(obj["retain_until_utc_claim"])<min_time:
            fail("RETENTION_TOO_SHORT:"+str(i))
        for k in ("retention_request_id","hold_request_id"):
            if not isinstance(obj[k],str) or not obj[k]:
                fail("PROVIDER_REQUEST_ID_MISSING:"+str(i))
    return {"object_lock_readback_consistent":True,"retention_claims_match_policy":True,
      "retention_capture_sha256":sha(saved)}
def qualify(plan,pin,p345,p344,p343,c343,p342,registration,answers,transport,
            anchor,readback,bundle,saved):
    checked=verify345(p345,sha(p345),p344,p343,c343,p342,registration,answers,
                      transport,anchor,readback,bundle)
    if not checked["three_version_pairs_matched"]:fail("FROZEN_345_EVENTS_FAILED")
    matched=verify_saved(plan,pin,p345,p344,readback,bundle,p343,saved)
    return {**HOLD,**matched,"signed_event_source_requalified":True,
      "selected_data_events_matched":checked["selected_data_events_matched"],
      "reasons":["OBJECT_LOCK_POLICY_SNAPSHOT_IS_NOT_RETENTION_HISTORY",
       "SAVED_STS_AND_S3_RESPONSES_NOT_INDEPENDENT_PROVIDER_ATTESTATION",
       "BUCKET_OBJECT_LOCK_CONFIGURATION_AND_REPLICATION_NOT_QUALIFIED",
       "RETENTION_START_TIME_NOT_INDEPENDENTLY_AUTHENTICATED",
       "SAME_CONTROLLER_MAY_REPLACE_ALL_LOCAL_EVIDENCE"]}
def main():
    ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest="mode",required=True)
    args_names=("plan346","plan345","plan344","plan343","capture343","plan342",
        "registration342","answers341","transport342","anchor344","readback344","bundle312")
    for mode in ("capture","verify"):
        p=sub.add_parser(mode)
        for k in args_names:p.add_argument("--"+k,type=Path,required=True)
        p.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            p.add_argument("--execute",action="store_true");p.add_argument("--out",type=Path,required=True)
        else:p.add_argument("--record",type=Path,required=True)
    a=ap.parse_args()
    try:
        def load(k):return json.loads(getattr(a,k.replace("-","_")).read_bytes())
        x=[load(k) for k in args_names]
        if a.mode=="capture":
            if not a.execute:fail("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            session=boto3.Session(profile_name=x[0]["profile"])
            saved=capture(x[0],a.plan_sha256,x[1],x[2],x[10],x[11],x[3],
                          session.client("sts"),session.client("s3"))
            with a.out.open("x",encoding="utf-8") as stream:stream.write(
                json.dumps(saved,sort_keys=True,separators=(",",":")))
            result={**HOLD,"capture_sha256":sha(saved),"capture_only":True}
        else:result=qualify(x[0],a.plan_sha256,*x[1:],load("record"))
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
