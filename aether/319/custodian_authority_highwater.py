#!/usr/bin/env python3
"""AETHER-319-RS: signed custody authority, external highwater and event ancestry.

Offline, strictly fail-closed. Signatures prove possession of supplied keys only.
Externally administered custody, native AWS event origin, remote immutability
and elapsed-time proof remain unverified. HOLD never changes.
"""
import argparse,base64,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"292"),str(ROOT/"318")]
from attestation_audit import verify as ed_verify
from provider_retention_authorization import qualify as qualify318,canonical,sha_obj,stamp
SCHEMA="AETHER-319/custody-authority-boundary-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "independent_custodian_authorization_verified":False,
      "external_highwater_independently_authenticated":False,
      "historical_cloudtrail_configuration_authenticated":False,
      "remote_immutability_verified":False,
      "authenticated_elapsed_time_verified":False}
def fail(reason):raise ValueError(reason)
def strict(obj,fields,reason):
    if not isinstance(obj,dict) or set(obj)!=set(fields):fail(reason)
def sha(x):return sha_obj(x)
def hex64(value):return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{64}",value) is not None
def verify_statement(obj,pem,fields,name):
    strict(obj,set(fields)|{"signature_b64"},name+"_SCHEMA_INVALID")
    if not ed_verify(pem,{k:v for k,v in obj.items() if k!="signature_b64"},obj["signature_b64"]):
        fail(name+"_SIGNATURE_INVALID")
def validate(plan,plan_pin,source_plan,source_record):
    strict(plan,{"schema","source_318_plan_sha256","source_318_record_sha256",
                 "source_317_highwater_sha256","custodian_account",
                 "custodian_authorizer_key_pem","custodian_authorizer_key_sha256",
                 "external_anchor_key_pem","external_anchor_key_sha256",
                 "history_key_pem","history_key_sha256",
                 "source_roots","expected_anchor_sequence","expected_anchor_version",
                 "expected_retention_until"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-319/plan-v1" or not hex64(plan_pin) or sha(plan)!=plan_pin:
        fail("PLAN_PIN_INVALID")
    if (plan["source_318_plan_sha256"]!=sha(source_plan) or
        plan["source_318_record_sha256"]!=sha(source_record) or
        plan["source_317_highwater_sha256"]!=source_plan["source_317_highwater_sha256"]):
        fail("SOURCE_DIGEST_CHANGED")
    if plan["custodian_account"]!=source_plan["custodian_account_claim"]:
        fail("CUSTODIAN_ACCOUNT_CHANGED")
    roots=plan["source_roots"]
    strict(roots,{"operator","provider","custodian","anchor","history"},"SOURCE_ROOTS_INVALID")
    if len(set(roots.values()))!=5 or not all(isinstance(v,str) and v for v in roots.values()):
        fail("DECLARED_SHARED_ANCESTRY")
    keys=[]
    for role in ("custodian_authorizer","external_anchor","history"):
        pem=plan[role+"_key_pem"]
        if not isinstance(pem,str) or not pem:
            fail("KEY_INVALID:"+role)
        if not hex64(plan[role+"_key_sha256"]) or sha_bytes(pem.encode())!=plan[role+"_key_sha256"]:
            fail("KEY_PIN_INVALID:"+role)
        keys.append(pem)
    if len(set(keys))!=3:fail("REUSED_SIGNING_KEY")
    if type(plan["expected_anchor_sequence"]) is not int or plan["expected_anchor_sequence"]<1:
        fail("ANCHOR_SEQUENCE_INVALID")
    if not isinstance(plan["expected_anchor_version"],str) or not plan["expected_anchor_version"]:
        fail("ANCHOR_VERSION_INVALID")
    stamp(plan["expected_retention_until"])
def sha_bytes(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()
def check_authorization(plan,plan_pin,source_plan,authority):
    fields={"schema","account","controller_claim","source_head_sha256",
            "plan_sha256","authorized_bucket_owner","authorized_versions",
            "authorization_nonce"}
    verify_statement(authority,plan["custodian_authorizer_key_pem"],fields,"AUTHORIZATION")
    if (authority["schema"]!="AETHER-319/custodian-authorization-v1" or
        authority["account"]!=plan["custodian_account"] or
        authority["source_head_sha256"]!=plan["source_317_highwater_sha256"] or
        authority["plan_sha256"]!=plan_pin or
        authority["authorized_bucket_owner"]!=source_plan["expected_bucket_owner"]):
        fail("AUTHORIZATION_BINDING_CHANGED")
    actual=[(o["bucket"],o["key"],o["version"]) for o in source_plan["objects"]]
    allowed=authority["authorized_versions"]
    if not isinstance(allowed,list) or allowed!=[list(o) for o in actual]:
        fail("AUTHORIZED_VERSIONS_CHANGED")
    if not isinstance(authority["authorization_nonce"],str) or len(authority["authorization_nonce"])<16:
        fail("AUTHORIZATION_NONCE_INVALID")
    if not isinstance(authority["controller_claim"],str) or not authority["controller_claim"]:
        fail("AUTHORIZATION_CONTROLLER_MISSING")
def check_anchor(plan,plan_pin,source_record,anchor):
    fields={"schema","sequence","version","source_head_sha256","source_record_sha256",
            "plan_sha256","retention_mode_claim","retain_until_claim",
            "signer_controller_claim","nonce"}
    verify_statement(anchor,plan["external_anchor_key_pem"],fields,"ANCHOR")
    if (anchor["schema"]!="AETHER-319/remote-anchor-v1" or
        anchor["sequence"]!=plan["expected_anchor_sequence"] or
        anchor["version"]!=plan["expected_anchor_version"] or
        anchor["source_head_sha256"]!=plan["source_317_highwater_sha256"] or
        anchor["source_record_sha256"]!=sha(source_record) or
        anchor["plan_sha256"]!=plan_pin):
        fail("ANCHOR_HIGHWATER_OR_SOURCE_CHANGED")
    if (anchor["retention_mode_claim"]!="COMPLIANCE" or
        stamp(anchor["retain_until_claim"])<stamp(plan["expected_retention_until"])):
        fail("ANCHOR_RETENTION_WEAKENED")
    if not isinstance(anchor["signer_controller_claim"],str) or not anchor["signer_controller_claim"]:
        fail("ANCHOR_CONTROLLER_MISSING")
    if not isinstance(anchor["nonce"],str) or len(anchor["nonce"])<16:
        fail("ANCHOR_NONCE_INVALID")
def check_history(plan,plan_pin,source_plan,source_record,history):
    fields={"schema","plan_sha256","source_record_sha256","trail_name",
            "window_start","window_end","events","source_controller_claim"}
    verify_statement(history,plan["history_key_pem"],fields,"HISTORY")
    if (history["schema"]!="AETHER-319/management-event-correlation-v1" or
        history["plan_sha256"]!=plan_pin or
        history["source_record_sha256"]!=sha(source_record) or
        history["trail_name"]!=source_plan["trail_name"] or
        history["window_start"]!=source_plan["history_start"] or
        history["window_end"]!=source_plan["history_end"]):
        fail("HISTORY_SOURCE_CHANGED")
    actual=source_record["management_events"]
    provided=history["events"]
    if not isinstance(provided,list) or len(provided)!=len(actual):
        fail("HISTORY_EVENT_SET_CHANGED")
    for idx,(statement,event) in enumerate(zip(provided,actual)):
        strict(statement,{"event_id","event_name","event_time","event_sha256",
                         "selector_state_claim"},"HISTORY_EVENT_SCHEMA")
        if any(statement[k]!=event[k] for k in ("event_id","event_name","event_time","event_sha256")):
            fail("HISTORY_EVENT_BINDING_CHANGED:"+str(idx))
        if statement["selector_state_claim"] not in ("unknown","enabled","disabled"):
            fail("HISTORY_SELECTOR_CLAIM_INVALID")
    if not isinstance(history["source_controller_claim"],str) or not history["source_controller_claim"]:
        fail("HISTORY_CONTROLLER_MISSING")
    return {"recorded_management_events":len(provided),
            "selector_state_transitions_claimed":sum(e["selector_state_claim"]!="unknown" for e in provided),
            "continuous_historical_coverage_verified":False}
def qualify(plan,plan_pin,source_plan,source_record,authorization,anchor,history):
    validate(plan,plan_pin,source_plan,source_record)
    previous=qualify318(source_plan,source_record,plan["source_317_highwater_sha256"])
    check_authorization(plan,plan_pin,source_plan,authorization)
    check_anchor(plan,plan_pin,source_record,anchor)
    past=check_history(plan,plan_pin,source_plan,source_record,history)
    return {**HOLD,"native_retention_claims_consistent":previous["native_retention_claims_consistent"],
            "authorization_signature_matched":True,"anchor_signature_matched":True,
            "history_signature_matched":True,**past,
            "highwater_receipt_sha256":sha(anchor),
            "reasons":["SIGNED_KEYS_NOT_EXTERNALLY_AUTHORIZED_BY_PROVIDER",
                       "EXTERNAL_HIGHWATER_LOCATION_NOT_INDEPENDENTLY_OBSERVED",
                       "HISTORICAL_EVENTS_ARE_SAVED_LOOKUP_CLAIMS_NOT_COMPLETE_AWS_LOGS",
                       "REMOTE_RETENTION_CANNOT_BE_PROVEN_WITH_SIGNED_ASSERTION"]}
def main():
    p=argparse.ArgumentParser()
    for field in ("plan","source-plan","source-record","authorization","anchor","history"):
        p.add_argument("--"+field,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        data={field:json.loads(getattr(a,field.replace("-","_")).read_bytes()) for field
              in ("plan","source-plan","source-record","authorization","anchor","history")}
        result=qualify(data["plan"],a.plan_sha256,
                       data["source-plan"],data["source-record"],
                       data["authorization"],data["anchor"],data["history"])
    except (OSError,ValueError,TypeError,KeyError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:130]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
