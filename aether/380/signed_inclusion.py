#!/usr/bin/env python3
"""AETHER-380-RS: RFC6962-style Merkle inclusion + Ed25519 signed root.
No external root custody or authenticated historical publication. Always HOLD.
"""
import base64,hashlib,json,re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from cryptography.exceptions import InvalidSignature

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "external_root_authenticated":False}
def canonical(x):
 return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def need(b,why):
 if not b:raise ValueError(why)
def exact(x,keys,why):need(isinstance(x,dict) and set(x)==set(keys),why)
def hex64(x):return isinstance(x,str) and re.fullmatch(r"[a-f0-9]{64}",x) is not None
def leaf_hash(data):return hashlib.sha256(b"\x00"+data).digest()
def node_hash(a,b):return hashlib.sha256(b"\x01"+a+b).digest()
def decode64(s,limit):
 need(isinstance(s,str) and len(s)<=4*((limit+2)//3),"BASE64_BOUND")
 try:d=base64.b64decode(s,validate=True)
 except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
 need(len(d)<=limit and base64.b64encode(d).decode()==s,"BASE64_NONCANONICAL")
 return d
def inclusion(leaf,index,size,path):
 """Bounded RFC6962 audit path, handling non-perfect trees."""
 need(type(size) is int and 1<=size<=4096 and type(index) is int and 0<=index<size,"TREE_POSITION")
 need(isinstance(path,list) and len(path)<=13,"PROOF_BOUND")
 fn=index;sn=size-1;v=leaf_hash(leaf)
 for hexval in path:
  need(hex64(hexval),"PROOF_HASH")
  sibling=bytes.fromhex(hexval)
  need(sn>0,"PROOF_OVERLONG")
  if fn%2==1 or fn==sn:
   v=node_hash(sibling,v)
   while fn%2==0 and fn!=0:
    fn//=2;sn//=2
  else:v=node_hash(v,sibling)
  fn//=2;sn//=2
 need(sn==0,"PROOF_INCOMPLETE")
 return v.hex()
def verify(trust,fixed_trust_sha,record):
 exact(trust,{"schema","log_id","key_pem","key_sha256","minimum_tree_size",
              "historical_root_sha256"},"TRUST_SCHEMA")
 need(trust["schema"]=="AETHER-380/trust-v1" and hex64(fixed_trust_sha)
      and sha(canonical(trust))==fixed_trust_sha,"TRUST_PIN_CHANGED")
 need(isinstance(trust["log_id"],str) and len(trust["log_id"])>=4,"LOG_ID")
 pem=trust["key_pem"]
 need(isinstance(pem,str) and sha(pem.encode())==trust["key_sha256"],"KEY_PIN_CHANGED")
 try:key=load_pem_public_key(pem.encode())
 except (ValueError,TypeError) as e:raise ValueError("KEY_INVALID") from e
 need(isinstance(key,Ed25519PublicKey),"KEY_TYPE")
 need(type(trust["minimum_tree_size"]) is int and 1<=trust["minimum_tree_size"]<=4096,"TREE_MIN")
 need(hex64(trust["historical_root_sha256"]),"ROOT_PIN")
 exact(record,{"schema","checkpoint","leaf_b64","leaf_index","audit_path"},"RECORD_SCHEMA")
 need(record["schema"]=="AETHER-380/proof-v1","RECORD_VERSION")
 ck=record["checkpoint"]
 exact(ck,{"schema","log_id","root_sha256","tree_size","issued_utc_claim","signature_b64"},"CHECKPOINT_SCHEMA")
 need(ck["schema"]=="AETHER-380/checkpoint-v1" and ck["log_id"]==trust["log_id"],"CHECKPOINT_ID")
 need(type(ck["tree_size"]) is int and
      trust["minimum_tree_size"]<=ck["tree_size"]<=4096,"TREE_SIZE")
 need(hex64(ck["root_sha256"]) and ck["root_sha256"]==trust["historical_root_sha256"],"ROOT_MISMATCH")
 need(isinstance(ck["issued_utc_claim"],str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",ck["issued_utc_claim"]) is not None,"TIME_CLAIM")
 try:sig=decode64(ck["signature_b64"],64)
 except ValueError as e:raise ValueError("SIGNATURE_FORMAT") from e
 need(len(sig)==64,"SIGNATURE_LENGTH")
 try:key.verify(sig,canonical({k:v for k,v in ck.items() if k!="signature_b64"}))
 except InvalidSignature as e:raise ValueError("SIGNATURE_INVALID") from e
 leaf=decode64(record["leaf_b64"],65536)
 computed=inclusion(leaf,record["leaf_index"],ck["tree_size"],record["audit_path"])
 need(computed==ck["root_sha256"],"INCLUSION_MISMATCH")
 return {**HOLD,"classification":"SIGNED_INCLUSION_CONSISTENT_HOLD",
         "signature_valid_against_caller_pinned_key":True,
         "inclusion_proof_valid":True,"leaf_sha256":sha(leaf),
         "reasons":["TRUST_KEY_PROVENANCE_NOT_EXTERNAL","NO_VERIFIED_PUBLICATION_TIME",
                    "ANCHOR_CUSTODY_NOT_INDEPENDENTLY_ESTABLISHED"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
