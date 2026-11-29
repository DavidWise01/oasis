#!/usr/bin/env python3
"""AETHER-338-RS: frozen CloudTrail key-source and exact versioned digest/log readback.

Explicit opt-in SDK capture; offline saved-record verification redoes AETHER-312
native RSA against the captured key list. The AWS response is an observation,
not independent AWS-origin attestation. HOLD always.
"""
import argparse,base64,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"337"),str(ROOT/"312"),str(ROOT/"311")]
from native_rsa_material import native_proof
from cloudtrail_key_provenance import key_index,qualify as qualify312,unpack_gzip
from provider_chronology_gate import sha,canon,rawhash
SCHEMA="AETHER-338/versioned-key-delivery-v1"
MAX=4*1024*1024
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "saved_key_source_matches_frozen_bundle":False,
 "signed_digest_versions_match":False,"signed_log_version_matches":False,
 "native_rsa_reverified":False,"aws_public_key_origin_independently_authenticated":False,
 "s3_delivery_independently_authenticated":False,
 "complete_historical_key_coverage_verified":False,
 "independent_external_custody_verified":False,
 "authenticated_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def strict(x,fields,reason):
    if not isinstance(x,dict) or set(x)!=set(fields):fail(reason)
def decode(value):
    try:return base64.b64decode(value,validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("BASE64_INVALID") from exc
def numeric_time(v):
    if not isinstance(v,datetime.datetime) or v.tzinfo is None:fail("KEY_TIME_UNAWARE")
    return v.timestamp()
def public_keys(response,region):
    if response.get("NextToken") not in (None,""):fail("KEY_PAGINATION_INCOMPLETE")
    records=response.get("PublicKeyList")
    if not isinstance(records,list) or not 1<=len(records)<=64:fail("KEY_RECORD_COUNT")
    entries=[]
    for record in records:
        if not isinstance(record,dict) or not isinstance(record.get("Value"),bytes):
            fail("KEY_RESPONSE_SCHEMA_INVALID")
        entries.append({"Fingerprint":record["Fingerprint"],
          "Value":base64.b64encode(record["Value"]).decode(),
          "ValidityStartTime":numeric_time(record["ValidityStartTime"]),
          "ValidityEndTime":numeric_time(record["ValidityEndTime"])})
    result={"region":region,"NextToken":None,"PublicKeyList":entries}
    key_index(result,region)
    return result
def digest_times(bundle):
    times=[]
    for entry in bundle["digests"]:
        raw=unpack_gzip(decode(entry["digest_gzip_b64"]))
        try:obj=json.loads(raw)
        except (ValueError,UnicodeError) as ex:raise ValueError("DIGEST_JSON_INVALID") from ex
        value=datetime.datetime.fromisoformat(obj["digestEndTime"].replace("Z","+00:00"))
        times.append(value)
    return min(times),max(times)
def sources(bundle):
    result=[{"role":"digest-"+str(i),"bucket":entry["expected_s3_bucket"],
        "key":entry["expected_s3_key"],"body":decode(entry["digest_gzip_b64"]),
        "signature_hex":entry["metadata_signature_hex"]}
        for i,entry in enumerate(bundle["digests"])]
    result.append({"role":"log","bucket":bundle["log_plan"]["expected_log_bucket"],
        "key":bundle["log_plan"]["expected_log_key"],
        "body":decode(bundle["log_gzip_b64"]),"signature_hex":None})
    return result
def validate(plan,pin,bundle,archive,plan337):
    strict(plan,{"schema","source337_plan_sha256","bundle_sha256","archive_sha256",
       "profile","region","account","key_list_sha256","objects"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-338/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    if plan["source337_plan_sha256"]!=sha(plan337) or plan["bundle_sha256"]!=sha(bundle) or plan["archive_sha256"]!=sha(archive):
        fail("FROZEN_337_SOURCE_CHANGED")
    if plan337["native_bundle_sha256"]!=sha(bundle) or plan337["archive_sha256"]!=sha(archive):
        fail("SOURCE337_ANCESTRY_CHANGED")
    if (plan["region"],plan["account"])!=(bundle["region"],bundle["account_id"]):
        fail("SOURCE_IDENTITY_CHANGED")
    if not isinstance(plan["profile"],str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}",plan["profile"]):
        fail("PROFILE_INVALID")
    if plan["key_list_sha256"]!=sha(bundle["list_public_keys"]):fail("KEY_PIN_CHANGED")
    src=sources(bundle); targets=plan["objects"]
    if not isinstance(targets,list) or len(targets)!=len(src) or not 2<=len(targets)<=25:
        fail("SOURCE_OBJECT_COUNT_CHANGED")
    used=set()
    for expected,t in zip(src,targets):
        strict(t,{"role","bucket","key","version","gzip_sha256","gzip_length","signature_hex"},
               "OBJECT_SCHEMA_INVALID")
        if (t["role"],t["bucket"],t["key"],t["signature_hex"])!=(
            expected["role"],expected["bucket"],expected["key"],expected["signature_hex"]):
            fail("OBJECT_SOURCE_BINDING_CHANGED")
        if (not isinstance(t["version"],str) or t["version"] in ("","null") or
            len(t["version"])>1024):fail("OBJECT_VERSION_UNPINNED")
        if (t["gzip_sha256"]!=rawhash(expected["body"]) or
            type(t["gzip_length"]) is not int or t["gzip_length"]!=len(expected["body"]) or
            not 1<=t["gzip_length"]<=MAX):
            fail("OBJECT_BYTES_PIN_CHANGED")
        key=(t["bucket"],t["key"],t["version"])
        if key in used:fail("DUPLICATE_OBJECT_SELECTOR")
        used.add(key)
def one_s3(t,account,s3):
    kw={"Bucket":t["bucket"],"Key":t["key"],"VersionId":t["version"],
        "ExpectedBucketOwner":account}
    rsp=s3.get_object(**kw)
    if rsp.get("VersionId")!=t["version"]:fail("S3_VERSION_CHANGED")
    body=rsp["Body"].read(MAX+1)
    if (not isinstance(body,bytes) or len(body)!=t["gzip_length"] or
        rawhash(body)!=t["gzip_sha256"] or rsp.get("ContentLength")!=len(body)):
        fail("S3_OBJECT_BYTES_OR_LENGTH_CHANGED")
    if t["signature_hex"] is not None:
        sig=(rsp.get("Metadata") or {}).get("signature")
        if not isinstance(sig,str) or sig.lower()!=t["signature_hex"].lower():
            fail("DIGEST_SIGNATURE_METADATA_CHANGED")
    return {"role":t["role"],"version":t["version"],"body_b64":base64.b64encode(body).decode(),
        "metadata_signature_hex":(rsp.get("Metadata") or {}).get("signature")
            if t["signature_hex"] is not None else None,
        "request_id":rsp.get("ResponseMetadata",{}).get("RequestId","")}
def capture(plan,pin,bundle,archive,plan337,sts,cloudtrail,s3):
    validate(plan,pin,bundle,archive,plan337)
    caller=sts.get_caller_identity()
    if caller.get("Account")!=plan["account"]:fail("STS_ACCOUNT_CHANGED")
    start,end=digest_times(bundle)
    response=cloudtrail.list_public_keys(StartTime=start,EndTime=end)
    keys=public_keys(response,plan["region"])
    if sha(keys)!=plan["key_list_sha256"]:fail("AWS_KEY_MATERIAL_OR_ROTATION_CHANGED")
    objects=[one_s3(t,plan["account"],s3) for t in plan["objects"]]
    return {"schema":SCHEMA,"plan_sha256":pin,"sts_account":caller["Account"],
        "sts_principal_arn":caller.get("Arn",""),"public_keys":keys,"objects":objects}
def verify_saved(plan,pin,bundle,archive,plan337,saved):
    validate(plan,pin,bundle,archive,plan337)
    strict(saved,{"schema","plan_sha256","sts_account","sts_principal_arn",
        "public_keys","objects"},"CAPTURE_SCHEMA_INVALID")
    if (saved["schema"]!=SCHEMA or saved["plan_sha256"]!=pin or
        saved["sts_account"]!=plan["account"]):fail("CAPTURE_IDENTITY_CHANGED")
    if not isinstance(saved["sts_principal_arn"],str):fail("CAPTURE_PRINCIPAL_INVALID")
    keys=saved["public_keys"]
    if sha(keys)!=plan["key_list_sha256"] or keys!=bundle["list_public_keys"]:
        fail("CAPTURE_KEY_MATERIAL_CHANGED")
    key_index(keys,plan["region"])
    if not isinstance(saved["objects"],list) or len(saved["objects"])!=len(plan["objects"]):
        fail("CAPTURE_OBJECT_COUNT_CHANGED")
    for obj,t,source in zip(saved["objects"],plan["objects"],sources(bundle)):
        strict(obj,{"role","version","body_b64","metadata_signature_hex","request_id"},
               "CAPTURE_OBJECT_SCHEMA_INVALID")
        raw=decode(obj["body_b64"])
        if (obj["role"]!=t["role"] or obj["version"]!=t["version"] or
            raw!=source["body"] or rawhash(raw)!=t["gzip_sha256"] or
            (obj["metadata_signature_hex"] or "").lower()!=(t["signature_hex"] or "").lower()):
            fail("CAPTURE_OBJECT_SUBSTITUTED")
    verified_bundle={**bundle,"list_public_keys":keys}
    proof,native=native_proof(verified_bundle,archive)
    if native["cloudtrail_signature_matches_selected_key"] is not True:
        fail("NATIVE_RSA_REQUALIFICATION_FAILED")
    if (plan337["expected_log_uncompressed_sha256"]!=native["log_uncompressed_sha256"] or
        plan337["expected_rsa_chain_head_sha256"]!=native["chain_head_sha256"]):
        fail("FROZEN_337_RSA_RESULT_CHANGED")
    return {**HOLD,"saved_key_source_matches_frozen_bundle":True,
        "signed_digest_versions_match":True,"signed_log_version_matches":True,
        "native_rsa_reverified":True,
        "native_chain_head_sha256":native["chain_head_sha256"],
        "record_sha256":sha(saved),
        "reasons":["AUTHENTICATED_SDK_SESSION_IS_NOT_INDEPENDENT_CUSTODY",
            "SAVED_AWS_RESPONSES_NOT_PROVIDER_ATTESTATIONS",
            "KEY_ROTATION_OUTSIDE_CAPTURED_INTERVAL_UNVERIFIED",
            "COORDINATED_RSA_KEY_AND_LOG_SUBSTITUTION_POSSIBLE_WITH_REPIN"]}
def main():
    p=argparse.ArgumentParser();subs=p.add_subparsers(dest="mode",required=True)
    for mode in ("capture","verify"):
        x=subs.add_parser(mode)
        for n in ("plan338","source337-plan","bundle312","archive336"):
            x.add_argument("--"+n,type=Path,required=True)
        x.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            x.add_argument("--execute",action="store_true")
            x.add_argument("--out",type=Path,required=True)
        else:x.add_argument("--record",type=Path,required=True)
    args=p.parse_args()
    try:
        def get(n):return json.loads(getattr(args,n.replace("-","_")).read_bytes())
        plan=get("plan338");p337=get("source337-plan");bundle=get("bundle312");archive=get("archive336")
        if args.mode=="capture":
            if not args.execute:fail("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            session=boto3.Session(profile_name=plan["profile"],region_name=plan["region"])
            saved=capture(plan,args.plan_sha256,bundle,archive,p337,
                          session.client("sts"),session.client("cloudtrail"),session.client("s3"))
            with args.out.open("x",encoding="utf-8") as out:out.write(canon(saved).decode())
            result={**HOLD,"capture_sha256":sha(saved),"capture_only":True}
        else:result=verify_saved(plan,args.plan_sha256,bundle,archive,p337,get("record"))
    except (OSError,ValueError,TypeError,KeyError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:150]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
