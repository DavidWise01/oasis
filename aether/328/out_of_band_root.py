#!/usr/bin/env python3
"""AETHER-328-RS: reject coordinated replacement of RSA evidence and witness.

An out-of-band, precommitted root is an INPUT, not proof of actual independent
custody. Compare to immutable external anchor before trusting new signatures.
No AWS calls; never changes operational HOLD.
"""
import argparse,base64,hashlib,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"327"))
from independent_key_anchor import verify as verify327,sha,canon,digest,key_roots,strict
SCHEMA="AETHER-328/out-of-band-root-v1"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"root_independently_custodied":False,
      "custodians_independently_administered":False,
      "aws_key_origin_independently_authenticated":False,
      "authenticated_elapsed_time_verified":False}
def fail(s):raise ValueError(s)
def hex64(x):return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
def decode(x):
    try:return base64.b64decode(x,validate=True)
    except (ValueError,TypeError) as e:raise ValueError("SIGNATURE_ENCODING_INVALID") from e
def signed(st,pem,role):
    strict(st,{"schema","root_sha256","source327_sha256","key_roots_sha256",
               "sequence","head_sha256","controller_claim","nonce","signature_b64"},
           role+"_SCHEMA_INVALID")
    if not isinstance(pem,str):fail(role+"_PUBLIC_KEY_MISSING")
    try:key=serialization.load_pem_public_key(pem.encode())
    except (ValueError,TypeError) as e:raise ValueError(role+"_PUBLIC_KEY_INVALID") from e
    if not isinstance(key,Ed25519PublicKey):fail(role+"_KEY_TYPE_INVALID")
    body={k:v for k,v in st.items() if k!="signature_b64"}
    try:key.verify(decode(st["signature_b64"]),canon(body))
    except InvalidSignature as e:raise ValueError(role+"_SIGNATURE_INVALID") from e
    if st["schema"]!="AETHER-328/custodian-statement-v1":fail(role+"_SCHEMA_VERSION")
    if not isinstance(st["nonce"],str) or not 16<=len(st["nonce"])<=128:
        fail(role+"_NONCE_INVALID")
    return body
def root_check(root,pinned_hash):
    strict(root,{"schema","frozen_327_plan_sha256","frozen_327_witness_sha256",
                 "frozen_key_roots_sha256","highwater_sequence","highwater_head_sha256",
                 "custodian_public_key_sha256s","custodian_controller_labels"},
           "ROOT_SCHEMA_INVALID")
    if root["schema"]!=SCHEMA or not hex64(pinned_hash) or sha(root)!=pinned_hash:
        fail("OUT_OF_BAND_ROOT_PIN_CHANGED")
    for field in ("frozen_327_plan_sha256","frozen_327_witness_sha256",
                  "frozen_key_roots_sha256","highwater_head_sha256"):
        if not hex64(root[field]):fail("ROOT_HASH_INVALID:"+field)
    if type(root["highwater_sequence"]) is not int or root["highwater_sequence"]<1:
        fail("ROOT_SEQUENCE_INVALID")
    keys=root["custodian_public_key_sha256s"]
    labels=root["custodian_controller_labels"]
    if (not isinstance(keys,list) or len(keys)!=2 or any(not hex64(k) for k in keys)
        or keys[0]==keys[1] or not isinstance(labels,list) or len(labels)!=2
        or not all(isinstance(v,str) and v for v in labels) or labels[0]==labels[1]):
        fail("ROOT_WITNESS_ROLES_NOT_DISTINCT")
def qualify(root,pinned_hash,plan327,plan325,plan326,bundles,capture326,
            witness327,pub327,statements,pubkeys):
    root_check(root,pinned_hash)
    if (sha(plan327)!=root["frozen_327_plan_sha256"] or
        digest(pub327.encode())!=root["frozen_327_witness_sha256"] or
        sha(key_roots(bundles))!=root["frozen_key_roots_sha256"]):
        fail("FROZEN_EXTERNAL_ROOT_DISAGREES")
    if (plan327["expected_anchor_sequence"]!=root["highwater_sequence"] or
        plan327["expected_anchor_head_sha256"]!=root["highwater_head_sha256"]):
        fail("HIGHWATER_ROLLBACK_OR_REWRITE")
    if not isinstance(statements,list) or len(statements)!=2 or not isinstance(pubkeys,list) or len(pubkeys)!=2:
        fail("TWO_CUSTODIANS_REQUIRED")
    if [digest(p.encode()) for p in pubkeys]!=root["custodian_public_key_sha256s"]:
        fail("CUSTODIAN_KEYS_NOT_PRECOMMITTED")
    if sha(witness327)!=sha(witness327):fail("UNREACHABLE")  # unused by trust
    nonces=set()
    for index,(statement,pem) in enumerate(zip(statements,pubkeys)):
        body=signed(statement,pem,"CUSTODIAN_"+str(index))
        if (body["root_sha256"]!=pinned_hash or
            body["source327_sha256"]!=sha(plan327) or
            body["key_roots_sha256"]!=root["frozen_key_roots_sha256"] or
            body["sequence"]!=root["highwater_sequence"] or
            body["head_sha256"]!=root["highwater_head_sha256"] or
            body["controller_claim"]!=root["custodian_controller_labels"][index]):
            fail("CUSTODIAN_STATEMENT_BINDING_CHANGED:"+str(index))
        if body["nonce"] in nonces:fail("CUSTODIAN_NONCE_REPLAY")
        nonces.add(body["nonce"])
    prev=verify327(plan327,sha(plan327),plan325,plan326,bundles,capture326,witness327,pub327)
    if prev["rsa_digest_parity_with_supplied_keys"] is not True:
        fail("SOURCE327_RSA_PARITY_MISSING")
    return {**HOLD,"two_signatures_match_precommitted_root":True,
            "root_consistent_with_327":True,"root_sha256":pinned_hash,
            "reasons":["ROOT_IS_CALLER_SUPPLIED_NOT_INDEPENDENTLY_OBSERVED",
                       "DIFFERENT_PUBLIC_KEYS_NOT_DIFFERENT_ADMINISTRATORS",
                       "PRECOMMITTED_ROOT_ORIGIN_AND_WITNESS_CONTROLLER_UNKNOWN",
                       "PHYSICAL_GATE_REMAINS_HOLD"]}
def main():
    p=argparse.ArgumentParser()
    for name in ("root","plan327","plan325","plan326","bundles",
                 "capture326","witness327","public327","statements","custodian-keys"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--root-sha256",required=True)
    args=p.parse_args()
    try:
        def j(name):return json.loads(getattr(args,name.replace("-","_")).read_bytes())
        result=qualify(j("root"),args.root_sha256,j("plan327"),j("plan325"),
                       j("plan326"),j("bundles"),j("capture326"),j("witness327"),
                       args.public327.read_text(),j("statements"),
                       [Path(p).read_text() for p in j("custodian-keys")])
    except (ValueError,KeyError,TypeError,OSError) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:128]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
