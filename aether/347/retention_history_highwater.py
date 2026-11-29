#!/usr/bin/env python3
"""AETHER-347-RS: append-only retention observations and pinned highwater.

Cryptographic verification of caller-supplied claims only. No independent
custody, provider-origin proof, or trusted clock; authority always HOLD.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"346"))
from object_lock_custody import verify_saved as verify346,sha,rawsha,time,exact,fail
from rotated_key_custody import canon
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"retention_history_consistent":False,
 "signed_highwater_consistent":False,
 "external_custody_independently_verified":False,
 "provider_retention_history_authenticated":False,
 "trusted_pre_response_timestamp_verified":False,
 "independent_administrator_verified":False,
 "posthoc_fabrication_excluded":False}
def decode(value):
    try:return base64.b64decode(value,validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("BASE64_INVALID") from exc
def pub(pem):
    try:key=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError,AttributeError) as exc:raise ValueError("HIGHWATER_KEY_INVALID") from exc
    if not isinstance(key,Ed25519PublicKey):fail("HIGHWATER_KEY_NOT_ED25519")
    return key
def signed(record,pem):
    sig=decode(record["signature_b64"])
    if len(sig)!=64:fail("HIGHWATER_SIGNATURE_LENGTH_INVALID")
    try:pub(pem).verify(sig,canon({k:v for k,v in record.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError("HIGHWATER_SIGNATURE_INVALID") from exc
def verify(plan,pin,p346,p345,p344,readback,bundle,p343,c346,history,highwater,external_prior_pin):
    exact(plan,{"schema","source346_plan_sha256","source346_capture_sha256",
       "history_sha256","prior_highwater_sha256","signer_pem","signer_pem_sha256",
       "controller_claim","start_sequence","max_observation_gap_seconds"},
       "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-347/history-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for field,obj in (("source346_plan_sha256",p346),
       ("source346_capture_sha256",c346),("history_sha256",history)):
        if plan[field]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+field)
    if external_prior_pin!=plan["prior_highwater_sha256"] or not re.fullmatch("[0-9a-f]{64}",external_prior_pin):
        fail("EXTERNAL_PRIOR_HIGHWATER_CHANGED")
    if (not isinstance(plan["signer_pem"],str) or
        rawsha(plan["signer_pem"].encode())!=plan["signer_pem_sha256"]):
        fail("HIGHWATER_PUBLIC_KEY_PIN_CHANGED")
    pub(plan["signer_pem"])
    if (type(plan["start_sequence"]) is not int or plan["start_sequence"]<1 or
        type(plan["max_observation_gap_seconds"]) is not int or
        not 1<=plan["max_observation_gap_seconds"]<=86400):
        fail("HISTORY_SEQUENCE_OR_TIME_POLICY_INVALID")
    baseline=verify346(p346,sha(p346),p345,p344,readback,bundle,p343,c346)
    if not baseline["retention_claims_match_policy"]:fail("FROZEN_346_RETENTION_FAILED")
    if not isinstance(history,list) or not 2<=len(history)<=24:
        fail("HISTORY_LENGTH_INVALID")
    previous_hash=sha(c346);previous_time=None;previous_rows=None
    for i,entry in enumerate(history):
        exact(entry,{"schema","sequence","previous_sha256","observed_utc_claim",
          "capture346_sha256","records"},"HISTORY_ENTRY_SCHEMA_INVALID")
        if (entry["schema"]!="AETHER-347/retention-observation-v1" or
            type(entry["sequence"]) is not int or
            entry["sequence"]!=plan["start_sequence"]+i or
            entry["previous_sha256"]!=previous_hash or
            entry["capture346_sha256"]!=sha(c346)):
            fail("HISTORY_ANCESTRY_OR_ROLLBACK:"+str(i))
        observed=time(entry["observed_utc_claim"])
        if previous_time is not None:
            seconds=(observed-previous_time).total_seconds()
            if seconds<=0 or seconds>plan["max_observation_gap_seconds"]:
                fail("HISTORY_TIME_ORDER_CLAIM_INVALID")
        records=entry["records"]
        if not isinstance(records,list) or len(records)!=3:fail("THREE_HISTORY_RECORDS_REQUIRED")
        for j,(row,base) in enumerate(zip(records,c346["records"])):
            exact(row,{"role","version","mode","retain_until_utc_claim","legal_hold_status"},
                  "HISTORY_RECORD_SCHEMA_INVALID")
            if row["role"]!=base["role"] or row["version"]!=base["version"]:
                fail("HISTORY_VERSION_CHANGED:"+str(j))
            if row["mode"] not in ("COMPLIANCE","GOVERNANCE") or row["legal_hold_status"] not in ("ON","OFF"):
                fail("HISTORY_POLICY_INVALID")
            if p346["require_compliance_mode"] and row["mode"]!="COMPLIANCE":
                fail("HISTORY_COMPLIANCE_LOST")
            if p346["require_legal_hold_on"] and row["legal_hold_status"]!="ON":
                fail("HISTORY_LEGAL_HOLD_LOST")
            if time(row["retain_until_utc_claim"])<time(base["retain_until_utc_claim"]):
                fail("HISTORY_RETENTION_BELOW_FROZEN_BASELINE")
            if previous_rows is not None and time(row["retain_until_utc_claim"])<time(
                previous_rows[j]["retain_until_utc_claim"]):
                fail("HISTORY_RETENTION_REGRESSION")
        previous_time=observed;previous_rows=records;previous_hash=sha(entry)
    if previous_rows!=[{"role":x["role"],"version":x["version"],
       "mode":x["retention_mode"],"retain_until_utc_claim":x["retain_until_utc_claim"],
       "legal_hold_status":x["legal_hold_status"]} for x in c346["records"]]:
        fail("LATEST_RETENTION_SNAPSHOT_CHANGED")
    exact(highwater,{"schema","controller_claim","history_head_sha256",
      "source346_capture_sha256","prior_highwater_sha256","sequence",
      "observed_utc_claim","nonce_b64","signature_b64"},"HIGHWATER_SCHEMA_INVALID")
    if highwater["schema"]!="AETHER-347/signed-highwater-v1":fail("HIGHWATER_VERSION_INVALID")
    if len(decode(highwater["nonce_b64"]))!=32:fail("HIGHWATER_NONCE_INVALID")
    signed(highwater,plan["signer_pem"])
    if (highwater["controller_claim"]!=plan["controller_claim"] or
        highwater["history_head_sha256"]!=previous_hash or
        highwater["source346_capture_sha256"]!=sha(c346) or
        highwater["prior_highwater_sha256"]!=external_prior_pin or
        type(highwater["sequence"]) is not int or
        highwater["sequence"]!=history[-1]["sequence"]+1):
        fail("HIGHWATER_CHAIN_OR_REPLAY")
    if time(highwater["observed_utc_claim"])<previous_time:fail("HIGHWATER_TIME_BACKWARD")
    return {**HOLD,"retention_history_consistent":True,
       "signed_highwater_consistent":True,"history_head_sha256":previous_hash,
       "highwater_sha256":sha(highwater),"observations":len(history),
       "reasons":["HISTORY_ENTRIES_ARE_CALLER_SUPPLIED_NOT_INDEPENDENT_S3_READBACKS",
         "EXTERNAL_HIGHWATER_PIN_IS_NOT_INDEPENDENTLY_CUSTODIED",
         "SIGNED_OBSERVATION_TIME_IS_NOT_A_TRUSTED_TIMESTAMP",
         "ONE_CONTROLLER_CAN_REGENERATE_ENTIRE_HISTORY"]}
def main():
    p=argparse.ArgumentParser()
    for n in ("plan347","plan346","plan345","plan344","readback344","bundle312",
              "plan343","capture346","history347","highwater347"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def j(n):return json.loads(getattr(a,n).read_bytes())
        x=[j(n) for n in ("plan347","plan346","plan345","plan344","readback344",
             "bundle312","plan343","capture346","history347","highwater347")]
        out=verify(x[0],a.plan_sha256,*x[1:],a.external_prior_sha256)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
