"""AETHER-497 — bytes-to-receipt checkpoint acquisition (offline, fail-closed).

A verifier can bind a ZIP read to Ed25519 proof, but cannot infer remote
custodian independence from caller-owned pins or injected transports.
"""
from dataclasses import dataclass
from hashlib import sha256
import io,json,re,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
HEX=re.compile(r"^[0-9a-f]{64}$")
MAX_BYTES=2*1024*1024
def canonical(v):
 return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
@dataclass(frozen=True)
class Enrollment:
 custodian:str
 host:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def payload(self):
  return {"protocol":"AETHER-497-ENROLL-v1","custodian":self.custodian,"host":self.host,
          "key_id":self.key_id,"public_key":self.public_key.hex()}
 def digest(self):return sha256(canonical(self.payload())).hexdigest()
@dataclass(frozen=True)
class Receipt:
 custodian:str
 host:str
 key_id:str
 artifact_id:int
 zip_sha256:str
 byte_count:int
 frozen_checkpoint:str
 session_id:str
 nonce:str
 socket_peer:str
 tls_verified:bool
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-497-RECEIPT-v1","custodian":self.custodian,
    "host":self.host,"key_id":self.key_id,"artifact_id":self.artifact_id,
    "zip_sha256":self.zip_sha256,"byte_count":self.byte_count,
    "frozen_checkpoint":self.frozen_checkpoint,"session_id":self.session_id,
    "nonce":self.nonce,"socket_peer":self.socket_peer,"tls_verified":self.tls_verified}
@dataclass(frozen=True)
class Readback:
 data:bytes
 receipt:Receipt
 declared_peer:str
 tls_hostname_verified:bool
 proxy_used:bool
 redirected:bool

def result(code,checked=0,checkpoint=None):
 return {"phase":"AETHER-497","classification":code,"signed_readbacks_verified":checked,
   "readback_checkpoint":checkpoint,"live_socket_observed":False,
   "real_original_zip_observed":False,"independent_custody_verified":False,
   "externally_retained_checkpoint_verified":False,"accepted_witnesses":0,
   "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}

def zip_ok(data):
 if not isinstance(data,bytes) or not 0<len(data)<=MAX_BYTES:return False
 try:
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   rows=z.infolist()
   return bool(rows) and len(rows)<=256 and all(
     r.file_size<=MAX_BYTES and not r.flag_bits&1 for r in rows) and z.testzip() is None
 except (zipfile.BadZipFile,ValueError,RuntimeError,NotImplementedError,OSError,OverflowError):
  return False

def qualify(enrollments,challenges,acquire,*,artifact_id,original_zip_sha256,
            frozen_checkpoint,prior_observed_checkpoint=None):
 if (type(artifact_id) is not int or artifact_id<=0 or not all(
   isinstance(v,str) and HEX.fullmatch(v) for v in (original_zip_sha256,frozen_checkpoint))):
  raise ValueError("invalid original commitment")
 if not isinstance(enrollments,(list,tuple)) or len(enrollments)!=2 or not all(isinstance(e,Enrollment) for e in enrollments):
  return result("TWO_CUSTODIANS_REQUIRED_HOLD")
 for e in enrollments:
  if (not all(isinstance(v,str) and v for v in (e.custodian,e.host,e.key_id))
      or not isinstance(e.public_key,bytes) or len(e.public_key)!=32
      or e.enrollment_sha256!=e.digest()):
   return result("INVALID_ENROLLMENT_HOLD")
 if any(getattr(enrollments[0],field)==getattr(enrollments[1],field) for field in ("custodian","host","key_id","public_key")):
  return result("CLONED_CUSTODIAN_OR_KEY_HOLD")
 if (not isinstance(challenges,dict) or set(challenges)!={e.custodian for e in enrollments}
    or not all(isinstance(v,tuple) and len(v)==2 and all(
      isinstance(t,str) and len(t)>=16 for t in v) for v in challenges.values())
    or len({v[1] for v in challenges.values()})!=2):
  return result("MISSING_OR_REPLAYED_CHALLENGES_HOLD")
 if not callable(acquire):return result("ACQUISITION_NOT_CONFIGURED_HOLD")
 checked=0;prior=None
 for e in enrollments:
  session,nonce=challenges[e.custodian]
  try:rb=acquire(e,session,nonce)
  except Exception:return result("ACQUISITION_INTERRUPTED_HOLD",checked)
  if not isinstance(rb,Readback):return result("INVALID_READBACK_HOLD",checked)
  if (rb.redirected is not False or rb.proxy_used is not False
      or rb.tls_hostname_verified is not True):
   return result("TLS_OR_REDIRECT_REFUSAL_HOLD",checked)
  if not zip_ok(rb.data):return result("ZIP_INVALID_OR_TRUNCATED_HOLD",checked)
  archive_hash=sha256(rb.data).hexdigest()
  if archive_hash!=original_zip_sha256:return result("ORIGINAL_ZIP_BYTES_FORK_HOLD",checked)
  if prior is not None and rb.data!=prior:return result("INCONSISTENT_ACQUIRED_BYTES_HOLD",checked)
  prior=rb.data
  r=rb.receipt
  if not isinstance(r,Receipt):return result("SIGNED_RECEIPT_MISSING_HOLD",checked)
  if (r.custodian,r.host,r.key_id)!=(e.custodian,e.host,e.key_id):
   return result("CUSTODIAN_IDENTITY_FORK_HOLD",checked)
  if (r.artifact_id!=artifact_id or r.zip_sha256!=archive_hash or
      type(r.byte_count) is not int or r.byte_count!=len(rb.data) or
      r.frozen_checkpoint!=frozen_checkpoint):
   return result("RECEIPT_ANCESTRY_FORK_HOLD",checked)
  if (r.session_id,r.nonce)!=(session,nonce):
   return result("RECEIPT_NONCE_REPLAY_HOLD",checked)
  if (not isinstance(rb.declared_peer,str) or not rb.declared_peer
      or r.socket_peer!=rb.declared_peer or r.tls_verified is not True):
   return result("RECEIPT_SOCKET_CLAIM_FORK_HOLD",checked)
  try:
   Ed25519PublicKey.from_public_bytes(e.public_key).verify(r.signature,canonical(r.payload()))
  except (InvalidSignature,ValueError,TypeError,AttributeError):
   return result("RECEIPT_SIGNATURE_INVALID_HOLD",checked)
  checked+=1
 observed=sha256(canonical({"protocol":"AETHER-497-CHECKPOINT-v1",
   "original_zip_sha256":original_zip_sha256,"frozen_checkpoint":frozen_checkpoint,
   "artifact_id":artifact_id,"readback_count":checked})).hexdigest()
 if prior_observed_checkpoint is not None and observed!=prior_observed_checkpoint:
  return result("PRIOR_ACQUISITION_CHECKPOINT_FORK_HOLD",checked,observed)
 return result("SIGNED_BYTE_RECEIPTS_CUSTODY_UNPROVEN_HOLD",checked,observed)
