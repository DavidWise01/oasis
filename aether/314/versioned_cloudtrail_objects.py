#!/usr/bin/env python3
"""AETHER-314-RS: versioned CloudTrail evidence transport and independent checks.

Explicit opt-in read-only AWS S3 GetObject/HeadObject. No implicit network.
'aws cloudtrail validate-logs' is a CLI command, NOT a CloudTrail API.
Earlier AETHER freezes are left unchanged. Physical authority remains HOLD.
"""
import argparse,base64,datetime,hashlib,json,os,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"313"))
from aws_cloudtrail_readback import reconcile as verify313
SCHEMA="AETHER-314/versioned-objects-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"external_custody_verified":False,
      "authenticated_elapsed_time_verified":False,"historical_selector_coverage_verified":False,
      "aws_cli_native_validation_executed":False}
CAP=4*1024*1024
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def fail(s):raise ValueError(s)
def strict(value,fields,reason):
    if not isinstance(value,dict) or set(value)!=set(fields):fail(reason)
def decode(value):
    try:return base64.b64decode(value,validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("OBJECT_BASE64_INVALID") from exc
def target(bucket,key,version):
    for label,value in (("bucket",bucket),("key",key),("version",version)):
        if not isinstance(value,str) or not 1<=len(value)<=1024:fail("S3_TARGET_INVALID:"+label)
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]",bucket) or ".." in bucket:
        fail("BUCKET_INVALID")
    if key.startswith("/") or version=="null":fail("UNVERSIONED_OR_ABSOLUTE_OBJECT")
def expected_locations(bundle):
    if not isinstance(bundle,dict) or not isinstance(bundle.get("digests"),list):
        fail("SOURCE_BUNDLE_INVALID")
    entries=[("digest",e["expected_s3_bucket"],e["expected_s3_key"]) for e in bundle["digests"]]
    lp=bundle["log_plan"]
    entries.append(("log",lp["expected_log_bucket"],lp["expected_log_key"]))
    if not 2<=len(entries)<=25 or len(set((b,k) for _,b,k in entries))!=len(entries):
        fail("SOURCE_OBJECT_LOCATIONS_INVALID")
    return entries
def validate_plan(plan,bundle,evidence):
    strict(plan,{"schema","region","account_id","bundle_sha256","evidence313_sha256",
                 "objects","validate_logs_trail_arn","validate_logs_start",
                 "validate_logs_end"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-314/plan-v1" or plan["bundle_sha256"]!=sha(canonical(bundle)) or plan["evidence313_sha256"]!=sha(canonical(evidence)):
        fail("SOURCE_PIN_MISMATCH")
    if plan["region"]!=bundle["region"] or plan["account_id"]!=bundle["account_id"]:
        fail("ACCOUNT_REGION_CHANGED")
    if not re.fullmatch(r"\d{12}",plan["account_id"]):fail("ACCOUNT_ID_INVALID")
    if not isinstance(plan["objects"],list) or len(plan["objects"])!=len(expected_locations(bundle)):
        fail("OBJECT_SET_INVALID")
    for item,(kind,bucket,key) in zip(plan["objects"],expected_locations(bundle)):
        strict(item,{"kind","bucket","key","version","raw_sha256","raw_length"},"OBJECT_PLAN_INVALID")
        if (item["kind"],item["bucket"],item["key"])!=(kind,bucket,key):
            fail("OBJECT_PATH_SUBSTITUTED")
        target(bucket,key,item["version"])
        if not isinstance(item["raw_sha256"],str) or not re.fullmatch("[0-9a-f]{64}",item["raw_sha256"]):
            fail("OBJECT_SHA_PIN_INVALID")
        if type(item["raw_length"]) is not int or not 1<=item["raw_length"]<=CAP:
            fail("OBJECT_LENGTH_INVALID")
    trail=plan["validate_logs_trail_arn"]
    if not isinstance(trail,str) or not trail.startswith("arn:aws:cloudtrail:"+plan["region"]+":"+plan["account_id"]+":trail/"):
        fail("TRAIL_ARN_INVALID")
    for x in ("validate_logs_start","validate_logs_end"):
        if not isinstance(plan[x],str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",plan[x]):
            fail("VALIDATION_TIME_INVALID")
    if plan["validate_logs_start"]>=plan["validate_logs_end"]:
        fail("VALIDATION_INTERVAL_INVALID")
def safe_get(s3,bucket,key,version,owner):
    """s3 may be a mock; actual AWS calls occur only in explicit CLI capture."""
    response=s3.get_object(Bucket=bucket,Key=key,VersionId=version,ExpectedBucketOwner=owner)
    if response.get("VersionId")!=version:fail("S3_VERSION_CHANGED")
    content=response["Body"].read(CAP+1)
    if not isinstance(content,bytes) or not content or len(content)>CAP:
        fail("S3_OBJECT_SIZE_INVALID")
    reported=response.get("ContentLength")
    if reported is not None and (type(reported) is not int or reported!=len(content)):
        fail("S3_CONTENT_LENGTH_CHANGED")
    if response.get("ContentEncoding","identity") not in ("identity",None):
        fail("S3_CONTENT_ENCODING_CHANGED")
    meta=response.get("Metadata",{})
    if not isinstance(meta,dict):fail("S3_METADATA_INVALID")
    return {"version":version,"raw_sha256":sha(content),"raw_length":len(content),
            "raw_b64":base64.b64encode(content).decode(),
            "request_id":response.get("ResponseMetadata",{}).get("RequestId",""),
            "signature_metadata":meta.get("signature"),
            "object_lock_mode":response.get("ObjectLockMode"),
            "retain_until_claim":str(response.get("ObjectLockRetainUntilDate",""))}
def capture(plan,bundle,evidence,s3):
    validate_plan(plan,bundle,evidence)
    rows=[]
    for item in plan["objects"]:
        r=safe_get(s3,item["bucket"],item["key"],item["version"],plan["account_id"])
        if r["raw_sha256"]!=item["raw_sha256"] or r["raw_length"]!=item["raw_length"]:
            fail("S3_EXACT_OBJECT_PIN_CHANGED")
        if item["kind"]=="digest":
            e=evidence["digest_metadata"][len(rows)]
            if r["signature_metadata"]!=e["signature_hex"]:
                fail("DIGEST_S3_SIGNATURE_METADATA_CHANGED")
        rows.append({"kind":item["kind"],"bucket":item["bucket"],"key":item["key"],**r})
    return {"schema":SCHEMA,"plan_sha256":sha(canonical(plan)),"entries":rows}
def verify_saved(plan,bundle,evidence,result):
    validate_plan(plan,bundle,evidence)
    strict(result,{"schema","plan_sha256","entries"},"CAPTURE_SCHEMA_INVALID")
    if result["schema"]!=SCHEMA or result["plan_sha256"]!=sha(canonical(plan)):
        fail("CAPTURE_PLAN_CHANGED")
    rows=result["entries"]
    if not isinstance(rows,list) or len(rows)!=len(plan["objects"]):
        fail("CAPTURE_OBJECT_COUNT_INVALID")
    for index,(entry,item) in enumerate(zip(rows,plan["objects"])):
        strict(entry,{"kind","bucket","key","version","raw_sha256","raw_length","raw_b64",
                      "request_id","signature_metadata","object_lock_mode",
                      "retain_until_claim"},"SAVED_OBJECT_SCHEMA_INVALID")
        if (entry["kind"],entry["bucket"],entry["key"],entry["version"])!=(
                item["kind"],item["bucket"],item["key"],item["version"]):
            fail("SAVED_OBJECT_LOCATION_CHANGED")
        raw=decode(entry["raw_b64"])
        if not raw or len(raw)>CAP or len(raw)!=item["raw_length"] or sha(raw)!=item["raw_sha256"] or sha(raw)!=entry["raw_sha256"] or entry["raw_length"]!=len(raw):
            fail("SAVED_OBJECT_BYTES_CHANGED")
        if entry["kind"]=="digest":
            frozen=evidence["digest_metadata"][index]
            if entry["signature_metadata"]!=frozen["signature_hex"]:
                fail("SAVED_DIGEST_SIGNATURE_METADATA_CHANGED")
            if raw!=decode(bundle["digests"][index]["digest_gzip_b64"]):
                fail("SAVED_DIGEST_NOT_FROZEN_SOURCE")
        else:
            if raw!=decode(bundle["log_gzip_b64"]):
                fail("SAVED_LOG_NOT_FROZEN_SOURCE")
    # Check source chain only after exact wire bytes, key and metadata agreement.
    crypto=verify313(bundle,evidence)
    return {**HOLD,"byte_and_crypto_parity":True,
            "object_count":len(rows),"source_chain_head_sha256":crypto["digest_chain_head_sha256"],
            "capture_sha256":sha(canonical(result)),
            "reasons":["SAVED_AWS_RESPONSES_NOT_INDEPENDENT_CUSTODY_PROOF",
                       "VALIDATE_LOGS_CLI_NOT_EXECUTED_BY_THIS_VERIFIER",
                       "CURRENT_EVENT_SELECTORS_NOT_HISTORICAL_COVERAGE",
                       "NO_EXTERNAL_ELAPSED_TIME_WITNESS"]}
def command_argv(plan):
    # subprocess execution must be explicit, not an internal side effect.
    return ["aws","cloudtrail","validate-logs","--trail-arn",plan["validate_logs_trail_arn"],
            "--start-time",plan["validate_logs_start"],"--end-time",plan["validate_logs_end"],
            "--region",plan["region"],"--verbose"]
def main():
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest="action",required=True)
    for action in ("capture","verify","native-command"):
        p=sub.add_parser(action)
        p.add_argument("--plan",type=Path,required=True)
        p.add_argument("--bundle",type=Path,required=True)
        p.add_argument("--evidence",type=Path,required=True)
        if action=="capture":p.add_argument("--out",type=Path,required=True)
        if action=="verify":p.add_argument("--capture",type=Path,required=True)
    a=parser.parse_args()
    try:
        plan=json.loads(a.plan.read_bytes());bundle=json.loads(a.bundle.read_bytes())
        evidence=json.loads(a.evidence.read_bytes())
        validate_plan(plan,bundle,evidence)
        if a.action=="native-command":
            result={**HOLD,"command":command_argv(plan),"executed":False}
        elif a.action=="verify":
            result=verify_saved(plan,bundle,evidence,json.loads(a.capture.read_bytes()))
        else:
            import boto3
            s3=boto3.client("s3",region_name=plan["region"])
            captured=capture(plan,bundle,evidence,s3)
            with a.out.open("x",encoding="utf-8") as target_file:
                target_file.write(canonical(captured).decode())
            result={**HOLD,"capture_sha256":sha(canonical(captured)),
                    "object_count":len(captured["entries"]),"captured_only":True}
    except (ValueError,KeyError,TypeError,OSError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
