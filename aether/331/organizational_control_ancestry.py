#!/usr/bin/env python3
"""AETHER-331-RS: read-only organizational control-path overlap checks.

Distinct AWS accounts, management IDs and Organization IDs are only claims
observed through the caller's credential context. They do NOT prove distinct
beneficial controllers or independent custody. Never promote beyond HOLD.
"""
import argparse,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"330"))
from versioned_receipt_custody import qualify as qualify330,verify_saved as verify330,sha,canon
SCHEMA="AETHER-331/organizations-control-path-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"administrators_independently_verified":False,
      "organizational_control_paths_independently_authenticated":False,
      "beneficial_controller_independence_verified":False,
      "retained_root_custody_independent":False,
      "external_utc_time_authenticated":False}
def reject(reason):raise ValueError(reason)
def strict(value,fields,reason):
    if not isinstance(value,dict) or set(value)!=set(fields):reject(reason)
def ident(value,pattern,reason):
    if not isinstance(value,str) or not re.fullmatch(pattern,value):reject(reason)
def owners(p330,c330):
    if not isinstance(p330.get("targets"),list) or not isinstance(c330.get("entries"),list) or len(p330["targets"])!=len(c330["entries"]):
        reject("SOURCE330_CAPTURE_SHAPE_CHANGED")
    result={}
    for target,entry in zip(p330["targets"],c330["entries"]):
        account=target["owner"]
        if account!=entry.get("account"):reject("SOURCE330_OWNER_CHANGED")
        if not isinstance(entry.get("principal_arn"),str) or not entry["principal_arn"]:
            reject("SOURCE330_PRINCIPAL_MISSING")
        result.setdefault(account,set()).add(entry["principal_arn"])
    if len(result)!=2:reject("EXACTLY_TWO_OWNER_ACCOUNTS_REQUIRED")
    return {account:sorted(principals) for account,principals in result.items()}
def validate(plan,pin,p330,c330):
    strict(plan,{"schema","source330_plan_sha256","source330_capture_sha256",
                 "targets","require_distinct_organizations"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-331/plan-v1" or sha(plan)!=pin:reject("PLAN_PIN_CHANGED")
    if plan["source330_plan_sha256"]!=sha(p330) or plan["source330_capture_sha256"]!=sha(c330):
        reject("SOURCE330_PIN_CHANGED")
    if plan["require_distinct_organizations"] is not True:reject("CROSS_ORG_REQUIRED")
    source_owners=owners(p330,c330)
    targets=plan["targets"]
    if not isinstance(targets,list) or len(targets)!=2:reject("TWO_CONTROLLERS_REQUIRED")
    profiles=set(); orgs=set(); management=set();accounts=set()
    for t in targets:
        strict(t,{"profile","account","expected_session_arn",
                  "organization_id","management_account_id","receipt_capture_sha256"},
               "TARGET_SCHEMA_INVALID")
        ident(t["profile"],r"[A-Za-z0-9_-]{1,64}","PROFILE_INVALID")
        ident(t["account"],r"\d{12}","ACCOUNT_INVALID")
        ident(t["organization_id"],r"o-[a-z0-9]{10,32}","ORG_ID_INVALID")
        ident(t["management_account_id"],r"\d{12}","MANAGEMENT_ACCOUNT_INVALID")
        ident(t["expected_session_arn"],r"arn:aws(?:-us-gov|-cn)?:sts::\d{12}:assumed-role/[^ ]+","SESSION_ARN_INVALID")
        if t["account"] not in source_owners or t["expected_session_arn"] not in source_owners[t["account"]]:
            reject("SOURCE330_SESSION_CHANGED")
        if t["expected_session_arn"].split("::")[1][:12]!=t["account"]:
            reject("SESSION_ACCOUNT_CHANGED")
        if t["receipt_capture_sha256"]!=sha(c330):reject("CAPTURE_HIGHWATER_BINDING_CHANGED")
        if t["account"]==t["management_account_id"]:reject("TARGET_IS_OWN_ORG_MANAGER")
        if t["profile"] in profiles or t["account"] in accounts:reject("DUPLICATE_PROFILE_OR_ACCOUNT")
        profiles.add(t["profile"]);accounts.add(t["account"])
        orgs.add(t["organization_id"]);management.add(t["management_account_id"])
    if len(orgs)!=2 or len(management)!=2:
        reject("SHARED_ORGANIZATION_OR_MANAGER")
    if set(source_owners)!=accounts:reject("SOURCE_OWNER_COVERAGE_MISMATCH")
def acquire_one(t,sts,organizations):
    response=sts.get_caller_identity()
    if response.get("Account")!=t["account"] or response.get("Arn")!=t["expected_session_arn"]:
        reject("STS_IDENTITY_CHANGED")
    org=organizations.describe_organization().get("Organization",{})
    if org.get("Id")!=t["organization_id"]:
        reject("ORGANIZATION_CHANGED")
    manager=org.get("ManagementAccountId",org.get("MasterAccountId"))
    if manager!=t["management_account_id"]:
        reject("MANAGEMENT_ACCOUNT_CHANGED")
    account=organizations.describe_account(AccountId=t["account"]).get("Account",{})
    if account.get("Id")!=t["account"] or account.get("Status") not in ("ACTIVE",):
        reject("ACCOUNT_NOT_ACTIVE_OR_CHANGED")
    return {"caller_account":response["Account"],"caller_arn":response["Arn"],
            "organization_id":org["Id"],"management_account_id":manager,
            "member_account_id":account["Id"],"member_status":"ACTIVE",
            "organization_request_id":org.get("ResponseMetadata",{}).get("RequestId",""),
            "account_request_id":account.get("ResponseMetadata",{}).get("RequestId","")}
def capture(plan,pin,p330,c330,clients):
    validate(plan,pin,p330,c330)
    if not isinstance(clients,list) or len(clients)!=2:reject("CLIENT_COUNT_INVALID")
    return {"schema":SCHEMA,"plan_sha256":pin,
            "observations":[acquire_one(t,*client) for t,client in zip(plan["targets"],clients)]}
def verify_saved(plan,pin,p330,c330,record):
    validate(plan,pin,p330,c330)
    strict(record,{"schema","plan_sha256","observations"},"CAPTURE_SCHEMA_INVALID")
    if record["schema"]!=SCHEMA or record["plan_sha256"]!=pin:
        reject("CAPTURE_SOURCE_CHANGED")
    rows=record["observations"]
    if not isinstance(rows,list) or len(rows)!=2:reject("CAPTURE_CONTROLLER_COUNT_CHANGED")
    for t,row in zip(plan["targets"],rows):
        strict(row,{"caller_account","caller_arn","organization_id","management_account_id",
                    "member_account_id","member_status","organization_request_id",
                    "account_request_id"},"CAPTURE_ROW_SCHEMA_INVALID")
        for field,expected in (
            ("caller_account",t["account"]),
            ("caller_arn",t["expected_session_arn"]),
            ("organization_id",t["organization_id"]),
            ("management_account_id",t["management_account_id"]),
            ("member_account_id",t["account"]),("member_status","ACTIVE")):
            if row[field]!=expected:reject("SAVED_CONTROLLER_CHANGED:"+field)
    return {"organization_claims_nonoverlapping":True,
            "owner_accounts_checked":2,"capture_sha256":sha(record)}
def qualify(plan,pin,p330,c330,record,p329,root328,prior,receipts,baseline_pin,
            root328pin,p327,p325,p326,bundles,capture326,witness327,pub327,
            statements328,pubkeys328):
    source=qualify330(p330,sha(p330),p329,root328,prior,receipts,baseline_pin,c330,
                     root328pin,p327,p325,p326,bundles,capture326,witness327,
                     pub327,statements328,pubkeys328)
    if source["frozen_329_requalified"] is not True:reject("SOURCE330_NOT_QUALIFIED")
    check=verify_saved(plan,pin,p330,c330,record)
    return {**HOLD,**check,"frozen_330_chain_requalified":True,
        "reasons":["TWO_ORGANIZATIONS_MAY_SHARE_THE_SAME_BENEFICIAL_CONTROLLER",
                   "SAVED_ORGANIZATIONS_API_OUTPUT_NOT_INDEPENDENT_ATTESTATION",
                   "CREDENTIAL_AND_SESSION_OWNERSHIP_NOT_INDEPENDENTLY_WITNESSED",
                   "NO_EXTERNAL_ELAPSED_TIME_OR_HISTORICAL_ACCOUNT_CONTROL"]}
def main():
    ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest="mode",required=True)
    base=("plan","source330-plan","capture330")
    ancestry=("source329-plan","root328","prior","receipts",
              "plan327","plan325","plan326","bundles","capture326",
              "witness327","pub327","statements328","pubkeys328")
    for mode in ("capture","qualify"):
        p=sub.add_parser(mode)
        for field in base+(ancestry if mode=="qualify" else ()):
            p.add_argument("--"+field,type=Path,required=True)
        p.add_argument("--plan-sha256",required=True)
        if mode=="capture":
            p.add_argument("--execute",action="store_true")
            p.add_argument("--out",type=Path,required=True)
        else:
            p.add_argument("--record",type=Path,required=True)
            for name in ("external-baseline-sha256","root328-sha256"):
                p.add_argument("--"+name,required=True)
    a=ap.parse_args()
    try:
        def load(k):return json.loads(getattr(a,k.replace("-","_")).read_bytes())
        plan=load("plan");p330=load("source330-plan");c330=load("capture330")
        if a.mode=="capture":
            if not a.execute:reject("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            clients=[]
            for t in plan["targets"]:
                session=boto3.Session(profile_name=t["profile"])
                clients.append((session.client("sts"),session.client("organizations")))
            evidence=capture(plan,a.plan_sha256,p330,c330,clients)
            with a.out.open("x",encoding="utf-8") as out:out.write(canon(evidence).decode())
            result={**HOLD,"capture_sha256":sha(evidence),"capture_only":True}
        else:
            pubs=[Path(x).read_text() for x in load("pubkeys328")]
            result=qualify(plan,a.plan_sha256,p330,c330,load("record"),
                           load("source329-plan"),load("root328"),load("prior"),load("receipts"),
                           a.external_baseline_sha256,a.root328_sha256,load("plan327"),
                           load("plan325"),load("plan326"),load("bundles"),load("capture326"),
                           load("witness327"),a.pub327.read_text(),load("statements328"),pubs)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:140]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
