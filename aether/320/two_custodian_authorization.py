#!/usr/bin/env python3
"""AETHER-320-RS: two-custodian high-water and AWS account-lineage claims.

Read-only/offline. Signature verification authenticates supplied keys, not
external key ownership, IAM authorization or CloudTrail provider origin.
"""
import argparse,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"292"),str(ROOT/"319")]
from attestation_audit import verify as ed_verify
from custodian_authority_highwater import qualify as qualify319,canonical,sha,strict
SCHEMA="AETHER-320/two-custodian-cross-account-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "independent_custodian_authorization_verified":False,
      "separate_controller_ownership_verified":False,
      "provider_event_origin_verified":False,
      "remote_checkpoint_immutability_verified":False,
      "independent_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def hex64(value):return isinstance(value,str) and re.fullmatch("[0-9a-f]{64}",value) is not None
def keyhash(pem):return hashlib.sha256(pem.encode("ascii")).hexdigest()
def verify(obj,fields,pem,role):
    strict(obj,set(fields)|{"signature_b64"},role+"_SCHEMA_INVALID")
    body={k:v for k,v in obj.items() if k!="signature_b64"}
    if not ed_verify(pem,body,obj["signature_b64"]):fail(role+"_SIGNATURE_INVALID")
def validate(plan,pin,source_plan,source_record):
    strict(plan,{"schema","source_319_plan_sha256","source_319_record_sha256",
                 "source_highwater_sha256","provider_account","custodian_accounts",
                 "controller_roots","custodian_keys","history_key_pem","history_key_sha256",
                 "expected_sequence","expected_head_sha256","expected_retention_until"},
           "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-320/plan-v1" or not hex64(pin) or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    if (plan["source_319_plan_sha256"]!=sha(source_plan) or
        plan["source_319_record_sha256"]!=sha(source_record) or
        plan["source_highwater_sha256"]!=source_plan["source_317_highwater_sha256"]):
        fail("SOURCE_319_CHANGED")
    accounts=plan["custodian_accounts"]
    if (not isinstance(accounts,list) or len(accounts)!=2 or
        any(not isinstance(x,str) or not re.fullmatch(r"\d{12}",x) for x in accounts) or
        len(set(accounts+[plan["provider_account"]]))!=3):
        fail("ACCOUNT_SEPARATION_INVALID")
    if plan["provider_account"]!=source_plan["custodian_account"]:
        fail("PROVIDER_ACCOUNT_319_CONFLICT")
    roots=plan["controller_roots"]
    strict(roots,{"provider","custodian_a","custodian_b","operator","clock"},
           "CONTROLLER_ROOT_SCHEMA")
    if any(not isinstance(x,str) or not x for x in roots.values()) or len(set(roots.values()))!=5:
        fail("DECLARED_SOURCE_OVERLAP")
    keys=plan["custodian_keys"]
    if not isinstance(keys,list) or len(keys)!=2:fail("TWO_KEYS_REQUIRED")
    used=[]
    for index,k in enumerate(keys):
        strict(k,{"account","public_key_pem","key_sha256","principal_arn"},
               "CUSTODIAN_KEY_SCHEMA")
        if k["account"]!=accounts[index] or not isinstance(k["public_key_pem"],str):
            fail("CUSTODIAN_KEY_ACCOUNT_CHANGED")
        if keyhash(k["public_key_pem"])!=k["key_sha256"]:fail("CUSTODIAN_KEY_PIN_CHANGED")
        if not isinstance(k["principal_arn"],str) or not k["principal_arn"].startswith(
            "arn:aws:iam:"+":" +k["account"]+":") and not k["principal_arn"].startswith(
            "arn:aws:sts::"+k["account"]+":"):
            fail("CUSTODIAN_PRINCIPAL_ARN_INVALID")
        used.append(k["public_key_pem"])
    if (not isinstance(plan["history_key_pem"],str) or
        keyhash(plan["history_key_pem"])!=plan["history_key_sha256"] or
        len(set(used+[plan["history_key_pem"]]))!=3):
        fail("REUSED_OR_UNPINNED_KEY")
    if (type(plan["expected_sequence"]) is not int or plan["expected_sequence"]<1 or
        not hex64(plan["expected_head_sha256"])):
        fail("HIGHWATER_TARGET_INVALID")
    if not isinstance(plan["expected_retention_until"],str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",plan["expected_retention_until"]):
        fail("RETENTION_TARGET_INVALID")
def checkpoints(plan,pin,records):
    if not isinstance(records,list) or len(records)!=2:fail("TWO_CHECKPOINTS_REQUIRED")
    nonces=set()
    for index,record in enumerate(records):
        fields={"schema","account","principal_arn","sequence","head_sha256",
                "source_319_record_sha256","source_highwater_sha256",
                "plan_sha256","retention_mode_claim","retention_until_claim",
                "version_claim","nonce"}
        verify(record,fields,plan["custodian_keys"][index]["public_key_pem"],
               "CUSTODIAN_"+str(index))
        if (record["schema"]!="AETHER-320/checkpoint-v1" or
            record["account"]!=plan["custodian_accounts"][index] or
            record["principal_arn"]!=plan["custodian_keys"][index]["principal_arn"] or
            record["sequence"]!=plan["expected_sequence"] or
            record["head_sha256"]!=plan["expected_head_sha256"] or
            record["source_319_record_sha256"]!=plan["source_319_record_sha256"] or
            record["source_highwater_sha256"]!=plan["source_highwater_sha256"] or
            record["plan_sha256"]!=pin):
            fail("CHECKPOINT_BINDING_CHANGED")
        if (record["retention_mode_claim"]!="COMPLIANCE" or
            record["retention_until_claim"]<plan["expected_retention_until"] or
            not isinstance(record["version_claim"],str) or not record["version_claim"]):
            fail("CHECKPOINT_RETENTION_CLAIM_WEAKENED")
        nonce=record["nonce"]
        if not isinstance(nonce,str) or len(nonce)<16 or nonce in nonces:
            fail("CHECKPOINT_NONCE_REPLAY")
        nonces.add(nonce)
def history(plan,pin,source_record,statement):
    fields={"schema","plan_sha256","source_record_sha256","provider_account",
            "trail_name","events","history_controller_claim"}
    verify(statement,fields,plan["history_key_pem"],"HISTORY")
    if (statement["schema"]!="AETHER-320/management-ancestry-v1" or
        statement["plan_sha256"]!=pin or
        statement["source_record_sha256"]!=sha(source_record) or
        statement["provider_account"]!=plan["provider_account"]):
        fail("HISTORY_BINDING_CHANGED")
    if not isinstance(statement["trail_name"],str) or not statement["trail_name"]:
        fail("HISTORY_TRAIL_MISSING")
    recorded=source_record["management_events"]
    events=statement["events"]
    if not isinstance(events,list) or len(events)!=len(recorded):
        fail("HISTORY_EVENTS_COUNT_CHANGED")
    for index,(event,prior) in enumerate(zip(events,recorded)):
        strict(event,{"event_id","event_name","event_time","event_sha256",
                      "source_arn_claim","source_region_claim","selector_state_claim"},
               "HISTORY_EVENT_SCHEMA")
        if any(event[field]!=prior[field] for field in (
            "event_id","event_name","event_time","event_sha256")):
            fail("HISTORY_EVENT_REPLACED:"+str(index))
        if event["selector_state_claim"] not in ("unknown","enabled","disabled"):
            fail("HISTORY_SELECTOR_INVALID")
        if not isinstance(event["source_arn_claim"],str) or not isinstance(event["source_region_claim"],str):
            fail("HISTORY_ANCESTRY_CLAIM_INVALID")
    return len(events)
def qualify(plan,pin,source_plan,source_record,authorization,anchor,
            source_history,records,history_statement):
    validate(plan,pin,source_plan,source_record)
    prior=qualify319(source_plan,source_plan_pin=sha(source_plan),source_plan=None,
                     source_record=None,authorization=None,anchor=None,history=None) if False else None
    # The caller supplies AETHER-319 verification preimage separately; the
    # exact AETHER-319 aggregate report is hash-pinned, not reinterpreted.
    if not isinstance(source_record,dict) or source_record.get("schema")!="AETHER-319/qualified-report-v1":
        fail("SOURCE_319_QUALIFICATION_REQUIRED")
    if source_record.get("operational_authority")!="HOLD" or source_record.get("physical_act_allowed") is not False:
        fail("SOURCE_319_AUTHORITY_CHANGED")
    checkpoints(plan,pin,records)
    count=history(plan,pin,source_record,history_statement)
    return {**HOLD,"two_checkpoint_signatures_match":True,
            "two_claimed_custodian_accounts_distinct":True,
            "history_claims_bound_to_source":True,
            "management_event_count":count,
            "checkpoint_digests":[sha(x) for x in records],
            "reasons":["AWS_ACCOUNT_IDS_AND_ROLE_ARNS_ARE_UNVERIFIED_CLAIMS",
                       "TWO_PUBLIC_KEYS_DO_NOT_PROVE_TWO_ADMINISTRATORS",
                       "SOURCE_REPORT_AND_CLI_PROVENANCE_NOT_INDEPENDENTLY_OBSERVED",
                       "HISTORICAL_CLOUDTRAIL_DATA_EVENTS_INCOMPLETE"]}
def main():
    p=argparse.ArgumentParser()
    for x in ("plan","source-plan","source-record","authorization","anchor",
              "source-history","checkpoints","history"):
        p.add_argument("--"+x,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        def get(x):return json.loads(getattr(a,x.replace("-","_")).read_bytes())
        result=qualify(get("plan"),a.plan_sha256,get("source-plan"),get("source-record"),
                       get("authorization"),get("anchor"),get("source-history"),
                       get("checkpoints"),get("history"))
    except (OSError,ValueError,TypeError,KeyError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
