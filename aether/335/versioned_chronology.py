#!/usr/bin/env python3
"""AETHER-335-RS: bounded versioned S3 chronology readback and tamper detection.

Comparisons cover provider-response CLAIMS and byte-for-byte source pins.
LastModified from saved boto3 responses is not an independent time attestation.
No AWS writes. No operational promotion. Earlier freezes remain immutable.
"""
import argparse,base64,datetime,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"334"))
from preissuance_transport import check as check334,sha,canon,utc
SCHEMA="AETHER-335/versioned-chronology-v1"
CAP=65536
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"versioned_observation_claims_match":False,
 "stored_event_order_claims_match":False,"authenticated_provider_time_verified":False,
 "independent_provider_origin_verified":False,"external_custody_verified":False,
 "posthoc_fabrication_excluded":False}
def fail(reason):raise ValueError(reason)
def strict(o,fields,reason):
    if not isinstance(o,dict) or set(o)!=set(fields):fail(reason)
def rawsha(b):return hashlib.sha256(b).hexdigest()
def b64(x):
    try:return base64.b64decode(x,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
def iso(dt):
    if not isinstance(dt,datetime.datetime) or dt.tzinfo is None:fail("S3_LASTMODIFIED_UNTRUSTED_FORMAT")
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def records(registration,transport):
    if not isinstance(transport,list) or len(transport)!=2:fail("TWO_TRANSPORT_RECORDS_REQUIRED")
    return [registration]+transport
def validate(plan,pin,p334,p333,issue,p332,responses,c330,prior,registration,transport):
    strict(plan,{"schema","source334_plan_sha256","source333_plan_sha256",
      "source333_issuance_sha256","registration_sha256","transport_sha256s",
      "prior_highwater_sha256","sources330_332_sha256","targets",
      "max_event_delay_seconds"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-335/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    expected={"source334_plan_sha256":sha(p334),"source333_plan_sha256":sha(p333),
      "source333_issuance_sha256":sha(issue),"registration_sha256":sha(registration),
      "transport_sha256s":[sha(t) for t in transport],
      "prior_highwater_sha256":sha(prior),
      "sources330_332_sha256":[sha(c330),sha(p332),sha(responses)]}
    for k,v in expected.items():
        if plan[k]!=v:fail("FROZEN_SOURCE_CHANGED:"+k)
    if type(plan["max_event_delay_seconds"]) is not int or not 1<=plan["max_event_delay_seconds"]<=3600:
        fail("MAX_DELAY_POLICY_INVALID")
    targets=plan["targets"]; source=records(registration,transport)
    if not isinstance(targets,list) or len(targets)!=3:fail("THREE_VERSIONED_OBJECTS_REQUIRED")
    triples=set();accounts=set()
    for i,(t,obj) in enumerate(zip(targets,source)):
        strict(t,{"profile","region","owner","bucket","key","version",
                  "bytes_sha256","byte_length","observed_role"},"TARGET_SCHEMA_INVALID")
        if t["observed_role"]!=("registration" if i==0 else "transport-"+str(i-1)):
            fail("OBSERVATION_ROLE_CHANGED")
        for k in ("profile","region","bucket","key","version"):
            if not isinstance(t[k],str) or not t[k] or len(t[k])>1024:fail("S3_SELECTOR_INVALID")
        if t["version"]=="null" or not re.fullmatch("[0-9]{12}",t["owner"]):
            fail("S3_OWNER_OR_VERSION_INVALID")
        raw=canon(obj)
        if (t["bytes_sha256"]!=rawsha(raw) or t["byte_length"]!=len(raw) or
            not 0<len(raw)<=CAP):fail("SOURCE_BYTES_PIN_CHANGED")
        selector=(t["bucket"],t["key"],t["version"])
        if selector in triples:fail("S3_VERSION_SELECTOR_REUSED")
        triples.add(selector);accounts.add(t["owner"])
    if len(accounts)<2:fail("NO_SEPARATE_ACCOUNT_SELECTORS")
def read(t,s3,sts):
    who=sts.get_caller_identity()
    if who.get("Account")!=t["owner"]:fail("STS_ACCOUNT_CHANGED")
    rsp=s3.get_object(Bucket=t["bucket"],Key=t["key"],VersionId=t["version"],
                      ExpectedBucketOwner=t["owner"])
    if rsp.get("VersionId")!=t["version"]:fail("VERSION_ID_CHANGED")
    raw=rsp["Body"].read(CAP+1)
    if (not isinstance(raw,bytes) or len(raw)!=t["byte_length"] or
        rawsha(raw)!=t["bytes_sha256"]):fail("S3_OBJECT_BYTES_CHANGED")
    if rsp.get("ContentLength")!=len(raw):fail("S3_CONTENT_LENGTH_CHANGED")
    return {"version":rsp["VersionId"],"owner":who["Account"],
            "body_b64":base64.b64encode(raw).decode(),
            "last_modified_claim":iso(rsp.get("LastModified")),
            "request_id":rsp.get("ResponseMetadata",{}).get("RequestId","")}
def observe(plan,pin,p334,p333,issue,p332,responses,c330,prior,registration,transport,clients):
    validate(plan,pin,p334,p333,issue,p332,responses,c330,prior,registration,transport)
    if not isinstance(clients,list) or len(clients)!=3:fail("THREE_CLIENTS_REQUIRED")
    return {"schema":SCHEMA,"plan_sha256":pin,
            "observations":[read(t,*c) for t,c in zip(plan["targets"],clients)]}
def verify(plan,pin,p334,p333,issue,p332,responses,c330,prior,
           registration,transport,observation):
    validate(plan,pin,p334,p333,issue,p332,responses,c330,prior,registration,transport)
    source=check334(p334,sha(p334),p333,issue,p332,responses,c330,prior,
                    registration,transport)
    if source["pre_issuance_and_transport_claims_correlate"] is not True:
        fail("SOURCE334_CORRELATION_MISSING")
    strict(observation,{"schema","plan_sha256","observations"},"CAPTURE_SCHEMA_INVALID")
    if observation["schema"]!=SCHEMA or observation["plan_sha256"]!=pin:
        fail("CAPTURE_PLAN_CHANGED")
    rows=observation["observations"]; originals=records(registration,transport)
    if not isinstance(rows,list) or len(rows)!=3:fail("THREE_READBACK_ROWS_REQUIRED")
    last=None;seq=[]
    for i,(t,row,original) in enumerate(zip(plan["targets"],rows,originals)):
        strict(row,{"version","owner","body_b64","last_modified_claim","request_id"},
               "CAPTURE_ROW_SCHEMA_INVALID")
        raw=b64(row["body_b64"])
        if (row["owner"]!=t["owner"] or row["version"]!=t["version"] or
            raw!=canon(original) or rawsha(raw)!=t["bytes_sha256"]):
            fail("SAVED_PROVIDER_OBJECT_SUBSTITUTED")
        value=utc(row["last_modified_claim"])
        if i and not last<value:fail("PROVIDER_TIME_ORDER_CLAIM_CHANGED")
        if last and (value-last).total_seconds()>plan["max_event_delay_seconds"]:
            fail("PROVIDER_EVENT_DELAY_EXCESSIVE")
        seq.append(row["last_modified_claim"]);last=value
    if not utc(issue["issued_utc_claim"])<=utc(seq[0])<utc(issue["expires_utc_claim"]):
        fail("REGISTRATION_PROVIDER_TIME_OUTSIDE_ISSUE_CLAIM")
    if utc(seq[-1])>utc(issue["expires_utc_claim"]):
        fail("TRANSPORT_PROVIDER_TIME_OUTSIDE_EXPIRY_CLAIM")
    return {**HOLD,"versioned_observation_claims_match":True,
        "stored_event_order_claims_match":True,
        "claimed_provider_times":seq,
        "observation_sha256":sha(observation),
        "reasons":["SAVED_S3_LASTMODIFIED_RESPONSES_NOT_AUTHENTICATED_TIMESTAMP_ATTESTATIONS",
                   "SOURCE333_ENVELOPE_INCLUDES_RESPONSE_HASHES_BEFORE_PROVEN_ISSUANCE",
                   "THREE_AWS_PROFILES_NOT_PROOF_OF_INDEPENDENT_CONTROL",
                   "COORDINATED_POSTHOC_REWRITE_CAN_MATCH_ALL_CALLER_SUPPLIED_PINS"]}
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    paths=("plan","source334-plan","source333-plan","issue333","source332-plan",
           "responses332","capture330","prior333","registration334","transport334")
    for mode in ("capture","verify"):
        q=sp.add_parser(mode)
        for name in paths:q.add_argument("--"+name,type=Path,required=True)
        q.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            q.add_argument("--execute",action="store_true")
            q.add_argument("--out",type=Path,required=True)
        else:q.add_argument("--observations",type=Path,required=True)
    a=p.parse_args()
    try:
        def data(k):return json.loads(getattr(a,k.replace("-","_")).read_bytes())
        p335,p334,p333,issue,p332,responses,c330,prior,reg,tr=[
            data(k) for k in paths]
        if a.mode=="capture":
            if not a.execute:fail("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            validate(p335,a.plan_sha256,p334,p333,issue,p332,responses,c330,prior,reg,tr)
            clients=[]
            for t in p335["targets"]:
                ses=boto3.Session(profile_name=t["profile"],region_name=t["region"])
                clients.append((ses.client("s3"),ses.client("sts")))
            captured=observe(p335,a.plan_sha256,p334,p333,issue,p332,
                             responses,c330,prior,reg,tr,clients)
            with a.out.open("x",encoding="utf-8") as fh:fh.write(canon(captured).decode())
            result={**HOLD,"capture_sha256":sha(captured),"capture_only":True}
        else:
            result=verify(p335,a.plan_sha256,p334,p333,issue,p332,responses,
                          c330,prior,reg,tr,data("observations"))
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:150]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
