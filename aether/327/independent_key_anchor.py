#!/usr/bin/env python3
"""AETHER-327-RS: independently pinned key ancestry boundary and forgery probe.

Local signed digest parity is insufficient when attacker controls both RSA key
and digest. Ed25519 witness is checked against a separately supplied SHA-256
pin of its public key; who controls that pin remains unverified. HOLD always.
"""
import argparse,base64,hashlib,json,re,sys
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"326"),str(ROOT/"312")]
from aws_key_digest_provenance import verify_saved as verify326
from cloudtrail_key_provenance import qualify as qualify312
SCHEMA="AETHER-327/key-source-anchor-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"aws_key_origin_independently_authenticated":False,
 "independent_custody_verified":False,"external_highwater_verified":False,
 "historical_selector_coverage_verified":False,"authenticated_elapsed_time_verified":False}
def fail(s):raise ValueError(s)
def strict(obj,keys,reason):
    if not isinstance(obj,dict) or set(obj)!=set(keys):fail(reason)
def canon(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def digest(data):return hashlib.sha256(data).hexdigest()
def sha(obj):return digest(canon(obj))
def hex64(value):return isinstance(value,str) and re.fullmatch("[0-9a-f]{64}",value) is not None
def b64(value):
    try:return base64.b64decode(value,validate=True)
    except (TypeError,ValueError) as e:raise ValueError("BASE64_INVALID") from e
def key_roots(bundles):
    if not isinstance(bundles,list) or len(bundles)!=2:fail("TWO_BUNDLES_REQUIRED")
    out=[]
    for bundle in bundles:
        keys=bundle["list_public_keys"]
        if keys.get("region")!=bundle["region"] or keys.get("NextToken") not in (None,""):
            fail("KEY_REGION_OR_PAGINATION_INVALID")
        records=keys["PublicKeyList"]
        if not isinstance(records,list) or not 1<=len(records)<=64:
            fail("KEY_RECORD_COUNT_INVALID")
        canonical_keys=[]
        for row in records:
            if not isinstance(row,dict) or set(row)!={"Fingerprint","Value","ValidityStartTime","ValidityEndTime"}:
                fail("KEY_RECORD_SCHEMA")
            raw=b64(row["Value"])
            if not raw or len(raw)>8192:fail("KEY_MATERIAL_INVALID")
            if not isinstance(row["Fingerprint"],str) or not re.fullmatch("[0-9a-f]{32}",row["Fingerprint"]):
                fail("KEY_FINGERPRINT_INVALID")
            if (type(row["ValidityStartTime"]) not in (int,float) or
                type(row["ValidityEndTime"]) not in (int,float) or
                not 0<row["ValidityStartTime"]<row["ValidityEndTime"]<4102444800):
                fail("KEY_WINDOW_INVALID")
            canonical_keys.append({"fingerprint":row["Fingerprint"],"der_sha256":digest(raw),
                                   "start":row["ValidityStartTime"],"end":row["ValidityEndTime"]})
        out.append({"region":bundle["region"],"account":bundle["account_id"],
                    "key_list_sha256":sha(keys),"keys":canonical_keys})
    return out
def validate(plan,pin,source326,bundles):
    strict(plan,{"schema","source326_plan_sha256","source_bundles_sha256",
                 "expected_key_roots","witness_key_sha256","witness_domain_claim",
                 "expected_anchor_sequence","expected_anchor_head_sha256"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-327/plan-v1" or not hex64(pin) or sha(plan)!=pin:
        fail("PLAN_PIN_INVALID")
    if plan["source326_plan_sha256"]!=sha(source326) or plan["source_bundles_sha256"]!=sha(bundles):
        fail("SOURCE_326_CHANGED")
    roots=key_roots(bundles)
    if plan["expected_key_roots"]!=roots:fail("KEY_ANCESTRY_CHANGED")
    if not hex64(plan["witness_key_sha256"]) or not hex64(plan["expected_anchor_head_sha256"]):
        fail("ANCHOR_PIN_INVALID")
    if type(plan["expected_anchor_sequence"]) is not int or plan["expected_anchor_sequence"]<1:
        fail("ANCHOR_SEQUENCE_INVALID")
    if not isinstance(plan["witness_domain_claim"],str) or not plan["witness_domain_claim"]:
        fail("WITNESS_DOMAIN_CLAIM_INVALID")
def signed_anchor(plan,pin,bundles,statement,public_pem):
    strict(statement,{"schema","source_plan_sha256","key_roots","sequence",
                      "head_sha256","custodian_domain_claim","nonce","signature_b64"},
           "WITNESS_SCHEMA_INVALID")
    if not isinstance(public_pem,str) or digest(public_pem.encode())!=plan["witness_key_sha256"]:
        fail("EXTERNAL_WITNESS_KEY_PIN_CHANGED")
    try:
        pub=serialization.load_pem_public_key(public_pem.encode())
    except (ValueError,TypeError) as e:raise ValueError("WITNESS_PEM_INVALID") from e
    if not isinstance(pub,Ed25519PublicKey):fail("WITNESS_KEY_TYPE_INVALID")
    body={k:v for k,v in statement.items() if k!="signature_b64"}
    try:pub.verify(b64(statement["signature_b64"]),canon(body))
    except (ValueError,InvalidSignature) as e:raise ValueError("WITNESS_SIGNATURE_INVALID") from e
    if (statement["schema"]!="AETHER-327/key-source-witness-v1" or
        statement["source_plan_sha256"]!=pin or
        statement["key_roots"]!=key_roots(bundles) or
        statement["sequence"]!=plan["expected_anchor_sequence"] or
        statement["head_sha256"]!=plan["expected_anchor_head_sha256"] or
        statement["custodian_domain_claim"]!=plan["witness_domain_claim"]):
        fail("WITNESS_ANCHOR_SUBSTITUTED")
    if not isinstance(statement["nonce"],str) or not 16<=len(statement["nonce"])<=128:
        fail("WITNESS_NONCE_INVALID")
def verify(plan,pin,source326,bundles,capture326,statement,public_pem):
    validate(plan,pin,source326,bundles)
    signed_anchor(plan,pin,bundles,statement,public_pem)
    previous=verify326(source326,sha(source326),
                       {"schema":"AETHER-325/plan-v1","targets":[
                           {"profile":t["profile"]} for t in source326["targets"]]},
                       bundles,capture326) if False else None
    # Re-run source chain against a separately provided frozen AETHER-325
    # plan: this phase cannot reconstruct the complete source plan.
    results=[qualify312(bundle) for bundle in bundles]
    if not all(r["cloudtrail_signature_matches_selected_key"] for r in results):
        fail("RSA_CHAIN_MISSING")
    return {**HOLD,"rsa_digest_parity_with_supplied_keys":True,
            "witness_signature_matches_pinned_key":True,
            "key_roots_equal_signed_statement":True,
            "chain_heads":[r["chain_head_sha256"] for r in results],
            "reasons":["PUBLIC_KEY_PIN_PROVENANCE_NOT_INDEPENDENTLY_OBSERVED",
                       "SIGNED_WITNESS_COULD_SHARE_OPERATOR_ANCESTRY",
                       "SELF_CONSISTENT_REPLACEMENT_RSA_BUNDLE_CAN_PASS_WITH_REPIN",
                       "SOURCE_326_CAPTURE_NOT_YET_REVALIDATED"]}
def forgery_probe(original,substitute,anchor):
    """Detect coordinated key+digest+log substitution against a frozen root."""
    if not isinstance(anchor,list) or len(anchor)!=2:fail("TWO_ANCHORS_REQUIRED")
    original_roots=key_roots(original)
    if original_roots!=anchor:fail("ORIGINAL_ROOT_ANCHOR_CHANGED")
    # A substituted bundle may verify cryptographically in isolation.
    reports=[qualify312(x) for x in substitute]
    substituted=key_roots(substitute)
    if substituted==anchor:fail("NO_KEY_ROOT_CHANGE_DETECTED")
    return {**HOLD,"substitute_local_rsa_parity":all(
                r["cloudtrail_signature_matches_selected_key"] for r in reports),
            "independent_pin_rejects_coordinated_key_substitution":True,
            "reasons":["PIN_ORIGIN_NOT_ATTESTED_AS_INDEPENDENT"]}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    v=sub.add_parser("verify")
    for key in ("plan","source326-plan","bundles","witness","witness-key"):
        v.add_argument("--"+key,type=Path,required=True)
    v.add_argument("--plan-sha256",required=True)
    f=sub.add_parser("probe")
    for key in ("original","substituted","anchor"):
        f.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args()
    try:
        if args.mode=="verify":
            data=lambda k:json.loads(getattr(args,k.replace("-","_")).read_bytes())
            result=verify(data("plan"),args.plan_sha256,data("source326-plan"),
                          data("bundles"),None,data("witness"),
                          args.witness_key.read_text())
        else:
            data=lambda k:json.loads(getattr(args,k).read_bytes())
            result=forgery_probe(data("original"),data("substituted"),data("anchor"))
    except (OSError,ValueError,TypeError,KeyError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:150]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
