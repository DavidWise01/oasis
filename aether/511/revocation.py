"""AETHER-511: signed revocation and frozen-checkpoint challenge (offline).

Every output is HOLD. Locally signed checkpoint receipts, including a distinct
anchor key, do NOT demonstrate separately administered external retention.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"510"))
from succession import replay as scan510,Operator,GAPS,ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
LINE_MAX=16384
SOURCE_MAX=CAP*LINE_MAX
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def hold(code,n=0,tip=ZERO,revoked=0,forks=0):
 return {"phase":"AETHER-511","classification":code,"records":n,"head":tip,
 "revoked_keys":revoked,"retained_forks":forks,
 "independent_anchor_custody_verified":False,"externally_acquired_receipts":0,
 "original_444_zip_observed":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Anchor:
 identity:str
 domain:str
 public_key:bytes
 enrollment_sha256:str
 def pin(self):return digest({"protocol":"AETHER-511-ANCHOR-v1",
   "identity":self.identity,"domain":self.domain,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Receipt:
 operator:str
 key_id:str
 event:str
 epoch:str
 nonce:str
 source_tip:str
 source_count:int
 source_sha256:str
 original_sha256:str
 frozen_sha256:str
 anchor_identity:str
 operator_signature:bytes
 anchor_signature:bytes
 def payload(self):
  return {"protocol":"AETHER-511-RECEIPT-v1","operator":self.operator,
  "key_id":self.key_id,"event":self.event,"epoch":self.epoch,"nonce":self.nonce,
  "source_tip":self.source_tip,"source_count":self.source_count,
  "source_sha256":self.source_sha256,"original_sha256":self.original_sha256,
  "frozen_sha256":self.frozen_sha256,"anchor_identity":self.anchor_identity}
 def anchor_payload(self):return {"protocol":"AETHER-511-ANCHOR-CHALLENGE-v1",
  "claim":self.payload(),"operator_signature_sha256":sha256(self.operator_signature).hexdigest()}
def validate_pins(operators,anchor):
 return (isinstance(operators,(tuple,list)) and len(operators)==2 and
    all(isinstance(o,Operator) and isinstance(o.public_key,bytes) and len(o.public_key)==32
      and o.enrollment_sha256==o.enrollment() for o in operators)
    and len({o.identity for o in operators})==2
    and len({o.public_key for o in operators})==2
    and isinstance(anchor,Anchor) and isinstance(anchor.public_key,bytes)
    and len(anchor.public_key)==32 and anchor.enrollment_sha256==anchor.pin()
    and anchor.public_key not in {o.public_key for o in operators}
    and anchor.identity not in {o.identity for o in operators})
def verify(r,operators,anchor,original,frozen):
 if not isinstance(r,Receipt):return False
 op=next((o for o in operators if o.identity==r.operator),None)
 if op is None or r.key_id!=op.key_id or r.anchor_identity!=anchor.identity:return False
 if (r.event not in ("CHECKPOINT","REVOKE") or
   not isinstance(r.epoch,str) or len(r.epoch)<8 or
   not isinstance(r.nonce,str) or len(r.nonce)<24 or
   type(r.source_count) is not int or r.source_count<1 or
   not all(isinstance(v,str) and HEX.fullmatch(v) for v in (r.source_tip,r.source_sha256)) or
   r.original_sha256!=original or r.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(op.public_key).verify(r.operator_signature,canonical(r.payload()))
  Ed25519PublicKey.from_public_bytes(anchor.public_key).verify(r.anchor_signature,canonical(r.anchor_payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def scan(data,operators,anchor,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("INTERRUPTED_RECEIPT_JOURNAL_HOLD")
 lines=data[:-1].split(b"\n") if data else []
 if len(lines)>CAP:raise Quarantine("RECEIPT_CAPACITY_HOLD")
 head=ZERO;revoked=set();epochs=set();nonces=set();forks=0
 old_count=0;old_tip=ZERO
 fields={"protocol","operator","key_id","event","epoch","nonce","source_tip","source_count","source_sha256","original_sha256","frozen_sha256","anchor_identity"}
 for index,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_RECEIPT_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","receipt","operator_signature_hex","anchor_signature_hex","digest"}:
    raise ValueError("record shape")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("RECEIPT_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("RECEIPT_PARENT_FORK_HOLD")
   payload=row["receipt"]
   if not isinstance(payload,dict) or set(payload)!=fields or payload["protocol"]!="AETHER-511-RECEIPT-v1":raise ValueError("payload")
   r=Receipt(**{k:v for k,v in payload.items() if k!="protocol"},
     operator_signature=bytes.fromhex(row["operator_signature_hex"]),
     anchor_signature=bytes.fromhex(row["anchor_signature_hex"]))
   if not verify(r,operators,anchor,original,frozen):
    raise Quarantine("INVALID_HISTORICAL_CUSTODY_SIGNATURE_HOLD")
   if (r.operator,r.epoch) in epochs or r.nonce in nonces:
    raise Quarantine("CONSUMED_HISTORICAL_RECEIPT_CHALLENGE_HOLD")
   if r.operator in revoked:
    raise Quarantine("REVOKED_OPERATOR_RESURRECTION_HOLD")
   if r.source_count<old_count:
    raise Quarantine("SOURCE_COUNT_ROLLBACK_HOLD")
   kind=row["kind"]
   if kind not in ("CHECKPOINT","REVOKE","FORK"):raise ValueError("kind")
   if kind=="FORK":forks+=1
   else:
    if kind!=r.event:raise Quarantine("EVENT_KIND_SUBSTITUTION_HOLD")
    if r.source_count==old_count and old_count and r.source_tip!=old_tip:
     raise Quarantine("FROZEN_SOURCE_TIP_FORK_HOLD")
    if kind=="REVOKE":
     revoked.add(r.operator)
    old_count=r.source_count;old_tip=r.source_tip
   body={k:row[k] for k in ("index","previous","kind","receipt","operator_signature_hex","anchor_signature_hex")}
   if digest(body)!=row["digest"]:raise Quarantine("RECEIPT_DIGEST_FORK_HOLD")
   head=row["digest"];epochs.add((r.operator,r.epoch));nonces.add(r.nonce)
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_RECEIPT_JOURNAL_HOLD")
 return len(lines),head,revoked,epochs,nonces,forks,old_count,old_tip
class RevocationLedger:
 def __init__(self,path,operators,anchor,initial_cert_pins,*,original_sha256,frozen_sha256):
  if (not validate_pins(operators,anchor) or not isinstance(initial_cert_pins,dict) or
      set(initial_cert_pins)!={o.identity for o in operators} or
      len(set(initial_cert_pins.values()))!=2 or
      not all(isinstance(v,str) and HEX.fullmatch(v) for v in initial_cert_pins.values()) or
      not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_sha256,frozen_sha256))):
   raise ValueError("untrusted frozen custody enrollment")
  self.path=Path(path);self.operators=tuple(operators);self.anchor=anchor
  self.pins=dict(initial_cert_pins);self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE_MAX:raise Quarantine("RECEIPT_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<size:
   b=os.read(fd,min(65536,size-len(buf)))
   if not b:raise Quarantine("INTERRUPTED_RECEIPT_READ_HOLD")
   buf.extend(b)
  return bytes(buf)
 def _run(self,receipt=None,source=None,*,expected_head=None,expected_source_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if receipt is not None else fcntl.LOCK_SH)
   n,head,revoked,epochs,nonces,forks,prior_count,prior_tip=scan(
     self._read(fd),self.operators,self.anchor,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("EXPECTED_RECEIPT_HEAD_FORK_HOLD",n,head,len(revoked),forks)
   if receipt is None:return hold("RETAINED_CUSTODY_FORK_HOLD" if forks else "LOCAL_RECEIPT_PARITY_HOLD",n,head,len(revoked),forks)
   if expected_head is None:return hold("EXPECTED_RECEIPT_HEAD_REQUIRED_HOLD",n,head,len(revoked),forks)
   if n>=CAP:return hold("RECEIPT_CAPACITY_HOLD",n,head,len(revoked),forks)
   if not isinstance(source,bytes) or not 0<len(source)<=SOURCE_MAX:
    return hold("FROZEN_PIN_SOURCE_BYTES_REQUIRED_HOLD",n,head,len(revoked),forks)
   try:source_count,source_tip,*_=scan510(source,self.operators,self.pins,self.original,self.frozen)
   except Exception:return hold("CORRUPTED_PIN_SOURCE_HOLD",n,head,len(revoked),forks)
   if expected_source_head is not None and source_tip!=expected_source_head:
    return hold("CLAIMED_EXTERNAL_SOURCE_ANCHOR_FORK_HOLD",n,head,len(revoked),forks)
   if not verify(receipt,self.operators,self.anchor,self.original,self.frozen):
    return hold("INVALID_OPERATOR_OR_ANCHOR_SIGNATURE_HOLD",n,head,len(revoked),forks)
   if receipt.operator in revoked:return hold("REVOKED_OPERATOR_RESURRECTION_HOLD",n,head,len(revoked),forks)
   if (receipt.operator,receipt.epoch) in epochs or receipt.nonce in nonces:
    return hold("CONSUMED_RECEIPT_CHALLENGE_HOLD",n,head,len(revoked),forks)
   if source_count<prior_count:return hold("PIN_SOURCE_ROLLBACK_HOLD",n,head,len(revoked),forks)
   if prior_count:
    lines=source[:-1].split(b"\n")
    if len(lines)<prior_count or json.loads(lines[prior_count-1])["digest"]!=prior_tip:
     return hold("PIN_SOURCE_ANCESTRY_FORK_HOLD",n,head,len(revoked),forks)
   match=(receipt.source_count==source_count and receipt.source_tip==source_tip
      and receipt.source_sha256==sha256(source).hexdigest())
   kind=receipt.event if match else "FORK"
   body={"index":n,"previous":head,"kind":kind,"receipt":receipt.payload(),
      "operator_signature_hex":receipt.operator_signature.hex(),
      "anchor_signature_hex":receipt.anchor_signature.hex()}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return hold("INVALID_RECEIPT_LINE_HOLD",n,head,len(revoked),forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_RECEIPT_WRITE_HOLD",n,head,len(revoked),forks)
   os.fsync(fd)
   return hold("RETAINED_CUSTODY_FORK_HOLD" if kind=="FORK" else
     "LOCALLY_SIGNED_REVOCATION_CUSTODY_UNPROVEN_HOLD" if kind=="REVOKE" else
     "LOCALLY_SIGNED_CHECKPOINT_CUSTODY_UNPROVEN_HOLD",
     n+1,row["digest"],len(revoked)+int(kind=="REVOKE"),forks+int(kind=="FORK"))
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,UnicodeError,KeyError):return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def append(self,receipt,source,*,expected_head,expected_source_head=None):
  return self._run(receipt,source,expected_head=expected_head,expected_source_head=expected_source_head)
