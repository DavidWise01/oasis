#!/usr/bin/env python3
"""AETHER-344-RS: opt-in exact S3 version readback and signed prior anchor.

A signed anchor and saved provider LastModified claims do not authenticate
their own origin, independence, or pre-response historical existence. HOLD.
"""
import argparse,base64,datetime,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"343"))
from provider_precommitment import validate as validate343,sha,rawsha,time,strict,fail,MAX_BYTES
from rotated_key_custody import canon
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"versioned_readback_matches":False,
 "signed_anchor_claims_consistent":False,"aws_origin_independently_authenticated":False,
 "anchor_preexistence_independently_verified":False,
 "independent_custodian_control_verified":False,
 "authenticated_chronology_verified":False,"posthoc_rewrite_excluded":False}
def decode(x):
    try:return base64.b64decode(x,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
def public(pem):
    try:k=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError,AttributeError) as e:raise ValueError("ANCHOR_PUBLIC_KEY_INVALID") from e
    if not isinstance(k,Ed25519PublicKey):fail("ANCHOR_KEY_TYPE_INVALID")
    return k
def iso(d):
    if not isinstance(d,datetime.datetime) or d.tzinfo is None:
        fail("S3_LASTMODIFIED_INVALID")
    return d.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def check_plan(plan,pin,p343,c343,p342,registration,answers,transports):
    strict(plan,{"schema","source343_plan_sha256","source343_capture_sha256",
      "source342_plan_sha256","registration342_sha256","answers341_sha256",
      "transport342_sha256","anchor_pem","anchor_pem_sha256",
      "anchor_controller_claim","expected_anchor_sequence",
      "prior_anchor_sha256","profile"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-344/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for field,obj in (("source343_plan_sha256",p343),("source343_capture_sha256",c343),
      ("source342_plan_sha256",p342),("registration342_sha256",registration),
      ("answers341_sha256",answers),("transport342_sha256",transports)):
        if plan[field]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+field)
    if not isinstance(plan["anchor_pem"],str) or rawsha(plan["anchor_pem"].encode())!=plan["anchor_pem_sha256"]:
        fail("ANCHOR_KEY_PIN_CHANGED")
    public(plan["anchor_pem"])
    source_keys={p342["observer_key_sha256"]}|{w["public_key_sha256"] for w in p342["transport_witnesses"]}
    source_controllers={p342["observer_controller_claim"]}|{w["controller_claim"] for w in p342["transport_witnesses"]}
    if plan["anchor_pem_sha256"] in source_keys:fail("ANCHOR_REUSES_WITNESS_KEY")
    if plan["anchor_controller_claim"] in source_controllers:fail("ANCHOR_CONTROLLER_CLAIM_REUSED")
    if (type(plan["expected_anchor_sequence"]) is not int or
        plan["expected_anchor_sequence"]<1):fail("ANCHOR_SEQUENCE_INVALID")
    if not isinstance(plan["prior_anchor_sha256"],str) or not re.fullmatch("[0-9a-f]{64}",plan["prior_anchor_sha256"]):
        fail("PRIOR_ANCHOR_PIN_INVALID")
    if not isinstance(plan["profile"],str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}",plan["profile"]):
        fail("PROFILE_INVALID")
    validate343(p343,sha(p343),p342,registration,answers,transports,c343)
def check_anchor(plan,pin,p343,c343,registration,answers,anchor):
    strict(anchor,{"schema","controller_claim","source343_plan_sha256",
      "capture343_sha256","registration_sha256","prior_anchor_sha256",
      "sequence","signed_utc_claim","nonce_b64","signature_b64"},
      "ANCHOR_SCHEMA_INVALID")
    if anchor["schema"]!="AETHER-344/signed-prior-anchor-v1":fail("ANCHOR_VERSION_INVALID")
    sig=decode(anchor["signature_b64"]);nonce=decode(anchor["nonce_b64"])
    if len(sig)!=64 or len(nonce)!=32:fail("ANCHOR_SIGNATURE_OR_NONCE_LENGTH_INVALID")
    try:public(plan["anchor_pem"]).verify(sig,canon({k:v for k,v in anchor.items() if k!="signature_b64"}))
    except InvalidSignature as e:raise ValueError("ANCHOR_SIGNATURE_INVALID") from e
    if (anchor["controller_claim"]!=plan["anchor_controller_claim"] or
        anchor["source343_plan_sha256"]!=sha(p343) or
        anchor["capture343_sha256"]!=sha(c343) or
        anchor["registration_sha256"]!=sha(registration) or
        anchor["prior_anchor_sha256"]!=plan["prior_anchor_sha256"] or
        type(anchor["sequence"]) is not int or anchor["sequence"]!=plan["expected_anchor_sequence"]):
        fail("ANCHOR_ANCESTRY_OR_REPLAY_CHANGED")
    if not time(registration["registration_utc_claim"])<=time(anchor["signed_utc_claim"])<time(answers[0]["response_utc_claim"]):
        fail("ANCHOR_CHRONOLOGY_CLAIM_INVALID")
def read_one(target,account,s3):
    reply=s3.get_object(Bucket=target["bucket"],Key=target["key"],
        VersionId=target["version"],ExpectedBucketOwner=account)
    if reply.get("VersionId")!=target["version"]:fail("S3_VERSION_CHANGED")
    raw=reply["Body"].read(MAX_BYTES+1)
    if (not isinstance(raw,bytes) or len(raw)!=target["byte_length"] or
        rawsha(raw)!=target["bytes_sha256"] or reply.get("ContentLength")!=len(raw)):
        fail("S3_OBJECT_BYTES_OR_LENGTH_CHANGED")
    return {"role":target["role"],"version":target["version"],
       "body_b64":base64.b64encode(raw).decode(),
       "last_modified_utc_claim":iso(reply.get("LastModified")),
       "request_id":reply.get("ResponseMetadata",{}).get("RequestId","")}
def capture(plan,pin,p343,c343,p342,registration,answers,transports,anchor,sts,s3):
    check_plan(plan,pin,p343,c343,p342,registration,answers,transports)
    check_anchor(plan,pin,p343,c343,registration,answers,anchor)
    identity=sts.get_caller_identity()
    if identity.get("Account")!=p343["account"]:fail("STS_ACCOUNT_CHANGED")
    return {"schema":"AETHER-344/s3-readback-v1","plan_sha256":pin,
        "sts_account":identity["Account"],"sts_principal_claim":identity.get("Arn",""),
        "rows":[read_one(t,p343["account"],s3) for t in p343["objects"]]}
def verify_saved(plan,pin,p343,c343,p342,registration,answers,transports,anchor,saved):
    check_plan(plan,pin,p343,c343,p342,registration,answers,transports)
    check_anchor(plan,pin,p343,c343,registration,answers,anchor)
    strict(saved,{"schema","plan_sha256","sts_account","sts_principal_claim","rows"},
           "READBACK_SCHEMA_INVALID")
    if (saved["schema"]!="AETHER-344/s3-readback-v1" or
        saved["plan_sha256"]!=pin or saved["sts_account"]!=p343["account"]):
        fail("READBACK_IDENTITY_CHANGED")
    if not isinstance(saved["rows"],list) or len(saved["rows"])!=3:
        fail("EXACT_THREE_READBACK_ROWS_REQUIRED")
    original=c343["rows"]
    for i,(row,t,prev) in enumerate(zip(saved["rows"],p343["objects"],original)):
        strict(row,{"role","version","body_b64","last_modified_utc_claim",
                   "request_id"},"READBACK_ROW_SCHEMA_INVALID")
        payload=decode(row["body_b64"])
        if (row["role"]!=t["role"] or row["version"]!=t["version"] or
            rawsha(payload)!=t["bytes_sha256"] or len(payload)!=t["byte_length"] or
            row["last_modified_utc_claim"]!=prev["last_modified_utc_claim"]):
            fail("S3_READBACK_DIVERGES_FROM_343")
        time(row["last_modified_utc_claim"])
    return {**HOLD,"versioned_readback_matches":True,
       "signed_anchor_claims_consistent":True,"readback_sha256":sha(saved),
       "anchor_sha256":sha(anchor),
       "reasons":["SAVED_PROVIDER_FIELDS_AND_SIGNED_TIME_ARE_NOT_ATTESTED",
         "ANCHOR_CANNOT_PROVE_HISTORICAL_EXISTENCE_BEFORE_RESPONSES",
         "SDK_CREDENTIALS_AND_CUSTODIAN_MAY_SHARE_CONTROLLER",
         "INDEPENDENT_CLOUDTRAIL_OR_OBJECT_LOCK_READBACK_NOT_INCLUDED"]}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    for mode in ("capture","verify"):
        q=sub.add_parser(mode)
        for n in ("plan344","plan343","capture343","plan342","registration342",
                  "answers341","transport342","anchor344"):
            q.add_argument("--"+n,type=Path,required=True)
        q.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            q.add_argument("--execute",action="store_true");q.add_argument("--out",type=Path,required=True)
        else:q.add_argument("--record",type=Path,required=True)
    a=p.parse_args()
    try:
        def j(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        x=[j(n) for n in ("plan344","plan343","capture343","plan342","registration342",
                          "answers341","transport342","anchor344")]
        if a.mode=="capture":
            if not a.execute:fail("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            session=boto3.Session(profile_name=x[0]["profile"],region_name=x[1]["region"])
            result=capture(x[0],a.plan_sha256,*x[1:],session.client("sts"),session.client("s3"))
            with a.out.open("x",encoding="utf-8") as fh:fh.write(canon(result).decode())
            result={**HOLD,"capture_sha256":sha(result),"capture_only":True}
        else:result=verify_saved(x[0],a.plan_sha256,*x[1:],j("record"))
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:150]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
