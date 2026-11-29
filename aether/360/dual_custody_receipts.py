#!/usr/bin/env python3
"""AETHER-360-RS: dual-channel signed custody of recipient acknowledgments.

This offline verifier checks submitted signatures, frozen receipt hashes and
claimed chronology. Distinct keys/labels DO NOT establish independently
retrieved external evidence. Always HOLD.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"359"))
from recipient_delivery_ack import qualify as qualify359,sha,rawsha,canon,utc,public,exact,fail
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"frozen_359_qualified":False,
 "two_custody_signatures_valid":False,"custody_receipt_hashes_matched":False,
 "custody_channels_agree":False,"external_receipt_retrieval_authenticated":False,
 "external_time_authenticated":False,"independent_operator_control_verified":False,
 "historical_custody_verified":False,"coordinated_repinning_excluded":False}
def hex64(s):return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None
def decode(s):
    try:return base64.b64decode(s,validate=True)
    except (TypeError,ValueError) as e:raise ValueError("CUSTODY_BASE64_INVALID") from e
def check_plan(plan,pin,p359,ack_batch):
    exact(plan,{"schema","source359_plan_sha256","ack_batch_sha256",
       "channels","prior_custody_sha256","max_claimed_utc",
       "minimum_sequence"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-360/dual-custody-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    if plan["source359_plan_sha256"]!=sha(p359) or plan["ack_batch_sha256"]!=sha(ack_batch):
        fail("FROZEN_359_SOURCE_CHANGED")
    channels=plan["channels"]
    if not isinstance(channels,list) or len(channels)!=2:
        fail("EXACT_TWO_CUSTODY_CHANNELS_REQUIRED")
    ids=set();keys=set();controllers=set();endpoints=set()
    for c in channels:
        exact(c,{"channel_id","controller_claim","endpoint_claim","public_pem",
           "public_key_sha256"},"CHANNEL_SCHEMA_INVALID")
        for field in ("channel_id","controller_claim","endpoint_claim"):
            if not isinstance(c[field],str) or not 4<=len(c[field])<=256:
                fail("CHANNEL_ID_INVALID")
        if not isinstance(c["public_pem"],str) or rawsha(c["public_pem"].encode())!=c["public_key_sha256"]:
            fail("CHANNEL_KEY_PIN_CHANGED")
        public(c["public_pem"])
        ids.add(c["channel_id"]);keys.add(c["public_key_sha256"])
        controllers.add(c["controller_claim"]);endpoints.add(c["endpoint_claim"])
    if min(map(len,(ids,keys,controllers,endpoints)))!=2:
        fail("CHANNELS_NOT_DISTINCT_BY_DECLARATION")
    if not hex64(plan["prior_custody_sha256"]):
        fail("PRIOR_CUSTODY_PIN_INVALID")
    if type(plan["minimum_sequence"]) is not int or plan["minimum_sequence"]<1:
        fail("CUSTODY_SEQUENCE_INVALID")
    utc(plan["max_claimed_utc"])
def inspect(plan,pin,p359,ack_batch,custody,external_prior):
    check_plan(plan,pin,p359,ack_batch)
    if external_prior!=plan["prior_custody_sha256"]:
        fail("EXTERNAL_PRIOR_CUSTODY_PIN_CHANGED")
    exact(custody,{"schema","records"},"CUSTODY_BATCH_SCHEMA_INVALID")
    if custody["schema"]!="AETHER-360/custody-batch-v1":
        fail("CUSTODY_BATCH_VERSION_INVALID")
    records=custody["records"]
    if not isinstance(records,list) or len(records)!=2:
        fail("EXACT_TWO_CUSTODY_RECORDS_REQUIRED")
    expected=[sha(x) for x in ack_batch["receipts"]]
    if len(expected)<4 or len(expected)!=len(set(expected)):
        fail("ACK_SOURCE_NOT_UNIQUE")
    expected_batch=sha(ack_batch)
    times=[]
    for i,(c,record) in enumerate(zip(plan["channels"],records)):
        exact(record,{"schema","channel_id","controller_claim","endpoint_claim",
           "source359_sha256","ack_batch_sha256","ack_receipt_sha256",
           "prior_custody_sha256","sequence","observed_utc_claim",
           "nonce_b64","signature_b64"},"CUSTODY_RECORD_SCHEMA_INVALID")
        if record["schema"]!="AETHER-360/signed-custody-receipt-v1":
            fail("CUSTODY_RECORD_VERSION_INVALID")
        signature=decode(record["signature_b64"])
        if len(signature)!=64 or len(decode(record["nonce_b64"]))!=32:
            fail("CUSTODY_NONCE_OR_SIGNATURE_INVALID")
        try:public(c["public_pem"]).verify(signature,canon(
            {k:v for k,v in record.items() if k!="signature_b64"}))
        except InvalidSignature as e:raise ValueError("CUSTODY_SIGNATURE_INVALID") from e
        if (record["channel_id"]!=c["channel_id"] or
            record["controller_claim"]!=c["controller_claim"] or
            record["endpoint_claim"]!=c["endpoint_claim"] or
            record["source359_sha256"]!=sha(p359) or
            record["ack_batch_sha256"]!=expected_batch or
            record["prior_custody_sha256"]!=external_prior):
            fail("CUSTODY_ANCESTRY_CHANGED")
        if record["ack_receipt_sha256"]!=expected:
            fail("CUSTODY_RECEIPT_SET_CHANGED")
        if type(record["sequence"]) is not int or record["sequence"]<plan["minimum_sequence"]:
            fail("CUSTODY_ROLLBACK")
        moment=utc(record["observed_utc_claim"])
        if (moment>utc(plan["max_claimed_utc"]) or
            any(moment<utc(r["ack_utc_claim"]) for r in ack_batch["receipts"])):
            fail("CUSTODY_TIME_CLAIM_INVALID")
        times.append(moment)
    if times[1]<times[0]:
        fail("CUSTODY_CHANNEL_ORDER_CLAIM_INVALID")
    return {"custody_records_checked":2,"recipient_receipts_bound":len(expected),
       "custody_batch_sha256":sha(custody)}
def qualify(plan,pin,p359,p358,p357,p356,p355,p354,bundle,capture354,
    checkpoint354,prior354,old_head,inclusion355,new_head,proof356,
    observations357,gossip358,acks359,custody360,prior_custody,
    external_old_root,external_new_root):
    observed=inspect(plan,pin,p359,acks359,custody360,prior_custody)
    previous=qualify359(p359,sha(p359),p358,p357,p356,p355,p354,bundle,
       capture354,checkpoint354,prior354,old_head,inclusion355,new_head,
       proof356,observations357,gossip358,acks359,
       external_old_root,external_new_root)
    if previous["frozen_358_qualified"] is not True:
        fail("FROZEN_359_REJECTED")
    return {**HOLD,"frozen_359_qualified":True,
       "two_custody_signatures_valid":True,
       "custody_receipt_hashes_matched":True,"custody_channels_agree":True,
       **observed,
       "reasons":["TWO_SIGNED_RECORDS_ARE_OFFLINE_CALLER_SUPPLIED",
        "DECLARED_DIFFERENT_SIGNERS_DO_NOT_PROVE_INDEPENDENT_CONTROL",
        "CLAIMED_TIMESTAMPS_DO_NOT_PROVE_PREEXISTENCE",
        "ONE_CONTROLLER_CAN_REPIN_BOTH_CHANNELS_AND_RECIPIENTS"]}
def main():
    ap=argparse.ArgumentParser()
    names=("plan360","plan359","plan358","plan357","plan356","plan355",
      "plan354","bundle312","capture354","checkpoint354","oldhead355",
      "inclusion355","newhead356","consistency356","witnesses357","gossip358",
      "acks359","custody360")
    for n in names:ap.add_argument("--"+n,type=Path,required=True)
    for n in ("plan-sha256","prior354-sha256","prior-custody-sha256",
      "external-old-root","external-new-root"):ap.add_argument("--"+n,required=True)
    a=ap.parse_args()
    try:
        def j(n):return json.loads(getattr(a,n).read_bytes())
        d=[j(n) for n in names]
        out=qualify(d[0],a.plan_sha256,*d[1:10],a.prior354_sha256,
           *d[10:18],a.prior_custody_sha256,a.external_old_root,a.external_new_root)
    except (OSError,ValueError,KeyError,TypeError,ImportError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
