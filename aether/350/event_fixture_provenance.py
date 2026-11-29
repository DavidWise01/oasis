#!/usr/bin/env python3
"""AETHER-350-RS: provenance-aware CloudTrail event fixture and anti-repin gate.

No caller-supplied fixture or signed witness establishes independent provider
origin, real-world historical existence, or trusted custody. Always HOLD.
"""
import argparse,base64,hashlib,json,re
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"fixture_shape_qualified":False,
 "witness_pin_consistent":False,"native_cloudtrail_source_requalified":False,
 "actual_aws_event_fixture_verified":False,
 "independent_historical_witness_verified":False,
 "independent_provider_origin_verified":False,
 "trusted_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def canon(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False,ensure_ascii=True).encode()
def sha(value):return hashlib.sha256(canon(value)).hexdigest()
def rawsha(data):return hashlib.sha256(data).hexdigest()
def exact(obj,fields,reason):
    if not isinstance(obj,dict) or set(obj)!=set(fields):fail(reason)
def hex64(value):return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None
def b64(s):
    try:return base64.b64decode(s,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
def public(pem):
    try:key=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError,AttributeError) as e:raise ValueError("PUBLIC_KEY_INVALID") from e
    if not isinstance(key,Ed25519PublicKey):fail("PUBLIC_KEY_NOT_ED25519")
    return key
def time(value):
    import datetime
    if not isinstance(value,str) or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",value) is None:
        fail("UTC_CLAIM_FORMAT_INVALID")
    try:return datetime.datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError as e:raise ValueError("UTC_CLAIM_INVALID") from e
def event_retention(event):
    meta=event.get("additionalEventData")
    if not isinstance(meta,dict):fail("OBJECT_RETENTION_INFO_MISSING")
    info=meta.get("objectRetentionInfo")
    if not isinstance(info,dict):fail("OBJECT_RETENTION_INFO_MISSING")
    # The published AWS reference specifies the container and semantic
    # values, not a stable set of nested field names. A concrete fixture
    # must declare which observed spelling it uses; no guessed fallback.
    return info
def qualify(plan,pin,fixture,prior_witness,receipt,external_prior_pin):
    exact(plan,{"schema","fixture_sha256","prior_witness_sha256","witness_public_key_pem",
       "witness_public_key_sha256","witness_controller_claim","account",
       "region","expected_versions","expected_event_ids",
       "retention_field_map","expected_sequence"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-350/fixture-qualification-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    if plan["fixture_sha256"]!=sha(fixture):fail("FROZEN_FIXTURE_CHANGED")
    if not hex64(external_prior_pin) or external_prior_pin!=plan["prior_witness_sha256"]:
        fail("EXTERNAL_WITNESS_PIN_CHANGED")
    if sha(prior_witness)!=external_prior_pin:fail("PRIOR_WITNESS_HISTORY_CHANGED")
    if not isinstance(plan["witness_public_key_pem"],str) or rawsha(plan["witness_public_key_pem"].encode())!=plan["witness_public_key_sha256"]:
        fail("WITNESS_KEY_PIN_CHANGED")
    public(plan["witness_public_key_pem"])
    fields=plan["retention_field_map"]
    exact(fields,{"mode","retain_until"},"RETENTION_FIELD_MAP_INVALID")
    if (not all(isinstance(fields[k],str) and re.fullmatch("[A-Za-z][A-Za-z0-9]{0,63}",fields[k])
                for k in fields) or fields["mode"]==fields["retain_until"]):
        fail("RETENTION_FIELD_MAP_INVALID")
    exact(fixture,{"schema","provenance","events","source_digest_sha256",
       "redaction_manifest_sha256","capture_utc_claim"},"FIXTURE_SCHEMA_INVALID")
    if fixture["schema"]!="AETHER-350/event-fixture-v1":fail("FIXTURE_VERSION_INVALID")
    if fixture["provenance"] not in ("synthetic","caller-supplied-redacted"):
        fail("FIXTURE_PROVENANCE_INVALID")
    if not hex64(fixture["source_digest_sha256"]) or not hex64(fixture["redaction_manifest_sha256"]):
        fail("SOURCE_OR_REDACTION_DIGEST_INVALID")
    time(fixture["capture_utc_claim"])
    records=fixture["events"]
    if not isinstance(records,list) or len(records)!=3:fail("EXACT_THREE_EVENTS_REQUIRED")
    versions=plan["expected_versions"];ids=plan["expected_event_ids"]
    if not isinstance(versions,list) or len(versions)!=3 or len(set(tuple(v) for v in versions))!=3:
        fail("EXPECTED_VERSION_SELECTOR_INVALID")
    if not isinstance(ids,list) or len(ids)!=3 or len(set(ids))!=3:
        fail("EXPECTED_EVENT_ID_INVALID")
    for i,(event,version,expected_id) in enumerate(zip(records,versions,ids)):
        if not isinstance(event,dict) or not isinstance(event.get("requestParameters"),dict):
            fail("EVENT_REQUEST_FIELDS_MISSING")
        p=event["requestParameters"]
        if (event.get("eventName")!="PutObjectLockRetention" or
            event.get("eventSource")!="s3.amazonaws.com" or
            event.get("recipientAccountId")!=plan["account"] or
            event.get("awsRegion")!=plan["region"] or
            event.get("eventID")!=expected_id or
            (p.get("bucketName"),p.get("key"),p.get("versionId"))!=tuple(version)):
            fail("DOCUMENTED_EVENT_SELECTOR_CHANGED:"+str(i))
        info=event_retention(event)
        if fields["mode"] not in info or fields["retain_until"] not in info:
            fail("EVENT_FIELD_MAP_NOT_OBSERVED")
        if info[fields["mode"]]!="COMPLIANCE":fail("EVENT_RETENTION_MODE_CHANGED")
        time(info[fields["retain_until"]])
        time(event.get("eventTime"))
    exact(receipt,{"schema","witness_controller_claim","fixture_sha256",
       "previous_witness_sha256","sequence","signed_utc_claim","nonce_b64",
       "signature_b64"},"WITNESS_RECEIPT_SCHEMA_INVALID")
    if receipt["schema"]!="AETHER-350/witness-v1":fail("WITNESS_RECEIPT_VERSION_INVALID")
    signature=b64(receipt["signature_b64"])
    if len(signature)!=64 or len(b64(receipt["nonce_b64"]))!=32:
        fail("WITNESS_SIGNATURE_OR_NONCE_INVALID")
    try:public(plan["witness_public_key_pem"]).verify(signature,canon(
        {k:v for k,v in receipt.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError("WITNESS_SIGNATURE_INVALID") from exc
    if (receipt["witness_controller_claim"]!=plan["witness_controller_claim"] or
        receipt["fixture_sha256"]!=sha(fixture) or
        receipt["previous_witness_sha256"]!=external_prior_pin or
        type(receipt["sequence"]) is not int or
        receipt["sequence"]!=plan["expected_sequence"]):
        fail("WITNESS_ANCESTRY_OR_REPLAY_CHANGED")
    if time(receipt["signed_utc_claim"])<time(fixture["capture_utc_claim"]):
        fail("WITNESS_TIME_CLAIM_BACKWARD")
    return {**HOLD,"fixture_shape_qualified":True,
        "witness_pin_consistent":True,"fixture_sha256":sha(fixture),
        "witness_receipt_sha256":sha(receipt),
        "fixture_provenance":fixture["provenance"],
        "reasons":["NO_AUTHENTICATED_AWS_ORIGIN_FOR_REDACTED_FIXTURE",
          "REDACTION_MANIFEST_HASH_IS_NOT_A_VERIFIED_TRANSFORM",
          "PRIOR_WITNESS_HASH_IS_CALLER_SUPPLIED_NOT_EXTERNALLY_RETAINED",
          "SIGNATURE_AND_UTC_CLAIMS_DO_NOT_PROVE_HISTORICAL_CUSTODY",
          "THREE_MATCHES_DO_NOT_PROVE_COMPLETE_DATA_EVENT_COVERAGE"]}
def main():
    p=argparse.ArgumentParser()
    for n in ("plan350","fixture350","prior349","witness350"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n).read_bytes())
        result=qualify(load("plan350"),a.plan_sha256,load("fixture350"),
             load("prior349"),load("witness350"),a.external_prior_sha256)
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:150]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
