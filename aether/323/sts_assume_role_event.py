#!/usr/bin/env python3
"""AETHER-323-RS — bounded STS AssumeRole event ancestry.

Read-only CloudTrail LookupEvents + current STS GetCallerIdentity on
explicit --execute. No AssumeRole credential mint, IAM changes or ACT.
Provider responses saved to JSON remain claims without independent provenance.
"""
import argparse,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"322"))
from iam_role_trust_boundary import qualify as qualify322,strict,sha,role_name
from cross_account_checkpoint_readback import canonical,same_principal
SCHEMA="AETHER-323/sts-event-ancestry-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "assumer_independence_verified":False,
      "provider_event_integrity_independently_verified":False,
      "historical_event_coverage_verified":False,
      "authenticated_elapsed_time_verified":False,
      "cross_account_authority_established":False}
def fail(s):raise ValueError(s)
def utc(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",value):
        fail("UTC_FORMAT_INVALID")
    try:return datetime.datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError as exc:raise ValueError("UTC_INVALID") from exc
def iso(value):
    if not isinstance(value,datetime.datetime) or value.tzinfo is None:fail("NAIVE_PROVIDER_TIME")
    return value.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def digest(raw):return hashlib.sha256(raw.encode()).hexdigest()
def validate(plan,pin,p322,r322):
    strict(plan,{"schema","source322_plan_sha256","source322_record_sha256",
                 "targets","explicit_region_event_history_only"},"PLAN_INVALID")
    if plan["schema"]!="AETHER-323/plan-v1" or pin!=sha(plan):fail("PLAN_PIN_INVALID")
    if plan["source322_plan_sha256"]!=sha(p322) or plan["source322_record_sha256"]!=sha(r322):
        fail("SOURCE_322_CHANGED")
    if plan["explicit_region_event_history_only"] is not True:fail("HISTORY_BOUNDARY_MISSING")
    targets=plan["targets"]
    if not isinstance(targets,list) or len(targets)!=2:fail("TWO_TARGETS_REQUIRED")
    seen=set()
    for i,t in enumerate(targets):
        strict(t,{"aws_profile","region","account","role_arn","expected_session_arn",
                  "source_principal_arn","event_start","event_end","expected_event_id"},
               "TARGET_SCHEMA_INVALID")
        if t["role_arn"]!=p322["custodian_roles"][i]:fail("ROLE_322_CHANGED")
        account=t["account"]
        role_name(t["role_arn"],account)
        if not same_principal(t["role_arn"],t["expected_session_arn"],account):
            fail("ASSUMED_SESSION_NOT_ROLE")
        if (not isinstance(t["source_principal_arn"],str) or
            t["source_principal_arn"]!=p322["trusted_principals"][i]):
            fail("CALLING_PRINCIPAL_CHANGED")
        if not isinstance(t["aws_profile"],str) or not re.fullmatch("[a-zA-Z0-9_-]{1,64}",t["aws_profile"]):
            fail("PROFILE_INVALID")
        if t["aws_profile"] in seen:fail("PROFILE_REUSED")
        seen.add(t["aws_profile"])
        if not isinstance(t["region"],str) or not re.fullmatch("[a-z0-9-]{3,32}",t["region"]):
            fail("REGION_INVALID")
        if utc(t["event_start"])>=utc(t["event_end"]):fail("EVENT_WINDOW_INVALID")
        if utc(t["event_end"])-utc(t["event_start"])>datetime.timedelta(days=7):
            fail("EVENT_WINDOW_EXCESSIVE")
        if not isinstance(t["expected_event_id"],str) or not 8<=len(t["expected_event_id"])<=128:
            fail("EVENT_ID_INVALID")
    if len({t["expected_event_id"] for t in targets})!=2:fail("EVENT_ID_REUSED")
def check_event(t,raw):
    if not isinstance(raw,str) or not 0<len(raw)<=65536:fail("EVENT_BYTES_INVALID")
    try:e=json.loads(raw)
    except ValueError as exc:raise ValueError("CLOUDTRAIL_JSON_INVALID") from exc
    if not isinstance(e,dict):fail("EVENT_SCHEMA_INVALID")
    if e.get("eventSource")!="sts.amazonaws.com" or e.get("eventName")!="AssumeRole":
        fail("EVENT_NOT_STS_ASSUME_ROLE")
    if e.get("eventID")!=t["expected_event_id"] or e.get("awsRegion")!=t["region"]:
        fail("EVENT_ID_OR_REGION_CHANGED")
    if not utc(t["event_start"])<=utc(e.get("eventTime"))<=utc(t["event_end"]):
        fail("EVENT_TIME_OUTSIDE_WINDOW")
    req=e.get("requestParameters") or {}
    rsp=e.get("responseElements") or {}
    assumer=rsp.get("assumedRoleUser") or {}
    if req.get("roleArn")!=t["role_arn"] or assumer.get("arn")!=t["expected_session_arn"]:
        fail("ROLE_OR_SESSION_BINDING_CHANGED")
    if req.get("roleSessionName")!=t["expected_session_arn"].rsplit("/",1)[-1]:
        fail("ROLE_SESSION_NAME_CHANGED")
    uid=e.get("userIdentity") or {}
    if uid.get("arn")!=t["source_principal_arn"]:
        fail("CALLING_PRINCIPAL_NOT_MATCHED")
    if e.get("errorCode") or e.get("errorMessage"):
        fail("FAILED_ROLE_ASSUMPTION_EVENT")
    # There is deliberately no check on secret ExternalId or temporary AWS
    # Credentials: neither should be included in a publishable artifact.
    return {"event_id":e["eventID"],"event_sha256":digest(raw),
            "role_arn":req["roleArn"],"assumed_session_arn":assumer["arn"],
            "caller_arn":uid["arn"],"event_time":e["eventTime"],
            "aws_region":e["awsRegion"]}
def acquire_one(t,sts,cloudtrail):
    identity=sts.get_caller_identity()
    if (identity.get("Account")!=t["account"] or
        identity.get("Arn")!=t["expected_session_arn"]):
        fail("LIVE_STS_SESSION_CHANGED")
    start,end=utc(t["event_start"]),utc(t["event_end"])
    now=datetime.datetime.now(datetime.timezone.utc)
    if end>now or start<now-datetime.timedelta(days=89):
        fail("LOOKUP_OUTSIDE_RECENT_WINDOW")
    # Bound pagination. Event IDs may be unindexed in Event history; search
    # EventName=AssumeRole and filter exact eventID and parsed body afterward.
    token=None;seen=set();matches=[]
    for _ in range(10):
        params={"LookupAttributes":[{"AttributeKey":"EventName",
                                      "AttributeValue":"AssumeRole"}],
                "StartTime":start,"EndTime":end,"MaxResults":50}
        if token:params["NextToken"]=token
        page=cloudtrail.lookup_events(**params)
        events=page.get("Events")
        if not isinstance(events,list):fail("LOOKUP_RESPONSE_INVALID")
        for entry in events:
            if entry.get("EventId")!=t["expected_event_id"]:continue
            evidence=check_event(t,entry.get("CloudTrailEvent"))
            if entry.get("EventTime") is None or iso(entry["EventTime"])!=evidence["event_time"]:
                fail("LOOKUP_WRAPPER_TIME_CONFLICT")
            matches.append({"event":evidence,"raw_event":entry["CloudTrailEvent"]})
        token=page.get("NextToken")
        if not token:break
        if not isinstance(token,str) or token in seen:fail("LOOKUP_TOKEN_CYCLE")
        seen.add(token)
    else:fail("LOOKUP_PAGINATION_INCOMPLETE")
    if len(matches)!=1:fail("UNIQUE_ROLE_EVENT_NOT_FOUND")
    return {"caller_account":identity["Account"],
            "caller_session_arn":identity["Arn"],
            "event":matches[0]["event"],"raw_event":matches[0]["raw_event"]}
def capture(plan,pin,p322,r322,clients):
    validate(plan,pin,p322,r322)
    if not isinstance(clients,list) or len(clients)!=2:fail("CLIENTS_MISSING")
    return {"schema":SCHEMA,"plan_sha256":pin,
            "entries":[acquire_one(t,*client) for t,client in zip(plan["targets"],clients)]}
def verify_saved(plan,pin,p322,r322,record):
    validate(plan,pin,p322,r322)
    strict(record,{"schema","plan_sha256","entries"},"CAPTURE_SCHEMA_INVALID")
    if record["schema"]!=SCHEMA or record["plan_sha256"]!=pin:fail("RECORD_PIN_CHANGED")
    if not isinstance(record["entries"],list) or len(record["entries"])!=2:
        fail("TWO_EVENT_READBACKS_REQUIRED")
    for t,row in zip(plan["targets"],record["entries"]):
        strict(row,{"caller_account","caller_session_arn","event","raw_event"},
               "EVENT_RECORD_SCHEMA_INVALID")
        if row["caller_account"]!=t["account"] or row["caller_session_arn"]!=t["expected_session_arn"]:
            fail("SAVED_STS_IDENTITY_CHANGED")
        parsed=check_event(t,row["raw_event"])
        if parsed!=row["event"]:fail("RAW_EVENT_BINDING_CHANGED")
    return {"two_sts_events_match":True,"event_hashes":[e["event"]["event_sha256"]
                                             for e in record["entries"]]}
def qualify(plan,pin,p322,r322,record,p321,r321,p320,p319,p318,r318,
            authority319,anchor319,history319,checks320,history320):
    prior=qualify322(p322,sha(p322),p321,r321,r322,p320,p319,p318,
                     r318,authority319,anchor319,history319,checks320,history320)
    result=verify_saved(plan,pin,p322,r322,record)
    return {**HOLD,**result,
            "frozen_iam_trust_parity":prior["trust_policies_match"],
            "reasons":["SAVED_STS_EVENT_NOT_INDEPENDENT_PROVIDER_CUSTODY",
                       "ASSUME_ROLE_EVENT_NOT_PROOF_OF_SEPARATE_ADMINISTRATORS",
                       "CLOUDTRAIL_LOOKUP_RECENT_HISTORY_NOT_COMPLETE_COVERAGE",
                       "NO_EXTERNALLY_AUTHENTICATED_TIME"]}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    base=("plan","source322-plan","record322")
    ancestors=("source321-plan","record321","source320-plan","source319-plan",
               "source318-plan","record318","authority319","anchor319",
               "history319","checks320","history320")
    for mode in ("capture","qualify"):
        q=sub.add_parser(mode)
        for name in base+(ancestors if mode=="qualify" else ()):
            q.add_argument("--"+name,type=Path,required=True)
        q.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            q.add_argument("--execute",action="store_true")
            q.add_argument("--out",type=Path,required=True)
        else:q.add_argument("--record",type=Path,required=True)
    args=p.parse_args()
    try:
        def load(name):return json.loads(getattr(args,name.replace("-","_")).read_bytes())
        plan=load("plan");p322=load("source322-plan");r322=load("record322")
        if args.mode=="capture":
            if not args.execute:fail("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            clients=[]
            for t in plan["targets"]:
                session=boto3.Session(profile_name=t["aws_profile"],region_name=t["region"])
                clients.append((session.client("sts"),session.client("cloudtrail")))
            record=capture(plan,args.plan_sha256,p322,r322,clients)
            with args.out.open("x",encoding="utf-8") as f:f.write(canonical(record).decode())
            result={**HOLD,"capture_sha256":sha(record),"capture_only":True}
        else:
            record=load("record")
            result=qualify(plan,args.plan_sha256,p322,r322,record,
                           *[load(name) for name in ancestors])
    except (OSError,ValueError,TypeError,KeyError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
