#!/usr/bin/env python3
"""AETHER-354-RS: exact-version CloudTrail ingress and checkpoint consistency.

S3 API-shaped evidence and signed time are caller-supplied unless an authorized
operator separately executes the read-only collector. Nothing here verifies
independent historical custody or authorizes physical actions. Always HOLD.
"""
import argparse,base64,datetime,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"353"),str(ROOT/"352"),str(ROOT/"312")]
from event_fixture_provenance import sha,rawsha,canon
from cloudtrail_key_provenance import qualify as native312
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"versioned_source_bytes_matched":False,
 "rsa_native_digest_matched":False,"signed_checkpoint_consistent":False,
 "aws_source_independently_authenticated":False,
 "historical_preexistence_verified":False,
 "external_custody_independently_verified":False,
 "provider_timestamp_verified":False,
 "s3_log_delivery_independently_verified":False}
MAX_SIZE=4*1024*1024
def fail(reason):raise ValueError(reason)
def exact(x,keys,code):
    if not isinstance(x,dict) or set(x)!=set(keys):fail(code)
def utc(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",value):
        fail("UTC_FORMAT_INVALID")
    try:return datetime.datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=datetime.timezone.utc)
    except ValueError as e:raise ValueError("UTC_INVALID") from e
def stamp(value):
    if not isinstance(value,datetime.datetime) or value.tzinfo is None:
        fail("S3_TIME_INVALID")
    return value.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def b64(value):
    try:return base64.b64decode(value,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("B64_INVALID") from e
def key(pem):
    try:k=serialization.load_pem_public_key(pem.encode())
    except (AttributeError,TypeError,ValueError) as e:raise ValueError("CHECKPOINT_KEY_INVALID") from e
    if not isinstance(k,Ed25519PublicKey):fail("CHECKPOINT_KEY_NOT_ED25519")
    return k
def select_bytes(bundle):
    entries=bundle["digests"]
    if not isinstance(entries,list) or len(entries)!=2:fail("EXACT_TWO_DIGESTS_REQUIRED")
    result=[]
    for i,e in enumerate(entries):
        expected=b64(e["digest_gzip_b64"])
        result.append(("digest-"+str(i),e["expected_s3_bucket"],e["expected_s3_key"],expected))
    result.append(("log",bundle["log_plan"]["expected_log_bucket"],
        bundle["log_plan"]["expected_log_key"],b64(bundle["log_gzip_b64"])))
    if any(not 1<=len(x[3])<=MAX_SIZE for x in result):fail("SOURCE_BYTE_LIMIT")
    return result
def check_plan(plan,pin,bundle,external_prior):
    exact(plan,{"schema","native_bundle_sha256","account","region","profile",
        "selectors","checkpoint_pem","checkpoint_pem_sha256","checkpoint_controller",
        "prior_external_checkpoint_sha256","expected_sequence"},
        "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-354/source-ingress-v1" or pin!=sha(plan):
        fail("PLAN_PIN_CHANGED")
    if plan["native_bundle_sha256"]!=sha(bundle):
        fail("FROZEN_BUNDLE_CHANGED")
    if plan["account"]!=bundle["account_id"] or plan["region"]!=bundle["region"]:
        fail("ACCOUNT_REGION_MISMATCH")
    if not isinstance(plan["profile"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",plan["profile"]):
        fail("PROFILE_INVALID")
    if not isinstance(plan["checkpoint_pem"],str) or rawsha(plan["checkpoint_pem"].encode())!=plan["checkpoint_pem_sha256"]:
        fail("CHECKPOINT_KEY_PIN_CHANGED")
    key(plan["checkpoint_pem"])
    if (not isinstance(external_prior,str) or
        not re.fullmatch(r"[a-f0-9]{64}",external_prior) or
        external_prior!=plan["prior_external_checkpoint_sha256"]):
        fail("EXTERNAL_PRIOR_PIN_CHANGED")
    if type(plan["expected_sequence"]) is not int or plan["expected_sequence"]<1:
        fail("SEQUENCE_POLICY_INVALID")
    sources=select_bytes(bundle)
    selectors=plan["selectors"]
    if not isinstance(selectors,list) or len(selectors)!=3:fail("THREE_VERSION_SELECTORS_REQUIRED")
    unique=set()
    for selector,(role,bucket,path,blob) in zip(selectors,sources):
        exact(selector,{"role","bucket","key","version_id","raw_sha256",
                        "byte_length"},"SELECTOR_SCHEMA_INVALID")
        if (selector["role"]!=role or selector["bucket"]!=bucket or
            selector["key"]!=path or selector["raw_sha256"]!=rawsha(blob) or
            selector["byte_length"]!=len(blob)):
            fail("SOURCE_SELECTOR_DIVERGED")
        version=selector["version_id"]
        if not isinstance(version,str) or not version or version=="null":
            fail("SOURCE_VERSION_UNPINNED")
        t=(bucket,path,version)
        if t in unique:fail("DUPLICATE_SOURCE_SELECTOR")
        unique.add(t)
    return sources
def read_only_capture(plan,pin,bundle,external_prior,sts,s3):
    sources=check_plan(plan,pin,bundle,external_prior)
    if sts.get_caller_identity().get("Account")!=plan["account"]:
        fail("STS_ACCOUNT_CHANGED")
    rows=[]
    for selector,(role,_,_,expected) in zip(plan["selectors"],sources):
        response=s3.get_object(Bucket=selector["bucket"],Key=selector["key"],
           VersionId=selector["version_id"],ExpectedBucketOwner=plan["account"])
        if response.get("DeleteMarker") is True or response.get("VersionId")!=selector["version_id"]:
            fail("S3_SOURCE_VERSION_CHANGED")
        blob=response["Body"].read(MAX_SIZE+1)
        if (not isinstance(blob,bytes) or blob!=expected or
            response.get("ContentLength")!=len(blob)):
            fail("S3_SOURCE_BYTES_CHANGED")
        rows.append({"role":role,"version_id":selector["version_id"],
          "raw_b64":base64.b64encode(blob).decode(),
          "last_modified_utc_claim":stamp(response.get("LastModified")),
          "request_id":response.get("ResponseMetadata",{}).get("RequestId","")})
    return {"schema":"AETHER-354/source-capture-v1","plan_sha256":pin,
       "account":plan["account"],"rows":rows}
def validate_capture(plan,pin,bundle,external_prior,capture):
    sources=check_plan(plan,pin,bundle,external_prior)
    exact(capture,{"schema","plan_sha256","account","rows"},"CAPTURE_SCHEMA_INVALID")
    if (capture["schema"]!="AETHER-354/source-capture-v1" or
        capture["plan_sha256"]!=pin or capture["account"]!=plan["account"]):
        fail("CAPTURE_ANCESTRY_CHANGED")
    if not isinstance(capture["rows"],list) or len(capture["rows"])!=3:
        fail("THREE_S3_READBACKS_REQUIRED")
    for i,(row,selector,source) in enumerate(zip(capture["rows"],plan["selectors"],sources)):
        exact(row,{"role","version_id","raw_b64","last_modified_utc_claim",
               "request_id"},"READBACK_ROW_SCHEMA_INVALID")
        if (row["role"]!=selector["role"] or row["version_id"]!=selector["version_id"] or
            b64(row["raw_b64"])!=source[3]):
            fail("READBACK_BYTES_OR_VERSION_DIVERGED:"+str(i))
        utc(row["last_modified_utc_claim"])
        if not isinstance(row["request_id"],str) or not row["request_id"]:
            fail("S3_REQUEST_ID_MISSING")
    return len(sources)
def validate_checkpoint(plan,pin,capture,receipt,external_prior):
    exact(receipt,{"schema","capture_sha256","plan_sha256","controller_claim",
       "previous_checkpoint_sha256","sequence","issued_utc_claim","nonce_b64",
       "signature_b64"},"CHECKPOINT_SCHEMA_INVALID")
    if receipt["schema"]!="AETHER-354/signed-checkpoint-v1":
        fail("CHECKPOINT_SCHEMA_VERSION_INVALID")
    signature=b64(receipt["signature_b64"])
    if len(signature)!=64 or len(b64(receipt["nonce_b64"]))!=32:
        fail("CHECKPOINT_SIGNATURE_LENGTH_INVALID")
    try:key(plan["checkpoint_pem"]).verify(signature,canon(
        {k:v for k,v in receipt.items() if k!="signature_b64"}))
    except InvalidSignature as e:raise ValueError("CHECKPOINT_SIGNATURE_INVALID") from e
    if (receipt["capture_sha256"]!=sha(capture) or receipt["plan_sha256"]!=pin or
        receipt["controller_claim"]!=plan["checkpoint_controller"] or
        receipt["previous_checkpoint_sha256"]!=external_prior or
        type(receipt["sequence"]) is not int or
        receipt["sequence"]!=plan["expected_sequence"]):
        fail("CHECKPOINT_ANCESTRY_OR_REPLAY")
    claimed=utc(receipt["issued_utc_claim"])
    if any(utc(row["last_modified_utc_claim"])>claimed for row in capture["rows"]):
        fail("CHECKPOINT_TIME_CLAIM_BEFORE_SOURCE")
def qualify(plan,pin,bundle,capture,receipt,external_prior):
    count=validate_capture(plan,pin,bundle,external_prior,capture)
    validate_checkpoint(plan,pin,capture,receipt,external_prior)
    native=native312(bundle)
    if native["cloudtrail_signature_matches_selected_key"] is not True:
        fail("NATIVE_RSA_NOT_ACCEPTED")
    return {**HOLD,"versioned_source_bytes_matched":True,
        "rsa_native_digest_matched":True,"signed_checkpoint_consistent":True,
        "source_objects_checked":count,"capture_sha256":sha(capture),
        "checkpoint_sha256":sha(receipt),
        "reasons":["SAVED_S3_RESPONSES_CANNOT_AUTHENTICATE_THEIR_OWN_ORIGIN",
           "SIGNING_KEY_AND_EXTERNAL_PRIOR_CHECKPOINT_CUSTODY_UNVERIFIED",
           "AWS_LISTPUBLICKEYS_AND_CLOUDTRAIL_LOG_DELIVERY_NOT_INDEPENDENTLY_AUTHENTICATED",
           "SIGNED_TIMES_DO_NOT_PROVE_REAL_WORLD_PREEXISTENCE"]}
def main():
    p=argparse.ArgumentParser()
    for name in ("plan354","bundle312","capture354","checkpoint354"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n).read_bytes())
        result=qualify(load("plan354"),a.plan_sha256,load("bundle312"),
              load("capture354"),load("checkpoint354"),a.external_prior_sha256)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:150]]}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1
if __name__=="__main__":raise SystemExit(main())
