#!/usr/bin/env python3
"""AETHER-352-RS: opt-in CloudTrail public-key readback and custody pins.

Checks an AWS API-shaped capture against frozen AETHER-312 key evidence, and
requires a separately signed historical receipt. No proof of external trust
root origin, preexistence, independent operators, or physical act authority.
"""
import argparse,base64,datetime,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"351"),str(ROOT/"312")]
from signed_redaction_proof import verify as verify351,sha,rawsha,canon
from cloudtrail_key_provenance import key_index,qualify as qualify312
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"native_redaction_chain_consistent":False,
 "cloudtrail_key_readback_consistent":False,"checkpoint_signature_matched":False,
 "aws_api_origin_independently_authenticated":False,
 "cloudtrail_delivery_independently_verified":False,
 "checkpoint_historical_preexistence_verified":False,
 "controller_separation_verified":False,"third_party_custody_verified":False}
def fail(s):raise ValueError(s)
def exact(x,fields,s):
    if not isinstance(x,dict) or set(x)!=set(fields):fail(s)
def timestamp(x):
    if not isinstance(x,str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",x) is None:
        fail("UTC_CLAIM_INVALID")
    try:return datetime.datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError as e:raise ValueError("UTC_CLAIM_INVALID") from e
def decode(x):
    try:return base64.b64decode(x,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
def public(pem):
    try:key=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError,AttributeError) as e:raise ValueError("CHECKPOINT_KEY_INVALID") from e
    if not isinstance(key,Ed25519PublicKey):fail("CHECKPOINT_KEY_NOT_ED25519")
    return key
def plan_check(plan,pin,p351,bundle,external_pin):
    exact(plan,{"schema","source351_plan_sha256","native_bundle_sha256",
       "account","region","profile","checkpoint_public_key_pem",
       "checkpoint_public_key_sha256","checkpoint_controller_claim",
       "previous_checkpoint_sha256","expected_sequence"},
       "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-352/key-provenance-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    if plan["source351_plan_sha256"]!=sha(p351) or plan["native_bundle_sha256"]!=sha(bundle):
        fail("FROZEN_SOURCE_CHANGED")
    if (plan["account"]!=bundle["account_id"] or plan["region"]!=bundle["region"]):
        fail("ACCOUNT_OR_REGION_CHANGED")
    if not isinstance(plan["profile"],str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}",plan["profile"]):
        fail("PROFILE_INVALID")
    if (not isinstance(plan["checkpoint_public_key_pem"],str) or
        rawsha(plan["checkpoint_public_key_pem"].encode())!=plan["checkpoint_public_key_sha256"]):
        fail("CHECKPOINT_KEY_PIN_CHANGED")
    public(plan["checkpoint_public_key_pem"])
    if not isinstance(plan["checkpoint_controller_claim"],str) or len(plan["checkpoint_controller_claim"])<4:
        fail("CONTROLLER_CLAIM_INVALID")
    if (type(plan["expected_sequence"]) is not int or plan["expected_sequence"]<1 or
        not isinstance(external_pin,str) or not re.fullmatch("[0-9a-f]{64}",external_pin) or
        plan["previous_checkpoint_sha256"]!=external_pin):
        fail("EXTERNAL_CHECKPOINT_PIN_CHANGED")
def normalized(item):
    # Python boto3 returns datetime objects and key bytes for ListPublicKeys.
    keys=item.get("PublicKeyList")
    if not isinstance(keys,list) or not 1<=len(keys)<=64:fail("KEY_LIST_INVALID")
    rows=[]
    for key in keys:
        value=key.get("Value")
        if not isinstance(value,bytes):fail("PUBLIC_KEY_BYTES_REQUIRED")
        start=key.get("ValidityStartTime");end=key.get("ValidityEndTime")
        if not isinstance(start,datetime.datetime) or not isinstance(end,datetime.datetime):
            fail("PUBLIC_KEY_WINDOW_INVALID")
        rows.append({"Fingerprint":key.get("Fingerprint"),
                     "Value":base64.b64encode(value).decode(),
                     "ValidityStartTime":start.timestamp(),
                     "ValidityEndTime":end.timestamp()})
    rows.sort(key=lambda r:r["Fingerprint"])
    return rows
def capture(plan,pin,p351,bundle,external_pin,sts,cloudtrail):
    plan_check(plan,pin,p351,bundle,external_pin)
    if sts.get_caller_identity().get("Account")!=plan["account"]:fail("STS_ACCOUNT_CHANGED")
    rows=[];token=None
    for page_number in range(16):
        kw={"NextToken":token} if token else {}
        response=cloudtrail.list_public_keys(**kw)
        rows.extend(normalized(response) if response.get("PublicKeyList") else [])
        token=response.get("NextToken")
        if not token:break
    else:fail("KEY_PAGINATION_BOUND")
    if not rows or len(rows)>64:fail("KEY_LIST_INVALID")
    return {"schema":"AETHER-352/cloudtrail-key-capture-v1",
      "plan_sha256":pin,"account":plan["account"],"region":plan["region"],
      "keys":sorted(rows,key=lambda r:r["Fingerprint"]),
      "capture_utc_claim":datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
def match_key_material(plan,pin,bundle,capture_record):
    exact(capture_record,{"schema","plan_sha256","account","region","keys",
       "capture_utc_claim"},"CAPTURE_SCHEMA_INVALID")
    if (capture_record["schema"]!="AETHER-352/cloudtrail-key-capture-v1" or
        capture_record["plan_sha256"]!=pin or capture_record["account"]!=plan["account"] or
        capture_record["region"]!=plan["region"]):
        fail("CAPTURE_ANCESTRY_CHANGED")
    timestamp(capture_record["capture_utc_claim"])
    saved=capture_record["keys"]
    if not isinstance(saved,list) or not 1<=len(saved)<=64:fail("CAPTURE_KEY_COUNT_INVALID")
    names=("Fingerprint","Value","ValidityStartTime","ValidityEndTime")
    for row in saved:exact(row,names,"CAPTURE_KEY_SCHEMA_INVALID")
    if len({r["Fingerprint"] for r in saved})!=len(saved):
        fail("CAPTURE_FINGERPRINT_REUSED")
    def normalized_digest(rows):
        return sorted([(r["Fingerprint"],r["Value"],float(r["ValidityStartTime"]),
              float(r["ValidityEndTime"])) for r in rows])
    expected=bundle["list_public_keys"]
    key_index({"region":plan["region"],"PublicKeyList":saved,"NextToken":None},plan["region"])
    key_index(expected,plan["region"])
    if normalized_digest(saved)!=normalized_digest(expected["PublicKeyList"]):
        fail("AWS_KEY_READBACK_DIFFERS_FROM_312")
    return len(saved)
def verify_receipt(plan,pin,capture_record,receipt,external_pin):
    exact(receipt,{"schema","plan_sha256","capture_sha256",
       "previous_checkpoint_sha256","controller_claim","sequence",
       "signed_utc_claim","nonce_b64","signature_b64"},
       "RECEIPT_SCHEMA_INVALID")
    if receipt["schema"]!="AETHER-352/signed-checkpoint-v1":fail("RECEIPT_VERSION_INVALID")
    sig=decode(receipt["signature_b64"])
    if len(sig)!=64 or len(decode(receipt["nonce_b64"]))!=32:
        fail("RECEIPT_SIGNATURE_OR_NONCE_INVALID")
    try:public(plan["checkpoint_public_key_pem"]).verify(sig,canon(
        {k:v for k,v in receipt.items() if k!="signature_b64"}))
    except InvalidSignature as e:raise ValueError("CHECKPOINT_SIGNATURE_INVALID") from e
    if (receipt["plan_sha256"]!=pin or receipt["capture_sha256"]!=sha(capture_record) or
        receipt["previous_checkpoint_sha256"]!=external_pin or
        receipt["controller_claim"]!=plan["checkpoint_controller_claim"] or
        type(receipt["sequence"]) is not int or
        receipt["sequence"]!=plan["expected_sequence"]):
        fail("CHECKPOINT_ANCESTRY_OR_REPLAY_CHANGED")
    if timestamp(receipt["signed_utc_claim"])<timestamp(capture_record["capture_utc_claim"]):
        fail("CHECKPOINT_TIME_CLAIM_BACKWARD")
def verify(plan,pin,p351,p350,fixture,prior349,witness350,external_prior,
           bundle,manifest,external_bundle_pin,capture_record,receipt,external_pin):
    plan_check(plan,pin,p351,bundle,external_pin)
    matched=match_key_material(plan,pin,bundle,capture_record)
    verify_receipt(plan,pin,capture_record,receipt,external_pin)
    ancestor=verify351(p351,sha(p351),p350,fixture,prior349,witness350,
                       external_prior,bundle,manifest,external_bundle_pin)
    if ancestor["native_rsa_digest_matched"] is not True or not ancestor["deterministic_redaction_replayed"]:
        fail("FROZEN_351_REJECTED")
    return {**HOLD,"native_redaction_chain_consistent":True,
      "cloudtrail_key_readback_consistent":True,"checkpoint_signature_matched":True,
      "readback_keys":matched,"capture_sha256":sha(capture_record),
      "checkpoint_sha256":sha(receipt),
      "reasons":["LIST_PUBLIC_KEYS_CAPTURE_IS_CALLER_SUPPLIED_IN_OFFLINE_VERIFIER",
       "STS_ACCOUNT_AND_LIST_PUBLIC_KEYS_SHARE_SAME_AWS_CREDENTIAL_CONTEXT",
       "SIGNED_CHECKPOINT_DOES_NOT_PROVE_INDEPENDENT_ISSUER_OR_PREEXISTENCE",
       "FULL_REAL_WORLD_SOURCE_DELIVERY_AND_TIME_UNAUTHENTICATED"]}
def main():
    ap=argparse.ArgumentParser()
    names=("plan352","plan351","plan350","fixture350","prior349","witness350",
         "bundle312","manifest351","capture352","checkpoint352")
    for n in names:ap.add_argument("--"+n,type=Path,required=True)
    ap.add_argument("--plan-sha256",required=True)
    ap.add_argument("--external-prior-sha256",required=True)
    ap.add_argument("--external-bundle-sha256",required=True)
    ap.add_argument("--external-checkpoint-sha256",required=True)
    args=ap.parse_args()
    try:
        def load(n):return json.loads(getattr(args,n).read_bytes())
        x=[load(n) for n in names]
        result=verify(x[0],args.plan_sha256,*x[1:6],args.external_prior_sha256,
            x[6],x[7],args.external_bundle_sha256,x[8],x[9],args.external_checkpoint_sha256)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:160]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
