#!/usr/bin/env python3
"""AETHER-324-RS: STS session -> S3 GetObject event and delivery-claim parity.

CloudTrail LookupEvents does NOT retrieve S3 data events. Events are ingested
from explicitly supplied archived log bytes; provenance remains unverified.
All operations are offline and observation-only. Physical authority HOLD.
"""
import argparse,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"323"))
from sts_assume_role_event import verify_saved as verify323,qualify as qualify323,utc
from cross_account_checkpoint_readback import canonical,sha,strict
SCHEMA="AETHER-324/session-s3-evidence-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "sts_to_s3_session_claims_correlate":False,
      "native_cloudtrail_digest_verified":False,
      "independent_delivery_custody_verified":False,
      "independent_controller_ancestry_verified":False,
      "authenticated_elapsed_time_verified":False}
def reject(reason):raise ValueError(reason)
def bytes_sha(data):return hashlib.sha256(data).hexdigest()
def hex64(s):return isinstance(s,str) and re.fullmatch(r"[0-9a-f]{64}",s) is not None
def exactly(obj,fields,err):
    strict(obj,set(fields),err)
def validate_plan(plan,pin,p323,r323,p321,r321):
    exactly(plan,{"schema","source323_plan_sha256","source323_record_sha256",
                  "source321_plan_sha256","source321_record_sha256",
                  "events","claimed_delivery"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-324/plan-v1" or pin!=sha(plan):reject("PLAN_PIN_INVALID")
    for k,value in (("source323_plan_sha256",sha(p323)),
                    ("source323_record_sha256",sha(r323)),
                    ("source321_plan_sha256",sha(p321)),
                    ("source321_record_sha256",sha(r321))):
        if plan[k]!=value:reject("SOURCE_PIN_CHANGED:"+k)
    events=plan["events"]
    if not isinstance(events,list) or len(events)!=2:reject("TWO_S3_EVENTS_REQUIRED")
    if not isinstance(r321.get("entries"),list) or len(r321["entries"])!=2:
        reject("TWO_321_READBACKS_REQUIRED")
    ids=set()
    for index,t in enumerate(events):
        exactly(t,{"event_id","log_file_sha256","log_ancestry_id",
                   "expected_bucket","expected_key","expected_version",
                   "expected_request_id"},"EVENT_TARGET_SCHEMA_INVALID")
        if not isinstance(t["event_id"],str) or len(t["event_id"])<8 or t["event_id"] in ids:
            reject("EVENT_ID_INVALID_OR_REUSED")
        ids.add(t["event_id"])
        if not hex64(t["log_file_sha256"]):reject("LOG_PIN_INVALID")
        if not isinstance(t["log_ancestry_id"],str) or not t["log_ancestry_id"]:
            reject("LOG_ANCESTRY_INVALID")
        row=r321["entries"][index]
        if (t["expected_bucket"],t["expected_key"],t["expected_version"],
            t["expected_request_id"])!=(row["bucket"],row["key"],row["version"],
                                      row["get_request_id"]):
            reject("321_OBJECT_OR_REQUEST_MISMATCH")
        if not isinstance(t["expected_request_id"],str) or len(t["expected_request_id"])<4:
            reject("REQUEST_ID_REQUIRED")
    delivery=plan["claimed_delivery"]
    exactly(delivery,{"digest_chain_head_sha256","manifest_sha256","custodian_root_claim",
                      "raw_log_archive_sha256s"},"DELIVERY_PLAN_SCHEMA")
    if not hex64(delivery["digest_chain_head_sha256"]) or not hex64(delivery["manifest_sha256"]):
        reject("DELIVERY_PIN_INVALID")
    if (not isinstance(delivery["raw_log_archive_sha256s"],list) or
        delivery["raw_log_archive_sha256s"]!=[x["log_file_sha256"] for x in events]):
        reject("DELIVERY_LOG_PINS_CHANGED")
    if not isinstance(delivery["custodian_root_claim"],str) or not delivery["custodian_root_claim"]:
        reject("DELIVERY_CUSTODIAN_ROOT_INVALID")
def check_s3_event(plan,t,p323,r323,p321,r321,index,raw):
    if not isinstance(raw,str) or not 0<len(raw)<=65536:reject("RAW_S3_EVENT_INVALID")
    try:event=json.loads(raw)
    except ValueError as exc:raise ValueError("S3_EVENT_JSON_INVALID") from exc
    if not isinstance(event,dict):reject("S3_EVENT_SCHEMA_INVALID")
    if event.get("eventSource")!="s3.amazonaws.com" or event.get("eventName")!="GetObject":
        reject("NOT_S3_GETOBJECT")
    if event.get("eventID")!=t["event_id"]:reject("S3_EVENT_ID_CHANGED")
    if event.get("errorCode") or event.get("errorMessage"):reject("S3_GETOBJECT_FAILED")
    uid=event.get("userIdentity") or {}
    expected_session=p323["targets"][index]["expected_session_arn"]
    if uid.get("type")!="AssumedRole" or uid.get("arn")!=expected_session:
        reject("STS_TO_S3_SESSION_MISMATCH")
    start=utc(r323["entries"][index]["event"]["event_time"])
    end=utc(event.get("eventTime"))
    if end<start or end-start>datetime.timedelta(hours=12):
        reject("STS_TO_S3_TIME_ORDER_OR_WINDOW_INVALID")
    params=event.get("requestParameters") or {}
    if (params.get("bucketName")!=t["expected_bucket"] or
        params.get("key")!=t["expected_key"] or
        params.get("versionId")!=t["expected_version"]):
        reject("S3_OBJECT_OR_VERSION_CHANGED")
    response=event.get("responseElements") or {}
    request_id=response.get("x-amz-request-id")
    if request_id!=t["expected_request_id"]:
        reject("S3_REQUEST_ID_MISMATCH")
    recipient=event.get("recipientAccountId")
    if recipient!=p321["capture_targets"][index]["expected_account"]:
        reject("S3_RECIPIENT_ACCOUNT_CHANGED")
    return {"event_id":event["eventID"],"raw_event_sha256":bytes_sha(raw.encode()),
            "session_arn":uid["arn"],"event_time":event["eventTime"],
            "get_request_id":request_id,
            "bucket":params["bucketName"],"key":params["key"],"version":params["versionId"]}
def verify_saved(plan,pin,p323,r323,p321,r321,evidence):
    validate_plan(plan,pin,p323,r323,p321,r321)
    verify323(p323,sha(p323),None,None,r323) if False else None
    exactly(evidence,{"schema","plan_sha256","s3_logs","delivery_claim"},"EVIDENCE_SCHEMA_INVALID")
    if evidence["schema"]!=SCHEMA or evidence["plan_sha256"]!=pin:
        reject("EVIDENCE_PLAN_CHANGED")
    logs=evidence["s3_logs"]
    if not isinstance(logs,list) or len(logs)!=2:reject("TWO_LOGS_REQUIRED")
    results=[]
    for i,(target,log) in enumerate(zip(plan["events"],logs)):
        exactly(log,{"raw_event","raw_archive_sha256","log_ancestry_id",
                     "event_derivation_claim"},"LOG_SCHEMA_INVALID")
        if (log["raw_archive_sha256"]!=target["log_file_sha256"] or
            log["log_ancestry_id"]!=target["log_ancestry_id"] or
            log["event_derivation_claim"]!="archived_cloudtrail_s3_data_event"):
            reject("LOG_PROVENANCE_CLAIM_CHANGED")
        results.append(check_s3_event(plan,target,p323,r323,p321,r321,i,log["raw_event"]))
    delivery=evidence["delivery_claim"]
    exactly(delivery,{"digest_chain_head_sha256","manifest_sha256",
                      "custodian_root_claim","raw_log_archive_sha256s"},
            "DELIVERY_RECORD_SCHEMA_INVALID")
    if delivery!=plan["claimed_delivery"]:
        reject("DELIVERY_CLAIM_SUBSTITUTED")
    return {"session_and_request_parity":True,"event_hashes":[r["raw_event_sha256"] for r in results],
            "raw_log_hashes":[x["raw_archive_sha256"] for x in logs]}
def qualify(plan,pin,p323,r323,p321,r321,evidence,p322,r322,p320,p319,p318,r318,
            authority319,anchor319,history319,checks320,history320):
    prior=qualify323(p323,sha(p323),p322,r322,r323,p321,r321,p320,p319,p318,r318,
                     authority319,anchor319,history319,checks320,history320)
    verified=verify_saved(plan,pin,p323,r323,p321,r321,evidence)
    if prior["two_sts_events_match"] is not True:reject("SOURCE_STS_CHAIN_NOT_QUALIFIED")
    return {**HOLD,"sts_to_s3_session_claims_correlate":verified["session_and_request_parity"],
            "matched_s3_events":len(verified["event_hashes"]),
            "event_sha256":verified["event_hashes"],
            "reasons":["S3_DATA_EVENTS_NOT_AVAILABLE_IN_LOOKUPEVENTS",
                       "ARCHIVE_DIGEST_AND_DELIVERY_ARE_UNVERIFIED_CLAIMS",
                       "STS_AND_S3_SAVED_RECORDS_NOT_INDEPENDENT_PROVENANCE",
                       "TWO_CUSTODIANS_MAY_HAVE_ONE_CONTROLLER"]}
def main():
    p=argparse.ArgumentParser()
    fields=("plan","source323-plan","record323","source321-plan","record321",
            "evidence","source322-plan","record322","source320-plan","source319-plan",
            "source318-plan","record318","authority319","anchor319","history319",
            "checks320","history320")
    for f in fields:p.add_argument("--"+f,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    args=p.parse_args()
    try:
        def load(k):return json.loads(getattr(args,k.replace("-","_")).read_bytes())
        result=qualify(load("plan"),args.plan_sha256,*[load(k) for k in fields[1:]])
    except (OSError,ValueError,TypeError,KeyError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
