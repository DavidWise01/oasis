#!/usr/bin/env python3
"""AETHER-355-RS: signed transparency checkpoint and Merkle inclusion for 354.

Verifies hash-tree consistency and a signed, pinned checkpoint. Caller-supplied
keys, UTC claims and inclusion paths do not prove independent operation or
historical publication. Physical authorization is permanently HOLD.
"""
import argparse,base64,hashlib,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"354"))
from versioned_cloudtrail_ingress import qualify as verify354,sha,rawsha,canon,utc
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"frozen_354_verified":False,
 "checkpoint_signature_valid":False,"merkle_inclusion_valid":False,
 "externally_pinned_root_matched":False,
 "independent_log_operator_authenticated":False,
 "historical_publication_independently_verified":False,
 "trusted_time_verified":False,"physical_qualification_verified":False}
def fail(x):raise ValueError(x)
def exact(x,fields,why):
    if not isinstance(x,dict) or set(x)!=set(fields):fail(why)
def h(raw):return hashlib.sha256(raw).digest()
def leaf(raw):return h(b"\x00"+raw)
def node(left,right):return h(b"\x01"+left+right)
def hex32(value):
    if not isinstance(value,str) or not re.fullmatch("[0-9a-f]{64}",value):
        fail("SHA256_HEX_INVALID")
    return bytes.fromhex(value)
def inclusion(leaf_hash, index, size, path):
    """RFC6962-style inclusion proof for a fixed nonempty tree."""
    if (type(index) is not int or type(size) is not int or
        not 0<=index<size<=1048576 or not isinstance(path,list) or len(path)>21):
        fail("MERKLE_POSITION_INVALID")
    fn=index;sn=size-1;current=leaf_hash
    for sibling_hex in path:
        if sn==0:fail("MERKLE_PATH_TRAILING_NODES")
        sibling=hex32(sibling_hex)
        if fn%2 or fn==sn:
            current=node(sibling,current)
            while fn%2==0 and fn!=0:
                fn//=2;sn//=2
        else:
            current=node(current,sibling)
        fn//=2;sn//=2
    if sn!=0:fail("MERKLE_PATH_INCOMPLETE")
    return current
def public(pem):
    try:k=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError,AttributeError) as e:raise ValueError("LOG_PUBLIC_KEY_INVALID") from e
    if not isinstance(k,Ed25519PublicKey):fail("LOG_PUBLIC_KEY_NOT_ED25519")
    return k
def signature(pub, record):
    try:blob=base64.b64decode(record["signature_b64"],validate=True)
    except (ValueError,TypeError) as e:raise ValueError("CHECKPOINT_SIGNATURE_ENCODING") from e
    if len(blob)!=64:fail("CHECKPOINT_SIGNATURE_LENGTH_INVALID")
    try:public(pub).verify(blob,canon({k:v for k,v in record.items() if k!="signature_b64"}))
    except InvalidSignature as e:raise ValueError("CHECKPOINT_SIGNATURE_INVALID") from e
def validate(plan,pin,p354,capture,checkpoint354,receipt,proof,external_root):
    exact(plan,{"schema","source354_plan_sha256","source354_capture_sha256",
       "source354_checkpoint_sha256","observer_pem","observer_key_sha256",
       "observer_claim","log_id","max_checkpoint_utc_claim"},
       "PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-355/transparency-inclusion-v1" or sha(plan)!=pin:
        fail("PLAN_PIN_CHANGED")
    for n,obj in (("source354_plan_sha256",p354),
      ("source354_capture_sha256",capture),
      ("source354_checkpoint_sha256",checkpoint354)):
        if plan[n]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+n)
    if (not isinstance(plan["observer_pem"],str) or
        plan["observer_key_sha256"]!=rawsha(plan["observer_pem"].encode())):
        fail("OBSERVER_KEY_PIN_CHANGED")
    public(plan["observer_pem"])
    if plan["observer_key_sha256"]==p354["checkpoint_pem_sha256"]:
        fail("OBSERVER_REUSES_354_KEY")
    if plan["observer_claim"]==p354["checkpoint_controller"]:
        fail("OBSERVER_CONTROLLER_CLAIM_REUSED")
    if not isinstance(plan["log_id"],str) or not re.fullmatch("[A-Za-z0-9._-]{4,128}",plan["log_id"]):
        fail("LOG_ID_INVALID")
    bound=utc(plan["max_checkpoint_utc_claim"])
    exact(receipt,{"schema","log_id","tree_size","root_sha256","issued_utc_claim",
        "previous_root_sha256","signature_b64"},"LOG_CHECKPOINT_SCHEMA_INVALID")
    if receipt["schema"]!="AETHER-355/signed-tree-head-v1" or receipt["log_id"]!=plan["log_id"]:
        fail("LOG_CHECKPOINT_ID_CHANGED")
    if type(receipt["tree_size"]) is not int or not 1<=receipt["tree_size"]<=1048576:
        fail("LOG_TREE_SIZE_INVALID")
    if not isinstance(receipt["previous_root_sha256"],str) or not re.fullmatch(
        "[0-9a-f]{64}",receipt["previous_root_sha256"]):
        fail("PREVIOUS_ROOT_UNPINNED")
    claimed=utc(receipt["issued_utc_claim"])
    if claimed>bound:fail("CHECKPOINT_ISSUED_AFTER_CUTOFF_CLAIM")
    if claimed<utc(checkpoint354["issued_utc_claim"]):
        fail("CHECKPOINT_ISSUED_BEFORE_CAPTURE_CLAIM")
    signature(plan["observer_pem"],receipt)
    if hex32(receipt["root_sha256"])!=hex32(external_root):
        fail("EXTERNAL_ROOT_PIN_MISMATCH")
    exact(proof,{"schema","leaf_sha256","leaf_index","tree_size",
          "audit_path"},"INCLUSION_SCHEMA_INVALID")
    if proof["schema"]!="AETHER-355/inclusion-v1" or proof["tree_size"]!=receipt["tree_size"]:
        fail("INCLUSION_TREE_CHANGED")
    # Domain-separated leaf commits to frozen 354 signed checkpoint and its capture.
    payload=canon({"schema":"AETHER-355/leaf-v1",
        "capture354_sha256":sha(capture),"checkpoint354_sha256":sha(checkpoint354),
        "source354_plan_sha256":sha(p354)})
    expected_leaf=leaf(payload)
    if hex32(proof["leaf_sha256"])!=expected_leaf:fail("INCLUSION_LEAF_CHANGED")
    calculated=inclusion(expected_leaf,proof["leaf_index"],receipt["tree_size"],proof["audit_path"])
    if calculated!=hex32(receipt["root_sha256"]):fail("MERKLE_ROOT_DIVERGENCE")
    return {"leaf_sha256":expected_leaf.hex(),"root_sha256":calculated.hex()}
def qualify(plan,pin,p354,bundle,capture,checkpoint354,prior354,receipt,proof,external_root):
    pins=validate(plan,pin,p354,capture,checkpoint354,receipt,proof,external_root)
    result=verify354(p354,sha(p354),bundle,capture,checkpoint354,prior354)
    if not result["rsa_native_digest_matched"]:fail("SOURCE_354_RSA_UNVERIFIED")
    return {**HOLD,"frozen_354_verified":True,
      "checkpoint_signature_valid":True,"merkle_inclusion_valid":True,
      "externally_pinned_root_matched":True,**pins,
      "reasons":["EXTERNAL_ROOT_PIN_IS_CALLER_SUPPLIED_NOT_THIRD_PARTY_RETRIEVED",
        "OBSERVER_PUBLIC_KEY_NOT_INDEPENDENTLY_AUTHENTICATED",
        "UTC_FIELDS_ARE_SIGNED_CLAIMS_NOT_HISTORICAL_TIMESTAMP_PROOF",
        "SIGNED_INCLUSION_DOES_NOT_PROVE_IMMUTABLE_OUTSIDE_CUSTODY"]}
def main():
    p=argparse.ArgumentParser()
    for n in ("plan355","plan354","bundle312","capture354","checkpoint354","treehead355","proof355"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--prior354-sha256",required=True)
    p.add_argument("--external-root-sha256",required=True)
    a=p.parse_args()
    try:
        def j(n):return json.loads(getattr(a,n).read_bytes())
        out=qualify(j("plan355"),a.plan_sha256,j("plan354"),j("bundle312"),
           j("capture354"),j("checkpoint354"),a.prior354_sha256,
           j("treehead355"),j("proof355"),a.external_root_sha256)
    except (OSError,KeyError,ValueError,TypeError,ImportError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
