#!/usr/bin/env python3
"""AETHER-397: offline Sigstore TUF root 10->16 verification from GitHub-observed bytes.
No live updater transport, independent bootstrap custody, or historic trusted time.
"""
import hashlib,json,re,sys
from datetime import datetime,timezone
from pathlib import Path
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec,ed25519,rsa,padding
from cryptography.exceptions import InvalidSignature

HERE=Path(__file__).resolve().parent
INITIAL=HERE.parent/"393/evidence/sigstore-root-history-10.json"
SOURCE=HERE/"evidence"
HOLD=dict(operational_authority="HOLD",physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False,
 bootstrap_independently_trusted=False)
def fail(unless,msg):
 if not unless:raise ValueError(msg)
def digest(data):return hashlib.sha256(data).hexdigest()
def canonical(data):return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def read(path,limit=131072):
 raw=Path(path).read_bytes()
 fail(0<len(raw)<=limit,"BYTE_BOUND")
 try:obj=json.loads(raw)
 except (UnicodeError,ValueError) as e:raise ValueError("JSON_INVALID") from e
 fail(type(obj) is dict and type(obj.get("signed")) is dict and type(obj.get("signatures")) is list,"TUF_ENVELOPE")
 return raw,obj
def utc(value):
 fail(type(value) is str and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",value),"TIME_FORMAT")
 return datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
def verify_role(meta,root,role):
 signed=meta["signed"];keys=root["keys"];access=root["roles"].get(role)
 fail(type(access) is dict and type(access.get("threshold")) is int,"ROLE_MISSING")
 assigned=access.get("keyids")
 fail(type(assigned) is list and len(set(assigned))==len(assigned)
      and 1<=access["threshold"]<=len(assigned),"ROLE_THRESHOLD")
 accepted=set()
 for entry in meta["signatures"]:
  fail(type(entry) is dict and "keyid" in entry and "sig" in entry,"SIGNATURE_SCHEMA")
  keyid=entry["keyid"]
  if keyid not in assigned or keyid in accepted:continue
  definition=keys.get(keyid)
  fail(type(definition) is dict,"ROOT_KEY_MISSING")
  try:
   key=serialization.load_pem_public_key(definition["keyval"]["public"].encode())
   sig=bytes.fromhex(entry["sig"])
   if definition.get("scheme")=="ecdsa-sha2-nistp256":
    fail(isinstance(key,ec.EllipticCurvePublicKey) and isinstance(key.curve,ec.SECP256R1),"KEY_TYPE")
    key.verify(sig,canonical(signed),ec.ECDSA(hashes.SHA256()))
   elif definition.get("scheme")=="ed25519":
    fail(isinstance(key,ed25519.Ed25519PublicKey),"KEY_TYPE")
    key.verify(sig,canonical(signed))
   elif definition.get("scheme")=="rsassa-pss-sha256":
    fail(isinstance(key,rsa.RSAPublicKey),"KEY_TYPE")
    key.verify(sig,canonical(signed),padding.PSS(mgf=padding.MGF1(hashes.SHA256()),salt_length=hashes.SHA256().digest_size),hashes.SHA256())
   else:raise ValueError("KEY_SCHEME_UNSUPPORTED")
  except (InvalidSignature,ValueError,KeyError,TypeError):
   continue
  accepted.add(keyid)
 fail(len(accepted)>=access["threshold"],"SIGNATURE_THRESHOLD_"+role.upper())
 return len(accepted)
def metadata_ref(parent,name,raw,expected_version):
 meta=parent["signed"]["meta"].get(name)
 fail(type(meta) is dict and type(meta.get("version")) is int and meta["version"]==expected_version,"REFERENCE_VERSION_"+name)
 if "length" in meta:fail(type(meta["length"]) is int and len(raw)==meta["length"],"REFERENCE_LENGTH_"+name)
 if "hashes" in meta:
  hashes_obj=meta["hashes"]
  fail(type(hashes_obj) is dict and hashes_obj.get("sha256")==digest(raw),"REFERENCE_HASH_"+name)
def check(now="2026-11-30T23:00:00Z",file_root=INITIAL,evidence=SOURCE):
 now_dt=utc(now)
 raw_old,old=read(file_root)
 fail(old["signed"].get("_type")=="root" and old["signed"].get("version")==10,"BOOTSTRAP_ROOT_VERSION")
 verify_role(old,old["signed"],"root")
 chain=[{"version":10,"sha256":digest(raw_old)}]
 for number in range(11,17):
  raw,updated=read(Path(evidence)/(str(number)+".root.json"))
  fail(updated["signed"].get("_type")=="root" and updated["signed"].get("version")==number,"ROOT_SEQUENCE")
  verify_role(updated,old["signed"],"root")
  verify_role(updated,updated["signed"],"root")
  chain.append({"version":number,"sha256":digest(raw)})
  old=updated
 root=old["signed"]
 fail(utc(root["expires"])>now_dt,"CURRENT_ROOT_EXPIRED")
 latest_raw,latest=read(Path(evidence)/"root.json")
 fail(latest_raw==raw,"CURRENT_ROOT_FORK")
 records={}
 for role in ("timestamp","snapshot","targets"):
  record,parsed=read(Path(evidence)/(role+".json"))
  fail(parsed["signed"].get("_type")==role,"ROLE_TYPE_"+role)
  fail(utc(parsed["signed"]["expires"])>now_dt,"EXPIRED_"+role)
  verify_role(parsed,root,role)
  records[role]=(record,parsed)
 timestamp=records["timestamp"][1];snapshot=records["snapshot"][1];targets=records["targets"][1]
 metadata_ref(timestamp,"snapshot.json",records["snapshot"][0],snapshot["signed"]["version"])
 metadata_ref(snapshot,"targets.json",records["targets"][0],targets["signed"]["version"])
 actual_target=(Path(evidence)/"trusted_root.json").read_bytes()
 info=targets["signed"]["targets"].get("trusted_root.json")
 fail(type(info) is dict,"TRUSTED_ROOT_TARGET_MISSING")
 fail(type(info.get("length")) is int and info["length"]==len(actual_target),"TARGET_LENGTH")
 fail(type(info.get("hashes")) is dict and info["hashes"].get("sha256")==digest(actual_target),"TARGET_DIGEST")
 parsed=json.loads(actual_target)
 fail(type(parsed) is dict and type(parsed.get("tlogs")) is list,"TRUSTED_ROOT_SCHEMA")
 return {**HOLD,"classification":"PUBLISHED_TUF_CHAIN_SIGNATURES_VALID_HOLD",
  "root_rotation_signatures_valid":True,"top_level_role_signatures_valid":True,
  "published_target_authenticated_to_candidate_root":True,
  "root_versions":[v["version"] for v in chain],
  "target_sha256":digest(actual_target),
  "timestamp_version":timestamp["signed"]["version"],
  "snapshot_version":snapshot["signed"]["version"],
  "targets_version":targets["signed"]["version"],
  "limitations":["INITIAL_ROOT_V10_PIN_NOT_INDEPENDENTLY_ESTABLISHED",
   "GITHUB_METADATA_COPIES_ARE_NOT_A_LIVE_TUF_REFRESH",
   "VALIDITY_TIME_USES_CALLER_CLOCK_NOT_TRUSTED_TIMESTAMP"]}
def assess(*args,**kwargs):
 try:return check(*args,**kwargs)
 except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:180]}
if __name__=="__main__":
 result=assess()
 print(json.dumps(result,sort_keys=True))
 raise SystemExit(0 if result["classification"]=="PUBLISHED_TUF_CHAIN_SIGNATURES_VALID_HOLD" else 1)
