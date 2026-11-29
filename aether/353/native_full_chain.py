#!/usr/bin/env python3
"""AETHER-353-RS: generate and verify a complete synthetic RSA -> 352 chain.

Every byte, signing key and witness in this harness is generated locally.
Passing the synthetic chain demonstrates implementation interoperability,
not authentic AWS provenance, independent custody or physical authorization.
"""
import argparse,base64,copy,datetime,gzip,json,sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/str(i)) for i in (352,351,350,312)]
from cloudtrail_key_custody import verify as verify352
from cloudtrail_key_provenance import qualify as qualify312,canon as native_canon
from event_fixture_provenance import sha,rawsha,canon
from test_cloudtrail_key_provenance import TestCloudTrail312

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "synthetic_native_rsa_chain_executed":False,
 "synthetic_redaction_replayed":False,
 "synthetic_key_readback_matched":False,
 "independent_aws_key_origin_verified":False,
 "independent_witness_custody_verified":False,
 "trusted_historical_checkpoint_verified":False}
def pub(k):
    return k.public_key().public_bytes(serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(k,record):
    return {**record,"signature_b64":base64.b64encode(k.sign(canon(record))).decode()}
def build():
    """Build all cross-phase inputs without monkey-patching any verifier."""
    old=TestCloudTrail312();old.setUp()
    actor350=Ed25519PrivateKey.generate()
    actor352=Ed25519PrivateKey.generate()
    prior349={"schema":"AETHER-349/witness-v1","head":"synthetic-only"}
    external349=sha(prior349)
    originals=[]
    redacted=[]
    for i in range(3):
        event={"eventSource":"s3.amazonaws.com","eventName":"PutObjectLockRetention",
          "awsRegion":"us-east-1","recipientAccountId":"123456789012",
          "eventID":"synthetic-retention-353-"+str(i),
          "eventTime":"2026-11-28T16:30:00Z",
          "requestID":"synthetic-353-"+str(i),
          "requestParameters":{"bucketName":"archive-353",
             "key":"object-"+str(i),"versionId":"version-"+str(i)},
          "additionalEventData":{"objectRetentionInfo":{"retentionMode":"COMPLIANCE",
             "retainUntilDate":"2027-12-29T00:00:00Z"}},
          "userIdentity":{"synthetic_private":"redact-"+str(i)}}
        originals.append(event)
        clean=copy.deepcopy(event);clean.pop("userIdentity")
        redacted.append(clean)
    old.events["Records"].extend(originals)
    original= native_canon(old.events)
    old.log=gzip.compress(original,mtime=0)
    old.digestB["logFiles"][0]["hashValue"]=rawsha(original)
    old.rebuild()
    old.bundle["digests"]=[old.a,old.b]
    old.bundle["log_gzip_b64"]=base64.b64encode(old.log).decode()
    bundle=old.bundle
    source_bundle_pin=sha(bundle)
    manifest={"schema":"AETHER-351/redaction-manifest-v1",
      "source_log_uncompressed_sha256":rawsha(original),
      "source_bundle_sha256":source_bundle_pin,
      "source_event_ids":[event["eventID"] for event in redacted],
      "redaction_policy":"remove-only-allowlist-v1",
      "records":[{"event_id":source["eventID"],"source_event_sha256":sha(source),
         "redacted_event_sha256":sha(clean),"removed_fields":["userIdentity"]}
         for source,clean in zip(originals,redacted)]}
    fixture={"schema":"AETHER-350/event-fixture-v1","provenance":"synthetic",
      "source_digest_sha256":rawsha(original),
      "redaction_manifest_sha256":sha(manifest),
      "capture_utc_claim":"2026-11-28T17:01:00Z",
      "events":redacted}
    p350={"schema":"AETHER-350/fixture-qualification-v1",
      "fixture_sha256":sha(fixture),"prior_witness_sha256":external349,
      "witness_public_key_pem":pub(actor350),
      "witness_public_key_sha256":rawsha(pub(actor350).encode()),
      "witness_controller_claim":"synthetic-witness-350",
      "account":"123456789012","region":"us-east-1",
      "expected_versions":[["archive-353","object-"+str(i),"version-"+str(i)]
            for i in range(3)],
      "expected_event_ids":[event["eventID"] for event in redacted],
      "retention_field_map":{"mode":"retentionMode","retain_until":"retainUntilDate"},
      "expected_sequence":52}
    witness350=sign(actor350,{"schema":"AETHER-350/witness-v1",
      "witness_controller_claim":p350["witness_controller_claim"],
      "fixture_sha256":sha(fixture),"previous_witness_sha256":external349,
      "sequence":52,"signed_utc_claim":"2026-11-28T17:02:00Z",
      "nonce_b64":base64.b64encode(b"5"*32).decode()})
    p351={"schema":"AETHER-351/redaction-proof-v1",
      "source350_plan_sha256":sha(p350),"fixture350_sha256":sha(fixture),
      "witness350_sha256":sha(witness350),
      "native_bundle_sha256":source_bundle_pin,
      "redaction_manifest_sha256":sha(manifest),
      "external_bundle_anchor_sha256":source_bundle_pin}
    previous352="e"*64
    p352={"schema":"AETHER-352/key-provenance-v1",
      "source351_plan_sha256":sha(p351),"native_bundle_sha256":source_bundle_pin,
      "account":"123456789012","region":"us-east-1","profile":"synthetic353",
      "checkpoint_public_key_pem":pub(actor352),
      "checkpoint_public_key_sha256":rawsha(pub(actor352).encode()),
      "checkpoint_controller_claim":"synthetic-checkpoint-352",
      "previous_checkpoint_sha256":previous352,"expected_sequence":61}
    key_record=copy.deepcopy(bundle["list_public_keys"]["PublicKeyList"][0])
    capture352={"schema":"AETHER-352/cloudtrail-key-capture-v1",
      "plan_sha256":sha(p352),"account":"123456789012","region":"us-east-1",
      "keys":[key_record],"capture_utc_claim":"2026-11-28T17:03:00Z"}
    checkpoint352=sign(actor352,{"schema":"AETHER-352/signed-checkpoint-v1",
      "plan_sha256":sha(p352),"capture_sha256":sha(capture352),
      "previous_checkpoint_sha256":previous352,
      "controller_claim":"synthetic-checkpoint-352",
      "sequence":61,"signed_utc_claim":"2026-11-28T17:04:00Z",
      "nonce_b64":base64.b64encode(b"6"*32).decode()})
    return {"plan350":p350,"fixture350":fixture,"prior349":prior349,
       "witness350":witness350,"plan351":p351,"bundle312":bundle,
       "manifest351":manifest,"plan352":p352,"capture352":capture352,
       "checkpoint352":checkpoint352,"external349":external349,
       "external_bundle":source_bundle_pin,"external352":previous352,
       "_rsa_private_test_only":old.key,"_witness350_private_test_only":actor350,
       "_checkpoint352_private_test_only":actor352}
def qualify(inputs):
    native=qualify312(inputs["bundle312"])
    verified=verify352(inputs["plan352"],sha(inputs["plan352"]),
        inputs["plan351"],inputs["plan350"],inputs["fixture350"],
        inputs["prior349"],inputs["witness350"],inputs["external349"],
        inputs["bundle312"],inputs["manifest351"],inputs["external_bundle"],
        inputs["capture352"],inputs["checkpoint352"],inputs["external352"])
    if native["cloudtrail_signature_matches_selected_key"] is not True:
        raise ValueError("NATIVE_RSA_NOT_QUALIFIED")
    if verified["native_redaction_chain_consistent"] is not True:
        raise ValueError("FROZEN_REDACTION_CHAIN_NOT_QUALIFIED")
    return {**HOLD,"synthetic_native_rsa_chain_executed":True,
      "synthetic_redaction_replayed":True,"synthetic_key_readback_matched":True,
      "digests_checked":native["digests_checked"],
      "signed_log_sha256":native["log_uncompressed_sha256"],
      "synthetic_fixture_sha256":sha(inputs["fixture350"]),
      "reasons":["ALL_SIGNING_KEYS_GENERATED_LOCALLY_FOR_SYNTHETIC_TEST",
        "CALLER_SUPPLIED_AWS_PUBLIC_KEYS_AND_PREVIOUS_CHECKPOINTS",
        "NO_INDEPENDENT_HISTORICAL_REGISTRATION_OR_PHYSICAL_PERMISSION"]}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--execute-synthetic",action="store_true")
    args=p.parse_args()
    try:
        if not args.execute_synthetic:raise ValueError("EXPLICIT_SYNTHETIC_EXECUTION_REQUIRED")
        result=qualify(build())
    except (ValueError,KeyError,TypeError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:150]]}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1 if result["operational_authority"]=="HOLD" else 2
if __name__=="__main__":raise SystemExit(main())
