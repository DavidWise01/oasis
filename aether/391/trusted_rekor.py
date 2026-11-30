#!/usr/bin/env python3
"""AETHER-391: Bind Rekor signed notes to exact TUF-target bytes and acquisition receipt.
Cryptographic signature success is not independently verified historical custody.
"""
import base64,hashlib,json,re,sys
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"387"))
import rekor_v1
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec,ed25519

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "historical_root_custody_verified":False}
def need(ok,why):
 if not ok:raise ValueError(why)
def sha(v):return hashlib.sha256(v).hexdigest()
def b64(s):
 need(type(s) is str and len(s)<=8192,"BASE64_BOUND")
 try:v=base64.b64decode(s,validate=True)
 except (ValueError,TypeError) as e:raise ValueError("BASE64_INVALID") from e
 need(base64.b64encode(v).decode()==s,"BASE64_NONCANONICAL")
 return v
def utc(s):
 need(type(s) is str and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",s),"UTC_FORMAT")
 try:return datetime.strptime(s,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
 except ValueError as e:raise ValueError("UTC_INVALID") from e
def extract_key(target_bytes,base_url,now_claim):
 need(type(target_bytes) is bytes and 1<=len(target_bytes)<=131072,"TARGET_BOUND")
 try:doc=json.loads(target_bytes)
 except (UnicodeError,ValueError) as e:raise ValueError("TARGET_JSON") from e
 need(type(doc) is dict and type(doc.get("tlogs")) is list and len(doc["tlogs"])<=32,"TLOG_SCHEMA")
 need(type(base_url) is str and base_url=="https://rekor.sigstore.dev","BASE_URL")
 choices=[]
 for entry in doc["tlogs"]:
  if type(entry) is not dict or entry.get("baseUrl")!=base_url:continue
  keyinfo=entry.get("publicKey",{})
  need(type(keyinfo) is dict and type(entry.get("logId")) is dict,"TLOG_KEY_SCHEMA")
  key_der=b64(keyinfo.get("rawBytes"))
  key_id=b64(entry["logId"].get("keyId"))
  need(len(key_id)==32 and hashlib.sha256(key_der).digest()==key_id,"LOG_ID_KEY_BINDING")
  details=keyinfo.get("keyDetails")
  need(details in ("PKIX_ECDSA_P256_SHA_256","PKIX_ED25519"),"KEY_ALGORITHM")
  validity=keyinfo.get("validFor",{})
  need(type(validity) is dict and "start" in validity,"KEY_VALIDITY")
  claimed=utc(now_claim)
  need(utc(validity["start"])<=claimed and ("end" not in validity or claimed<=utc(validity["end"])),"KEY_OUTSIDE_CLAIMED_VALIDITY")
  try:key=serialization.load_der_public_key(key_der)
  except ValueError as e:raise ValueError("KEY_DER") from e
  if details=="PKIX_ECDSA_P256_SHA_256":
   need(isinstance(key,ec.EllipticCurvePublicKey) and isinstance(key.curve,ec.SECP256R1),"KEY_TYPE")
  else:need(isinstance(key,ed25519.Ed25519PublicKey),"KEY_TYPE")
  choices.append((key,key_id,details))
 need(len(choices)==1,"REKOR_KEY_SELECTION")
 return choices[0]
def verify_note(note_bytes,key,algorithm):
 need(type(note_bytes) is bytes and 1<=len(note_bytes)<=8192,"NOTE_BOUND")
 try:note=note_bytes.decode("utf-8")
 except UnicodeError as e:raise ValueError("NOTE_UTF8") from e
 parts=note.split("\n\n")
 need(len(parts)==2 and parts[0].startswith("rekor.sigstore.dev - "),"NOTE_FRAME")
 head=parts[0]+"\n"
 signatures=[line for line in parts[1].split("\n") if line]
 need(len(signatures)==1 and signatures[0].startswith("— rekor.sigstore.dev "),"SIGNATURE_FRAME")
 packed=b64(signatures[0][len("— rekor.sigstore.dev "):])
 need(len(packed)>=5,"SIGNATURE_LENGTH")
 # 4-byte key hint is a selector, NOT a trust root. Verify the full signature.
 signature=packed[4:]
 try:
  if algorithm=="PKIX_ECDSA_P256_SHA_256":key.verify(signature,head.encode(),ec.ECDSA(hashes.SHA256()))
  else:key.verify(signature,head.encode())
 except InvalidSignature as e:raise ValueError("SIGNED_NOTE_INVALID") from e
 return sha(note_bytes)
def verify(target_bytes,receipt,checkpoint_response_bytes,claimed_observed_utc):
 receipt_keys={"classification","tuf_client_executed","target_sha256","target_name",
               "bootstrap_root_sha256","target_bytes","reasons",
               "operational_authority","physical_act_allowed","physical_qualification_percent",
               "independent_custody_verified","trusted_timestamp_verified","historical_finality_verified",
               "rekor_checkpoint_signature_verified"}
 need(type(receipt) is dict and set(receipt)==receipt_keys,"RECEIPT_SCHEMA")
 need(receipt["operational_authority"]=="HOLD" and receipt["physical_act_allowed"] is False
      and receipt["independent_custody_verified"] is False,"RECEIPT_AUTHORITY_CHANGED")
 need(type(receipt["target_bytes"]) is int and receipt["target_bytes"]==len(target_bytes)
      and type(receipt["reasons"]) is list and
      isinstance(receipt["bootstrap_root_sha256"],str) and
      re.fullmatch("[0-9a-f]{64}",receipt["bootstrap_root_sha256"]),"RECEIPT_BINDING")
 need(receipt["classification"]=="TUF_CLIENT_VERIFIED_HOLD" and receipt["tuf_client_executed"] is True,"LIVE_TUF_REQUIRED")
 need(receipt["target_name"]=="trusted_root.json" and receipt["target_sha256"]==sha(target_bytes),"TARGET_RECEIPT_MISMATCH")
 response_result=rekor_v1.verify_raw(checkpoint_response_bytes)
 try:response=json.loads(checkpoint_response_bytes)
 except (ValueError,UnicodeError) as e:raise ValueError("CHECKPOINT_RESPONSE_JSON") from e
 note_bytes=response["signedTreeHead"].encode("utf-8")
 key,key_id,algorithm=extract_key(target_bytes,"https://rekor.sigstore.dev",claimed_observed_utc)
 note_sha=verify_note(note_bytes,key,algorithm)
 return {**HOLD,"classification":"TUF_RECEIPT_BOUND_REKOR_SIGNATURE_HOLD",
         "signature_valid_against_target_key":True,
         "key_selected_from_target":True,
         "target_sha256":sha(target_bytes),"rekor_log_key_id":key_id.hex(),
         "signed_note_sha256":note_sha,"checkpoint_response_sha256":sha(checkpoint_response_bytes),
         "checkpoint_tree_size":response_result["active_checkpoint"]["tree_size"],
         "limitations":["RECEIPT_IS_NOT_CRYPTOGRAPHICALLY_ATTESTED",
                        "TUF_BOOTSTRAP_ROOT_OUTSIDE_CUSTODY_NOT_PROVEN",
                        "OBSERVATION_TIME_IS_CALLER_CLAIM",
                        "NO_HISTORICAL_PUBLICATION_TIMESTAMP"]}
def assess(*args):
 try:return verify(*args)
 except (ValueError,TypeError,KeyError,AttributeError) as e:return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:120]}
