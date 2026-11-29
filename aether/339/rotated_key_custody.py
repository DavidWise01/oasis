#!/usr/bin/env python3
"""AETHER-339-RS: frozen AWS key-window and independently pinned root claims.

This checks internal consistency, NOT beneficial administrative independence,
AWS API response provenance, third-party custody, or authenticated time.
"""
import argparse,base64,datetime as dt,hashlib,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"rotation_windows_consistent":False,
 "externally_supplied_highwater_matches":False,"independent_custody_verified":False,
 "aws_key_origin_independently_authenticated":False,
 "independent_administrator_verified":False,"authenticated_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def canon(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def sha(value):return hashlib.sha256(canon(value)).hexdigest()
def rawsha(value):return hashlib.sha256(value).hexdigest()
def fields(value,required,error):
    if not isinstance(value,dict) or set(value)!=set(required):fail(error)
def hex64(value):return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None
def key(pem):
    try:public=serialization.load_pem_public_key(pem.encode())
    except (AttributeError,ValueError,TypeError) as exc:raise ValueError("WITNESS_PUBLIC_KEY_INVALID") from exc
    if not isinstance(public,Ed25519PublicKey):fail("WITNESS_KEY_NOT_ED25519")
    return public
def signed(statement,pem):
    fields(statement,{"schema","sequence","prior_sha256","rotation_manifest_sha256",
        "source338_capture_sha256","account","region","highwater_utc_claim",
        "controller_claim","nonce_b64","signature_b64"},"CHECKPOINT_SCHEMA_INVALID")
    if statement["schema"]!="AETHER-339/signed-checkpoint-v1":fail("CHECKPOINT_SCHEMA_VERSION_INVALID")
    try:
        nonce=base64.b64decode(statement["nonce_b64"],validate=True)
        signature=base64.b64decode(statement["signature_b64"],validate=True)
    except (TypeError,ValueError) as exc:raise ValueError("SIGNATURE_OR_NONCE_BASE64_INVALID") from exc
    if len(nonce)!=32 or len(signature)!=64:fail("CHECKPOINT_NONCE_OR_SIGNATURE_LENGTH_INVALID")
    try:key(pem).verify(signature,canon({k:v for k,v in statement.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError("CHECKPOINT_SIGNATURE_INVALID") from exc
def time(value):
    if not isinstance(value,str) or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",value) is None:
        fail("UTC_TIME_FORMAT_INVALID")
    try:return dt.datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError as exc:raise ValueError("UTC_TIME_VALUE_INVALID") from exc
def epoch(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not 0<value<4102444800:
        fail("KEY_WINDOW_EPOCH_INVALID")
    return dt.datetime.fromtimestamp(value,tz=dt.timezone.utc)
def rotation(plan,manifest,saved338):
    fields(manifest,{"schema","account","region","windows","required_digest_times"},
           "ROTATION_MANIFEST_SCHEMA_INVALID")
    if manifest["schema"]!="AETHER-339/rotation-manifest-v1":fail("ROTATION_MANIFEST_VERSION_INVALID")
    if manifest["account"]!=plan["account"] or manifest["region"]!=plan["region"]:
        fail("MANIFEST_ACCOUNT_OR_REGION_CHANGED")
    if saved338.get("sts_account")!=plan["account"]:fail("SOURCE338_ACCOUNT_CHANGED")
    keylist=saved338.get("public_keys")
    if (not isinstance(keylist,dict) or keylist.get("region")!=plan["region"] or
            keylist.get("NextToken") not in (None,"")):fail("KEY_SOURCE_PAGINATION_OR_REGION_INVALID")
    keys=keylist.get("PublicKeyList");windows=manifest["windows"]
    if not isinstance(keys,list) or not isinstance(windows,list) or not 2<=len(windows)<=32:
        fail("KEY_WINDOW_COUNT_INVALID")
    if len(keys)!=len(windows):fail("KEY_WINDOW_SOURCE_COUNT_CHANGED")
    if not isinstance(manifest["required_digest_times"],list) or not 1<=len(manifest["required_digest_times"])<=64:
        fail("DIGEST_TIMESTAMP_COUNT_INVALID")
    selected=[];seen=set()
    for window in windows:
        fields(window,{"fingerprint","key_der_sha256","valid_from","valid_until"},
               "WINDOW_SCHEMA_INVALID")
        if (not isinstance(window["fingerprint"],str) or
            re.fullmatch(r"[0-9a-f]{32}",window["fingerprint"]) is None or
            not hex64(window["key_der_sha256"])):fail("WINDOW_KEY_ID_INVALID")
        matches=[k for k in keys if isinstance(k,dict) and k.get("Fingerprint")==window["fingerprint"]]
        if len(matches)!=1 or window["fingerprint"] in seen:fail("KEY_FINGERPRINT_REUSED_OR_MISSING")
        seen.add(window["fingerprint"]);item=matches[0]
        if set(item)!={"Fingerprint","Value","ValidityStartTime","ValidityEndTime"}:
            fail("KEY_SOURCE_SCHEMA_INVALID")
        try:raw=base64.b64decode(item["Value"],validate=True)
        except (ValueError,TypeError) as exc:raise ValueError("DER_BASE64_INVALID") from exc
        if rawsha(raw)!=window["key_der_sha256"]:fail("KEY_DER_SUBSTITUTED")
        start,end=epoch(item["ValidityStartTime"]),epoch(item["ValidityEndTime"])
        if start!=time(window["valid_from"]) or end!=time(window["valid_until"]) or start>=end:
            fail("KEY_WINDOW_CHANGED")
        selected.append((start,end,window["fingerprint"]))
    selected.sort()
    for a,b in zip(selected,selected[1:]):
        if a[1]<b[0]:fail("KEY_ROTATION_GAP")
        if a[1]>b[0]:fail("KEY_ROTATION_OVERLAP")
    stamps=[time(x) for x in manifest["required_digest_times"]]
    if stamps!=sorted(set(stamps)):fail("DIGEST_TIMES_REPLAYED_OR_UNORDERED")
    for stamp in stamps:
        if sum(start<=stamp<=end for start,end,_ in selected)!=1:
            fail("DIGEST_KEY_WINDOW_COVERAGE_AMBIGUOUS")
    return {"rotation_windows":len(selected),"digest_times_covered":len(stamps)}
def verify(plan,pinned_plan_sha256,source338_plan,saved338,manifest,prior,checkpoint,external_prior_sha256):
    fields(plan,{"schema","source338_plan_sha256","source338_capture_sha256",
        "rotation_manifest_sha256","prior_checkpoint_sha256","account","region",
        "witness_public_key_pem","witness_public_key_sha256","controller_claim",
        "minimum_highwater_sequence"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-339/plan-v1" or sha(plan)!=pinned_plan_sha256:fail("PLAN_PIN_CHANGED")
    if (plan["source338_plan_sha256"]!=sha(source338_plan) or
        plan["source338_capture_sha256"]!=sha(saved338) or
        plan["rotation_manifest_sha256"]!=sha(manifest)):fail("FROZEN_SOURCE_CHANGED")
    if (not hex64(external_prior_sha256) or
        external_prior_sha256!=plan["prior_checkpoint_sha256"] or
        sha(prior)!=external_prior_sha256):fail("EXTERNAL_PRIOR_PIN_CHANGED")
    if (not isinstance(plan["witness_public_key_pem"],str) or
        rawsha(plan["witness_public_key_pem"].encode())!=plan["witness_public_key_sha256"]):
        fail("WITNESS_KEY_PIN_CHANGED")
    key(plan["witness_public_key_pem"])
    fields(prior,{"schema","sequence","head_sha256","observed_utc_claim"},"PRIOR_SCHEMA_INVALID")
    if (prior["schema"]!="AETHER-339/prior-v1" or type(prior["sequence"]) is not int or
        prior["sequence"]<1 or not hex64(prior["head_sha256"])):fail("PRIOR_INVALID")
    earlier_time=time(prior["observed_utc_claim"])
    details=rotation(plan,manifest,saved338)
    signed(checkpoint,plan["witness_public_key_pem"])
    if (checkpoint["prior_sha256"]!=sha(prior) or
        checkpoint["rotation_manifest_sha256"]!=sha(manifest) or
        checkpoint["source338_capture_sha256"]!=sha(saved338) or
        checkpoint["account"]!=plan["account"] or checkpoint["region"]!=plan["region"] or
        checkpoint["controller_claim"]!=plan["controller_claim"] or
        type(checkpoint["sequence"]) is not int or
        checkpoint["sequence"]!=prior["sequence"]+1 or
        checkpoint["sequence"]<plan["minimum_highwater_sequence"]):
        fail("CHECKPOINT_BINDING_OR_ROLLBACK")
    if time(checkpoint["highwater_utc_claim"])<earlier_time:fail("HIGHWATER_CLAIM_BACKWARD")
    return {**HOLD,**details,"rotation_windows_consistent":True,
        "externally_supplied_highwater_matches":True,"checkpoint_sha256":sha(checkpoint),
        "reasons":["EXTERNAL_PIN_IS_CALLER_SUPPLIED_NOT_INDEPENDENTLY_CUSTODIED",
         "DIFFERENT_KEY_WINDOWS_DO_NOT_ATTEST_AWS_SOURCE",
         "ONE_SIGNING_CONTROLLER_CAN_CONTROL_ALL_KEYS_AND_RECORDS",
         "HIGHWATER_UTC_FIELD_IS_NOT_AUTHENTICATED_EXTERNAL_TIME"]}
def qualify(plan,pin,source338_plan,saved338,manifest,prior,checkpoint,external_pin,bundle,archive,source337_plan):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"338"))
    from versioned_key_delivery import verify_saved as verify338
    prior_result=verify338(source338_plan,sha(source338_plan),bundle,archive,source337_plan,saved338)
    if prior_result["native_rsa_reverified"] is not True:fail("FROZEN_338_RSA_NOT_REQUALIFIED")
    result=verify(plan,pin,source338_plan,saved338,manifest,prior,checkpoint,external_pin)
    return {**result,"frozen_338_requalified":True}
def main():
    parser=argparse.ArgumentParser()
    for name in ("plan","source338-plan","capture338","rotation-manifest","prior","checkpoint","bundle312","archive336","source337-plan"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--plan-sha256",required=True)
    parser.add_argument("--external-prior-sha256",required=True)
    args=parser.parse_args()
    try:
        def read(n):return json.loads(getattr(args,n.replace("-","_")).read_bytes())
        result=qualify(read("plan"),args.plan_sha256,read("source338-plan"),read("capture338"),
            read("rotation-manifest"),read("prior"),read("checkpoint"),args.external_prior_sha256,
            read("bundle312"),read("archive336"),read("source337-plan"))
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:160]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
