#!/usr/bin/env python3
"""AETHER-313-RS: opt-in AWS CloudTrail key, digest metadata and selector readback.

Uses credentialed read-only boto3 APIs only on explicit capture. Offline
verification checks returned fields and AETHER-312 chain consistency, but
caller-supplied capture JSON cannot independently prove account/control.
"""
import argparse,base64,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"312"))
from cloudtrail_key_provenance import qualify as qualify312,unpack_gzip,utc,sha
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"aws_origin_independently_authenticated":False,
      "independent_custodian_verified":False,"independent_elapsed_time_verified":False,
      "complete_data_event_coverage_verified":False}
SCHEMA="AETHER-313/aws-key-and-delivery-v1"
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def hex64(x):return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) is not None
def stop(s):raise ValueError(s)
def strict(x,keys,error):
    if not isinstance(x,dict) or set(x)!=set(keys):stop(error)
def time_bounds(bundle):
    ends=[]
    for entry in bundle["digests"]:
        data=unpack_gzip(base64.b64decode(entry["digest_gzip_b64"],validate=True))
        value=json.loads(data)
        ends.append(utc(value["digestEndTime"]))
    if not ends or len(ends)>24:stop("DIGEST_SET_INVALID")
    return min(ends),max(ends)
def iso(dt):
    if not isinstance(dt,datetime.datetime):stop("AWS_TIMESTAMP_INVALID")
    if dt.tzinfo is None:stop("NAIVE_AWS_TIMESTAMP_REJECTED")
    return dt.astimezone(datetime.timezone.utc).isoformat().replace("+00:00","Z")
def clean_keys(result):
    if not isinstance(result,dict) or not isinstance(result.get("PublicKeyList"),list):
        stop("AWS_PUBLIC_KEYS_RESPONSE_INVALID")
    out=[]
    for p in result["PublicKeyList"]:
        if not isinstance(p,dict):stop("AWS_PUBLIC_KEY_ENTRY_INVALID")
        val=p["Value"]
        if not isinstance(val,bytes):stop("AWS_PUBLIC_KEY_NOT_BYTES")
        out.append({"Fingerprint":p["Fingerprint"],"Value":base64.b64encode(val).decode(),
                    "ValidityStartTime":p["ValidityStartTime"].timestamp(),
                    "ValidityEndTime":p["ValidityEndTime"].timestamp()})
    return {"PublicKeyList":out,"NextToken":result.get("NextToken")}
def validate_selector_field(fields):
    if not isinstance(fields,list):return False
    named={field.get("Field"):field for field in fields if isinstance(field,dict)}
    event=named.get("eventCategory")
    resource=named.get("resources.type")
    name=named.get("eventName")
    readonly=named.get("readOnly")
    if not event or "Data" not in event.get("Equals",[]):return False
    if not resource or "AWS::S3::Object" not in resource.get("Equals",[]):return False
    if name and "GetObject" not in name.get("Equals",[]):return False
    if readonly and "false" in readonly.get("Equals",[]):return False
    if any("Not" in k for field in named.values() for k in field):
        return False
    return True
def selector_allows_read(selectors,bucket,key):
    # Deliberately conservative; explicit selectors are only configuration
    # claims, not proof that event delivery was continuous.
    if not isinstance(selectors,dict):stop("SELECTOR_RESPONSE_INVALID")
    advanced=selectors.get("AdvancedEventSelectors") or []
    if advanced:
        for sel in advanced:
            if not isinstance(sel,dict):continue
            if validate_selector_field(sel.get("FieldSelectors")):
                fields={f["Field"]:f for f in sel["FieldSelectors"]}
                resource=fields.get("resources.ARN")
                if resource:
                    locations=resource.get("StartsWith",[])+resource.get("Equals",[])
                    uri="arn:aws:s3:::"+bucket+"/"+key
                    if not any(uri.startswith(p) for p in locations):continue
                return True
        return False
    traditional=selectors.get("EventSelectors",[])
    if not isinstance(traditional,list):return False
    target="arn:aws:s3:::"+bucket+"/"+key
    for sel in traditional:
        if not isinstance(sel,dict) or sel.get("ReadWriteType")=="WriteOnly":continue
        for resource in sel.get("DataResources",[]):
            if resource.get("Type")=="AWS::S3::Object" and any(
                target.startswith(s) for s in resource.get("Values",[]) if isinstance(s,str)
            ):return True
    return False
def acquire(bundle,trail,region,expected_owner,ct_client,s3_client,sts_client):
    """Injectable clients; no AWS call unless invoked by an explicit caller."""
    if bundle["region"]!=region or not re.fullmatch(r"[0-9]{12}",expected_owner):
        stop("REGION_OR_OWNER_INVALID")
    start,end=time_bounds(bundle)
    identity=sts_client.get_caller_identity()
    if identity.get("Account")!=expected_owner:stop("CALLING_ACCOUNT_CHANGED")
    response=ct_client.list_public_keys(StartTime=start,EndTime=end)
    if response.get("NextToken"):stop("KEY_LIST_PAGINATION_INCOMPLETE")
    keys=clean_keys(response)
    status=ct_client.get_trail_status(Name=trail)
    if not status.get("IsLogging") or status.get("LatestDigestDeliveryError"):
        stop("TRAIL_LOGGING_OR_DIGEST_DELIVERY_ERROR")
    delivery=status.get("LatestDigestDeliveryTime")
    if not isinstance(delivery,datetime.datetime) or delivery<end:
        stop("DIGEST_DELIVERY_BEHIND_DIGEST_END")
    selectors=ct_client.get_event_selectors(TrailName=trail)
    logplan=bundle["log_plan"]
    if not selector_allows_read(selectors,logplan["object_bucket"],logplan["object_key"]):
        stop("S3_GETOBJECT_SELECTOR_NOT_ESTABLISHED")
    metadata=[]
    for entry in bundle["digests"]:
        bucket=entry["expected_s3_bucket"];key=entry["expected_s3_key"]
        head=s3_client.head_object(Bucket=bucket,Key=key,ExpectedBucketOwner=expected_owner)
        signature=head.get("Metadata",{}).get("signature")
        if not isinstance(signature,str) or not re.fullmatch(r"[0-9a-fA-F]{128,1024}",signature):
            stop("S3_DIGEST_SIGNATURE_METADATA_MISSING")
        if signature.lower()!=entry["metadata_signature_hex"].lower():
            stop("S3_DIGEST_METADATA_SIGNATURE_CHANGED")
        metadata.append({"bucket":bucket,"key":key,"signature_hex":signature.lower(),
                         "version_id":head.get("VersionId"),"request_id":head.get("ResponseMetadata",{}).get("RequestId","")})
    return {"schema":SCHEMA,"region":region,"trail":trail,"expected_owner":expected_owner,
            "bundle_sha256":sha(canon(bundle)),"list_public_keys":{**keys,"region":region},
            "digest_metadata":metadata,"selector_allowance_claim":True,
            "is_logging":True,"latest_digest_delivery_time":iso(delivery),
            "sts_caller_account":identity["Account"],
            "captured_operation_claims":["ListPublicKeys","GetTrailStatus",
               "GetEventSelectors","HeadObject","GetCallerIdentity"]}
def reconcile(bundle,evidence):
    strict(evidence,{"schema","region","trail","expected_owner","bundle_sha256",
        "list_public_keys","digest_metadata","selector_allowance_claim",
        "is_logging","latest_digest_delivery_time","sts_caller_account",
        "captured_operation_claims"},"EVIDENCE_SCHEMA_INVALID")
    if evidence["schema"]!=SCHEMA or evidence["bundle_sha256"]!=sha(canon(bundle)):
        stop("BUNDLE_PIN_CHANGED")
    if (evidence["region"]!=bundle["region"] or evidence["expected_owner"]!=bundle["account_id"]
        or evidence["sts_caller_account"]!=bundle["account_id"]):
        stop("AWS_ACCOUNT_OR_REGION_CONFLICT")
    if evidence["is_logging"] is not True or evidence["selector_allowance_claim"] is not True:
        stop("TRAIL_OR_SELECTOR_REJECTED")
    _,end=time_bounds(bundle)
    if utc(evidence["latest_digest_delivery_time"])<end:
        stop("DIGEST_DELIVERY_TOO_EARLY")
    metas=evidence["digest_metadata"]
    if not isinstance(metas,list) or len(metas)!=len(bundle["digests"]):
        stop("DIGEST_METADATA_COUNT_INVALID")
    for row,entry in zip(metas,bundle["digests"]):
        if (row["bucket"]!=entry["expected_s3_bucket"] or
            row["key"]!=entry["expected_s3_key"] or
            row["signature_hex"]!=entry["metadata_signature_hex"].lower()):
            stop("S3_DIGEST_METADATA_BINDING_CHANGED")
    derived={**bundle,"list_public_keys":evidence["list_public_keys"]}
    result=qualify312(derived)
    return {**HOLD,"offline_crypto_verified_against_claimed_aws_keys":True,
            "digest_chain_head_sha256":result["chain_head_sha256"],
            "matched_request_ids":result["matched_request_ids"],
            "evidence_sha256":sha(canon(evidence)),
            "reasons":["SAVED_AWS_API_RESPONSES_NOT_INDEPENDENT_KEY_ORIGIN_PROOF",
                       "TRAIL_SELECTOR_CONFIGURATION_NOT_PROOF_OF_HISTORICAL_COVERAGE",
                       "DIGEST_DELIVERY_TIME_NOT_AUTHENTICATED_ELAPSED_TIME",
                       "NO_SEPARATE_CUSTODIAN_PROVENANCE"]}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="action",required=True)
    x=sub.add_parser("capture")
    x.add_argument("--bundle",type=Path,required=True);x.add_argument("--trail",required=True)
    x.add_argument("--region",required=True);x.add_argument("--expected-owner",required=True)
    x.add_argument("--out",type=Path,required=True)
    y=sub.add_parser("reconcile")
    y.add_argument("--bundle",type=Path,required=True);y.add_argument("--evidence",type=Path,required=True)
    args=p.parse_args()
    try:
        bundle=json.loads(args.bundle.read_bytes())
        if args.action=="capture":
            import boto3
            result=acquire(bundle,args.trail,args.region,args.expected_owner,
                boto3.client("cloudtrail",region_name=args.region),
                boto3.client("s3",region_name=args.region),
                boto3.client("sts",region_name=args.region))
            with args.out.open("x",encoding="utf-8") as handle:
                handle.write(canon(result).decode())
            result={**HOLD,"capture_evidence_sha256":sha(canon(result)),
                    "captured_record_only":True,
                    "reasons":["LIVE_AWS_CLIENT_READBACK_NOT_INDEPENDENT_CUSTODY_PROOF"]}
        else:result=reconcile(bundle,json.loads(args.evidence.read_bytes()))
    except (OSError,KeyError,ValueError,TypeError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,indent=2,sort_keys=True))
    return 1
if __name__=="__main__":raise SystemExit(main())
