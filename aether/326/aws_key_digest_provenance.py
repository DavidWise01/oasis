#!/usr/bin/env python3
"""AETHER-326-RS — explicit AWS key and versioned CloudTrail digest readback.

Confirms consistency of AWS ListPublicKeys *response claims* and digest S3
objects against frozen AETHER-325 bundles. Native cryptographic verification
delegates to frozen AETHER-312; no independent key provenance is promoted.
"""
import argparse,base64,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"325")]
from cloudtrail_key_provenance import key_index,qualify as qualify312,unpack_gzip
from native_log_event_inclusion import verify_capture as verify325,sha,canonical
SCHEMA="AETHER-326/key-digest-readback-v1"
MAX=4*1024*1024
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "native_rsa_signature_matches_supplied_aws_keys":False,
      "versioned_digest_bytes_match":False,
      "aws_key_origin_independently_authenticated":False,
      "independent_digest_delivery_verified":False,
      "independent_custodian_ancestry_verified":False,
      "authenticated_elapsed_time_verified":False}
def reject(s):raise ValueError(s)
def rawsha(b):return hashlib.sha256(b).hexdigest()
def strict(v,fields,reason):
    if not isinstance(v,dict) or set(v)!=set(fields):reject(reason)
def decode(v):
    try:return base64.b64decode(v,validate=True)
    except (TypeError,ValueError) as e:raise ValueError("BASE64_INVALID") from e
def seconds(v):
    if not isinstance(v,datetime.datetime) or v.tzinfo is None:reject("KEY_TIME_NAIVE")
    return v.timestamp()
def key_record(v):
    if not isinstance(v,dict) or not isinstance(v.get("Value"),bytes):
        reject("AWS_KEY_RESPONSE_INVALID")
    return {"Fingerprint":v["Fingerprint"],"Value":base64.b64encode(v["Value"]).decode(),
            "ValidityStartTime":seconds(v["ValidityStartTime"]),
            "ValidityEndTime":seconds(v["ValidityEndTime"])}
def validate(plan,pin,source325,bundles):
    strict(plan,{"schema","source325_plan_sha256","source_bundles_sha256",
                 "targets"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-326/plan-v1" or pin!=sha(plan):
        reject("PLAN_PIN_INVALID")
    if plan["source325_plan_sha256"]!=sha(source325) or plan["source_bundles_sha256"]!=sha(bundles):
        reject("FROZEN_325_SOURCE_CHANGED")
    if not isinstance(bundles,list) or len(bundles)!=2 or not isinstance(plan["targets"],list) or len(plan["targets"])!=2:
        reject("TWO_CHAINS_REQUIRED")
    seen=set()
    for i,(t,bundle) in enumerate(zip(plan["targets"],bundles)):
        strict(t,{"profile","region","account","objects","expected_key_list_sha256"},
               "TARGET_SCHEMA_INVALID")
        if (t["profile"],t["region"],t["account"])!=(
            source325["targets"][i]["profile"],bundle["region"],bundle["account_id"]):
            reject("TARGET_ANCESTRY_CHANGED")
        if not isinstance(t["objects"],list) or len(t["objects"])!=len(bundle["digests"]):
            reject("DIGEST_VERSION_COUNT_CHANGED")
        if sha(bundle["list_public_keys"])!=t["expected_key_list_sha256"]:
            reject("KEY_LIST_SOURCE_PIN_CHANGED")
        if (t["profile"],t["region"]) in seen:reject("PROFILE_REGION_REUSED")
        seen.add((t["profile"],t["region"]))
        for entry,obj in zip(bundle["digests"],t["objects"]):
            strict(obj,{"bucket","key","version","gzip_sha256","gzip_length","signature_hex"},
                   "DIGEST_VERSION_SCHEMA")
            data=decode(entry["digest_gzip_b64"])
            if (obj["bucket"],obj["key"],obj["signature_hex"])!=(
                entry["expected_s3_bucket"],entry["expected_s3_key"],entry["metadata_signature_hex"]):
                reject("DIGEST_SOURCE_PATH_CHANGED")
            if not isinstance(obj["version"],str) or obj["version"] in ("","null"):
                reject("DIGEST_VERSION_REQUIRED")
            if (not data or len(data)>MAX or obj["gzip_sha256"]!=rawsha(data) or
                type(obj["gzip_length"]) is not int or obj["gzip_length"]!=len(data)):
                reject("DIGEST_BYTES_PIN_CHANGED")
def capture_one(t,bundle,cloudtrail,s3,sts):
    identity=sts.get_caller_identity()
    if identity.get("Account")!=t["account"]:reject("STS_ACCOUNT_CHANGED")
    chain=[json.loads(unpack_gzip(decode(x["digest_gzip_b64"]))) for x in bundle["digests"]]
    start=datetime.datetime.fromisoformat(chain[0]["digestEndTime"].replace("Z","+00:00"))
    end=datetime.datetime.fromisoformat(chain[-1]["digestEndTime"].replace("Z","+00:00"))
    response=cloudtrail.list_public_keys(StartTime=start,EndTime=end)
    if response.get("NextToken") not in (None,""):reject("KEY_PAGINATION_INCOMPLETE")
    keys={"region":t["region"],"NextToken":None,
          "PublicKeyList":[key_record(x) for x in response.get("PublicKeyList",[])]}
    # A saved key list must be exactly the pinned frozen bundle key list,
    # not merely contain a matching private test key.
    if sha(keys)!=t["expected_key_list_sha256"]:reject("AWS_KEY_LIST_CHANGED")
    key_index(keys,t["region"])
    objects=[]
    for obj in t["objects"]:
        kw={"Bucket":obj["bucket"],"Key":obj["key"],"VersionId":obj["version"],
            "ExpectedBucketOwner":t["account"]}
        res=s3.get_object(**kw)
        if res.get("VersionId")!=obj["version"]:reject("S3_DIGEST_VERSION_CHANGED")
        content=res["Body"].read(MAX+1)
        if not isinstance(content,bytes) or len(content)!=obj["gzip_length"] or rawsha(content)!=obj["gzip_sha256"]:
            reject("S3_DIGEST_BYTES_CHANGED")
        if res.get("ContentLength")!=len(content):reject("S3_DIGEST_LENGTH_CHANGED")
        signature=(res.get("Metadata") or {}).get("signature")
        if not isinstance(signature,str) or signature.lower()!=obj["signature_hex"].lower():
            reject("DIGEST_SIGNATURE_METADATA_CHANGED")
        objects.append({"version":res["VersionId"],"raw_gzip_b64":base64.b64encode(content).decode(),
                        "gzip_sha256":rawsha(content),"signature_hex":signature.lower(),
                        "request_id":res.get("ResponseMetadata",{}).get("RequestId","")})
    return {"sts_account":identity["Account"],"public_keys":keys,"objects":objects}
def capture(plan,pin,source325,bundles,clients):
    validate(plan,pin,source325,bundles)
    if not isinstance(clients,list) or len(clients)!=2:reject("TWO_CLIENTS_REQUIRED")
    return {"schema":SCHEMA,"plan_sha256":pin,"chains":[capture_one(t,b,*clients[i])
        for i,(t,b) in enumerate(zip(plan["targets"],bundles))]}
def verify_saved(plan,pin,source325,bundles,record):
    validate(plan,pin,source325,bundles)
    strict(record,{"schema","plan_sha256","chains"},"CAPTURE_SCHEMA_INVALID")
    if record["schema"]!=SCHEMA or record["plan_sha256"]!=pin:reject("CAPTURE_PIN_CHANGED")
    if not isinstance(record["chains"],list) or len(record["chains"])!=2:reject("CAPTURE_CHAINS_INVALID")
    out=[]
    for t,bundle,entry in zip(plan["targets"],bundles,record["chains"]):
        strict(entry,{"sts_account","public_keys","objects"},"CAPTURE_CHAIN_SCHEMA")
        if entry["sts_account"]!=t["account"] or sha(entry["public_keys"])!=t["expected_key_list_sha256"]:
            reject("CAPTURE_KEY_OR_ACCOUNT_CHANGED")
        key_index(entry["public_keys"],t["region"])
        if not isinstance(entry["objects"],list) or len(entry["objects"])!=len(t["objects"]):
            reject("CAPTURE_OBJECT_COUNT_CHANGED")
        for obj,raw_entry,source in zip(t["objects"],entry["objects"],bundle["digests"]):
            strict(raw_entry,{"version","raw_gzip_b64","gzip_sha256","signature_hex",
                              "request_id"},"CAPTURE_DIGEST_SCHEMA")
            raw=decode(raw_entry["raw_gzip_b64"])
            if (raw_entry["version"]!=obj["version"] or
                raw_entry["gzip_sha256"]!=obj["gzip_sha256"] or len(raw)!=obj["gzip_length"] or
                rawsha(raw)!=obj["gzip_sha256"] or
                raw!=decode(source["digest_gzip_b64"]) or
                raw_entry["signature_hex"]!=obj["signature_hex"]):
                reject("CAPTURE_DIGEST_SUBSTITUTED")
        signed=qualify312({**bundle,"list_public_keys":entry["public_keys"]})
        if not signed["cloudtrail_signature_matches_selected_key"]:reject("SIGNED_CHAIN_FAILED")
        out.append({"digest_chain_head_sha256":signed["chain_head_sha256"],
                    "digests_checked":signed["digests_checked"]})
    return {"native_rsa_signature_matches_supplied_aws_keys":True,
            "versioned_digest_bytes_match":True,"chains":out}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    for mode in ("capture","verify"):
        x=sub.add_parser(mode)
        for key in ("plan","source325-plan","bundles"):
            x.add_argument("--"+key,type=Path,required=True)
        x.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            x.add_argument("--execute",action="store_true");x.add_argument("--out",type=Path,required=True)
        else:x.add_argument("--record",type=Path,required=True)
    a=p.parse_args()
    try:
        def load(k):return json.loads(getattr(a,k.replace("-","_")).read_bytes())
        plan=load("plan");source=load("source325-plan");bundles=load("bundles")
        if a.mode=="capture":
            if not a.execute:reject("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            clients=[]
            for t in plan["targets"]:
                session=boto3.Session(profile_name=t["profile"],region_name=t["region"])
                clients.append((session.client("cloudtrail"),session.client("s3"),session.client("sts")))
            record=capture(plan,a.plan_sha256,source,bundles,clients)
            with a.out.open("x",encoding="utf-8") as f:f.write(canonical(record).decode())
            result={**HOLD,"record_sha256":sha(record),"captured_only":True}
        else:result={**HOLD,**verify_saved(plan,a.plan_sha256,source,bundles,load("record")),
                     "reasons":["SAVED_AWS_API_RESPONSES_NOT_INDEPENDENT_PROVIDER_ATTESTATION",
                                "TWO_PROFILES_NOT_INDEPENDENT_WITNESSES"]}
    except (ValueError,TypeError,KeyError,OSError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:128]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
