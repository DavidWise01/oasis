#!/usr/bin/env python3
"""AETHER-336-RS — signed CloudTrail chronology gate; all trust unverified."""
import argparse,base64,datetime,hashlib,json,re
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "signed_provider_chronology_consistent":False,
      "provider_event_origin_independently_authenticated":False,
      "checkpoint_independently_custodied":False,
      "true_challenge_before_response_verified":False,
      "authenticated_elapsed_time_verified":False}
def fail(x):raise ValueError(x)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def sha(x):return hashlib.sha256(canon(x)).hexdigest()
def rawhash(x):return hashlib.sha256(x).hexdigest()
def strict(x,fields,reason):
    if not isinstance(x,dict) or set(x)!=set(fields):fail(reason)
def hx(x):return isinstance(x,str) and re.fullmatch("[a-f0-9]{64}",x) is not None
def dec(x):
    try:return base64.b64decode(x,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("INVALID_BASE64") from e
def utc(x):
    if not isinstance(x,str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",x):fail("EVENT_TIME_FORMAT_INVALID")
    try:return datetime.datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError as e:raise ValueError("EVENT_TIME_INVALID") from e
def public_key(pem):
    try:key=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError,AttributeError) as e:raise ValueError("CHECKPOINT_PUBLIC_KEY_INVALID") from e
    if not isinstance(key,Ed25519PublicKey):fail("CHECKPOINT_KEY_TYPE_INVALID")
    return key
def validate(plan,pin,source335,capture335,archive,proof,prior):
    strict(plan,{"schema","source335_plan_sha256","source335_capture_sha256","archive_sha256",
      "rsa_proof_sha256","prior_checkpoint_sha256","witness_pem","witness_pem_sha256",
      "challenge_id","account","bucket","keys","event_ids","max_delay_seconds"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-336/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for name,value in (("source335_plan_sha256",source335),("source335_capture_sha256",capture335),
      ("archive_sha256",archive),("rsa_proof_sha256",proof),("prior_checkpoint_sha256",prior)):
        if plan[name]!=sha(value):fail("SOURCE_PIN_CHANGED:"+name)
    if rawhash(plan["witness_pem"].encode())!=plan["witness_pem_sha256"]:fail("WITNESS_KEY_PIN_CHANGED")
    public_key(plan["witness_pem"])
    if not isinstance(plan["challenge_id"],str) or not re.fullmatch("[A-Za-z0-9_-]{12,128}",plan["challenge_id"]):
        fail("CHALLENGE_ID_INVALID")
    for name in ("keys","event_ids"):
        a=plan[name]
        if not isinstance(a,list) or len(a)!=3 or len(set(a))!=3:fail("SELECTOR_INVALID:"+name)
    if not isinstance(plan["account"],str) or not re.fullmatch(r"\d{12}",plan["account"]):fail("ACCOUNT_INVALID")
    if type(plan["max_delay_seconds"]) is not int or not 1<=plan["max_delay_seconds"]<=3600:fail("DELAY_POLICY_INVALID")
    strict(prior,{"schema","sequence","challenge_id","head_sha256"},"PRIOR_SCHEMA_INVALID")
    if prior["schema"]!="AETHER-336/prior-v1" or type(prior["sequence"]) is not int or prior["sequence"]<1 or not hx(prior["head_sha256"]):
        fail("PRIOR_CHECKPOINT_INVALID")
    if prior["challenge_id"]==plan["challenge_id"]:fail("CHALLENGE_REPLAYED")
    strict(proof,{"schema","archive_sha256","rsa_verified","digest_chain_head_sha256","bundle_pin_sha256"},"RSA_PROOF_SCHEMA_INVALID")
    if proof["schema"]!="AETHER-336/qualified-rsa-claim-v1" or proof["rsa_verified"] is not True or not hx(proof["digest_chain_head_sha256"]) or not hx(proof["bundle_pin_sha256"]):
        fail("RSA_QUALIFICATION_REQUIRED")
    if proof["archive_sha256"]!=archive["archive_sha256"]:fail("RSA_LOG_ARCHIVE_DISAGREES")
def event_times(archive,plan):
    strict(archive,{"schema","archive_b64","archive_sha256","records"},"ARCHIVE_SCHEMA_INVALID")
    if archive["schema"]!="AETHER-336/observed-log-v1":fail("ARCHIVE_VERSION_INVALID")
    raw=dec(archive["archive_b64"])
    if len(raw)>262144 or rawhash(raw)!=archive["archive_sha256"]:fail("ARCHIVE_BYTES_CHANGED")
    try:data=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise ValueError("ARCHIVE_JSON_INVALID") from e
    if not isinstance(data,dict) or set(data)!={"Records"} or not isinstance(data["Records"],list) or len(data["Records"])>2048:
        fail("ARCHIVE_RECORDS_INVALID")
    if not isinstance(archive["records"],list) or len(archive["records"])!=3:fail("EXACT_THREE_EVENTS_REQUIRED")
    times=[]
    for i,event_id in enumerate(plan["event_ids"]):
        found=[r for r in data["Records"] if isinstance(r,dict) and r.get("eventID")==event_id]
        if len(found)!=1 or found[0]!=archive["records"][i]:fail("EVENT_MISSING_DUPLICATED_OR_ALTERED")
        event=found[0];req=event.get("requestParameters")
        if event.get("eventSource")!="s3.amazonaws.com" or event.get("eventName")!="PutObject":fail("EVENT_OPERATION_INVALID")
        if not isinstance(req,dict) or (req.get("bucketName"),req.get("key"))!=(plan["bucket"],plan["keys"][i]):
            fail("EVENT_OBJECT_BINDING_CHANGED")
        if event.get("recipientAccountId")!=plan["account"]:fail("EVENT_ACCOUNT_CHANGED")
        times.append(utc(event.get("eventTime")))
    if not times[0]<times[1]<times[2]:fail("CLOUDTRAIL_EVENT_ORDER_INVALID")
    return times
def verify(plan,pin,source335,capture335,archive,proof,prior,checkpoint):
    validate(plan,pin,source335,capture335,archive,proof,prior)
    strict(checkpoint,{"schema","challenge_id","source_plan_sha256","archive_sha256",
        "source335_capture_sha256","prior_checkpoint_sha256","prior_sequence","sequence",
        "event_ids","event_times","checkpoint_time_claim","signature_b64"},"CHECKPOINT_SCHEMA_INVALID")
    if checkpoint["schema"]!="AETHER-336/signed-checkpoint-v1":fail("CHECKPOINT_VERSION_INVALID")
    body={k:v for k,v in checkpoint.items() if k!="signature_b64"}
    signature=dec(checkpoint["signature_b64"])
    if len(signature)!=64:fail("CHECKPOINT_SIGNATURE_LENGTH_INVALID")
    try:public_key(plan["witness_pem"]).verify(signature,canon(body))
    except InvalidSignature as e:raise ValueError("CHECKPOINT_SIGNATURE_INVALID") from e
    if (checkpoint["challenge_id"]!=plan["challenge_id"] or checkpoint["source_plan_sha256"]!=pin or
        checkpoint["archive_sha256"]!=sha(archive) or checkpoint["source335_capture_sha256"]!=sha(capture335) or
        checkpoint["prior_checkpoint_sha256"]!=sha(prior) or checkpoint["prior_sequence"]!=prior["sequence"] or
        checkpoint["sequence"]!=prior["sequence"]+1 or checkpoint["event_ids"]!=plan["event_ids"]):
        fail("CHECKPOINT_ANCESTRY_OR_REPLAY_CHANGED")
    times=event_times(archive,plan)
    if checkpoint["event_times"]!=[t.strftime("%Y-%m-%dT%H:%M:%SZ") for t in times]:
        fail("CHECKPOINT_EVENT_TIMES_CHANGED")
    if utc(checkpoint["checkpoint_time_claim"])<times[-1]:fail("CHECKPOINT_BEFORE_EVENTS")
    if any((y-x).total_seconds()>plan["max_delay_seconds"] for x,y in zip(times,times[1:])):
        fail("EVENT_DELAY_EXCESSIVE")
    return {**HOLD,"signed_provider_chronology_consistent":True,
            "observed_event_ids":list(plan["event_ids"]),"checkpoint_sha256":sha(checkpoint),
            "reasons":["SAVED_RSA_PROOF_NOT_REVERIFIED_AGAINST_AETHER312",
             "CLOUDTRAIL_EVENTTIMES_AND_CHECKPOINT_TIME_NOT_PROVIDER_ATTESTED",
             "WITNESS_KEY_AND_CHRONOLOGY_CAN_SHARE_ONE_CONTROLLER",
             "SIGNED_SOURCE335_CAPTURE_NOT_REVERIFIED_IN_THIS_GATE",
             "COORDINATED_POSTHOC_FABRICATION_REMAINS_POSSIBLE"]}
def main():
    p=argparse.ArgumentParser()
    for name in ("plan","source335-plan","capture335","archive","rsa-proof","prior","checkpoint"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        out=verify(load("plan"),a.plan_sha256,load("source335-plan"),load("capture335"),
                   load("archive"),load("rsa-proof"),load("prior"),load("checkpoint"))
    except (ValueError,KeyError,TypeError,OSError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
