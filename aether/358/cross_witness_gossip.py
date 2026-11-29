#!/usr/bin/env python3
"""AETHER-358-RS — signed cross-observer gossip, replay and equivocation gate.

External endpoint custody, HTTPS transport identity and issuer key provenance
remain caller-supplied claims. All outcomes remain operationally HOLD.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"357"))
from split_view_witness import (qualify as qualify357,sha,rawsha,canon,utc,public,
    exact,hex32,fail)
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"frozen_357_qualified":False,
 "gossip_signature_chain_valid":False,"cross_observer_root_consistent":False,
 "equivocation_detected":False,"real_external_endpoints_contacted":False,
 "transport_identity_authenticated":False,
 "observer_control_independently_verified":False,
 "historical_existence_independently_verified":False,
 "independent_external_custody_verified":False}
def check_plan(plan,pin,p357,gossip):
    exact(plan,{"schema","source357_plan_sha256","gossip_sha256",
      "log_id","max_message_count","max_utc_claim","witnesses"},
      "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-358/gossip-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    if plan["source357_plan_sha256"]!=sha(p357) or plan["gossip_sha256"]!=sha(gossip):
        fail("FROZEN_SOURCE_CHANGED")
    if plan["log_id"]!=p357["log_id"]:
        fail("LOG_ID_CHANGED")
    if type(plan["max_message_count"]) is not int or not 2<=plan["max_message_count"]<=256:
        fail("GOSSIP_BOUNDS_INVALID")
    utc(plan["max_utc_claim"])
    if plan["witnesses"]!=p357["witnesses"]:
        fail("WITNESS_TRUST_ROOT_REPLACED")
    if len(plan["witnesses"])!=2:fail("EXACT_TWO_WITNESSES_REQUIRED")
def verify_message(msg,w,plan):
    exact(msg,{"schema","origin_id","recipient_id","log_id","epoch",
      "source_head_sha256","tree_size","root_sha256","sequence",
      "previous_message_sha256","observed_utc_claim","nonce_b64",
      "signature_b64"},"GOSSIP_MESSAGE_SCHEMA_INVALID")
    if msg["schema"]!="AETHER-358/message-v1":
        fail("GOSSIP_MESSAGE_VERSION_INVALID")
    if msg["origin_id"]!=w["witness_id"] or msg["log_id"]!=plan["log_id"]:
        fail("GOSSIP_ORIGIN_CHANGED")
    other=[r["witness_id"] for r in plan["witnesses"] if r["witness_id"]!=w["witness_id"]]
    if msg["recipient_id"]!=other[0] or msg["epoch"] not in ("old","new"):
        fail("GOSSIP_RECIPIENT_OR_EPOCH_INVALID")
    if type(msg["tree_size"]) is not int or not 1<=msg["tree_size"]<=1048576:
        fail("GOSSIP_TREE_SIZE_INVALID")
    if type(msg["sequence"]) is not int or msg["sequence"]<1:
        fail("GOSSIP_SEQUENCE_INVALID")
    hex32(msg["root_sha256"]);hex32(msg["source_head_sha256"])
    if not isinstance(msg["previous_message_sha256"],str) or not re.fullmatch(
       "[0-9a-f]{64}",msg["previous_message_sha256"]):
        fail("GOSSIP_PREDECESSOR_INVALID")
    try:
        nonce=base64.b64decode(msg["nonce_b64"],validate=True)
        signature=base64.b64decode(msg["signature_b64"],validate=True)
    except (ValueError,TypeError) as e:raise ValueError("GOSSIP_BASE64_INVALID") from e
    if len(nonce)!=32 or len(signature)!=64:
        fail("GOSSIP_NONCE_OR_SIGNATURE_LENGTH_INVALID")
    now=utc(msg["observed_utc_claim"])
    if now>utc(plan["max_utc_claim"]):fail("GOSSIP_TIME_CLAIM_AFTER_CUTOFF")
    try:
        public(w["public_pem"]).verify(signature,
           canon({k:v for k,v in msg.items() if k!="signature_b64"}))
    except InvalidSignature as e:raise ValueError("GOSSIP_SIGNATURE_INVALID") from e
    return now
def compare(plan,pin,p357,old_head,new_head,observations,gossip):
    check_plan(plan,pin,p357,gossip)
    exact(gossip,{"schema","initial_predecessors","messages"},
          "GOSSIP_BATCH_SCHEMA_INVALID")
    if gossip["schema"]!="AETHER-358/batch-v1":fail("GOSSIP_BATCH_VERSION_INVALID")
    starts=gossip["initial_predecessors"]
    exact(starts,{"old","new"},"GOSSIP_INITIAL_SCHEMA_INVALID")
    for epoch in ("old","new"):
        if not isinstance(starts[epoch],list) or len(starts[epoch])!=2 or any(
          not isinstance(s,str) or not re.fullmatch("[0-9a-f]{64}",s)
          for s in starts[epoch]):
            fail("GOSSIP_INITIAL_PREDECESSOR_INVALID")
    msgs=gossip["messages"]
    if not isinstance(msgs,list) or not 4<=len(msgs)<=plan["max_message_count"]:
        fail("GOSSIP_MESSAGE_COUNT_INVALID")
    views={};last={}
    for index,m in enumerate(msgs):
        witness=next((w for w in plan["witnesses"] if w["witness_id"]==m.get("origin_id")),None) if isinstance(m,dict) else None
        if witness is None:fail("UNKNOWN_GOSSIP_WITNESS")
        now=verify_message(m,witness,plan)
        epoch=m["epoch"];identity=(epoch,m["origin_id"])
        head=old_head if epoch=="old" else new_head
        # A correctly signed contradiction is preserved as detectable
        # equivocation, rather than being mislabeled a signature failure.
        if (m["tree_size"],m["root_sha256"])!=(head["tree_size"],head["root_sha256"]):
            fail("SIGNED_SPLIT_VIEW:"+epoch+":"+m["origin_id"])
        if m["source_head_sha256"]!=sha(head):
            fail("GOSSIP_HEAD_ANCESTRY_CHANGED")
        historical=observations[epoch][0 if witness==plan["witnesses"][0] else 1]
        if m["sequence"]<=historical["sequence"]:
            fail("GOSSIP_REPLAY_OF_FROZEN_OBSERVATION")
        prior=last.get(identity)
        if prior is None:
            expected=starts[epoch][0 if witness==plan["witnesses"][0] else 1]
        else:
            expected=prior[0]
            if m["sequence"]<=prior[1] or now<prior[2]:
                fail("GOSSIP_REPLAY_OR_TIME_ROLLBACK")
        if m["previous_message_sha256"]!=expected:
            fail("GOSSIP_PREDECESSOR_FORK")
        last[identity]=(sha(m),m["sequence"],now)
        views[identity]=m
    for epoch in ("old","new"):
        for witness in plan["witnesses"]:
            if (epoch,witness["witness_id"]) not in views:
                fail("GOSSIP_COVERAGE_INCOMPLETE")
    return {"gossip_messages_checked":len(msgs),
       "final_messages_sha256":{epoch:{
         w["witness_id"]:views[(epoch,w["witness_id"])]["root_sha256"]
         for w in plan["witnesses"]} for epoch in ("old","new")}}
def qualify(plan,pin,p357,p356,p355,p354,bundle,capture354,checkpoint354,
   prior354,old_head,inclusion355,new_head,consistency356,observations357,
   gossip,external_old_root,external_new_root):
    outcome=compare(plan,pin,p357,old_head,new_head,observations357,gossip)
    ancestor=qualify357(p357,sha(p357),p356,p355,p354,bundle,capture354,
      checkpoint354,prior354,old_head,inclusion355,new_head,consistency356,
      observations357,external_old_root,external_new_root)
    if not ancestor["frozen_356_qualified"]:fail("FROZEN_357_REJECTED")
    return {**HOLD,"frozen_357_qualified":True,
      "gossip_signature_chain_valid":True,
      "cross_observer_root_consistent":True,**outcome,
      "reasons":["SIGNED_GOSSIP_IS_CALLER_SUPPLIED_NOT_FETCHED",
       "DECLARED_ENDPOINTS_AND_WITNESS_KEYS_ARE_NOT_INDEPENDENT_TRUST_ROOTS",
       "TWO_WITNESSES_CAN_SHARE_ONE_BENEFICIAL_CONTROLLER",
       "MATCHING_HISTORIES_DO_NOT_EXCLUDE_OTHER_SPLIT_VIEWS"]}
def main():
    p=argparse.ArgumentParser()
    files=("plan358","plan357","plan356","plan355","plan354","bundle312",
      "capture354","checkpoint354","oldhead355","inclusion355",
      "newhead356","consistency356","witnesses357","gossip358")
    for name in files:p.add_argument("--"+name,type=Path,required=True)
    for name in ("plan_sha256","prior354_sha256","external_old_root",
       "external_new_root"):
        p.add_argument("--"+name.replace("_","-"),required=True)
    a=p.parse_args()
    try:
        def j(n):return json.loads(getattr(a,n).read_bytes())
        v=[j(n) for n in files]
        out=qualify(v[0],a.plan_sha256,v[1],v[2],v[3],v[4],v[5],v[6],
          v[7],a.prior354_sha256,v[8],v[9],v[10],v[11],v[12],v[13],
          a.external_old_root,a.external_new_root)
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        out={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:160]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
