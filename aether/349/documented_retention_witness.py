#!/usr/bin/env python3
"""AETHER-349-RS: AWS-documented Object Lock event-shape qualification.

AETHER-348 is frozen. Its PutObjectRetention event-name assumption conflicts
with documented CloudTrail PutObjectLockRetention events. This independently
requalifies frozen 347 + 348's snapshot/plan/timestamp predicates, then uses a
documented shape selector. No real AWS or independent time claims. HOLD.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"348"),str(ROOT/"347"),str(ROOT/"312")]
from second_epoch_retention import pin_check,verify_second,timestamp_receipt,public,decode
from retention_history_highwater import verify as verify347,sha,rawsha,time
from cloudtrail_key_provenance import qualify as qualify312,unpack_gzip
from rotated_key_custody import canon
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,
 "documented_event_shape_matched":False,
 "rsa_signed_log_matched":False,
 "second_epoch_bound":False,
 "observer_receipt_signature_matched":False,
 "provider_keys_independently_authenticated":False,
 "historical_checkpoint_independently_custodied":False,
 "trusted_provider_timestamp_verified":False,
 "beneficial_controller_independence_verified":False,
 "complete_event_inventory_verified":False}
def fail(code):raise ValueError(code)
def exact(value,keys,label):
    if not isinstance(value,dict) or set(value)!=set(keys):fail(label)
def hex64(value):return isinstance(value,str) and re.fullmatch("[0-9a-f]{64}",value) is not None
def parse_events(bundle):
    try:raw=unpack_gzip(decode(bundle["log_gzip_b64"]))
    except (KeyError,ValueError,TypeError) as exc:raise ValueError("SIGNED_LOG_UNAVAILABLE") from exc
    try:payload=json.loads(raw)
    except (ValueError,UnicodeError) as exc:raise ValueError("SIGNED_LOG_JSON_INVALID") from exc
    records=payload.get("Records") if isinstance(payload,dict) else None
    if not isinstance(records,list) or len(records)>10000:fail("SIGNED_EVENT_COUNT_INVALID")
    return records
def retention_info(value):
    # AWS documents the container but does not promise a stable subfield
    # spelling here. Require one of two explicitly enumerated representations.
    if not isinstance(value,dict):fail("RETENTION_INFO_ABSENT")
    pairs=(("retentionMode","retainUntilDate"),("mode","retainUntilDate"))
    matches=[(value.get(a),value.get(b)) for a,b in pairs if a in value and b in value]
    if len(matches)!=1:fail("RETENTION_INFO_SHAPE_AMBIGUOUS")
    mode,until=matches[0]
    if mode not in ("COMPLIANCE","GOVERNANCE"):fail("RETENTION_INFO_MODE_INVALID")
    time(until)
    return mode,until
def match_transitions(plan348,plan343,second,records):
    selectors=plan348["expected_transition_request_ids"]
    if not isinstance(selectors,list) or len(selectors)!=3:fail("THREE_TRANSITIONS_REQUIRED")
    found=[];used=set()
    for i,(target,expected,request) in enumerate(zip(plan343["objects"],second["records"],selectors)):
        match=[]
        for record in records:
            if not isinstance(record,dict):continue
            params=record.get("requestParameters")
            if not isinstance(params,dict):continue
            if (record.get("eventName")!="PutObjectLockRetention" or
                record.get("eventSource")!="s3.amazonaws.com" or
                record.get("recipientAccountId")!=plan348["account"] or
                record.get("awsRegion")!=plan343["region"] or
                record.get("requestID")!=request or
                (params.get("bucketName"),params.get("key"),
                 params.get("versionId"))!=(
                   target["bucket"],target["key"],target["version"])):
                continue
            info=(record.get("additionalEventData") or {}).get("objectRetentionInfo")
            mode,until=retention_info(info)
            if (mode!=expected["retention_mode"] or
                time(until)!=time(expected["retain_until_utc_claim"])):
                fail("CLOUDTRAIL_RETENTION_DIFFERS_FROM_SNAPSHOT:"+str(i))
            match.append(record)
        if len(match)!=1:fail("DOCUMENTED_EVENT_MISSING_OR_AMBIGUOUS:"+str(i))
        item=match[0]
        if not isinstance(item.get("eventID"),str) or item["eventID"] in used:
            fail("DOCUMENTED_EVENT_ID_REUSED")
        used.add(item["eventID"]);found.append(item)
    return found
def witness(plan,pin,plan348,second,source348_time,events,record,external_pin):
    exact(record,{"schema","observer_id","controller_claim","source348_time_sha256",
       "second_epoch_sha256","event_ids","prior_witness_sha256","utc_claim",
       "nonce_b64","signature_b64"},"WITNESS_RECEIPT_SCHEMA_INVALID")
    if record["schema"]!="AETHER-349/witness-v1":fail("WITNESS_RECEIPT_VERSION_INVALID")
    if not hex64(external_pin) or external_pin!=plan["previous_witness_sha256"]:
        fail("EXTERNAL_WITNESS_PIN_CHANGED")
    sig=decode(record["signature_b64"])
    if len(sig)!=64 or len(decode(record["nonce_b64"]))!=32:
        fail("WITNESS_SIGNATURE_OR_NONCE_INVALID")
    try:public(plan["observer_pem"]).verify(sig,canon(
        {k:v for k,v in record.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError("WITNESS_SIGNATURE_INVALID") from exc
    if (record["observer_id"]!=plan["observer_id"] or
        record["controller_claim"]!=plan["observer_controller_claim"] or
        record["source348_time_sha256"]!=sha(source348_time) or
        record["second_epoch_sha256"]!=sha(second) or
        record["event_ids"]!=[x["eventID"] for x in events] or
        record["prior_witness_sha256"]!=external_pin):
        fail("WITNESS_ANCESTRY_OR_REPLAY_CHANGED")
    current=time(record["utc_claim"])
    if current<time(source348_time["observation_utc_claim"]):
        fail("WITNESS_TIME_CLAIM_BACKWARD")
def check_plan(plan,pin,plan348,p347,second,time348,bundle):
    exact(plan,{"schema","source348_plan_sha256","source347_plan_sha256",
        "second_epoch_sha256","source348_time_sha256","native_bundle_sha256",
        "observer_id","observer_controller_claim","observer_pem",
        "observer_public_key_sha256","previous_witness_sha256"},
        "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-349/documented-shape-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    for name,obj in (("source348_plan_sha256",plan348),
        ("source347_plan_sha256",p347),("second_epoch_sha256",second),
        ("source348_time_sha256",time348),("native_bundle_sha256",bundle)):
        if plan[name]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+name)
    if (not isinstance(plan["observer_pem"],str) or
        rawsha(plan["observer_pem"].encode())!=plan["observer_public_key_sha256"]):
        fail("WITNESS_KEY_PIN_CHANGED")
    public(plan["observer_pem"])
    if plan["observer_public_key_sha256"] in (plan348["witness_pem_sha256"],
           p347["signer_pem_sha256"]):
        fail("WITNESS_KEY_REUSED")
    if plan["observer_controller_claim"] in (
          plan348["witness_controller_claim"],p347["controller_claim"]):
        fail("WITNESS_CONTROLLER_REUSED")
    if not hex64(plan["previous_witness_sha256"]):
        fail("WITNESS_PREVIOUS_PIN_INVALID")
def verify(plan,pin,plan348,p347,p346,p345,p344,readback,bundle,p343,c346,
           history,highwater,external_prior,second,time348,record,external_witness):
    check_plan(plan,pin,plan348,p347,second,time348,bundle)
    pin_check(plan348,sha(plan348),p347,c346,history,highwater,bundle)
    prior=verify347(p347,sha(p347),p346,p345,p344,readback,bundle,p343,c346,
                    history,highwater,external_prior)
    if not prior["signed_highwater_consistent"]:fail("FROZEN_HISTORY_REJECTED")
    verify_second(plan348,sha(plan348),p343,c346,second)
    native=qualify312(bundle)
    if not native["cloudtrail_signature_matches_selected_key"]:
        fail("NATIVE_RSA_REJECTED")
    events=match_transitions(plan348,p343,second,parse_events(bundle))
    # Requalify AETHER-348 timestamp with corrected documented event IDs,
    # rather than invoking its conflicting old transition selector.
    timestamp_receipt(plan348,sha(plan348),highwater,second,events,time348)
    witness(plan,pin,plan348,second,time348,events,record,external_witness)
    return {**HOLD,"documented_event_shape_matched":True,
      "rsa_signed_log_matched":True,"second_epoch_bound":True,
      "observer_receipt_signature_matched":True,
      "transition_ids":[e["eventID"] for e in events],
      "witness_receipt_sha256":sha(record),
      "reasons":["PRIOR_AETHER_348_EVENT_SELECTOR_DIVERGES_FROM_AWS_DOCUMENTATION",
       "SOURCE_KEY_AND_CUSTODY_ROOTS_ARE_CALLER_SUPPLIED",
       "TWO_WITNESS_KEYS_DO_NOT_PROVE_INDEPENDENT_BENEFICIAL_CONTROL",
       "SIGNED_UTC_FIELDS_DO_NOT_PROVE_HISTORICAL_PREEXISTENCE"]}
def main():
    p=argparse.ArgumentParser()
    names=("plan349","plan348","plan347","plan346","plan345","plan344",
      "readback344","bundle312","plan343","capture346","history347",
      "highwater347","second348","time348","witness349")
    for name in names:p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    p.add_argument("--external-witness-sha256",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n).read_bytes())
        x=[load(n) for n in names]
        out=verify(x[0],a.plan_sha256,*x[1:12],
                   a.external_prior_sha256,*x[12:],a.external_witness_sha256)
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        out={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:160]]}
    print(json.dumps(out,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
