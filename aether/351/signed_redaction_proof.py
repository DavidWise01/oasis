#!/usr/bin/env python3
"""AETHER-351-RS: deterministic redaction proof from RSA-checked CloudTrail log.

The original gzip is verified via frozen AETHER-312. Selected event projections
must equal frozen AETHER-350 redacted fixture byte-for-byte. Caller-supplied
AWS keys and external witness are not independently authenticated. HOLD.
"""
import argparse,copy,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"350"),str(ROOT/"312"),str(ROOT/"311")]
from event_fixture_provenance import qualify as qualify350,sha,rawsha,canon,exact,fail,hex64
from cloudtrail_key_provenance import qualify as qualify312,unpack_gzip
import base64
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "native_rsa_digest_matched":False,
 "deterministic_redaction_replayed":False,
 "original_event_bytes_bound":False,
 "aws_key_origin_independently_authenticated":False,
 "independent_redaction_audit_verified":False,
 "third_party_historical_checkpoint_verified":False,
 "source_log_delivery_independently_verified":False,
 "complete_data_event_coverage_verified":False}
# Policy: only remove exact approved fields, never substitute values or
# introduce new source fields. Source event IDs must remain available.
ALLOWED_REMOVALS=("sourceIPAddress","userAgent","userIdentity",
                  "requestParameters.x-amz-acl","additionalEventData.callerIdentity")
def remove_field(event,path):
    parts=path.split(".");node=event
    for part in parts[:-1]:
        if not isinstance(node,dict) or part not in node:
            fail("REDACTION_PATH_NOT_PRESENT:"+path)
        node=node[part]
    if not isinstance(node,dict) or parts[-1] not in node:
        fail("REDACTION_PATH_NOT_PRESENT:"+path)
    del node[parts[-1]]
def validated_manifest(manifest,fixture,plan):
    exact(manifest,{"schema","source_log_uncompressed_sha256",
       "source_bundle_sha256","fixture_sha256","records","redaction_policy"},
       "REDACTION_MANIFEST_SCHEMA_INVALID")
    if manifest["schema"]!="AETHER-351/redaction-manifest-v1":
        fail("REDACTION_MANIFEST_VERSION_INVALID")
    if manifest["redaction_policy"]!="remove-only-allowlist-v1":
        fail("REDACTION_POLICY_INVALID")
    if manifest["fixture_sha256"]!=sha(fixture):
        fail("MANIFEST_FIXTURE_CHANGED")
    rows=manifest["records"]
    if not isinstance(rows,list) or len(rows)!=3:fail("THREE_MAPPING_ROWS_REQUIRED")
    ids=plan["expected_event_ids"]
    for i,row in enumerate(rows):
        exact(row,{"event_id","source_event_sha256","redacted_event_sha256",
                   "removed_fields"},"MAPPING_ROW_SCHEMA_INVALID")
        if row["event_id"]!=ids[i]:fail("MAPPING_EVENT_ID_CHANGED")
        fields=row["removed_fields"]
        if (not isinstance(fields,list) or len(fields)!=len(set(fields)) or
            any(f not in ALLOWED_REMOVALS for f in fields) or fields!=sorted(fields)):
            fail("REMOVAL_PATH_POLICY_INVALID")
        if not hex64(row["source_event_sha256"]) or not hex64(row["redacted_event_sha256"]):
            fail("MAPPING_HASH_INVALID")
def selected_source_events(raw,ids):
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise ValueError("SOURCE_LOG_JSON_INVALID") from e
    if not isinstance(obj,dict) or not isinstance(obj.get("Records"),list):
        fail("SOURCE_LOG_RECORDS_INVALID")
    if len(obj["Records"])>10000:fail("SOURCE_LOG_RECORD_LIMIT")
    result=[]
    for event_id in ids:
        matches=[e for e in obj["Records"] if isinstance(e,dict) and e.get("eventID")==event_id]
        if len(matches)!=1:fail("SIGNED_SOURCE_EVENT_MISSING_OR_DUPLICATED:"+str(event_id))
        result.append(matches[0])
    return result
def verify(plan,pin,p350,fixture,prior349,witness350,external_prior,bundle,
           manifest,externally_pinned_bundle_sha256):
    exact(plan,{"schema","source350_plan_sha256","fixture350_sha256",
       "witness350_sha256","native_bundle_sha256",
       "redaction_manifest_sha256","external_bundle_anchor_sha256"},
       "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-351/redaction-proof-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    for name,obj in (("source350_plan_sha256",p350),
      ("fixture350_sha256",fixture),("witness350_sha256",witness350),
      ("native_bundle_sha256",bundle),
      ("redaction_manifest_sha256",manifest)):
        if plan[name]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+name)
    if (not hex64(externally_pinned_bundle_sha256) or
        externally_pinned_bundle_sha256!=plan["external_bundle_anchor_sha256"] or
        externally_pinned_bundle_sha256!=sha(bundle)):
        fail("EXTERNAL_BUNDLE_PIN_CHANGED")
    previous=qualify350(p350,sha(p350),fixture,prior349,witness350,external_prior)
    if previous["fixture_shape_qualified"] is not True:fail("FROZEN_350_REJECTED")
    validated_manifest(manifest,fixture,p350)
    if (manifest["source_bundle_sha256"]!=sha(bundle) or
        fixture["redaction_manifest_sha256"]!=sha({
            "schema":manifest["schema"],
            "source_log_uncompressed_sha256":manifest["source_log_uncompressed_sha256"],
            "source_bundle_sha256":manifest["source_bundle_sha256"],
            "fixture_sha256":manifest["fixture_sha256"],
            "records":manifest["records"],
            "redaction_policy":manifest["redaction_policy"]})):
        # AETHER-350 fixture hash contains manifest hash. That creates a
        # circular commitment if the manifest also hashes the full fixture.
        # The documented solution is to bind the *event-array* hash only.
        fail("REDACTION_CIRCULAR_PIN_UNSUPPORTED")
    native=qualify312(bundle)
    if native["cloudtrail_signature_matches_selected_key"] is not True:
        fail("FROZEN_312_RSA_REJECTED")
    compressed=base64.b64decode(bundle["log_gzip_b64"],validate=True)
    original=unpack_gzip(compressed)
    if rawsha(original)!=manifest["source_log_uncompressed_sha256"]:
        fail("ORIGINAL_LOG_SHA256_CHANGED")
    sources=selected_source_events(original,p350["expected_event_ids"])
    for i,(source,row,expected) in enumerate(zip(sources,manifest["records"],fixture["events"])):
        if sha(source)!=row["source_event_sha256"]:fail("SOURCE_EVENT_BYTES_CHANGED:"+str(i))
        redacted=copy.deepcopy(source)
        for field in row["removed_fields"]:remove_field(redacted,field)
        if redacted!=expected or sha(redacted)!=row["redacted_event_sha256"]:
            fail("REDACTION_NOT_REPRODUCIBLE:"+str(i))
    return {**HOLD,"native_rsa_digest_matched":True,
       "deterministic_redaction_replayed":True,
       "original_event_bytes_bound":True,
       "source_uncompressed_sha256":rawsha(original),
       "replayed_event_count":3,
       "reasons":["KEY_PROVENANCE_AND_EXTERNAL_ANCHOR_ARE_CALLER_SUPPLIED",
          "REDACTION_REPLAY_DOES_NOT_PROVE_INDEPENDENT_REDACTION_REVIEW",
          "NO_INDEPENDENT_HISTORICAL_PRECOMMITMENT_OR_LOG_DELIVERY"]}
def main():
    p=argparse.ArgumentParser()
    for name in ("plan351","plan350","fixture350","prior349","witness350","bundle312","manifest351"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    p.add_argument("--external-bundle-sha256",required=True)
    a=p.parse_args()
    try:
        def read(n):return json.loads(getattr(a,n).read_bytes())
        result=verify(read("plan351"),a.plan_sha256,read("plan350"),read("fixture350"),
          read("prior349"),read("witness350"),a.external_prior_sha256,
          read("bundle312"),read("manifest351"),a.external_bundle_sha256)
    except (OSError,ValueError,KeyError,TypeError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
