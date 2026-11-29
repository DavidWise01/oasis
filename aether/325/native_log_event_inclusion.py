#!/usr/bin/env python3
"""AETHER-325-RS — versioned CloudTrail log inclusion in RSA-checked digest chains.

All AWS calls require explicit --execute. Caller-supplied AWS public key and
archive origin remain unverified; native cryptographic parity != independent
custody. Earlier AETHER source is imported read-only; HOLD is immutable.
"""
import argparse,base64,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"324")]
from cloudtrail_key_provenance import qualify as qualify312,unpack_gzip
from sts_s3_delivery_parity import verify_saved as verify324,qualify as qualify324,sha,canonical,check_s3_event
SCHEMA="AETHER-325/native-log-inclusion-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"native_digest_rsa_and_chain_matched":False,
      "two_s3_events_in_cryptographically_matched_logs":False,
      "aws_key_origin_independently_authenticated":False,
      "independent_delivery_custody_verified":False,
      "complete_historical_selector_coverage_verified":False,
      "authenticated_elapsed_time_verified":False}
CAP=4*1024*1024
def reject(s):raise ValueError(s)
def rawsha(b):return hashlib.sha256(b).hexdigest()
def strict(obj,fields,s):
    if not isinstance(obj,dict) or set(obj)!=set(fields):reject(s)
def b64(value):
    try:return base64.b64decode(value,validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("INVALID_BASE64") from exc
def validate(plan,pin,p324,e324,bundles):
    strict(plan,{"schema","source324_plan_sha256","source324_evidence_sha256",
                 "targets","two_bundle_sha256"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-325/plan-v1" or sha(plan)!=pin:reject("PLAN_PIN_CHANGED")
    if plan["source324_plan_sha256"]!=sha(p324) or plan["source324_evidence_sha256"]!=sha(e324):
        reject("SOURCE324_PIN_CHANGED")
    if not isinstance(bundles,list) or len(bundles)!=2 or not isinstance(plan["targets"],list) or len(plan["targets"])!=2:
        reject("TWO_LOG_BUNDLES_REQUIRED")
    if plan["two_bundle_sha256"]!=[sha(x) for x in bundles]:
        reject("DIGEST_BUNDLE_PIN_CHANGED")
    for i,(target,bundle) in enumerate(zip(plan["targets"],bundles)):
        strict(target,{"profile","region","owner","bucket","key","version",
                       "gzip_sha256","gzip_length","event_id"},"LOG_TARGET_SCHEMA_INVALID")
        lp=bundle["log_plan"]
        if (target["region"],target["owner"],target["bucket"],target["key"])!=(
            bundle["region"],bundle["account_id"],lp["expected_log_bucket"],lp["expected_log_key"]):
            reject("LOG_TARGET_LOCATION_CHANGED")
        if target["event_id"]!=p324["events"][i]["event_id"]:
            reject("LOG_EVENT_TARGET_CHANGED")
        if not isinstance(target["profile"],str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}",target["profile"]):
            reject("PROFILE_INVALID")
        if not isinstance(target["version"],str) or target["version"] in ("","null"):
            reject("LOG_VERSION_INVALID")
        raw=b64(bundle["log_gzip_b64"])
        if not 0<len(raw)<=CAP or rawsha(raw)!=target["gzip_sha256"] or len(raw)!=target["gzip_length"]:
            reject("FROZEN_LOG_BYTES_PIN_CHANGED")
        if target["gzip_sha256"]!=p324["events"][i]["log_file_sha256"]:
            reject("SOURCE324_ARCHIVE_PIN_CHANGED")
    if plan["targets"][0]["profile"]==plan["targets"][1]["profile"]:
        reject("PROFILE_REUSED")
def include(bundle,source_event):
    raw=b64(bundle["log_gzip_b64"])
    decoded=unpack_gzip(raw)
    try:data=json.loads(decoded)
    except (ValueError,UnicodeError) as exc:raise ValueError("LOG_JSON_INVALID") from exc
    records=data.get("Records") if isinstance(data,dict) else None
    if not isinstance(records,list) or len(records)>2048:reject("LOG_RECORD_SET_INVALID")
    try:event=json.loads(source_event)
    except (ValueError,UnicodeError) as exc:raise ValueError("SOURCE_EVENT_JSON_INVALID") from exc
    exact=[r for r in records if isinstance(r,dict) and r==event]
    if len(exact)!=1:reject("SIGNED_LOG_EVENT_NOT_UNIQUE_OR_ABSENT")
    return {"log_uncompressed_sha256":rawsha(decoded),
            "log_gzip_sha256":rawsha(raw),
            "record_count":len(records),"included_event_id":event["eventID"]}
def fetch(s3,target):
    response=s3.get_object(Bucket=target["bucket"],Key=target["key"],
                    VersionId=target["version"],ExpectedBucketOwner=target["owner"])
    if response.get("VersionId")!=target["version"]:reject("LIVE_VERSION_CHANGED")
    data=response["Body"].read(CAP+1)
    if not isinstance(data,bytes) or not 0<len(data)<=CAP:reject("LIVE_LOG_SIZE_INVALID")
    if len(data)!=target["gzip_length"] or rawsha(data)!=target["gzip_sha256"]:
        reject("LIVE_LOG_BYTES_CHANGED")
    if response.get("ContentLength")!=len(data):reject("LIVE_CONTENT_LENGTH_CHANGED")
    return {"version":response["VersionId"],"raw_gzip_b64":base64.b64encode(data).decode(),
            "gzip_sha256":rawsha(data),"s3_request_id":response.get("ResponseMetadata",{}).get("RequestId","")}
def capture(plan,pin,p324,e324,bundles,clients):
    validate(plan,pin,p324,e324,bundles)
    if not isinstance(clients,list) or len(clients)!=2:reject("CLIENT_COUNT_INVALID")
    return {"schema":SCHEMA,"plan_sha256":pin,
            "objects":[fetch(s3,t) for s3,t in zip(clients,plan["targets"])]}
def verify_capture(plan,pin,p324,e324,bundles,captured):
    validate(plan,pin,p324,e324,bundles)
    strict(captured,{"schema","plan_sha256","objects"},"CAPTURE_SCHEMA_INVALID")
    if captured["schema"]!=SCHEMA or captured["plan_sha256"]!=pin:reject("CAPTURE_PLAN_CHANGED")
    rows=captured["objects"]
    if not isinstance(rows,list) or len(rows)!=2:reject("TWO_CAPTURED_LOGS_REQUIRED")
    for target,bundle,row in zip(plan["targets"],bundles,rows):
        strict(row,{"version","raw_gzip_b64","gzip_sha256","s3_request_id"},"CAPTURE_OBJECT_SCHEMA")
        data=b64(row["raw_gzip_b64"])
        if (row["version"]!=target["version"] or row["gzip_sha256"]!=target["gzip_sha256"] or
            len(data)!=target["gzip_length"] or rawsha(data)!=target["gzip_sha256"] or
            data!=b64(bundle["log_gzip_b64"])):
            reject("CAPTURED_LOG_SUBSTITUTED")
def qualify(plan,pin,p324,e324,bundles,captured,p323,r323,p321,r321,
            p322,r322,p320,p319,p318,r318,authority319,anchor319,
            history319,checks320,history320):
    previous=qualify324(p324,sha(p324),p323,r323,p321,r321,e324,
                         p322,r322,p320,p319,p318,r318,authority319,
                         anchor319,history319,checks320,history320)
    if not previous["sts_to_s3_session_claims_correlate"]:
        reject("SOURCE324_SESSION_PARITY_MISSING")
    verify_capture(plan,pin,p324,e324,bundles,captured)
    results=[]
    for i,bundle in enumerate(bundles):
        signed=qualify312(bundle)
        if signed["cloudtrail_signature_matches_selected_key"] is not True or signed["digests_checked"]<2:
            reject("RSA_CHAIN_NOT_QUALIFIED")
        raw_event=e324["s3_logs"][i]["raw_event"]
        check_s3_event(p324,p324["events"][i],p323,r323,p321,r321,i,raw_event)
        item=include(bundle,raw_event)
        if item["log_gzip_sha256"]!=p324["events"][i]["log_file_sha256"]:
            reject("SOURCE324_LOG_HASH_CHANGED")
        results.append({"event_id":item["included_event_id"],
                       "chain_head_sha256":signed["chain_head_sha256"],
                       "log_uncompressed_sha256":item["log_uncompressed_sha256"],
                       "gzip_sha256":item["log_gzip_sha256"]})
    return {**HOLD,"native_digest_rsa_and_chain_matched":True,
            "two_s3_events_in_cryptographically_matched_logs":True,
            "verified_event_inclusion":results,
            "reasons":["LIST_PUBLIC_KEYS_AND_SIGNATURE_METADATA_FROM_CALLER_SUPPLIED_BUNDLES",
                       "SAVED_S3_GETOBJECT_RESPONSES_NOT_INDEPENDENTLY_ATTESTED",
                       "DIGEST_CHAIN_PARITY_NOT_COMPLETE_HISTORICAL_DELIVERY",
                       "TWO_CUSTODIAN_PROFILES_NOT_INDEPENDENT_WITNESSES"]}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    base=("plan","source324-plan","evidence324","bundles")
    earlier=("source323-plan","record323","source321-plan","record321",
             "source322-plan","record322","source320-plan","source319-plan",
             "source318-plan","record318","authority319","anchor319",
             "history319","checks320","history320")
    for mode in ("capture","qualify"):
        q=sub.add_parser(mode)
        for item in base+(earlier if mode=="qualify" else ()):
            q.add_argument("--"+item,type=Path,required=True)
        q.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            q.add_argument("--execute",action="store_true")
            q.add_argument("--out",type=Path,required=True)
        else:q.add_argument("--captured",type=Path,required=True)
    args=p.parse_args()
    try:
        def load(name):return json.loads(getattr(args,name.replace("-","_")).read_bytes())
        plan=load("plan");p324=load("source324-plan");e324=load("evidence324");bundles=load("bundles")
        if args.mode=="capture":
            if not args.execute:reject("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            clients=[boto3.Session(profile_name=t["profile"],region_name=t["region"]).client("s3")
                     for t in plan["targets"]]
            record=capture(plan,args.plan_sha256,p324,e324,bundles,clients)
            with args.out.open("x",encoding="utf-8") as out:out.write(canonical(record).decode())
            result={**HOLD,"capture_sha256":sha(record),"captured_only":True}
        else:
            result=qualify(plan,args.plan_sha256,p324,e324,bundles,load("captured"),
                           *[load(k) for k in earlier])
    except (ValueError,KeyError,TypeError,OSError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:130]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
