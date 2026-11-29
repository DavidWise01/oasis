#!/usr/bin/env python3
"""AETHER-321-RS: explicit read-only cross-account STS and S3 object version capture.

Two distinct boto3 named profiles are required. Caller account/role assertions,
versioned GetObject bytes, and object-lock readback are checked against the
frozen AETHER-320 statements. No assumed independent administration or ACT.
"""
import argparse,base64,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"320"))
from two_custodian_authorization import qualify as qualify320,canonical,sha
SCHEMA="AETHER-321/cross-account-readback-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"authenticated_independent_administration":False,
      "provider_account_control_proven":False,
      "remote_retention_enforcement_proven":False,
      "historical_cloudtrail_coverage_proven":False,
      "authenticated_elapsed_time":False}
MAX=65536
def reject(x):raise ValueError(x)
def strict(obj,keys,err):
    if not isinstance(obj,dict) or set(obj)!=set(keys):reject(err)
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def hex64(s):return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None
def base64bytes(s):
    try:return base64.b64decode(s,validate=True)
    except (TypeError,ValueError) as e:raise ValueError("BASE64_INVALID") from e
def validate(plan,plan_pin,source320plan,checkpoints):
    strict(plan,{"schema","source320_sha256","source_checkpoints_sha256",
                 "capture_targets","controller_profiles_distinct"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-321/plan-v1" or plan_pin!=sha(plan):
        reject("PLAN_PIN_MISMATCH")
    if plan["source320_sha256"]!=sha(source320plan) or plan["source_checkpoints_sha256"]!=sha(checkpoints):
        reject("FROZEN_SOURCE_CHANGED")
    targets=plan["capture_targets"]
    if not isinstance(targets,list) or len(targets)!=2 or len(checkpoints)!=2:
        reject("TWO_TARGETS_REQUIRED")
    if plan["controller_profiles_distinct"] is not True:reject("PROFILES_MUST_BE_DISTINCT")
    seen=set()
    for idx,t in enumerate(targets):
        strict(t,{"aws_profile","region","expected_account","expected_principal_arn",
                  "bucket","key","version","expected_raw_sha256","expected_length",
                  "minimum_retention_until"},"TARGET_SCHEMA_INVALID")
        if (t["expected_account"]!=source320plan["custodian_accounts"][idx] or
            t["expected_principal_arn"]!=source320plan["custodian_keys"][idx]["principal_arn"]):
            reject("TARGET_CUSTODIAN_CHANGED")
        if (not isinstance(t["aws_profile"],str) or
            not re.fullmatch("[A-Za-z0-9_-]{1,64}",t["aws_profile"]) or
            t["aws_profile"] in seen):
            reject("PROFILE_REUSED_OR_INVALID")
        seen.add(t["aws_profile"])
        if not re.fullmatch(r"\d{12}",t["expected_account"]):reject("ACCOUNT_INVALID")
        if not isinstance(t["region"],str) or not re.fullmatch("[a-z0-9-]{3,32}",t["region"]):
            reject("REGION_INVALID")
        if not isinstance(t["bucket"],str) or not t["bucket"] or not isinstance(t["key"],str) or not t["key"]:
            reject("S3_PATH_INVALID")
        if not isinstance(t["version"],str) or t["version"] in ("","null"):
            reject("VERSION_REQUIRED")
        if not hex64(t["expected_raw_sha256"]) or type(t["expected_length"]) is not int or not 1<=t["expected_length"]<=MAX:
            reject("OBJECT_PIN_INVALID")
        if not isinstance(t["minimum_retention_until"],str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",t["minimum_retention_until"]):
            reject("RETENTION_DATE_INVALID")
        raw=canonical(checkpoints[idx])
        if t["expected_raw_sha256"]!=hash_bytes(raw) or t["expected_length"]!=len(raw):
            reject("CHECKPOINT_OBJECT_BYTES_NOT_PINNED")
def same_principal(expected,actual,account):
    if expected==actual:return True
    prefix="arn:aws:iam::"+account+":role/"
    assumed="arn:aws:sts::"+account+":assumed-role/"
    if isinstance(expected,str) and isinstance(actual,str) and expected.startswith(prefix) and actual.startswith(assumed):
        role=expected[len(prefix):].split("/")[-1]
        return bool(role) and actual[len(assumed):].split("/")[0]==role and len(actual[len(assumed):].split("/"))>=2
    return False
def read_one(target,sts,s3):
    caller=sts.get_caller_identity()
    if caller.get("Account")!=target["expected_account"] or not same_principal(target["expected_principal_arn"],caller.get("Arn"),target["expected_account"]):
        reject("STS_ACCOUNT_OR_PRINCIPAL_CHANGED")
    params={"Bucket":target["bucket"],"Key":target["key"],
            "VersionId":target["version"],"ExpectedBucketOwner":target["expected_account"]}
    response=s3.get_object(**params)
    if response.get("VersionId")!=target["version"]:reject("S3_VERSION_CHANGED")
    raw=response["Body"].read(MAX+1)
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX:reject("S3_BODY_SIZE_INVALID")
    if len(raw)!=target["expected_length"] or hash_bytes(raw)!=target["expected_raw_sha256"]:
        reject("S3_OBJECT_BYTES_CHANGED")
    if response.get("ContentLength")!=len(raw):reject("S3_LENGTH_CHANGED")
    if response.get("ContentEncoding","identity") not in ("identity",None):
        reject("S3_ENCODING_CHANGED")
    retention=s3.get_object_retention(**params)
    details=retention.get("Retention",{})
    until=details.get("RetainUntilDate")
    if details.get("Mode")!="COMPLIANCE" or until is None or until.tzinfo is None:
        reject("RETENTION_NOT_COMPLIANCE")
    iso=until.astimezone(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if iso<target["minimum_retention_until"]:reject("RETENTION_TOO_SHORT")
    return {"account":caller["Account"],"principal_arn":caller["Arn"],
            "bucket":target["bucket"],"key":target["key"],"version":target["version"],
            "raw_sha256":hash_bytes(raw),"raw_b64":base64.b64encode(raw).decode(),
            "length":len(raw),"retention_mode":"COMPLIANCE","retain_until":iso,
            "get_request_id":response.get("ResponseMetadata",{}).get("RequestId",""),
            "retention_request_id":retention.get("ResponseMetadata",{}).get("RequestId","")}
def capture(plan,plan_pin,source320plan,checkpoints,clients):
    validate(plan,plan_pin,source320plan,checkpoints)
    if not isinstance(clients,list) or len(clients)!=2:reject("CLIENT_COUNT_CHANGED")
    rows=[]
    for t,(sts,s3) in zip(plan["capture_targets"],clients):
        rows.append(read_one(t,sts,s3))
    return {"schema":SCHEMA,"plan_sha256":plan_pin,"entries":rows}
def verify_saved(plan,plan_pin,source320plan,checkpoints,record):
    validate(plan,plan_pin,source320plan,checkpoints)
    strict(record,{"schema","plan_sha256","entries"},"CAPTURE_SCHEMA_INVALID")
    if record["schema"]!=SCHEMA or record["plan_sha256"]!=plan_pin:reject("CAPTURE_SOURCE_CHANGED")
    if not isinstance(record["entries"],list) or len(record["entries"])!=2:reject("TWO_READBACKS_REQUIRED")
    for t,row,checkpoint in zip(plan["capture_targets"],record["entries"],checkpoints):
        strict(row,{"account","principal_arn","bucket","key","version","raw_sha256",
                    "raw_b64","length","retention_mode","retain_until",
                    "get_request_id","retention_request_id"},"READBACK_SCHEMA_INVALID")
        for key,expected in (("account",t["expected_account"]),
                             ("bucket",t["bucket"]),("key",t["key"]),("version",t["version"]),
                             ("raw_sha256",t["expected_raw_sha256"]),("length",t["expected_length"])):
            if row[key]!=expected:reject("SAVED_IDENTITY_OR_OBJECT_CHANGED:"+key)
        if not same_principal(t["expected_principal_arn"],row["principal_arn"],t["expected_account"]):
            reject("SAVED_PRINCIPAL_ROLE_CHANGED")
        raw=base64bytes(row["raw_b64"])
        if raw!=canonical(checkpoint) or hash_bytes(raw)!=row["raw_sha256"]:
            reject("SAVED_CHECKPOINT_BYTES_CHANGED")
        if row["retention_mode"]!="COMPLIANCE" or row["retain_until"]<t["minimum_retention_until"]:
            reject("SAVED_RETENTION_WEAKENED")
    return {"two_versioned_objects_match":True,"two_sts_identity_claims_match":True,
            "capture_sha256":sha(record)}
def qualify(plan,pin,source320plan,source319plan,source318plan,source318record,
            authority319,anchor319,history319,checkpoints320,history320,record):
    previous=qualify320(source320plan,sha(source320plan),source319plan,source318plan,
                       source318record,authority319,anchor319,history319,checkpoints320,history320)
    result=verify_saved(plan,pin,source320plan,checkpoints320,record)
    return {**HOLD,**result,
            "source320_two_signatures_matched":previous["two_checkpoint_signatures_match"],
            "reasons":["STS_SAVED_RESULTS_ARE_NOT_AUTHENTICATED_REMOTE_ACCOUNT_CONTROL",
                       "S3_VERSION_AND_RETENTION_READBACK_NOT_INDEPENDENT_CUSTODY",
                       "TWO_AWS_PROFILES_CAN_SHARE_ONE_OPERATOR",
                       "NO_INDEPENDENT_CLOCK_OR_HISTORICAL_SELECTOR_COVERAGE"]}
def main():
    p=argparse.ArgumentParser();subs=p.add_subparsers(dest="mode",required=True)
    fields=["plan","source320-plan","checkpoints320"]
    extra=["source319-plan","source318-plan","source318-record","authority319","anchor319","history319","history320"]
    for mode in ("capture","qualify"):
        q=subs.add_parser(mode)
        for field in fields+(extra if mode=="qualify" else []):
            q.add_argument("--"+field,type=Path,required=True)
        q.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            q.add_argument("--execute",action="store_true");q.add_argument("--out",type=Path,required=True)
        else:q.add_argument("--record",type=Path,required=True)
    args=p.parse_args()
    try:
        def load(name):return json.loads(getattr(args,name.replace("-","_")).read_bytes())
        plan=load("plan");source=load("source320-plan");checks=load("checkpoints320")
        if args.mode=="capture":
            if not args.execute:reject("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            clients=[]
            for target in plan["capture_targets"]:
                session=boto3.Session(profile_name=target["aws_profile"],region_name=target["region"])
                clients.append((session.client("sts"),session.client("s3")))
            result=capture(plan,args.plan_sha256,source,checks,clients)
            with args.out.open("x",encoding="utf-8") as f:f.write(canonical(result).decode())
            result={**HOLD,"capture_sha256":sha(result),"saved_only":True}
        else:
            result=qualify(plan,args.plan_sha256,source,load("source319-plan"),
                           load("source318-plan"),load("source318-record"),
                           load("authority319"),load("anchor319"),load("history319"),
                           checks,load("history320"),load("record"))
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:130]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
