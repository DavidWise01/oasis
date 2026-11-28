#!/usr/bin/env python3
"""AETHER-312-RS: AWS CloudTrail key window and digest chain qualification.

Validates caller-supplied ListPublicKeys-like evidence, not its AWS origin.
Preserves AETHER-311 frozen source, including distinct fingerprint spellings.
Always HOLD.
"""
import argparse,base64,datetime,hashlib,json,re,sys
from pathlib import Path
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"311"))
from cloudtrail_native_integrity import unpack_gzip,verify_log,sha,signing_bytes,signature_hex
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"cloudtrail_signature_matches_selected_key":False,
      "aws_key_origin_authenticated":False,"cloudtrail_delivery_authenticated":False,
      "data_event_coverage_proven":False,"independent_external_custody_verified":False,
      "authenticated_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def canon(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def utc(s):
    if not isinstance(s,str) or not s.endswith("Z"):fail("UTC_TIMESTAMP_REQUIRED")
    try:return datetime.datetime.fromisoformat(s.replace("Z","+00:00"))
    except ValueError as e:raise ValueError("UTC_TIMESTAMP_INVALID") from e
def epoch(value):
    if isinstance(value,bool) or not isinstance(value,(float,int,str)):
        fail("KEY_VALIDITY_TIMESTAMP_INVALID")
    try:
        x=float(value)
        if not 0<x<4102444800:fail("KEY_VALIDITY_TIME_OUT_OF_RANGE")
        return datetime.datetime.fromtimestamp(x,tz=datetime.timezone.utc)
    except (ValueError,OverflowError) as e:raise ValueError("KEY_VALIDITY_TIME_INVALID") from e
def fingerprint(obj):
    # AWS docs show digestPublicKeyFingerprint in their example and
    # publicKeyFingerprint in the field-description table.
    candidates=[obj[n] for n in ("digestPublicKeyFingerprint","publicKeyFingerprint") if n in obj]
    if not candidates or len(set(candidates))!=1:fail("DIGEST_FINGERPRINT_AMBIGUOUS")
    value=candidates[0]
    if not isinstance(value,str) or not re.fullmatch("[0-9a-f]{32}",value):
        fail("DIGEST_FINGERPRINT_INVALID")
    return value
def key_index(evidence,region):
    if not isinstance(evidence,dict) or set(evidence)!={"region","PublicKeyList","NextToken"}:
        fail("LIST_PUBLIC_KEYS_EVIDENCE_SCHEMA")
    if evidence["region"]!=region or evidence["NextToken"] not in (None,""):
        fail("REGION_MISMATCH_OR_INCOMPLETE_PAGINATION")
    keys=evidence["PublicKeyList"]
    if not isinstance(keys,list) or not 1<=len(keys)<=64:fail("PUBLIC_KEY_LIST_INVALID")
    records=[]
    for rec in keys:
        if not isinstance(rec,dict) or set(rec)!={"Fingerprint","Value","ValidityStartTime","ValidityEndTime"}:
            fail("PUBLIC_KEY_RECORD_INVALID")
        if not isinstance(rec["Fingerprint"],str) or not re.fullmatch("[0-9a-f]{32}",rec["Fingerprint"]):
            fail("PUBLIC_KEY_FINGERPRINT_INVALID")
        start,end=epoch(rec["ValidityStartTime"]),epoch(rec["ValidityEndTime"])
        if not start<end:fail("KEY_VALIDITY_WINDOW_INVALID")
        try:
            der=base64.b64decode(rec["Value"],validate=True)
            public=serialization.load_der_public_key(der)
        except (ValueError,TypeError) as exc:raise ValueError("PUBLIC_KEY_DER_INVALID") from exc
        if not isinstance(public,rsa.RSAPublicKey) or public.key_size<2048:
            fail("RSA_KEY_TOO_SMALL_OR_WRONG_TYPE")
        records.append((rec["Fingerprint"],start,end,public,digest(der)))
    return records
def check_signed_digest(entry,keys,region,expected_bucket,expected_key):
    required={"digest_gzip_b64","metadata_signature_hex","expected_s3_bucket","expected_s3_key"}
    if not isinstance(entry,dict) or set(entry)!=required:fail("DIGEST_ENTRY_SCHEMA_INVALID")
    if entry["expected_s3_bucket"]!=expected_bucket or entry["expected_s3_key"]!=expected_key:
        fail("EXPECTED_DIGEST_LOCATION_CHANGED")
    try:gz=base64.b64decode(entry["digest_gzip_b64"],validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("DIGEST_BASE64_INVALID") from exc
    uncompressed=unpack_gzip(gz)
    try:obj=json.loads(uncompressed)
    except (UnicodeError,ValueError) as exc:raise ValueError("DIGEST_JSON_INVALID") from exc
    if not isinstance(obj,dict) or obj.get("digestS3Bucket")!=expected_bucket or obj.get("digestS3Object")!=expected_key:
        fail("DIGEST_LOCATION_DIVERGENCE")
    if obj.get("digestSignatureAlgorithm")!="SHA256withRSA":
        fail("DIGEST_SIGNATURE_ALGORITHM_INVALID")
    end=utc(obj.get("digestEndTime"))
    if obj.get("awsAccountId") is None:fail("DIGEST_ACCOUNT_ID_MISSING")
    fp=fingerprint(obj)
    candidates=[x for x in keys if x[0]==fp and x[1]<=end<=x[2]]
    if len(candidates)!=1:fail("REGIONAL_KEY_FINGERPRINT_OR_TIME_AMBIGUOUS")
    key=candidates[0][3]
    try:key.verify(signature_hex(entry["metadata_signature_hex"]),
                   signing_bytes(obj,uncompressed,obj.get("previousDigestSignature")),
                   padding.PKCS1v15(),hashes.SHA256())
    except InvalidSignature as e:raise ValueError("CLOUDTRAIL_RSA_SIGNATURE_INVALID") from e
    return obj,{"digest_raw_sha256":digest(gz),"digest_json_sha256":digest(uncompressed),
                "key_der_sha256":candidates[0][4],"selected_fingerprint":fp,
                "digest_end_time":obj["digestEndTime"]}
def check_chain(entries,key_records,region,account_id,log_plan,log_gzip):
    if not isinstance(entries,list) or not 1<=len(entries)<=24:
        fail("DIGEST_CHAIN_WINDOW_INVALID")
    checked=[];objects=[]
    for i,entry in enumerate(entries):
        if not isinstance(entry,dict):fail("CHAIN_ENTRY_INVALID")
        obj,result=check_signed_digest(entry,key_records,region,
                 entry["expected_s3_bucket"],entry["expected_s3_key"])
        if obj["awsAccountId"]!=account_id:fail("DIGEST_ACCOUNT_ID_CHANGED")
        if i:
            previous=objects[-1]
            for field,value in (("previousDigestS3Bucket",previous["digestS3Bucket"]),
                                ("previousDigestS3Object",previous["digestS3Object"]),
                                ("previousDigestHashValue",checked[-1]["digest_json_sha256"])):
                if obj.get(field)!=value:fail("PREVIOUS_DIGEST_CHAIN_BROKEN:"+field)
            if obj.get("previousDigestHashAlgorithm")!="SHA-256":
                fail("PREVIOUS_DIGEST_HASH_ALGORITHM_INVALID")
            if obj.get("previousDigestSignature")!=entries[i-1]["metadata_signature_hex"]:
                fail("PREVIOUS_DIGEST_SIGNATURE_LINK_INVALID")
            if utc(obj["digestEndTime"])<=utc(previous["digestEndTime"]):
                fail("DIGEST_TIME_NOT_INCREASING")
        objects.append(obj);checked.append(result)
    # Last digest must contain exact referenced log and two S3 data-event requests.
    latest=objects[-1]
    if (log_plan["expected_log_bucket"]!=entries[-1]["expected_s3_bucket"] or
        log_plan["account_id"]!=account_id or log_plan["region"]!=region):
        fail("LOG_PLAN_ANCESTRY_MISMATCH")
    # CloudTrail can deliver log objects into same bucket as digest, but not required.
    log=verify_log(log_plan,latest,log_gzip)
    return {"digests_checked":len(checked),"chain_head_sha256":checked[-1]["digest_json_sha256"],
            "key_evidence_sha256":checked[-1]["key_der_sha256"],
            "matched_request_ids":log["matched_request_ids"],
            "log_uncompressed_sha256":log["log_uncompressed_sha256"]}
def qualify(bundle):
    required={"schema","region","account_id","list_public_keys","digests","log_plan","log_gzip_b64"}
    if not isinstance(bundle,dict) or set(bundle)!=required or bundle["schema"]!="AETHER-312/qualification-v1":
        fail("BUNDLE_SCHEMA_INVALID")
    keys=key_index(bundle["list_public_keys"],bundle["region"])
    if not isinstance(bundle["account_id"],str) or not re.fullmatch("[0-9]{12}",bundle["account_id"]):
        fail("ACCOUNT_ID_INVALID")
    try:log_gzip=base64.b64decode(bundle["log_gzip_b64"],validate=True)
    except (ValueError,TypeError) as e:raise ValueError("LOG_GZIP_BASE64_INVALID") from e
    result=check_chain(bundle["digests"],keys,bundle["region"],bundle["account_id"],bundle["log_plan"],log_gzip)
    return {**HOLD,**result,"cloudtrail_signature_matches_selected_key":True,
            "reasons":["LIST_PUBLIC_KEYS_EVIDENCE_IS_CALLER_SUPPLIED_NOT_AWS_AUTHENTICATED",
                       "DIGEST_METADATA_SIGNATURE_ORIGIN_NOT_PROVEN",
                       "EVENT_SELECTOR_COVERAGE_NOT_AUTHENTICATED",
                       "EXTERNAL_STORAGE_OWNERSHIP_AND_ELAPSED_TIME_UNVERIFIED"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--bundle",type=Path,required=True)
    args=p.parse_args()
    try:
        if args.bundle.stat().st_size>32*1024*1024:fail("BUNDLE_SIZE_INVALID")
        result=qualify(json.loads(args.bundle.read_bytes()))
    except (OSError,TypeError,KeyError,ValueError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:130]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
