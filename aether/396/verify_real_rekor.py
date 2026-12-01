#!/usr/bin/env python3
"""AETHER-396-RS: verify actual Rekor v1 signed checkpoint against observed Sigstore key.
Real cryptographic verification; not a complete TUF verification or historical timestamp.
"""
import argparse,base64,hashlib,json,re,sys
from pathlib import Path
from datetime import datetime,timezone
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"387"))
import rekor_v1

HERE=Path(__file__).resolve().parent
TARGET_PATH=HERE/"evidence"/"sigstore-trusted-root-observed.json"
CHECKPOINT_PATH=HERE.parent/"395/evidence/rekor-v1-observed-20261130.json"
TARGET_BLOB_SHA1="effb0a19e6a0b3f69b3f0a2c72b5c2a02a0ddeea"
CHECKPOINT_BLOB_SHA1="a536790f440c772442e40041e0df42be1577b8ab"
LOG_URL="https://rekor.sigstore.dev"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "tuf_chain_verified":False,"independent_key_provenance_verified":False}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def blob_sha(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def decode(s):
 need(type(s) is str and len(s)<=4096,"BASE64_BOUND")
 try:out=base64.b64decode(s,validate=True)
 except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
 need(base64.b64encode(out).decode()==s,"BASE64_NONCANONICAL")
 return out
def key_from_target(raw):
 need(type(raw) is bytes and 1<=len(raw)<=131072,"TRUST_TARGET_BOUND")
 try:doc=json.loads(raw)
 except (ValueError,UnicodeError) as e:raise ValueError("TRUST_TARGET_JSON") from e
 need(type(doc) is dict and type(doc.get("tlogs")) is list and len(doc["tlogs"])<=32,"TLOG_SCHEMA")
 choices=[item for item in doc["tlogs"] if type(item) is dict and item.get("baseUrl")==LOG_URL]
 need(len(choices)==1,"REKOR_KEY_SELECTION")
 tlog=choices[0]
 need(tlog.get("hashAlgorithm")=="SHA2_256","LOG_HASH_ALGORITHM")
 info=tlog.get("publicKey")
 need(type(info) is dict and info.get("keyDetails")=="PKIX_ECDSA_P256_SHA_256","LOG_KEY_ALGORITHM")
 der=decode(info.get("rawBytes"))
 claimed_id=decode(tlog.get("logId",{}).get("keyId"))
 need(len(claimed_id)==32 and hashlib.sha256(der).digest()==claimed_id,"LOG_KEY_ID_MISMATCH")
 try:key=serialization.load_der_public_key(der)
 except ValueError as e:raise ValueError("LOG_KEY_PARSE") from e
 need(isinstance(key,ec.EllipticCurvePublicKey) and isinstance(key.curve,ec.SECP256R1),"KEY_TYPE")
 return key,claimed_id,info.get("validFor",{})
def verify(target_raw,checkpoint_raw,*,enforce_source_blobs=True):
 need(type(checkpoint_raw) is bytes and 1<=len(checkpoint_raw)<=16384,"CHECKPOINT_BOUND")
 if enforce_source_blobs:
  need(blob_sha(target_raw)==TARGET_BLOB_SHA1,"TARGET_SOURCE_CHANGED")
  need(blob_sha(checkpoint_raw)==CHECKPOINT_BLOB_SHA1,"CHECKPOINT_SOURCE_CHANGED")
 parsed=rekor_v1.verify_raw(checkpoint_raw)
 checkpoint=json.loads(checkpoint_raw)
 key,log_id,validity=key_from_target(target_raw)
 note=checkpoint["signedTreeHead"]
 parts=note.split("\n\n")
 need(len(parts)==2 and parts[0].startswith("rekor.sigstore.dev - "),"SIGNED_NOTE_FRAME")
 message=(parts[0]+"\n").encode("utf-8")
 lines=[line for line in parts[1].split("\n") if line]
 need(len(lines)==1 and lines[0].startswith("— rekor.sigstore.dev "),"SIGNED_NOTE_SIGNATURES")
 packed=decode(lines[0][len("— rekor.sigstore.dev "):])
 need(len(packed)>=5,"SIGNATURE_LENGTH")
 # Four-byte key hint in C2SP signed-note signature is checked against the
 # selected public-key identity. It is not itself a trust bootstrap.
 need(packed[:4]==log_id[:4],"SIGNATURE_KEY_HINT_MISMATCH")
 try:key.verify(packed[4:],message,ec.ECDSA(hashes.SHA256()))
 except InvalidSignature as e:raise ValueError("REKOR_SIGNATURE_INVALID") from e
 return {**HOLD,"classification":"REAL_REKOR_SIGNATURE_VALID_HOLD",
         "cryptographic_signature_valid_against_published_key":True,
         "published_key_sha256":sha(target_raw),"checkpoint_sha256":sha(checkpoint_raw),
         "key_id":log_id.hex(),"tree_size":parsed["active_checkpoint"]["tree_size"],
         "tree_id":parsed["active_checkpoint"]["tree_id"],
         "merkle_root":parsed["active_checkpoint"]["root_sha256"],
         "public_key_valid_from_claim":validity.get("start"),
         "limits":["PUBLISHED_TARGET_NOT_TUF_CHAIN_AUTHENTICATED",
                   "SOURCE_COMMIT_NOT_OUTSIDE_HISTORICAL_CUSTODY",
                   "SIGNED_TREE_HEAD_HAS_NO_TRUSTED_PUBLICATION_TIME"]}
def assess(*args,**kwargs):
 try:return verify(*args,**kwargs)
 except (ValueError,TypeError,KeyError,AttributeError,OSError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:160]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--target",type=Path,default=TARGET_PATH)
 p.add_argument("--checkpoint",type=Path,default=CHECKPOINT_PATH)
 args=p.parse_args()
 result=assess(args.target.read_bytes(),args.checkpoint.read_bytes())
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"]=="REAL_REKOR_SIGNATURE_VALID_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
