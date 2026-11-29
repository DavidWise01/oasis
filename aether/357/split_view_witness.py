#!/usr/bin/env python3
"""AETHER-357-RS — two-witness split-view and replay evidence gate.

Read-only, bounded, offline comparison of two independently keyed but NOT
independently authenticated witness records. A real third-party transport,
key provenance, beneficial control, trusted time and custody remain unproven.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"356"))
from append_only_consistency import (
    qualify as qualify356,validate as validate356,sha,rawsha,canon,
    utc,public,exact,hex32,fail)
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "frozen_356_qualified":False,
      "two_witness_signatures_matched":False,
      "split_view_detected_in_supplied_records":False,
      "same_size_root_agreement":False,
      "outside_transport_authenticated":False,
      "witness_keys_independently_authenticated":False,
      "beneficial_control_separation_verified":False,
      "historical_preexistence_verified":False,
      "split_view_globally_excluded":False}
def b64(raw):
    try:return base64.b64decode(raw,validate=True)
    except (ValueError,TypeError) as exc:raise ValueError("WITNESS_BASE64_INVALID") from exc
def verify_sig(pem,item):
    blob=b64(item["signature_b64"])
    if len(blob)!=64:fail("WITNESS_SIGNATURE_LENGTH_INVALID")
    try:public(pem).verify(blob,canon({k:v for k,v in item.items() if k!="signature_b64"}))
    except InvalidSignature as exc:raise ValueError("WITNESS_SIGNATURE_INVALID") from exc
def check_plan(plan,pin,p356,old_head,new_head,proof):
    exact(plan,{"schema","source356_plan_sha256","old_head_sha256",
      "new_head_sha256","consistency_proof_sha256","log_id","witnesses",
      "earliest_witness_utc_claim","latest_witness_utc_claim"},
      "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-357/split-view-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    for k,v in (("source356_plan_sha256",p356),
        ("old_head_sha256",old_head),("new_head_sha256",new_head),
        ("consistency_proof_sha256",proof)):
        if plan[k]!=sha(v):fail("FROZEN_SOURCE_CHANGED:"+k)
    if plan["log_id"]!=p356["log_id"]:fail("LOG_ID_CHANGED")
    witnesses=plan["witnesses"]
    if not isinstance(witnesses,list) or len(witnesses)!=2:
        fail("EXACT_TWO_WITNESSES_REQUIRED")
    names=set();keys=set();controllers=set()
    for w in witnesses:
        exact(w,{"witness_id","endpoint_claim","controller_claim",
          "public_pem","public_key_sha256"},"WITNESS_PLAN_SCHEMA_INVALID")
        if not all(isinstance(w[k],str) and 3<=len(w[k])<=256 for k in
                   ("witness_id","endpoint_claim","controller_claim")):
            fail("WITNESS_IDENTIFIER_INVALID")
        if (not isinstance(w["public_pem"],str) or
            rawsha(w["public_pem"].encode())!=w["public_key_sha256"]):
            fail("WITNESS_PUBLIC_KEY_PIN_CHANGED")
        public(w["public_pem"])
        names.add(w["witness_id"]);keys.add(w["public_key_sha256"])
        controllers.add(w["controller_claim"])
    if len(names)!=2 or len(keys)!=2 or len(controllers)!=2:
        fail("WITNESSES_NOT_DISTINCT_BY_DECLARATION")
    if plan["earliest_witness_utc_claim"] and (
      utc(plan["earliest_witness_utc_claim"])>utc(plan["latest_witness_utc_claim"])):
        fail("WITNESS_TIME_BOUNDS_INVALID")
    else:utc(plan["latest_witness_utc_claim"])
def record_validate(record,witness,head,plan):
    exact(record,{"schema","witness_id","endpoint_claim","controller_claim",
      "source_tree_head_sha256","log_id","tree_size","root_sha256",
      "observed_utc_claim","sequence","nonce_b64","signature_b64"},
      "WITNESS_RECORD_SCHEMA_INVALID")
    if record["schema"]!="AETHER-357/tree-head-observation-v1":
        fail("WITNESS_RECORD_VERSION_INVALID")
    if len(b64(record["nonce_b64"]))!=32:fail("WITNESS_NONCE_INVALID")
    verify_sig(witness["public_pem"],record)
    if (record["witness_id"]!=witness["witness_id"] or
        record["endpoint_claim"]!=witness["endpoint_claim"] or
        record["controller_claim"]!=witness["controller_claim"] or
        record["log_id"]!=plan["log_id"] or
        type(record["sequence"]) is not int or record["sequence"]<1):
        fail("WITNESS_CLAIM_SUBSTITUTED")
    if (record["source_tree_head_sha256"]!=sha(head) or
        type(record["tree_size"]) is not int or record["tree_size"]!=head["tree_size"] or
        hex32(record["root_sha256"])!=hex32(head["root_sha256"])):
        fail("WITNESS_TREE_HEAD_DISAGREEMENT")
    now=utc(record["observed_utc_claim"])
    if now<utc(head["issued_utc_claim"]) or now>utc(plan["latest_witness_utc_claim"]):
        fail("WITNESS_TIME_CLAIM_OUT_OF_BOUNDS")
    if plan["earliest_witness_utc_claim"] and now<utc(plan["earliest_witness_utc_claim"]):
        fail("WITNESS_TIME_CLAIM_OUT_OF_BOUNDS")
def validate(plan,pin,p356,old_head,new_head,proof,records):
    check_plan(plan,pin,p356,old_head,new_head,proof)
    exact(records,{"schema","old","new"},"WITNESS_BATCH_SCHEMA_INVALID")
    if records["schema"]!="AETHER-357/witness-batch-v1":
        fail("WITNESS_BATCH_VERSION_INVALID")
    # Detect two conflicting signed views before comparing either to the
    # locally frozen target head. This makes equivocation a first-class error.
    for epoch in ("old","new"):
        pair=records[epoch]
        if not isinstance(pair,list) or len(pair)!=2:
            fail("EXACT_TWO_PER_EPOCH_REQUIRED")
        for w,r in zip(plan["witnesses"],pair):
            exact(r,{"schema","witness_id","endpoint_claim","controller_claim",
              "source_tree_head_sha256","log_id","tree_size","root_sha256",
              "observed_utc_claim","sequence","nonce_b64","signature_b64"},
              "WITNESS_RECORD_SCHEMA_INVALID")
            verify_sig(w["public_pem"],r)
        if (pair[0]["tree_size"],pair[0]["root_sha256"])!=(
             pair[1]["tree_size"],pair[1]["root_sha256"]):
            fail("SPLIT_VIEW_DETECTED:"+epoch)
    for epoch,head in (("old",old_head),("new",new_head)):
        pair=records[epoch]
        if not isinstance(pair,list) or len(pair)!=2:
            fail("EXACT_TWO_PER_EPOCH_REQUIRED")
        for w,r in zip(plan["witnesses"],pair):
            record_validate(r,w,head,plan)
    for i in (0,1):
        older=records["old"][i];newer=records["new"][i]
        if (newer["sequence"]<=older["sequence"] or
            utc(newer["observed_utc_claim"])<utc(older["observed_utc_claim"]) or
            newer["tree_size"]<older["tree_size"]):
            fail("WITNESS_ROLLBACK_OR_REPLAY:"+str(i))
    for epoch in ("old","new"):
        first,second=records[epoch]
        if first["tree_size"]!=second["tree_size"] or first["root_sha256"]!=second["root_sha256"]:
            fail("SPLIT_VIEW_DETECTED:"+epoch)
    return {"witness_records_checked":4,
        "old_root_sha256":old_head["root_sha256"],
        "new_root_sha256":new_head["root_sha256"]}
def qualify(plan,pin,p356,p355,p354,bundle,capture354,checkpoint354,
           prior354,old_head,inclusion355,new_head,proof,records,
           external_old_root,external_new_root):
    matched=validate(plan,pin,p356,old_head,new_head,proof,records)
    previous=qualify356(p356,sha(p356),p355,p354,bundle,capture354,checkpoint354,
              prior354,old_head,inclusion355,new_head,proof,
              external_old_root,external_new_root)
    if not previous["append_only_consistency_valid"]:
        fail("FROZEN_356_REJECTED")
    return {**HOLD,"frozen_356_qualified":True,
      "two_witness_signatures_matched":True,
      "same_size_root_agreement":True,**matched,
      "reasons":["SIGNED_WITNESS_OBSERVATIONS_ARE_CALLER_SUPPLIED",
        "TWO_NOMINAL_ENDPOINTS_MAY_SHARE_A_BENEFICIAL_CONTROLLER",
        "MIRROR_OBSERVATIONS_DO_NOT_ESTABLISH_TRUSTED_PREEXISTENCE",
        "SPLIT_VIEW_CHECK_ONLY_COVERS_TWO_SUPPLIED_OBSERVERS"]}
def main():
    p=argparse.ArgumentParser()
    fields=("plan357","plan356","plan355","plan354","bundle312",
      "capture354","checkpoint354","oldhead355","inclusion355",
      "newhead356","consistency356","witnesses357")
    for k in fields:p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--prior354-sha256",required=True)
    p.add_argument("--external-old-root",required=True)
    p.add_argument("--external-new-root",required=True)
    a=p.parse_args()
    try:
        def load(n):return json.loads(getattr(a,n).read_bytes())
        x=[load(k) for k in fields]
        out=qualify(x[0],a.plan_sha256,x[1],x[2],x[3],x[4],
         x[5],x[6],a.prior354_sha256,x[7],x[8],x[9],x[10],x[11],
         a.external_old_root,a.external_new_root)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as exc:
        out={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:160]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
