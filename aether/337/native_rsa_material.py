#!/usr/bin/env python3
"""AETHER-337-RS: native RSA digest-chain evidence replacing a Boolean claim.

Required: exact gzip log bytes signed through AETHER-312, complete caller-supplied
key list, AETHER-335 captured source re-verification, and frozen AETHER-336
checkpoint. No independent AWS origin or custody established. HOLD always.
"""
import argparse,base64,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"311"),str(ROOT/"335"),str(ROOT/"336")]
from cloudtrail_key_provenance import qualify as qualify312,unpack_gzip
from versioned_chronology import verify as verify335
from provider_chronology_gate import verify as verify336,sha,rawhash,canon
SCHEMA="AETHER-337/rsa-material-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "rsa_signature_verified_against_supplied_key":False,
 "exact_signed_log_archive_matched":False,
 "frozen_335_and_336_requalified":False,
 "aws_public_key_origin_independently_verified":False,
 "external_delivery_custody_verified":False,
 "authenticated_provider_time_verified":False,
 "posthoc_fabrication_excluded":False}
def fail(msg):raise ValueError(msg)
def strict(x,keys,reason):
    if not isinstance(x,dict) or set(x)!=set(keys):fail(reason)
def unpack_archive(archive):
    try:raw=base64.b64decode(archive["archive_b64"],validate=True)
    except (TypeError,ValueError) as e:raise ValueError("ARCHIVE_BASE64_INVALID") from e
    if rawhash(raw)!=archive["archive_sha256"]:fail("ARCHIVE_HASH_CHANGED")
    return raw
def native_proof(bundle,archive):
    # Frozen AETHER-312 validates two digest RSA signatures, every adjacent
    # digest link, signed log hash, and the selected GetObject request IDs.
    result=qualify312(bundle)
    if result["cloudtrail_signature_matches_selected_key"] is not True:
        fail("NATIVE_RSA_312_FAILED")
    try:gz=base64.b64decode(bundle["log_gzip_b64"],validate=True)
    except (ValueError,TypeError) as e:raise ValueError("LOG_GZIP_BASE64_INVALID") from e
    raw=unpack_gzip(gz)
    if raw!=unpack_archive(archive):fail("SIGNED_LOG_ARCHIVE_BYTES_DIVERGE")
    if result["log_uncompressed_sha256"]!=rawhash(raw):
        fail("SIGNED_LOG_HASH_DIVERGES")
    return {"schema":"AETHER-336/qualified-rsa-claim-v1",
        "archive_sha256":rawhash(raw),"rsa_verified":True,
        "digest_chain_head_sha256":result["chain_head_sha256"],
        "bundle_pin_sha256":sha(bundle)},result
def validate_plan(plan,pin,source335,capture335,bundle,archive,source336,prior,checkpoint):
    strict(plan,{"schema","source335_plan_sha256","capture335_sha256",
         "native_bundle_sha256","archive_sha256","source336_plan_sha256",
         "source336_prior_sha256","source336_checkpoint_sha256",
         "expected_log_uncompressed_sha256","expected_rsa_chain_head_sha256"},
         "PLAN_SCHEMA_INVALID")
    if plan["schema"]!=SCHEMA or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for field,obj in (("source335_plan_sha256",source335),
      ("capture335_sha256",capture335),("native_bundle_sha256",bundle),
      ("archive_sha256",archive),("source336_plan_sha256",source336),
      ("source336_prior_sha256",prior),("source336_checkpoint_sha256",checkpoint)):
        if plan[field]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+field)
def qualify(plan,pin,source335,capture335,bundle,archive,source336,prior,checkpoint,
            p334,p333,issue,p332,responses,c330,prior333,registration,transport):
    validate_plan(plan,pin,source335,capture335,bundle,archive,source336,prior,checkpoint)
    proof,result=native_proof(bundle,archive)
    if (plan["expected_log_uncompressed_sha256"]!=result["log_uncompressed_sha256"] or
        plan["expected_rsa_chain_head_sha256"]!=result["chain_head_sha256"]):
        fail("NATIVE_RSA_RESULT_PIN_CHANGED")
    if source336["rsa_proof_sha256"]!=sha(proof):
        fail("SOURCE336_RSA_CLAIM_NOT_DERIVED_FROM_NATIVE_EVIDENCE")
    checked335=verify335(source335,sha(source335),p334,p333,issue,p332,responses,
                          c330,prior333,registration,transport,capture335)
    if (checked335["versioned_observation_claims_match"] is not True or
        checked335["stored_event_order_claims_match"] is not True):
        fail("FROZEN_335_CHRONOLOGY_FAILED")
    checked336=verify336(source336,sha(source336),source335,capture335,
                          archive,proof,prior,checkpoint)
    if checked336["signed_provider_chronology_consistent"] is not True:
        fail("FROZEN_336_CHECKPOINT_FAILED")
    return {**HOLD,"rsa_signature_verified_against_supplied_key":True,
        "exact_signed_log_archive_matched":True,
        "frozen_335_and_336_requalified":True,
        "native_digest_chain_head_sha256":result["chain_head_sha256"],
        "signed_log_sha256":result["log_uncompressed_sha256"],
        "digests_checked":result["digests_checked"],
        "reasons":["PUBLIC_KEY_LIST_ORIGIN_NOT_AUTHENTICATED_AGAINST_AWS",
           "LOG_DELIVERY_AND_S3_RETENTION_ORIGIN_NOT_INDEPENDENTLY_ATTESTED",
           "CLOUDTRAIL_EVENTTIMES_NOT_EXTERNALLY_VERIFIED",
           "COORDINATED_REPINNING_AND_SAME_OPERATOR_FORGERY_NOT_EXCLUDED"]}
def main():
    p=argparse.ArgumentParser()
    names=("plan337","source335-plan","capture335","rsa-bundle312",
      "archive336","source336-plan","prior336","checkpoint336",
      "source334-plan","source333-plan","issue333","source332-plan",
      "responses332","capture330","prior333","registration334","transport334")
    for n in names:p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        x=[load(n) for n in names]
        out=qualify(x[0],a.plan_sha256,*x[1:])
    except (ValueError,KeyError,TypeError,OSError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:150]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
