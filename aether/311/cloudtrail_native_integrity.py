#!/usr/bin/env python3
"""AETHER-311-RS: bounded offline AWS CloudTrail digest/log integrity qualification.

Implements CloudTrail digest data-signing string and RSA PKCS1v15/SHA256,
plus exact SHA256 hashes over decompressed log contents. Inputs are caller-held
bytes/keys; AWS-native authenticity is NOT established without independently
authenticated ListPublicKeys and delivery provenance. Always HOLD.
"""
import argparse,base64,hashlib,json,re,sys,zlib
from pathlib import Path
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from cryptography.exceptions import InvalidSignature

SCHEMA="AETHER-311/cloudtrail-offline-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"native_digest_signature_matched":False,
      "provider_key_origin_independently_verified":False,
      "provider_delivery_custody_verified":False,
      "independent_external_custody_verified":False}
MAX_FILE=4*1024*1024
MAX_JSON=8*1024*1024
def sha(raw):return hashlib.sha256(raw).hexdigest()
def hex64(value):return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None
def fail(message):raise ValueError(message)
def exact(obj,keys,reason):
    if not isinstance(obj,dict) or set(obj)!=set(keys):fail(reason)
def unpack_gzip(raw,limit=MAX_JSON):
    if not isinstance(raw,bytes) or not raw or len(raw)>MAX_FILE:fail("GZIP_RAW_LIMIT")
    inflater=zlib.decompressobj(16+zlib.MAX_WBITS)
    try:
        content=inflater.decompress(raw,limit+1)
        if len(content)>limit or not inflater.eof or inflater.unused_data:
            fail("GZIP_UNBOUNDED_OR_TRAILING")
        content+=inflater.flush()
        if len(content)>limit:fail("GZIP_EXPANDED_LIMIT")
        return content
    except zlib.error as exc:raise ValueError("GZIP_INVALID") from exc
def parse(raw,reason):
    try:return json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise ValueError(reason) from exc
def validate_plan(plan):
    exact(plan,{"schema","account_id","region","digest_bucket","digest_key",
                "digest_signature_hex","key_fingerprint","public_key_der_b64",
                "expected_log_bucket","expected_log_key","request_ids",
                "object_bucket","object_key","object_version"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-311/plan-v1":fail("PLAN_VERSION_INVALID")
    if not isinstance(plan["account_id"],str) or not re.fullmatch(r"[0-9]{12}",plan["account_id"]):
        fail("ACCOUNT_ID_INVALID")
    if not isinstance(plan["region"],str) or not re.fullmatch(r"[a-z0-9-]{3,32}",plan["region"]):
        fail("REGION_INVALID")
    for field in ("digest_bucket","digest_key","expected_log_bucket","expected_log_key",
                  "object_bucket","object_key","object_version"):
        if not isinstance(plan[field],str) or not 1<=len(plan[field])<=1024:
            fail("OBJECT_PATH_INVALID:"+field)
    if not isinstance(plan["request_ids"],list) or len(plan["request_ids"])!=2 or len(set(plan["request_ids"]))!=2:
        fail("TWO_DISTINCT_REQUEST_IDS_REQUIRED")
    if not all(isinstance(v,str) and 4<=len(v)<=256 for v in plan["request_ids"]):
        fail("REQUEST_ID_INVALID")
    if not isinstance(plan["key_fingerprint"],str) or not re.fullmatch("[0-9a-f]{32}",plan["key_fingerprint"]):
        fail("KEY_FINGERPRINT_INVALID")
def digest_fields(obj):
    for field in ("digestEndTime","digestS3Bucket","digestS3Object",
                  "digestPublicKeyFingerprint","digestSignatureAlgorithm","logFiles"):
        if field not in obj:fail("CLOUDTRAIL_DIGEST_FIELD_MISSING:"+field)
    if obj["digestSignatureAlgorithm"]!="SHA256withRSA":
        fail("DIGEST_ALGORITHM_UNSUPPORTED")
    if not isinstance(obj["logFiles"],list) or len(obj["logFiles"])>512:
        fail("LOG_FILE_COUNT_INVALID")
def signature_hex(value):
    if not isinstance(value,str) or not re.fullmatch(r"(?:[0-9a-f]{2}){64,512}",value):
        fail("DIGEST_SIGNATURE_ENCODING_INVALID")
    return bytes.fromhex(value)
def signing_bytes(digest_obj,digest_json,signature_of_previous):
    path=digest_obj["digestS3Bucket"]+"/"+digest_obj["digestS3Object"]
    return ("\n".join((digest_obj["digestEndTime"],path,sha(digest_json),
                       signature_of_previous or ""))).encode("utf-8")
def verify_digest(plan,digest_gzip):
    validate_plan(plan)
    raw=unpack_gzip(digest_gzip)
    obj=parse(raw,"DIGEST_JSON_INVALID")
    if not isinstance(obj,dict):fail("DIGEST_OBJECT_INVALID")
    digest_fields(obj)
    if (obj["digestS3Bucket"]!=plan["digest_bucket"] or
        obj["digestS3Object"]!=plan["digest_key"] or
        obj["digestPublicKeyFingerprint"]!=plan["key_fingerprint"]):
        fail("DIGEST_LOCATION_OR_FINGERPRINT_MISMATCH")
    prev=obj.get("previousDigestSignature")
    if prev is not None:signature_hex(prev)
    try:
        der=base64.b64decode(plan["public_key_der_b64"],validate=True)
        key=serialization.load_der_public_key(der)
    except (ValueError,TypeError) as exc:raise ValueError("KEY_DER_INVALID") from exc
    if not isinstance(key,rsa.RSAPublicKey) or key.key_size<2048:
        fail("RSA_PUBLIC_KEY_INVALID")
    try:key.verify(signature_hex(plan["digest_signature_hex"]),
                   signing_bytes(obj,raw,prev),padding.PKCS1v15(),hashes.SHA256())
    except InvalidSignature as exc:raise ValueError("DIGEST_RSA_SIGNATURE_INVALID") from exc
    return obj,raw
def verify_log(plan,digest_obj,log_gzip):
    log_json=unpack_gzip(log_gzip)
    references=[x for x in digest_obj["logFiles"]
        if isinstance(x,dict) and x.get("s3Bucket")==plan["expected_log_bucket"]
        and x.get("s3Object")==plan["expected_log_key"]]
    if len(references)!=1:fail("LOG_LOCATION_NOT_UNIQUE")
    entry=references[0]
    if entry.get("hashAlgorithm")!="SHA-256" or not hex64(entry.get("hashValue")):
        fail("LOG_HASH_ALGORITHM_INVALID")
    if sha(log_json)!=entry["hashValue"]:fail("LOG_CONTENT_HASH_MISMATCH")
    data=parse(log_json,"LOG_JSON_INVALID")
    if not isinstance(data,dict) or not isinstance(data.get("Records"),list):
        fail("CLOUDTRAIL_LOG_SCHEMA_INVALID")
    matched=set()
    for rec in data["Records"]:
        if not isinstance(rec,dict):continue
        if (rec.get("eventSource")!="s3.amazonaws.com" or rec.get("eventName")!="GetObject"
            or rec.get("awsRegion")!=plan["region"]):
            continue
        params=rec.get("requestParameters")
        if not isinstance(params,dict):continue
        if (params.get("bucketName")!=plan["object_bucket"] or
            params.get("key")!=plan["object_key"] or
            params.get("versionId")!=plan["object_version"]):
            continue
        if rec.get("requestID") in plan["request_ids"]:
            matched.add(rec["requestID"])
    if matched!=set(plan["request_ids"]):
        fail("S3_GETOBJECT_DATA_EVENTS_MISSING_OR_UNMATCHED")
    return {"log_uncompressed_sha256":sha(log_json),
            "matched_request_ids":sorted(matched),"record_count":len(data["Records"])}
def validate_chain(current_obj,previous_gzip,previous_signature,previous_key_der_b64):
    """Optional previous-digest link; validates digest hash, path and signature only.

    Full previous-log coverage and authenticated key origin require independent steps.
    """
    if previous_gzip is None: return False
    if any(current_obj.get(n) is None for n in
           ("previousDigestS3Bucket","previousDigestS3Object",
            "previousDigestHashValue","previousDigestSignature")):
        fail("PREVIOUS_DIGEST_LINK_MISSING")
    old_json=unpack_gzip(previous_gzip)
    old=parse(old_json,"PREVIOUS_DIGEST_JSON_INVALID")
    if not isinstance(old,dict):fail("PREVIOUS_DIGEST_INVALID")
    digest_fields(old)
    if (old["digestS3Bucket"]!=current_obj["previousDigestS3Bucket"] or
        old["digestS3Object"]!=current_obj["previousDigestS3Object"] or
        sha(old_json)!=current_obj["previousDigestHashValue"] or
        current_obj.get("previousDigestHashAlgorithm")!="SHA-256"):
        fail("PREVIOUS_DIGEST_HASH_OR_LOCATION_MISMATCH")
    if previous_signature!=current_obj["previousDigestSignature"]:
        fail("PREVIOUS_DIGEST_SIGNATURE_CHAIN_MISMATCH")
    try:
        der=base64.b64decode(previous_key_der_b64,validate=True)
        pub=serialization.load_der_public_key(der)
        if not isinstance(pub,rsa.RSAPublicKey) or pub.key_size<2048:
            fail("PREVIOUS_DIGEST_RSA_KEY_INVALID")
        pub.verify(signature_hex(previous_signature),
                   signing_bytes(old,old_json,old.get("previousDigestSignature")),
                   padding.PKCS1v15(),hashes.SHA256())
    except InvalidSignature as exc:raise ValueError("PREVIOUS_DIGEST_SIGNATURE_INVALID") from exc
    except (TypeError,ValueError) as exc:raise ValueError("PREVIOUS_DIGEST_KEY_INVALID") from exc
    return True
def qualify(plan,digest_gzip,log_gzip,prev_gzip=None,prev_key=None):
    obj,_=verify_digest(plan,digest_gzip)
    log=verify_log(plan,obj,log_gzip)
    previous_valid=validate_chain(obj,prev_gzip,obj.get("previousDigestSignature"),prev_key)
    return {**HOLD,"native_digest_signature_matched":True,
            "digest_sha256":sha(digest_gzip),"log_sha256":sha(log_gzip),
            "previous_digest_chain_matched":previous_valid,
            **log,"reasons":["PUBLIC_KEY_ORIGIN_NOT_AUTHENTICATED_AGAINST_AWS_API",
                             "CLOUDTRAIL_DELIVERY_AND_EVENT_COVERAGE_NOT_ATTESTED",
                             "EXTERNALLY_CONTROLLED_CUSTODY_UNVERIFIED",
                             "NO_AUTHENTICATED_ELAPSED_TIME"]}
def main():
    p=argparse.ArgumentParser()
    for arg in ("plan","digest-gzip","log-gzip"):
        p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--previous-digest-gzip",type=Path)
    p.add_argument("--previous-key-der-b64")
    a=p.parse_args()
    try:
        plan=json.loads(a.plan.read_bytes())
        digest_gzip=a.digest_gzip.read_bytes()
        log_gzip=a.log_gzip.read_bytes()
        prev=a.previous_digest_gzip.read_bytes() if a.previous_digest_gzip else None
        result=qualify(plan,digest_gzip,log_gzip,prev,a.previous_key_der_b64)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1
if __name__=="__main__":raise SystemExit(main())
