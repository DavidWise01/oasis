#!/usr/bin/env python3
"""AETHER-359-RS: recipient-signed delivery acknowledgments on frozen gossip.

Verifies claimed receipt and bounded acknowledgments, not genuine remote
transport, independent witness custody or trusted physical delivery. HOLD.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"358"))
from cross_witness_gossip import qualify as qualify358,compare as compare358
from split_view_witness import sha,rawsha,canon,utc,public,exact,hex32,fail
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "frozen_358_qualified":False,"recipient_signatures_valid":False,
      "delivery_hash_ancestry_valid":False,"receipt_replay_rejected":False,
      "external_delivery_authenticated":False,"recipient_control_independently_verified":False,
      "historical_receipt_custody_verified":False,"trusted_observation_time_verified":False}
def decode(value):
    try:return base64.b64decode(value,validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("ACK_BASE64_INVALID") from exc
def signature(witness,ack):
    sig=decode(ack["signature_b64"]);nonce=decode(ack["nonce_b64"])
    if len(sig)!=64 or len(nonce)!=32:fail("ACK_SIGNATURE_NONCE_LENGTH_INVALID")
    try:public(witness["public_pem"]).verify(
        sig,canon({k:v for k,v in ack.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError("ACK_SIGNATURE_INVALID") from exc
def check_plan(plan,pin,p358,gossip,acks):
    exact(plan,{"schema","source358_plan_sha256","source_gossip_sha256",
        "ack_batch_sha256","log_id","witnesses","max_ack_lag_seconds",
        "max_ack_utc_claim","initial_ack_predecessors"},
        "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-359/recipient-ack-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    if plan["source358_plan_sha256"]!=sha(p358) or plan["source_gossip_sha256"]!=sha(gossip) or plan["ack_batch_sha256"]!=sha(acks):
        fail("FROZEN_SOURCE_CHANGED")
    if plan["log_id"]!=p358["log_id"] or plan["witnesses"]!=p358["witnesses"]:
        fail("WITNESS_TRUST_ROOT_CHANGED")
    if type(plan["max_ack_lag_seconds"]) is not int or not 1<=plan["max_ack_lag_seconds"]<=3600:
        fail("ACK_DELAY_BOUND_INVALID")
    utc(plan["max_ack_utc_claim"])
    initial=plan["initial_ack_predecessors"]
    if not isinstance(initial,list) or len(initial)!=2 or any(
        not isinstance(v,str) or not re.fullmatch("[0-9a-f]{64}",v) for v in initial):
        fail("ACK_INITIAL_PREDECESSOR_INVALID")
def verify_acks(plan,pin,p358,gossip,acks):
    check_plan(plan,pin,p358,gossip,acks)
    exact(acks,{"schema","receipts"},"ACK_BATCH_SCHEMA_INVALID")
    if acks["schema"]!="AETHER-359/delivery-batch-v1":
        fail("ACK_BATCH_VERSION_INVALID")
    originals=gossip["messages"]
    receipts=acks["receipts"]
    if (not isinstance(originals,list) or not isinstance(receipts,list) or
        not 4<=len(originals)<=256 or len(receipts)!=len(originals)):
        fail("EXACT_DELIVERY_COVERAGE_REQUIRED")
    witnesses={w["witness_id"]:w for w in plan["witnesses"]}
    last={w["witness_id"]:(plan["initial_ack_predecessors"][i],0,None)
          for i,w in enumerate(plan["witnesses"])}
    seen=set()
    for index,(original,ack) in enumerate(zip(originals,receipts)):
        exact(ack,{"schema","log_id","source_message_sha256","sender_id",
            "recipient_id","epoch","tree_size","root_sha256","recipient_sequence",
            "previous_ack_sha256","ack_utc_claim","nonce_b64","signature_b64"},
            "ACK_RECORD_SCHEMA_INVALID")
        if ack["schema"]!="AETHER-359/recipient-receipt-v1":
            fail("ACK_RECORD_VERSION_INVALID")
        recipient=witnesses.get(original["recipient_id"])
        if recipient is None:fail("UNKNOWN_GOSSIP_RECIPIENT")
        signature(recipient,ack)
        if (ack["log_id"]!=plan["log_id"] or
            ack["sender_id"]!=original["origin_id"] or
            ack["recipient_id"]!=original["recipient_id"] or
            ack["epoch"]!=original["epoch"] or
            type(ack["tree_size"]) is not int or
            ack["tree_size"]!=original["tree_size"] or
            hex32(ack["root_sha256"])!=hex32(original["root_sha256"]) or
            ack["source_message_sha256"]!=sha(original)):
            fail("ACK_SOURCE_MESSAGE_CHANGED:"+str(index))
        digest=ack["source_message_sha256"]
        if digest in seen:fail("SOURCE_DELIVERY_REPLAYED")
        seen.add(digest)
        previous,sequence,previous_time=last[recipient["witness_id"]]
        if (type(ack["recipient_sequence"]) is not int or
            ack["recipient_sequence"]<=sequence):
            fail("ACK_SEQUENCE_ROLLBACK")
        if ack["previous_ack_sha256"]!=previous:
            fail("ACK_PREDECESSOR_FORK")
        sent=utc(original["observed_utc_claim"]);received=utc(ack["ack_utc_claim"])
        delta=(received-sent).total_seconds()
        if (delta<0 or delta>plan["max_ack_lag_seconds"] or
            received>utc(plan["max_ack_utc_claim"]) or
            (previous_time is not None and received<previous_time)):
            fail("ACK_TIME_CLAIM_INVALID")
        last[recipient["witness_id"]]=(sha(ack),ack["recipient_sequence"],received)
    if len(seen)!=len(originals):fail("ACK_COVERAGE_INCOMPLETE")
    return {"acknowledgments_checked":len(receipts),
      "final_recipient_acks_sha256":{k:v[0] for k,v in last.items()}}
def qualify(plan,pin,p358,p357,p356,p355,p354,bundle,capture354,
    checkpoint354,prior354,old_head,inclusion355,new_head,proof356,
    observations357,gossip,acks,external_old_root,external_new_root):
    matched=verify_acks(plan,pin,p358,gossip,acks)
    ancestor=qualify358(p358,sha(p358),p357,p356,p355,p354,bundle,
       capture354,checkpoint354,prior354,old_head,inclusion355,new_head,
       proof356,observations357,gossip,external_old_root,external_new_root)
    if ancestor["frozen_357_qualified"] is not True or ancestor["gossip_signature_chain_valid"] is not True:
        fail("FROZEN_358_REJECTED")
    return {**HOLD,"frozen_358_qualified":True,
        "recipient_signatures_valid":True,"delivery_hash_ancestry_valid":True,
        "receipt_replay_rejected":True,**matched,
        "reasons":["RECIPIENT_SIGNATURE_ONLY_PROVES_POSSESSION_OF_SUPPLIED_KEY",
            "NO_INDEPENDENT_HTTPS_DELIVERY_OR_CONTROL_PROVEN",
            "SIGNED_OBSERVATION_TIMES_ARE_UNTRUSTED_CLAIMS",
            "ONE_CONTROLLER_CAN_SIGN_BOTH_GOSSIP_AND_ACKNOWLEDGMENTS"]}
def main():
    p=argparse.ArgumentParser()
    paths=("plan359","plan358","plan357","plan356","plan355","plan354",
       "bundle312","capture354","checkpoint354","oldhead355",
       "inclusion355","newhead356","consistency356","witnesses357",
       "gossip358","acks359")
    for name in paths:p.add_argument("--"+name,type=Path,required=True)
    for name in ("plan-sha256","prior354-sha256","external-old-root","external-new-root"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    try:
        def j(name):return json.loads(getattr(a,name).read_bytes())
        d=[j(name) for name in paths]
        out=qualify(d[0],a.plan_sha256,d[1],d[2],d[3],d[4],d[5],
            d[6],d[7],d[8],a.prior354_sha256,d[9],d[10],d[11],
            d[12],d[13],d[14],d[15],a.external_old_root,a.external_new_root)
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        out={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:160]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
