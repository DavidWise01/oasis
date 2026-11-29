#!/usr/bin/env python3
"""AETHER-330-RS — read-only version-pinned retention of signed high-water receipts.

The AWS response and Object Lock metadata are saved claims until independently
authenticated. Source AETHER-329 signed chain is requalified. HOLD always.
"""
import argparse,base64,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"329"))
from retained_root_highwater import compare as compare329,qualify as qualify329,sha,canon
SCHEMA="AETHER-330/versioned-receipt-custody-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"receipt_versions_match":False,
 "retention_readback_matches":False,"independent_custody_verified":False,
 "provider_response_origin_verified":False,"administrator_independence_verified":False,
 "authenticated_elapsed_time_verified":False}
CAP=65536
def fail(s):raise ValueError(s)
def strict(obj,fields,error):
    if not isinstance(obj,dict) or set(obj)!=set(fields):fail(error)
def bytes_hash(raw):return hashlib.sha256(raw).hexdigest()
def decode(value):
    try:return base64.b64decode(value,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
def instant(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",value):
        fail("RETENTION_TIME_FORMAT_INVALID")
    try:return datetime.datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError as e:raise ValueError("RETENTION_TIME_INVALID") from e
def utc(dt):
    if not isinstance(dt,datetime.datetime) or dt.tzinfo is None:fail("AWS_RETENTION_TIME_NAIVE")
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def source_receipts(prior,receipts):
    if not isinstance(receipts,list) or not 1<=len(receipts)<=64:fail("RECEIPT_LIST_INVALID")
    return [prior]+receipts
def validate(plan,pin,p329,root328,prior,receipts,baseline_pin):
    strict(plan,{"schema","source329_plan_sha256","source328_root_sha256",
                 "signed_receipts_sha256","external_baseline_sha256",
                 "targets","minimum_retention_until"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-330/plan-v1" or pin!=sha(plan):fail("PLAN_PIN_INVALID")
    if (plan["source329_plan_sha256"]!=sha(p329) or
        plan["source328_root_sha256"]!=sha(root328) or
        plan["signed_receipts_sha256"]!=sha(source_receipts(prior,receipts)) or
        plan["external_baseline_sha256"]!=baseline_pin):
        fail("FROZEN_SOURCE_CHANGED")
    if baseline_pin!=sha(prior):fail("BASELINE_PIN_CHANGED")
    instant(plan["minimum_retention_until"])
    targets=plan["targets"]
    sources=source_receipts(prior,receipts)
    if not isinstance(targets,list) or len(targets)!=len(sources):fail("TARGET_COUNT_CHANGED")
    if len(targets)>65:fail("TARGET_COUNT_EXCESSIVE")
    for t,receipt in zip(targets,sources):
        strict(t,{"profile","region","owner","bucket","key","version","receipt_sha256",
                  "receipt_length","required_retention_mode"},"TARGET_SCHEMA_INVALID")
        for field in ("profile","region","owner","bucket","key","version"):
            if not isinstance(t[field],str) or not t[field] or len(t[field])>1024:
                fail("TARGET_FIELD_INVALID:"+field)
        if (not re.fullmatch(r"\d{12}",t["owner"]) or
            not re.fullmatch(r"[a-z0-9-]{3,32}",t["region"]) or
            not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",t["profile"])):
            fail("TARGET_IDENTITY_INVALID")
        if t["version"]=="null" or t["required_retention_mode"]!="COMPLIANCE":
            fail("VERSION_OR_RETENTION_MODE_INVALID")
        raw=canon(receipt)
        if (t["receipt_sha256"]!=bytes_hash(raw) or
            t["receipt_length"]!=len(raw) or len(raw)>CAP):
            fail("RECEIPT_BYTES_PIN_CHANGED")
    unique={(t["bucket"],t["key"],t["version"]) for t in targets}
    if len(unique)!=len(targets):fail("REUSED_RECEIPT_VERSION")
def read_one(t,min_retention,sts,s3):
    identity=sts.get_caller_identity()
    if identity.get("Account")!=t["owner"]:fail("STS_ACCOUNT_CHANGED")
    kw={"Bucket":t["bucket"],"Key":t["key"],"VersionId":t["version"],
        "ExpectedBucketOwner":t["owner"]}
    response=s3.get_object(**kw)
    if response.get("VersionId")!=t["version"]:fail("S3_VERSION_CHANGED")
    raw=response["Body"].read(CAP+1)
    if not isinstance(raw,bytes) or len(raw)!=t["receipt_length"] or bytes_hash(raw)!=t["receipt_sha256"]:
        fail("RECEIPT_BODY_CHANGED")
    if response.get("ContentLength")!=len(raw):fail("S3_LENGTH_CHANGED")
    retention=s3.get_object_retention(**kw)
    r=retention.get("Retention") or {}
    if r.get("Mode")!="COMPLIANCE":fail("OBJECT_LOCK_MODE_CHANGED")
    until=utc(r.get("RetainUntilDate"))
    if instant(until)<instant(min_retention):fail("OBJECT_LOCK_RETENTION_TOO_SHORT")
    return {"account":identity["Account"],"principal_arn":identity.get("Arn",""),
            "version":t["version"],"receipt_b64":base64.b64encode(raw).decode(),
            "receipt_sha256":bytes_hash(raw),"retention_mode":r["Mode"],
            "retain_until":until,
            "get_request_id":response.get("ResponseMetadata",{}).get("RequestId",""),
            "retention_request_id":retention.get("ResponseMetadata",{}).get("RequestId","")}
def capture(plan,pin,p329,root328,prior,receipts,baseline_pin,clients):
    validate(plan,pin,p329,root328,prior,receipts,baseline_pin)
    compare329(p329,sha(p329),root328,prior,receipts,baseline_pin)
    if not isinstance(clients,list) or len(clients)!=len(plan["targets"]):
        fail("CLIENT_COUNT_INVALID")
    return {"schema":SCHEMA,"plan_sha256":pin,
            "entries":[read_one(t,plan["minimum_retention_until"],*client)
                       for t,client in zip(plan["targets"],clients)]}
def verify_saved(plan,pin,p329,root328,prior,receipts,baseline_pin,saved):
    validate(plan,pin,p329,root328,prior,receipts,baseline_pin)
    previous=compare329(p329,sha(p329),root328,prior,receipts,baseline_pin)
    strict(saved,{"schema","plan_sha256","entries"},"CAPTURE_SCHEMA_INVALID")
    if saved["schema"]!=SCHEMA or saved["plan_sha256"]!=pin:fail("CAPTURE_PIN_CHANGED")
    entries=saved["entries"]
    sources=source_receipts(prior,receipts)
    if not isinstance(entries,list) or len(entries)!=len(sources):fail("CAPTURE_COUNT_CHANGED")
    for target,receipt,row in zip(plan["targets"],sources,entries):
        strict(row,{"account","principal_arn","version","receipt_b64","receipt_sha256",
                    "retention_mode","retain_until","get_request_id","retention_request_id"},
               "CAPTURE_ROW_SCHEMA_INVALID")
        raw=decode(row["receipt_b64"])
        if (row["account"]!=target["owner"] or row["version"]!=target["version"] or
            row["receipt_sha256"]!=target["receipt_sha256"] or raw!=canon(receipt)):
            fail("CAPTURE_RECEIPT_SUBSTITUTED")
        if row["retention_mode"]!="COMPLIANCE" or instant(row["retain_until"])<instant(plan["minimum_retention_until"]):
            fail("CAPTURE_RETENTION_DOWNGRADED")
        if not isinstance(row["principal_arn"],str):fail("CAPTURE_IDENTITY_INVALID")
    return {"receipt_versions_match":True,"retention_readback_matches":True,
            "highwater_sequence":previous["end_sequence"],
            "saved_capture_sha256":sha(saved)}
def qualify(plan,pin,p329,root328,prior,receipts,baseline_pin,saved,root328pin,
            plan327,plan325,plan326,bundles,capture326,witness327,pub327,
            statements328,pubkeys328):
    outcome=verify_saved(plan,pin,p329,root328,prior,receipts,baseline_pin,saved)
    frozen=qualify329(p329,sha(p329),root328,root328pin,prior,receipts,baseline_pin,
                      plan327,plan325,plan326,bundles,capture326,witness327,pub327,
                      statements328,pubkeys328)
    if frozen["frozen_root_328_requalified"] is not True:fail("FROZEN_329_CHAIN_FAILED")
    return {**HOLD,**outcome,"frozen_329_requalified":True,
            "reasons":["SAVED_S3_RESPONSES_NOT_PROVIDER_ATTESTATIONS",
                       "OBJECT_LOCK_READBACK_NOT_INDEPENDENT_CUSTODY",
                       "SIGNED_RECEIPT_TIME_NOT_EXTERNAL_CLOCK",
                       "SAME_CONTROLLER_CAN_HOLD_ALL_AWS_PROFILES"]}
def main():
    a=argparse.ArgumentParser();sub=a.add_subparsers(dest="mode",required=True)
    common=("plan","source329-plan","root328","prior","receipts")
    ancestry=("plan327","plan325","plan326","bundles","capture326",
              "witness327","pub327","statements328","pubkeys328")
    for mode in ("capture","qualify"):
        p=sub.add_parser(mode)
        for key in common+(ancestry if mode=="qualify" else ()):
            p.add_argument("--"+key,type=Path,required=True)
        p.add_argument("--plan-sha256",required=True)
        p.add_argument("--external-baseline-sha256",required=True)
        if mode=="qualify":
            p.add_argument("--root328-sha256",required=True)
            p.add_argument("--saved",type=Path,required=True)
        else:
            p.add_argument("--execute",action="store_true")
            p.add_argument("--out",type=Path,required=True)
    args=a.parse_args()
    try:
        def load(k):return json.loads(getattr(args,k.replace("-","_")).read_bytes())
        plan=load("plan");p329=load("source329-plan")
        root=load("root328");prior=load("prior");receipts=load("receipts")
        if args.mode=="capture":
            if not args.execute:fail("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            clients=[]
            for t in plan["targets"]:
                ses=boto3.Session(profile_name=t["profile"],region_name=t["region"])
                clients.append((ses.client("sts"),ses.client("s3")))
            result=capture(plan,args.plan_sha256,p329,root,prior,receipts,
                           args.external_baseline_sha256,clients)
            with args.out.open("x",encoding="utf-8") as out:out.write(canon(result).decode())
            result={**HOLD,"capture_sha256":sha(result),"capture_only":True}
        else:
            pubs=[Path(p).read_text() for p in load("pubkeys328")]
            result=qualify(plan,args.plan_sha256,p329,root,prior,receipts,
                           args.external_baseline_sha256,load("saved"),args.root328_sha256,
                           load("plan327"),load("plan325"),load("plan326"),load("bundles"),
                           load("capture326"),load("witness327"),args.pub327.read_text(),
                           load("statements328"),pubs)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:140]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
