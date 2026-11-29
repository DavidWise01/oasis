#!/usr/bin/env python3
"""AETHER-356-RS: RFC6962-style append-only Merkle consistency qualification.

Two signed tree heads and a verified inclusion in the frozen old tree.
Independent retrieval and operator custody are NOT verified. Always HOLD.
"""
import argparse,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"355"))
from transparency_checkpoint import (
    qualify as verify355,validate as validate355,sha,rawsha,canon,utc,
    signature,public,exact,hex32,node,fail)
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "frozen_355_verified":False,"old_and_new_signatures_valid":False,
      "append_only_consistency_valid":False,"historical_root_pin_matched":False,
      "independent_log_operator_verified":False,
      "preexisting_third_party_checkpoint_verified":False,
      "authenticated_external_retrieval_verified":False,
      "trusted_utc_verified":False,"split_view_excluded":False}
def consistency(m,n,old_root,new_root,audit_path):
    """Verify an RFC6962-style binary Merkle consistency proof.

    A zero-length proof is valid only for identical sizes and identical roots.
    Leaves are SHA256(0x00||data); inner nodes SHA256(0x01||left||right).
    """
    if type(m) is not int or type(n) is not int or not 1<=m<=n<=1048576:
        fail("CONSISTENCY_TREE_SIZE_INVALID")
    if not isinstance(audit_path,list) or len(audit_path)>32:
        fail("CONSISTENCY_AUDIT_PATH_INVALID")
    old=hex32(old_root);new=hex32(new_root)
    if m==n:
        if audit_path or old!=new:fail("EQUAL_SIZE_ROOT_FORK")
        return True
    fn=m-1;sn=n-1
    while fn&1:
        fn//=2;sn//=2
    if fn==0:
        fr=old;sr=old
    else:
        if not audit_path:fail("CONSISTENCY_AUDIT_PATH_MISSING")
        fr=hex32(audit_path[0]);sr=fr;audit_path=audit_path[1:]
    for sibling in audit_path:
        if sn==0:fail("CONSISTENCY_TRAILING_PROOF")
        x=hex32(sibling)
        if (fn&1) or fn==sn:
            fr=node(x,fr);sr=node(x,sr)
            while fn and not (fn&1):
                fn//=2;sn//=2
        else:
            sr=node(sr,x)
        fn//=2;sn//=2
    if sn!=0:fail("CONSISTENCY_PROOF_INCOMPLETE")
    if fr!=old or sr!=new:fail("CONSISTENCY_ROOT_DIVERGENCE")
    return True
def validate(plan,pin,p355,p354,capture354,checkpoint354,old_head,
             new_head,proof,external_old_root,external_new_root):
    exact(plan,{"schema","source355_plan_sha256","old_head_sha256",
       "new_head_sha256","consistency_proof_sha256","log_id",
       "observer_key_sha256","max_new_utc_claim"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-356/consistency-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    for field,obj in (("source355_plan_sha256",p355),
        ("old_head_sha256",old_head),("new_head_sha256",new_head),
        ("consistency_proof_sha256",proof)):
        if plan[field]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+field)
    if plan["log_id"]!=p355["log_id"] or plan["observer_key_sha256"]!=p355["observer_key_sha256"]:
        fail("LOG_OR_OBSERVER_CHANGED")
    if hex32(external_old_root)!=hex32(old_head["root_sha256"]):
        fail("HISTORICAL_ROOT_PIN_CHANGED")
    if hex32(external_new_root)!=hex32(new_head["root_sha256"]):
        fail("CURRENT_ROOT_PIN_CHANGED")
    # Qualify frozen old tree head and source commitments without asserting
    # a real AWS qualification from this isolated check.
    for head in (old_head,new_head):
        exact(head,{"schema","log_id","tree_size","root_sha256",
              "issued_utc_claim","previous_root_sha256","signature_b64"},
              "TREE_HEAD_SCHEMA_INVALID")
        if head["schema"]!="AETHER-355/signed-tree-head-v1" or head["log_id"]!=plan["log_id"]:
            fail("LOG_TREE_ID_CHANGED")
        signature(p355["observer_pem"],head)
    if (new_head["tree_size"]<old_head["tree_size"] or
       utc(new_head["issued_utc_claim"])<utc(old_head["issued_utc_claim"]) or
       utc(new_head["issued_utc_claim"])>utc(plan["max_new_utc_claim"])):
        fail("TREE_ROLLBACK_OR_UTC_CLAIM_INVALID")
    if new_head["previous_root_sha256"]!=old_head["root_sha256"]:
        fail("NEW_HEAD_PREVIOUS_ROOT_CHANGED")
    exact(proof,{"schema","old_size","new_size","audit_path"},
          "CONSISTENCY_PROOF_SCHEMA_INVALID")
    if proof["schema"]!="AETHER-356/rfc6962-consistency-v1" or (
        proof["old_size"],proof["new_size"])!=(
          old_head["tree_size"],new_head["tree_size"]):
        fail("CONSISTENCY_PROOF_SIZE_CHANGED")
    consistency(proof["old_size"],proof["new_size"],old_head["root_sha256"],
                new_head["root_sha256"],proof["audit_path"])
    return {"old_size":proof["old_size"],"new_size":proof["new_size"],
        "old_root_sha256":old_head["root_sha256"],
        "new_root_sha256":new_head["root_sha256"]}
def qualify(plan,pin,p355,p354,bundle,capture354,checkpoint354,prior354,
            old_head,inclusion355,new_head,proof,external_old_root,external_new_root):
    matched=validate(plan,pin,p355,p354,capture354,checkpoint354,old_head,
                      new_head,proof,external_old_root,external_new_root)
    prev=verify355(p355,sha(p355),p354,bundle,capture354,checkpoint354,
                   prior354,old_head,inclusion355,external_old_root)
    if not prev["merkle_inclusion_valid"] or not prev["frozen_354_verified"]:
        fail("FROZEN_355_REJECTED")
    return {**HOLD,"frozen_355_verified":True,
        "old_and_new_signatures_valid":True,"append_only_consistency_valid":True,
        "historical_root_pin_matched":True,**matched,
        "reasons":["BOTH_ROOTS_AND_LOG_KEY_REMAIN_CALLER_SUPPLIED",
          "RETRIEVAL_FROM_A_REAL_EXTERNAL_LOG_NOT_PERFORMED",
          "MATCHING_SIGNED_ROOTS_DO_NOT_PROVE_PREEXISTENCE",
          "BOTH_HEADS_COULD_BE_REISSUED_BY_THE_SAME_CONTROLLER"]}
def main():
    ap=argparse.ArgumentParser()
    fields=("plan356","plan355","plan354","bundle312","capture354",
        "checkpoint354","oldhead355","inclusion355","newhead356","consistency356")
    for field in fields:ap.add_argument("--"+field,type=Path,required=True)
    ap.add_argument("--plan-sha256",required=True)
    ap.add_argument("--prior354-sha256",required=True)
    ap.add_argument("--external-old-root",required=True)
    ap.add_argument("--external-new-root",required=True)
    a=ap.parse_args()
    try:
        def load(name):return json.loads(getattr(a,name).read_bytes())
        x=[load(name) for name in fields]
        out=qualify(x[0],a.plan_sha256,x[1],x[2],x[3],x[4],x[5],
            a.prior354_sha256,x[6],x[7],x[8],x[9],
            a.external_old_root,a.external_new_root)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
