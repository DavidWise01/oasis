#!/usr/bin/env python3
"""AETHER-318-RS: read-only S3 native retention + CloudTrail management history.

An authenticated SDK response is not an independently authorized custodian.
Historical LookupEvents is bounded to 90d and does not imply completeness.
No write methods; HOLD always.
"""
import argparse,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"317"))
from remote_retention_history import sha as sha_obj,canonical,hash64
SCHEMA="AETHER-318/provider-retention-history-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "provider_retention_enforcement_verified":False,
 "historical_selector_coverage_verified":False,
 "external_highwater_verified":False,"authenticated_elapsed_time_verified":False}
def fail(s):raise ValueError(s)
def strict(x,keys,s):
    if not isinstance(x,dict) or set(x)!=set(keys):fail(s)
def stamp(v):
    if not isinstance(v,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",v):fail("UTC_INVALID")
    try:return datetime.datetime.fromisoformat(v.replace("Z","+00:00"))
    except ValueError as e:raise ValueError("UTC_INVALID") from e
def iso(v):
    if not isinstance(v,datetime.datetime) or v.tzinfo is None:fail("AWS_DATE_NAIVE")
    return v.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def validate(plan):
    strict(plan,{"schema","region","expected_bucket_owner","custodian_account_claim",
       "source_317_highwater_sha256","objects","trail_name","history_start","history_end",
       "management_event_names","expected_controller_distinct"},"PLAN_INVALID")
    if plan["schema"]!="AETHER-318/plan-v1":fail("SCHEMA_VERSION")
    if not re.fullmatch(r"\d{12}",plan["expected_bucket_owner"]):fail("OWNER_INVALID")
    if not re.fullmatch(r"\d{12}",plan["custodian_account_claim"]):fail("CUSTODIAN_INVALID")
    if not hash64(plan["source_317_highwater_sha256"]):fail("SOURCE_HIGHWATER_INVALID")
    if plan["expected_controller_distinct"] is not True:fail("DISTINCT_CONTROLLER_CLAIM_REQUIRED")
    if plan["expected_bucket_owner"]==plan["custodian_account_claim"]:fail("SAME_ACCOUNT_CONTROLLER")
    if not re.fullmatch(r"[a-z0-9-]{3,32}",plan["region"]):fail("REGION_INVALID")
    objs=plan["objects"]
    if not isinstance(objs,list) or not 1<=len(objs)<=24:fail("OBJECT_SET_INVALID")
    loc=set()
    for obj in objs:
        strict(obj,{"bucket","key","version","minimum_retain_until","required_mode"},"OBJECT_SCHEMA")
        if any(not isinstance(obj[k],str) or not obj[k] for k in ("bucket","key","version")):
            fail("OBJECT_TARGET_INVALID")
        if obj["version"]=="null" or (obj["bucket"],obj["key"],obj["version"]) in loc:
            fail("VERSION_OR_DUPLICATE_INVALID")
        loc.add((obj["bucket"],obj["key"],obj["version"]))
        stamp(obj["minimum_retain_until"])
        if obj["required_mode"]!="COMPLIANCE":fail("COMPLIANCE_MODE_REQUIRED")
    if not isinstance(plan["trail_name"],str) or not plan["trail_name"]:fail("TRAIL_REQUIRED")
    if stamp(plan["history_start"])>=stamp(plan["history_end"]):fail("HISTORY_REVERSED")
    if not isinstance(plan["management_event_names"],list) or not plan["management_event_names"]:
        fail("EVENT_NAMES_REQUIRED")
    allowed={"PutEventSelectors","UpdateTrail","StartLogging","StopLogging","CreateTrail","DeleteTrail"}
    if len(set(plan["management_event_names"]))!=len(plan["management_event_names"]) or not set(plan["management_event_names"]).issubset(allowed):
        fail("EVENT_NAMES_NOT_ALLOWLISTED")
def read_retention(s3,plan):
    out=[]
    for obj in plan["objects"]:
        kw={"Bucket":obj["bucket"],"Key":obj["key"],"VersionId":obj["version"],
            "ExpectedBucketOwner":plan["expected_bucket_owner"]}
        head=s3.head_object(**kw)
        retention=s3.get_object_retention(**kw)
        legal=s3.get_object_legal_hold(**kw)
        if head.get("VersionId")!=obj["version"]:fail("OBJECT_VERSION_CHANGED")
        claim=retention.get("Retention",{})
        if claim.get("Mode")!="COMPLIANCE" or head.get("ObjectLockMode")!="COMPLIANCE":
            fail("COMPLIANCE_RETENTION_NOT_OBSERVED")
        until=iso(claim.get("RetainUntilDate"))
        if until<obj["minimum_retain_until"] or iso(head.get("ObjectLockRetainUntilDate"))!=until:
            fail("RETENTION_DATE_CONFLICT")
        if legal.get("LegalHold",{}).get("Status")!="ON":fail("LEGAL_HOLD_NOT_ON")
        out.append({"bucket":obj["bucket"],"key":obj["key"],"version":obj["version"],
                    "mode":"COMPLIANCE","retain_until":until,"legal_hold":"ON",
                    "head_request_id":head.get("ResponseMetadata",{}).get("RequestId",""),
                    "retention_request_id":retention.get("ResponseMetadata",{}).get("RequestId",""),
                    "legal_hold_request_id":legal.get("ResponseMetadata",{}).get("RequestId","")})
    return out
def management_history(ct,plan):
    # LookupEvents is recent management history, NOT exhaustive historical proof.
    now=datetime.datetime.now(datetime.timezone.utc)
    end=stamp(plan["history_end"]);start=stamp(plan["history_start"])
    if end>now or start<now-datetime.timedelta(days=89):
        fail("LOOKUP_EVENTS_OUTSIDE_89_DAY_SAFETY_WINDOW")
    pages=[];token=None;seen_tokens=set()
    for _ in range(20):
        kwargs={"StartTime":start,"EndTime":end,"MaxResults":50}
        if token:kwargs["NextToken"]=token
        result=ct.lookup_events(**kwargs)
        events=result.get("Events")
        if not isinstance(events,list):fail("EVENTS_SCHEMA_INVALID")
        for event in events:
            if event.get("EventName") not in plan["management_event_names"]:continue
            # Store exact event JSON digest to avoid false reclassification.
            raw=event.get("CloudTrailEvent")
            if not isinstance(raw,str) or len(raw)>65536:fail("MANAGEMENT_RAW_INVALID")
            try:parsed=json.loads(raw)
            except ValueError as exc:raise ValueError("MANAGEMENT_JSON_INVALID") from exc
            if parsed.get("eventSource")!="cloudtrail.amazonaws.com":fail("MANAGEMENT_EVENT_SOURCE_INVALID")
            pages.append({"event_id":event.get("EventId"),"event_name":event["EventName"],
                          "event_time":iso(event.get("EventTime")),
                          "event_sha256":hashlib.sha256(raw.encode()).hexdigest()})
        token=result.get("NextToken")
        if not token:break
        if token in seen_tokens:fail("EVENTS_PAGINATION_CYCLE")
        seen_tokens.add(token)
    else:fail("EVENTS_PAGINATION_INCOMPLETE")
    if len({x["event_id"] for x in pages})!=len(pages):fail("REPEATED_EVENT_ID")
    return pages
def capture(plan,s3,ct,sts_custodian):
    validate(plan)
    caller=sts_custodian.get_caller_identity()
    if caller.get("Account")!=plan["custodian_account_claim"]:
        fail("CUSTODIAN_ACCOUNT_CHANGED")
    rows=read_retention(s3,plan)
    events=management_history(ct,plan)
    return {"schema":SCHEMA,"plan_sha256":sha_obj(plan),
            "source_317_highwater_sha256":plan["source_317_highwater_sha256"],
            "custodian_calling_account":caller["Account"],
            "retention_rows":rows,"management_events":events,
            "history_absence_is_not_coverage_proof":True}
def qualify(plan,record,external_head):
    validate(plan)
    strict(record,{"schema","plan_sha256","source_317_highwater_sha256",
                   "custodian_calling_account","retention_rows","management_events",
                   "history_absence_is_not_coverage_proof"},"RECORD_SCHEMA_INVALID")
    if record["schema"]!=SCHEMA or record["plan_sha256"]!=sha_obj(plan):
        fail("RECORD_PLAN_CHANGED")
    if (record["source_317_highwater_sha256"]!=plan["source_317_highwater_sha256"] or
        external_head!=plan["source_317_highwater_sha256"]):
        fail("EXTERNAL_HIGHWATER_MISMATCH")
    if record["custodian_calling_account"]!=plan["custodian_account_claim"]:
        fail("CUSTODIAN_CALLER_CHANGED")
    if len(record["retention_rows"])!=len(plan["objects"]):fail("RETENTION_ROWS_MISSING")
    for item,observed in zip(plan["objects"],record["retention_rows"]):
        if (observed["bucket"],observed["key"],observed["version"])!=(
                item["bucket"],item["key"],item["version"]):fail("RETENTION_TARGET_CHANGED")
        if (observed["mode"]!="COMPLIANCE" or observed["legal_hold"]!="ON" or
            observed["retain_until"]<item["minimum_retain_until"]):
            fail("RETENTION_WEAKENED")
    events=record["management_events"]
    if not isinstance(events,list) or len(events)>1000:fail("MANAGEMENT_RECORDS_INVALID")
    seen=set()
    for ev in events:
        strict(ev,{"event_id","event_name","event_time","event_sha256"},"MANAGEMENT_RECORD_SCHEMA_INVALID")
        if (not isinstance(ev["event_id"],str) or not ev["event_id"] or
            ev["event_id"] in seen or ev["event_name"] not in plan["management_event_names"] or
            not hash64(ev["event_sha256"]) or
            not stamp(plan["history_start"])<=stamp(ev["event_time"])<=stamp(plan["history_end"])):
            fail("MANAGEMENT_RECORD_BOUNDARY_INVALID")
        seen.add(ev["event_id"])
    if record["history_absence_is_not_coverage_proof"] is not True:
        fail("HISTORY_BOUNDARY_REMOVED")
    return {**HOLD,"native_retention_claims_consistent":True,
           "history_management_event_count":len(record["management_events"]),
           "record_sha256":sha_obj(record),
           "reasons":["AWS_STS_CALLER_NOT_INDEPENDENT_ACCOUNT_AUTHORIZATION",
                      "LOOKUP_EVENTS_LIMITED_TO_RECENT_MANAGEMENT_HISTORY",
                      "OBJECT_LOCK_READBACK_NOT_DELETION_SURVIVAL_TEST",
                      "EXTERNAL_HEAD_LOCALLY_SUPPLIED_NOT_INDEPENDENT"]}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    for name in ("capture","qualify"):
        a=sub.add_parser(name);a.add_argument("--plan",type=Path,required=True)
        if name=="capture":a.add_argument("--out",type=Path,required=True)
        else:
            a.add_argument("--record",type=Path,required=True)
            a.add_argument("--external-head",required=True)
    x=p.parse_args()
    try:
        plan=json.loads(x.plan.read_bytes())
        if x.mode=="capture":
            import boto3
            record=capture(plan,boto3.client("s3",region_name=plan["region"]),
                boto3.client("cloudtrail",region_name=plan["region"]),
                boto3.client("sts",region_name=plan["region"]))
            with x.out.open("x",encoding="utf-8") as f:f.write(canonical(record).decode())
            result={**HOLD,"captured_record_sha256":sha_obj(record),"claim_only":True}
        else:result=qualify(plan,json.loads(x.record.read_bytes()),x.external_head)
    except (OSError,TypeError,ValueError,KeyError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:110]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
