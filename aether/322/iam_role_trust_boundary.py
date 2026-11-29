#!/usr/bin/env python3
"""AETHER-322-RS — read-only IAM trust-policy and assumed-role qualification.

Only explicit capture calls AWS. A policy match is not proof that an external
administrator owns the role. Reject broad/wildcard trusts. HOLD always.
"""
import argparse,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"321"))
from cross_account_checkpoint_readback import qualify as qualify321,canonical,sha,strict,same_principal
SCHEMA="AETHER-322/iam-trust-evidence-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_administration_verified":False,
      "provider_issued_role_authorization_verified":False,
      "historical_cloudtrail_coverage_verified":False,
      "authenticated_elapsed_time_verified":False}
def fail(s):raise ValueError(s)
def hex64(s):return isinstance(s,str) and re.fullmatch("[a-f0-9]{64}",s) is not None
def role_name(arn,account):
    prefix="arn:aws:iam::"+account+":role/"
    if not isinstance(arn,str) or not arn.startswith(prefix):fail("ROLE_ARN_REQUIRED")
    value=arn[len(prefix):]
    if not re.fullmatch(r"[A-Za-z0-9_+=,.@/-]{1,512}",value):fail("ROLE_NAME_INVALID")
    return value.rsplit("/",1)[-1]
def trust_policy(document,expected_principal,external_id):
    """Narrow allow-only policy matching one exact IAM principal + external ID.

    Conditions in other statements, explicit deny, wildcard and unknown
    operators fail closed rather than being treated as effective permissions.
    """
    if not isinstance(document,dict) or set(document)-{"Version","Statement","Id"}:
        fail("TRUST_POLICY_SCHEMA")
    stmts=document.get("Statement")
    if isinstance(stmts,dict):stmts=[stmts]
    if not isinstance(stmts,list) or len(stmts)!=1:fail("TRUST_STATEMENTS_NOT_EXACT")
    s=stmts[0]
    if not isinstance(s,dict) or set(s)-{"Sid","Effect","Principal","Action","Condition"}:
        fail("TRUST_STATEMENT_SCHEMA")
    actions=s.get("Action")
    if actions not in ("sts:AssumeRole",["sts:AssumeRole"]):fail("ACTION_NOT_EXACT")
    if s.get("Effect")!="Allow" or s.get("Principal")!={"AWS":expected_principal}:
        fail("TRUST_PRINCIPAL_TOO_BROAD")
    if not isinstance(external_id,str) or not 16<=len(external_id)<=256:
        fail("EXTERNAL_ID_INVALID")
    if s.get("Condition")!={"StringEquals":{"sts:ExternalId":external_id}}:
        fail("TRUST_EXTERNAL_ID_NOT_PINNED")
    return sha(document)
def plan_check(plan,pin,p321,record321):
    strict(plan,{"schema","source321_plan_sha256","source321_record_sha256",
                 "custodian_roles","trusted_principals","external_ids",
                 "distinct_controller_claims"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-322/plan-v1" or pin!=sha(plan):fail("PLAN_PIN_MISMATCH")
    if plan["source321_plan_sha256"]!=sha(p321) or plan["source321_record_sha256"]!=sha(record321):
        fail("SOURCE_321_CHANGED")
    if plan["distinct_controller_claims"] is not True:fail("CONTROLLER_BOUNDARY_MISSING")
    if any(not isinstance(plan[k],list) or len(plan[k])!=2 for k in
           ("custodian_roles","trusted_principals","external_ids")):fail("TWO_ROLES_REQUIRED")
    for i,target in enumerate(p321["capture_targets"]):
        if plan["custodian_roles"][i]!=target["expected_principal_arn"]:fail("CUSTODIAN_ROLE_CHANGED")
        role_name(plan["custodian_roles"][i],target["expected_account"])
        principal=plan["trusted_principals"][i]
        if not isinstance(principal,str) or not re.fullmatch(
            r"arn:aws:iam::\d{12}:(?:role|user)/[A-Za-z0-9_+=,.@/-]+",principal):
            fail("TRUSTED_PRINCIPAL_INVALID")
        if principal.split("::",1)[1][:12]==target["expected_account"]:
            fail("SELF_ACCOUNT_TRUST_NOT_CROSS_ACCOUNT")
        ext=plan["external_ids"][i]
        if not isinstance(ext,str) or len(ext)<16:fail("EXTERNAL_ID_INVALID")
    if len(set(plan["custodian_roles"]))!=2 or len(set(plan["trusted_principals"]))!=2 or len(set(plan["external_ids"]))!=2:
        fail("REUSED_ROLE_PRINCIPAL_OR_EXTERNAL_ID")
def read_role(plan,p321,iam_clients,sts_clients):
    if len(iam_clients)!=2 or len(sts_clients)!=2:fail("CLIENT_COUNT_INVALID")
    observations=[]
    for i,target in enumerate(p321["capture_targets"]):
        account=target["expected_account"]
        caller=sts_clients[i].get_caller_identity()
        if caller.get("Account")!=account:fail("STS_ACCOUNT_CHANGED")
        if not same_principal(plan["custodian_roles"][i],caller.get("Arn"),account):
            fail("STS_ASSUMED_ROLE_IDENTITY_CHANGED")
        role=iam_clients[i].get_role(RoleName=role_name(plan["custodian_roles"][i],account)).get("Role",{})
        if role.get("Arn")!=plan["custodian_roles"][i]:
            fail("IAM_ROLE_ARN_CHANGED")
        role_id=role.get("RoleId")
        if not isinstance(role_id,str) or not re.fullmatch(r"AROA[A-Z0-9]{10,40}",role_id):
            fail("IAM_ROLE_ID_INVALID")
        policy=role.get("AssumeRolePolicyDocument")
        if isinstance(policy,str):
            try:policy=json.loads(policy)
            except ValueError as exc:raise ValueError("IAM_POLICY_JSON_INVALID") from exc
        digest=trust_policy(policy,plan["trusted_principals"][i],plan["external_ids"][i])
        observations.append({"account":account,"role_arn":role["Arn"],
            "role_id":role_id,"caller_arn":caller.get("Arn"),"trust_policy":policy,
            "trust_sha256":digest,"sts_user_id_claim":caller.get("UserId"),
            "role_read_request_id":role.get("ResponseMetadata",{}).get("RequestId","")})
    if observations[0]["role_id"]==observations[1]["role_id"]:
        fail("ROLE_ID_REUSED")
    return observations
def capture(plan,pin,p321,record321,iam_clients,sts_clients):
    plan_check(plan,pin,p321,record321)
    return {"schema":SCHEMA,"plan_sha256":pin,
            "roles":read_role(plan,p321,iam_clients,sts_clients)}
def verify_saved(plan,pin,p321,record321,observed):
    plan_check(plan,pin,p321,record321)
    strict(observed,{"schema","plan_sha256","roles"},"CAPTURE_SCHEMA_INVALID")
    if observed["schema"]!=SCHEMA or observed["plan_sha256"]!=pin:
        fail("CAPTURE_PLAN_CHANGED")
    rows=observed["roles"]
    if not isinstance(rows,list) or len(rows)!=2:fail("TWO_ROLE_READBACKS_REQUIRED")
    ids=[]
    for i,row in enumerate(rows):
        strict(row,{"account","role_arn","role_id","caller_arn","trust_policy",
                    "trust_sha256","sts_user_id_claim","role_read_request_id"},
               "ROLE_READBACK_SCHEMA_INVALID")
        target=p321["capture_targets"][i]
        if row["account"]!=target["expected_account"] or row["role_arn"]!=plan["custodian_roles"][i]:
            fail("ROLE_IDENTITY_CHANGED")
        if not same_principal(plan["custodian_roles"][i],row["caller_arn"],target["expected_account"]):
            fail("STS_ROLE_SESSION_INVALID")
        if not isinstance(row["role_id"],str) or not re.fullmatch(r"AROA[A-Z0-9]{10,40}",row["role_id"]):
            fail("ROLE_ID_INVALID")
        if trust_policy(row["trust_policy"],plan["trusted_principals"][i],plan["external_ids"][i])!=row["trust_sha256"]:
            fail("POLICY_BYTES_CHANGED")
        ids.append(row["role_id"])
    if len(set(ids))!=2:fail("ROLE_IDS_OVERLAP")
    return {"trust_policies_match":True,"two_role_ids_distinct":True,
            "role_record_sha256":sha(observed)}
def qualify(plan,pin,p321,record321,observed,source320,source319,
            source318,record318,authority319,anchor319,history319,checks320,history320):
    prior=qualify321(p321,sha(p321),source320,source319,source318,record318,
                     authority319,anchor319,history319,checks320,history320,record321)
    evidence=verify_saved(plan,pin,p321,record321,observed)
    return {**HOLD,**evidence,"earlier_checkpoint_parity":prior["two_versioned_objects_match"],
            "reasons":["GETROLE_AND_STS_SAVED_READBACK_NOT_ACCOUNT_OWNERSHIP_PROOF",
                       "ASSUMEROLE_TRUST_POLICY_NOT_PROOF_OF_ACTUAL_ASSUME_ROLE_EVENT",
                       "CROSS_ACCOUNT_TRUST_CAN_BE_ADMINISTERED_BY_ONE_CONTROLLER",
                       "NO_INDEPENDENT_TIME_OR_HISTORICAL_EVENT_COVERAGE"]}
def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="mode",required=True)
    shared=("plan","source321-plan","record321")
    prior=("source320-plan","source319-plan","source318-plan","record318",
           "authority319","anchor319","history319","checks320","history320")
    for name in ("capture","qualify"):
        p=sub.add_parser(name)
        for item in shared+(prior if name=="qualify" else ()):
            p.add_argument("--"+item,type=Path,required=True)
        p.add_argument("--plan-sha256",required=True)
        if name=="capture":
            p.add_argument("--execute",action="store_true")
            p.add_argument("--out",type=Path,required=True)
        else:p.add_argument("--record",type=Path,required=True)
    args=parser.parse_args()
    try:
        def load(name):return json.loads(getattr(args,name.replace("-","_")).read_bytes())
        plan=load("plan");p321=load("source321-plan");r321=load("record321")
        if args.mode=="capture":
            if not args.execute:fail("EXPLICIT_EXECUTE_REQUIRED")
            import boto3
            roles=[];sts=[]
            for target in p321["capture_targets"]:
                ses=boto3.Session(profile_name=target["aws_profile"],region_name=target["region"])
                roles.append(ses.client("iam"));sts.append(ses.client("sts"))
            result=capture(plan,args.plan_sha256,p321,r321,roles,sts)
            with args.out.open("x",encoding="utf8") as out:out.write(canonical(result).decode())
            result={**HOLD,"capture_sha256":sha(result),"read_only_capture":True}
        else:result=qualify(plan,args.plan_sha256,p321,r321,load("record"),
                *[load(k) for k in prior])
    except (OSError,TypeError,ValueError,KeyError,ImportError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
