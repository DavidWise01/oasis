#!/usr/bin/env python3
"""AETHER-348-RS — second-epoch Object Lock readback, CloudTrail transition
claims, and a separate signed timestamp witness. Offline, fail closed, HOLD.

AWS ListPublicKeys material, data-event coverage, issuance time and independent
private-key custody are NOT established by caller-controlled saved records.
"""
import argparse,base64,datetime,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"347"),str(ROOT/"346"),str(ROOT/"312")]
from retention_history_highwater import verify as verify347,sha,rawsha,time
from object_lock_custody import read_one,verify_saved as verify346
from cloudtrail_key_provenance import qualify as qualify312,unpack_gzip
from rotated_key_custody import canon
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"second_epoch_retention_consistent":False,
 "native_signed_transition_events_match":False,
 "signed_timestamp_claim_matched":False,
 "independent_timestamp_verified":False,
 "independent_retention_history_verified":False,
 "aws_key_origin_independently_verified":False,
 "data_event_coverage_complete":False,
 "separate_beneficial_custody_verified":False,
 "physical_chronology_authenticated":False}
def fail(msg):raise ValueError(msg)
def exact(x,fields,label):
    if not isinstance(x,dict) or set(x)!=set(fields):fail(label)
def decode(x):
    try:return base64.b64decode(x,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
def public(pem):
    try:k=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError,AttributeError) as e:raise ValueError("WITNESS_KEY_INVALID") from e
    if not isinstance(k,Ed25519PublicKey):fail("WITNESS_NOT_ED25519")
    return k
def pin_check(plan,pin,p347,c346,history,highwater,bundle):
    exact(plan,{"schema","source347_plan_sha256","source346_capture_sha256",
       "history347_sha256","highwater347_sha256","native_bundle_sha256",
       "account","profile","witness_pem","witness_pem_sha256",
       "witness_controller_claim","expected_transition_request_ids",
       "minimum_epoch_gap_seconds","maximum_epoch_gap_seconds",
       "prior_timestamp_sha256"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-348/second-epoch-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    for key,obj in (("source347_plan_sha256",p347),("source346_capture_sha256",c346),
       ("history347_sha256",history),("highwater347_sha256",highwater),
       ("native_bundle_sha256",bundle)):
        if plan[key]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+key)
    if plan["account"]!=c346["account"] or not re.fullmatch(r"[0-9]{12}",plan["account"]):
        fail("SOURCE_ACCOUNT_CHANGED")
    if not isinstance(plan["profile"],str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}",plan["profile"]):
        fail("PROFILE_INVALID")
    if not isinstance(plan["witness_pem"],str) or rawsha(plan["witness_pem"].encode())!=plan["witness_pem_sha256"]:
        fail("WITNESS_PUBLIC_KEY_PIN_CHANGED")
    public(plan["witness_pem"])
    if plan["witness_pem_sha256"]==p347["signer_pem_sha256"]:
        fail("WITNESS_REUSES_347_SIGNER")
    if plan["witness_controller_claim"]==p347["controller_claim"]:
        fail("WITNESS_CONTROLLER_REUSED")
    ids=plan["expected_transition_request_ids"]
    if not isinstance(ids,list) or len(ids)!=3 or not all(
        isinstance(v,str) and 4<=len(v)<=256 for v in ids) or len(set(ids))!=3:
        fail("TRANSITION_SELECTORS_INVALID")
    x=plan["minimum_epoch_gap_seconds"];y=plan["maximum_epoch_gap_seconds"]
    if type(x) is not int or type(y) is not int or not 1<=x<=y<=86400*30:
        fail("EPOCH_GAP_POLICY_INVALID")
    if not isinstance(plan["prior_timestamp_sha256"],str) or not re.fullmatch("[0-9a-f]{64}",plan["prior_timestamp_sha256"]):
        fail("PRIOR_TIMESTAMP_INVALID")
def capture(plan,pin,p347,c346,history,highwater,bundle,p343,sts,s3):
    pin_check(plan,pin,p347,c346,history,highwater,bundle)
    if sts.get_caller_identity().get("Account")!=plan["account"]:
        fail("STS_ACCOUNT_CHANGED")
    return {"schema":"AETHER-348/second-readback-v1",
       "plan_sha256":pin,"sts_account":plan["account"],
       "records":[read_one(obj,s3,plan["account"]) for obj in p343["objects"]]}
def verify_second(plan,pin,p343,c346,second):
    exact(second,{"schema","plan_sha256","sts_account","records"},"SECOND_SCHEMA_INVALID")
    if (second["schema"]!="AETHER-348/second-readback-v1" or
        second["plan_sha256"]!=pin or second["sts_account"]!=plan["account"]):
        fail("SECOND_CAPTURE_PIN_CHANGED")
    rows=second["records"]
    if not isinstance(rows,list) or len(rows)!=3 or len(c346["records"])!=3:
        fail("EXACT_THREE_VERSIONS_REQUIRED")
    increased=0
    for i,(row,old,target) in enumerate(zip(rows,c346["records"],p343["objects"])):
        exact(row,{"role","version","retention_mode","retain_until_utc_claim",
                  "legal_hold_status","retention_request_id","hold_request_id"},
              "SECOND_RECORD_SCHEMA_INVALID")
        if (row["role"],row["version"])!=(target["role"],target["version"]) or (
            old["role"],old["version"])!=(target["role"],target["version"]):
            fail("SECOND_VERSION_CHANGED:"+str(i))
        if row["retention_mode"]!="COMPLIANCE" or row["legal_hold_status"]!="ON":
            fail("SECOND_LOCK_POLICY_LOST:"+str(i))
        before=time(old["retain_until_utc_claim"])
        after=time(row["retain_until_utc_claim"])
        if after<before:fail("SECOND_RETENTION_ROLLBACK:"+str(i))
        increased+=after>before
        if not isinstance(row["retention_request_id"],str) or not row["retention_request_id"]:
            fail("SECOND_RETENTION_REQUEST_ID_MISSING")
        if not isinstance(row["hold_request_id"],str) or not row["hold_request_id"]:
            fail("SECOND_HOLD_REQUEST_ID_MISSING")
    if increased!=3:fail("ALL_THREE_RETENTION_EXTENSIONS_REQUIRED")
def transition_events(plan,p343,c346,second,bundle):
    native=qualify312(bundle)
    if native["cloudtrail_signature_matches_selected_key"] is not True:
        fail("NATIVE_CLOUDTRAIL_RSA_FAILED")
    raw=unpack_gzip(decode(bundle["log_gzip_b64"]))
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise ValueError("SIGNED_LOG_JSON_INVALID") from e
    records=obj.get("Records")
    if not isinstance(records,list) or len(records)>10000:fail("SIGNED_LOG_RECORD_LIMIT")
    selected=[];used=set()
    for i,(target,request) in enumerate(zip(p343["objects"],plan["expected_transition_request_ids"])):
        matches=[r for r in records if isinstance(r,dict) and
          r.get("eventSource")=="s3.amazonaws.com" and r.get("eventName")=="PutObjectRetention" and
          r.get("recipientAccountId")==plan["account"] and
          r.get("requestID")==request and
          isinstance(r.get("requestParameters"),dict) and
          (r["requestParameters"].get("bucketName"),
           r["requestParameters"].get("key"),
           r["requestParameters"].get("versionId"))==(
            target["bucket"],target["key"],target["version"])]
        if len(matches)!=1:fail("SIGNED_RETENTION_EVENT_MISSING_OR_AMBIGUOUS:"+str(i))
        event=matches[0]
        if not isinstance(event.get("eventID"),str) or event["eventID"] in used:
            fail("SIGNED_EVENT_ID_REUSED")
        used.add(event["eventID"]);selected.append(event)
    return native,selected
def timestamp_receipt(plan,pin,highwater,second,events,receipt):
    exact(receipt,{"schema","controller_claim","plan_sha256","highwater347_sha256",
       "second_capture_sha256","transition_ids","prior_timestamp_sha256",
       "observation_utc_claim","nonce_b64","signature_b64"},"TIMESTAMP_SCHEMA_INVALID")
    if receipt["schema"]!="AETHER-348/signed-time-claim-v1":fail("TIMESTAMP_VERSION_INVALID")
    signature=decode(receipt["signature_b64"])
    if len(signature)!=64 or len(decode(receipt["nonce_b64"]))!=32:
        fail("TIMESTAMP_SIGNATURE_OR_NONCE_INVALID")
    try:public(plan["witness_pem"]).verify(signature,
             canon({k:v for k,v in receipt.items() if k!="signature_b64"}))
    except InvalidSignature as e:raise ValueError("TIMESTAMP_SIGNATURE_INVALID") from e
    if (receipt["controller_claim"]!=plan["witness_controller_claim"] or
        receipt["plan_sha256"]!=pin or
        receipt["highwater347_sha256"]!=sha(highwater) or
        receipt["second_capture_sha256"]!=sha(second) or
        receipt["transition_ids"]!=[e["eventID"] for e in events] or
        receipt["prior_timestamp_sha256"]!=plan["prior_timestamp_sha256"]):
        fail("TIMESTAMP_ANCESTRY_CHANGED")
    last=time(receipt["observation_utc_claim"])
    base=time(highwater["observed_utc_claim"])
    seconds=(last-base).total_seconds()
    if not plan["minimum_epoch_gap_seconds"]<=seconds<=plan["maximum_epoch_gap_seconds"]:
        fail("EPOCH_TIME_CLAIM_OUT_OF_RANGE")
    for e in events:
        if time(e["eventTime"])>last:fail("TRANSITION_CLAIM_AFTER_WITNESS")
    return sha(receipt)
def verify(plan,pin,p347,p346,p345,p344,readback,bundle,p343,c346,history,
           highwater,external_prior_pin,second,receipt):
    pin_check(plan,pin,p347,c346,history,highwater,bundle)
    prior=verify347(p347,sha(p347),p346,p345,p344,readback,bundle,p343,c346,
                    history,highwater,external_prior_pin)
    if not prior["signed_highwater_consistent"]:fail("FROZEN_347_REJECTED")
    verify_second(plan,pin,p343,c346,second)
    native,events=transition_events(plan,p343,c346,second,bundle)
    head=timestamp_receipt(plan,pin,highwater,second,events,receipt)
    return {**HOLD,"second_epoch_retention_consistent":True,
       "native_signed_transition_events_match":True,
       "signed_timestamp_claim_matched":True,
       "signed_log_sha256":native["log_uncompressed_sha256"],
       "timestamp_receipt_sha256":head,"matched_transition_events":len(events),
       "reasons":["SECOND_EPOCH_S3_RESPONSES_ARE_CALLER_SUPPLIED_EVIDENCE",
         "CLOUDTRAIL_PUBLIC_KEYS_ARE_NOT_INDEPENDENTLY_AUTHENTICATED",
         "SIGNED_TIMESTAMP_IS_NOT_TRUSTED_PROVIDER_TIME",
         "TWO_EPOCHS_DO_NOT_PROVE_ADMINISTRATIVE_INDEPENDENCE",
         "ALL_LOCAL_KEYS_RECORDS_AND_PINS_COULD_BE_REGENERATED"]}
def main():
    p=argparse.ArgumentParser()
    for n in ("plan348","plan347","plan346","plan345","plan344","readback344",
              "bundle312","plan343","capture346","history347","highwater347",
              "second348","time348"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def j(n):return json.loads(getattr(a,n).read_bytes())
        x=[j(n) for n in ("plan348","plan347","plan346","plan345","plan344",
           "readback344","bundle312","plan343","capture346","history347","highwater347",
           "second348","time348")]
        result=verify(x[0],a.plan_sha256,*x[1:11],a.external_prior_sha256,*x[11:])
    except (OSError,ValueError,KeyError,TypeError,ImportError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(result,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
