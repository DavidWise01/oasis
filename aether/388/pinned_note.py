#!/usr/bin/env python3
"""AETHER-388-RS — verify Rekor signed-note crypto against an out-of-band pinned key.
A key SHA pin is NOT a verified Sigstore TUF metadata chain. Always HOLD.
"""
import base64,hashlib,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec,ed25519
from cryptography.hazmat.primitives.serialization import load_pem_public_key
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"387"))
import rekor_v1

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "independently_trusted_key_verified":False,"tuf_chain_verified":False}
def digest(data):return hashlib.sha256(data).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def require(ok,reason):
 if not ok:raise ValueError(reason)
def exact(obj,keys,reason):require(type(obj) is dict and set(obj)==set(keys),reason)
def h64(s):return isinstance(s,str) and re.fullmatch(r"[a-f0-9]{64}",s) is not None
def decode(s,limit):
 require(isinstance(s,str) and len(s)<=4*((limit+2)//3),"BASE64_LIMIT")
 try:raw=base64.b64decode(s,validate=True)
 except (TypeError,ValueError) as exc:raise ValueError("BASE64_INVALID") from exc
 require(len(raw)<=limit and base64.b64encode(raw).decode()==s,"BASE64_NOT_CANONICAL")
 return raw
def check_signature(note,pem,algorithm):
 require(isinstance(note,str),"NOTE_TYPE")
 lines=note.split("\n\n")
 require(len(lines)==2 and lines[0].startswith("rekor.sigstore.dev - ") and lines[1].startswith("— rekor.sigstore.dev "),"NOTE_FRAME")
 msg=(lines[0]+"\n").encode()
 signatures=[s for s in lines[1].split("\n") if s]
 require(len(signatures)==1 and signatures[0].startswith("— rekor.sigstore.dev "),"SIGNATURE_LINES")
 sigbytes=decode(signatures[0].split(" ",2)[2],1024)
 require(len(sigbytes)>=5,"SIGNATURE_ENVELOPE")
 # Signed-note signatures contain a 4-byte key hint followed by the raw signature.
 # The hint is not treated as a trust root; provenance comes from the key's external pin.
 signature=sigbytes[4:]
 try:key=load_pem_public_key(pem.encode())
 except (TypeError,ValueError) as exc:raise ValueError("KEY_PARSE") from exc
 try:
  if algorithm=="ECDSA_P256_SHA256":
   require(isinstance(key,ec.EllipticCurvePublicKey) and isinstance(key.curve,ec.SECP256R1),"KEY_ALGORITHM")
   key.verify(signature,msg,ec.ECDSA(hashes.SHA256()))
  elif algorithm=="ED25519":
   require(isinstance(key,ed25519.Ed25519PublicKey),"KEY_ALGORITHM")
   key.verify(signature,msg)
  else:raise ValueError("KEY_ALGORITHM")
 except InvalidSignature as exc:raise ValueError("CHECKPOINT_SIGNATURE_INVALID") from exc
 return True
def verify(response_bytes,trust,fixed_trust_sha256,expected_response_sha256=None):
 exact(trust,{"schema","issuer_claim","key_pem","key_sha256","algorithm",
              "tuf_target_sha256","tuf_target_b64"},"TRUST_SCHEMA")
 require(trust["schema"]=="AETHER-388/pinned-key-v1" and h64(fixed_trust_sha256)
         and digest(canonical(trust))==fixed_trust_sha256,"TRUST_PIN_CHANGED")
 require(trust["issuer_claim"]=="sigstore-tuf-rekor","ISSUER_CLAIM")
 require(isinstance(trust["key_pem"],str) and len(trust["key_pem"])<=4096
         and digest(trust["key_pem"].encode())==trust["key_sha256"],"KEY_PIN_CHANGED")
 target=decode(trust["tuf_target_b64"],65536)
 require(h64(trust["tuf_target_sha256"]) and digest(target)==trust["tuf_target_sha256"],"TUF_TARGET_HASH_CHANGED")
 # Target bytes are checked for exact consistency, not for TUF root/targets signatures.
 try:target_obj=json.loads(target)
 except (UnicodeError,ValueError) as exc:raise ValueError("TUF_TARGET_JSON_INVALID") from exc
 require(type(target_obj) is dict,"TUF_TARGET_SCHEMA")
 parsed=rekor_v1.verify_raw(response_bytes,expected_response_sha256)
 try:response=json.loads(response_bytes)
 except (UnicodeError,ValueError) as exc:raise ValueError("RESPONSE_JSON") from exc
 require(check_signature(response["signedTreeHead"],trust["key_pem"],trust["algorithm"]),"SIGNATURE_INVALID")
 return {**HOLD,"classification":"PINNED_KEY_SIGNATURE_VALID_HOLD",
         "signed_note_valid_against_caller_pin":True,
         "rekor_structure_valid":True,
         "response_sha256":digest(response_bytes),
         "reasons":["TUF_TARGET_HASH_ONLY_NOT_TUF_CHAIN",
                    "PIN_CUSTODY_AND_SIGNING_KEY_PROVENANCE_UNVERIFIED",
                    "SIGNED_NOTE_HAS_NO_AUTHENTICATED_HISTORICAL_TIMESTAMP"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as exc:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(exc)[:120]}
