#!/usr/bin/env python3
"""AETHER-345-RS: RSA-signed CloudTrail log event coverage for 344 objects.

Only matches events in caller-provided RSA-signed material and frozen 344 data.
Does not independently authenticate AWS public-key origin, delivery, event
completeness or actual time. Never promotes physical authority.
"""
import argparse,base64,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"344"),str(ROOT/"312"),str(ROOT/"311")]
from provider_anchor_readback import verify_saved as verify344
from cloudtrail_key_provenance import qualify as qualify312,unpack_gzip
from rotated_key_custody import sha,rawsha,time
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"native_rsa_log_validated":False,
 "three_version_pairs_matched":False,
 "independent_aws_origin_verified":False,
 "independent_log_delivery_verified":False,
 "independent_anti_backdating_verified":False,
 "event_coverage_complete":False,
 "externally_authenticated_time_verified":False}
def fail(x):raise ValueError(x)
def exact(obj,keys,reason):
    if not isinstance(obj,dict) or set(obj)!=set(keys):fail(reason)
def validate(plan,pin,p344,readback,bundle):
    exact(plan,{"schema","source344_plan_sha256","source344_readback_sha256",
      "native_bundle_sha256","object_event_ids","put_request_ids",
      "max_readback_delay_seconds"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-345/log-coverage-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for field,obj in (("source344_plan_sha256",p344),
      ("source344_readback_sha256",readback),("native_bundle_sha256",bundle)):
        if plan[field]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+field)
    for field in ("object_event_ids","put_request_ids"):
        values=plan[field]
        if (not isinstance(values,list) or len(values)!=3 or
            any(not isinstance(x,str) or not x for x in values) or len(set(values))!=3):
            fail("EVENT_SELECTOR_INVALID:"+field)
    if (type(plan["max_readback_delay_seconds"]) is not int or
        not 1<=plan["max_readback_delay_seconds"]<=3600):
        fail("MAX_DELAY_POLICY_INVALID")
def events(bundle):
    try:gz=base64.b64decode(bundle["log_gzip_b64"],validate=True)
    except (ValueError,TypeError) as e:raise ValueError("LOG_ENCODING_INVALID") from e
    raw=unpack_gzip(gz)
    try:payload=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise ValueError("LOG_JSON_INVALID") from e
    if (not isinstance(payload,dict) or not isinstance(payload.get("Records"),list)
        or len(payload["Records"])>10000):fail("LOG_RECORDS_INVALID")
    return payload["Records"]
def check_pairs(plan,p343,readback,records):
    if len(records)>10000:fail("LOG_TOO_MANY_RECORDS")
    if not isinstance(readback.get("rows"),list) or len(readback["rows"])!=3:
        fail("EXACT_THREE_OBJECTS_REQUIRED")
    seen_events=set();seen_requests=set()
    for i,(target,receipt) in enumerate(zip(p343["objects"],readback["rows"])):
        want=(target["bucket"],target["key"],target["version"])
        get_request=receipt["request_id"];put_request=plan["put_request_ids"][i]
        if (not isinstance(get_request,str) or not get_request or
            get_request in seen_requests or put_request in seen_requests):
            fail("REQUEST_ID_REUSED_OR_MISSING")
        seen_requests.update((get_request,put_request))
        pairs=[]
        for kind,request_id in (("PutObject",put_request),("GetObject",get_request)):
            found=[]
            for item in records:
                if not isinstance(item,dict):continue
                params=item.get("requestParameters")
                if not isinstance(params,dict):continue
                if (item.get("eventSource")=="s3.amazonaws.com" and
                    item.get("eventName")==kind and
                    item.get("awsRegion")==p343["region"] and
                    item.get("recipientAccountId")==p343["account"] and
                    item.get("requestID")==request_id and
                    params.get("bucketName")==want[0] and params.get("key")==want[1] and
                    (params.get("versionId") if kind=="GetObject" else
                     (item.get("responseElements") or {}).get("x-amz-version-id"))==want[2]):
                    found.append(item)
            if len(found)!=1:fail("SIGNED_EVENT_MISSING_DUPLICATED_OR_WRONG_VERSION:"+str(i)+":"+kind)
            item=found[0]
            if (not isinstance(item.get("eventID"),str) or
                item["eventID"] in seen_events):
                fail("EVENT_ID_REPLAY")
            seen_events.add(item["eventID"]);pairs.append(item)
        if pairs[0]["eventID"]!=plan["object_event_ids"][i]:
            fail("PUT_EVENT_ID_CHANGED:"+str(i))
        placed=time(pairs[0]["eventTime"]);observed=time(pairs[1]["eventTime"])
        if (placed>observed or
            (observed-placed).total_seconds()>plan["max_readback_delay_seconds"]):
            fail("SIGNED_EVENT_TIME_ORDER_CLAIM_INVALID:"+str(i))
        # Saved GetObject response request ID is matched to a signed log event.
    return len(seen_events)
def verify(plan,pin,p344,p343,c343,p342,registration,answers,transport,
           anchor,readback,bundle):
    validate(plan,pin,p344,readback,bundle)
    earlier=verify344(p344,sha(p344),p343,c343,p342,registration,answers,
                      transport,anchor,readback)
    if earlier["versioned_readback_matches"] is not True:
        fail("FROZEN_344_REJECTED")
    native=qualify312(bundle)
    if native["cloudtrail_signature_matches_selected_key"] is not True:
        fail("RSA_DIGEST_NOT_VERIFIED")
    matched=check_pairs(plan,p343,readback,events(bundle))
    return {**HOLD,"native_rsa_log_validated":True,
      "three_version_pairs_matched":True,"selected_data_events_matched":matched,
      "signed_log_sha256":native["log_uncompressed_sha256"],
      "reasons":["SUPPLIED_RSA_PUBLIC_KEYS_NOT_INDEPENDENTLY_AUTHENTICATED",
        "SAVED_CLOUDTRAIL_EVENTS_DO_NOT_PROVE_COMPLETE_COVERAGE",
        "PUTOBJECT_VERSION_ID_SOURCED_FROM_RESPONSE_ELEMENTS_CLAIM",
        "SIGNED_EVENTTIME_FIELDS_DO_NOT_PROVE_TRUSTED_PRE_RESPONSE_ANCHOR",
        "SAME_CONTROLLER_CAN_REPLACE_SIGNING_KEYS_AND_FULL_HISTORY"]}
def main():
    ap=argparse.ArgumentParser()
    names=("plan345","plan344","plan343","capture343","plan342",
        "registration342","answers341","transport342","anchor344",
        "readback344","bundle312")
    for n in names:ap.add_argument("--"+n,type=Path,required=True)
    ap.add_argument("--plan-sha256",required=True)
    a=ap.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        x=[load(n) for n in names]
        result=verify(x[0],a.plan_sha256,*x[1:])
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:150]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
