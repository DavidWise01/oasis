"""AETHER-532 — signed checkpoint ancestry and independent-administrator claims.

The independent-administrator role is an OFFLINE enrollment claim, not a remotely
authenticated custodian. A signed checkpoint is not an off-host immutable anchor.
Every outcome is HOLD; no historical repair or custody promotion.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
import fcntl,json,os,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"531"))
from origin531 import scan as scan531,GAPS,ZERO,canonical,digest,Quarantine
CAP=512;LINE=16384;MAX_SOURCE=CAP*LINE;MAX_PROOF=32768
HEX=re.compile(r"^[a-f0-9]{64}$")
def hold(reason,n=0,head=ZERO,disputes=0,high=0):
 return {"phase":"AETHER-532","classification":reason,"records":n,"head":head,
 "retained_disputes":disputes,"retained_checkpoint_highwater":high,
 "authenticated_independent_administrators":0,
 "independent_offhost_checkpoints":0,"cross_machine_finality":False,
 "original_444_zip_observed":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class Administrator:
 identity:str
 claimed_domain:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-532-ADMIN-v1","identity":self.identity,
   "claimed_domain":self.claimed_domain,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Checkpoint:
 administrator:str
 claimed_origin:str
 epoch:int
 nonce:str
 parent:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 anchored_count:int
 anchored_tip:str
 purported_offhost_receipt_sha256:str
 purported_offhost_receipt_length:int
 historical_original_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-532-CHECKPOINT-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(Checkpoint.__dataclass_fields__)-{"signature"}|{"protocol"}
def enroll(admins):
 return (isinstance(admins,(list,tuple)) and len(admins)==2
 and all(isinstance(a,Administrator) and isinstance(a.identity,str) and a.identity
  and isinstance(a.claimed_domain,str) and a.claimed_domain
  and isinstance(a.public_key,bytes) and len(a.public_key)==32
  and a.enrollment_sha256==a.enrollment() for a in admins)
 and len({a.identity for a in admins})==2
 and len({a.claimed_domain for a in admins})==2
 and len({a.public_key for a in admins})==2)
def verify(c,admins,original,frozen):
 if not isinstance(c,Checkpoint):return False
 a=next((a for a in admins if a.identity==c.administrator),None)
 if a is None:return False
 if (not isinstance(c.claimed_origin,str) or not c.claimed_origin.startswith("https://")
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or type(c.source_count) is not int or not 0<c.source_count<=CAP
  or type(c.source_disputes) is not int or c.source_disputes<0
  or type(c.anchored_count) is not int or not 0<c.anchored_count<=c.source_count
  or type(c.purported_offhost_receipt_length) is not int
  or not 0<c.purported_offhost_receipt_length<=MAX_PROOF
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (
   c.parent,c.source_sha256,c.source_tip,c.anchored_tip,
   c.purported_offhost_receipt_sha256))
  or c.historical_original_zip_pin!=original or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(a.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def source_state(raw,ops,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:
  raise Quarantine("EXACT_SIGNED_531_SOURCE_REQUIRED_HOLD")
 try:
  n,head,disputes,*_=scan531(raw,ops,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_531_SIGNED_ANCESTRY_HOLD") from e
 return sha256(raw).hexdigest(),n,head,disputes
def anchor_at(raw,count):
 if type(count) is not int or count<1:raise Quarantine("INVALID_ANCHOR_COUNT_HOLD")
 rows=raw[:-1].split(b"\n")
 if len(rows)<count:raise Quarantine("ANCHOR_EXCEEDS_SOURCE_HOLD")
 try:return json.loads(rows[count-1])["digest"]
 except (ValueError,KeyError,TypeError) as e:raise Quarantine("INVALID_ANCHOR_ROW_HOLD") from e
def scan(raw,admins,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_532_JOURNAL_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("532_CAPACITY_HOLD")
 head=ZERO;disputes=0;high=0;anchor=ZERO;epochs={a.identity:0 for a in admins};nonces=set()
 for index,line in enumerate(rows):
  try:
   if not line or len(line)>LINE:raise Quarantine("INVALID_532_ROW_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=index:
    raise Quarantine("532_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("532_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("event")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:
     raise ValueError("claim")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-532-CHECKPOINT-v1":
     raise ValueError("payload")
    c=Checkpoint(**{k:v for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not verify(c,admins,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_532_SIGNATURE_HOLD")
    if c.parent!=head:raise Quarantine("HISTORICAL_532_PARENT_FORK_HOLD")
    if c.epoch<=epochs[c.administrator] or c.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_532_NONCE_HOLD")
    epochs[c.administrator]=c.epoch;nonces.add(c.nonce);claims.append(c)
   if {c.administrator for c in claims}!={a.identity for a in admins}:
    raise Quarantine("HISTORICAL_532_ADMIN_ALIAS_HOLD")
   fields=("source_sha256","source_count","source_tip","source_disputes",
    "anchored_count","anchored_tip","purported_offhost_receipt_sha256",
    "purported_offhost_receipt_length")
   same=tuple(getattr(claims[0],k) for k in fields)==tuple(getattr(claims[1],k) for k in fields)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_532_DISPUTE_HOLD")
   if same:
    c=claims[0]
    if c.anchored_count<high or (c.anchored_count==high and high and c.anchored_tip!=anchor):
     raise Quarantine("HISTORICAL_532_CHECKPOINT_ROLLBACK_HOLD")
    high=c.anchored_count;anchor=c.anchored_tip
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("532_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_532_JOURNAL_HOLD")
 return len(rows),head,disputes,high,anchor,epochs,nonces
class CheckpointLedger:
 def __init__(self,path,admins,source_operators,*,source_operator_pin,original_zip_pin,frozen_sha256):
  if (not enroll(admins) or not isinstance(source_operators,(list,tuple))
   or len(source_operators)!=2 or len({o.identity for o in source_operators})!=2
   or {a.identity for a in admins}&{o.identity for o in source_operators}
   or any(a.public_key==o.public_key for a in admins for o in source_operators)
   or source_operator_pin!=digest(sorted(o.enrollment_sha256 for o in source_operators))
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
    (source_operator_pin,original_zip_pin,frozen_sha256))):
   raise ValueError("invalid proposed custodian enrollment")
  self.path=Path(path);self.admins=tuple(admins);self.ops=tuple(source_operators)
  self.pin=source_operator_pin;self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE:raise Quarantine("532_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<size:
   part=os.read(fd,min(65536,size-len(buf)))
   if not part:raise Quarantine("INTERRUPTED_532_READ_HOLD")
   buf.extend(part)
  return bytes(buf)
 def _run(self,claims=None,sources=None,receipts=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,high,prior_anchor,epochs,nonces=scan(
    self._read(fd),self.admins,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return hold("STALE_532_EXPECTED_HEAD_HOLD",n,head,disputes,high)
   if claims is None:return hold("RETAINED_532_DISPUTE_HOLD" if disputes else
    "LOCAL_532_REPLAY_HOLD",n,head,disputes,high)
   if expected_head is None:return hold("532_EXPECTED_HEAD_REQUIRED_HOLD",n,head,disputes,high)
   if n>=CAP:return hold("532_CAPACITY_HOLD",n,head,disputes,high)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    verify(c,self.admins,self.original,self.frozen) for c in claims):
    return hold("TWO_SIGNED_532_CHECKPOINTS_REQUIRED_HOLD",n,head,disputes,high)
   if {c.administrator for c in claims}!={a.identity for a in self.admins}:
    return hold("TWO_532_ADMINISTRATORS_REQUIRED_HOLD",n,head,disputes,high)
   if (len({c.claimed_origin for c in claims})!=2 or len({c.nonce for c in claims})!=2
    or any(c.epoch<=epochs[c.administrator] or c.nonce in nonces for c in claims)):
    return hold("REPLAYED_OR_ALIASED_532_CHALLENGE_HOLD",n,head,disputes,high)
   if any(c.parent!=head for c in claims):
    return hold("SIGNED_532_PARENT_FORK_HOLD",n,head,disputes,high)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in (sources,receipts)):
    return hold("TWO_EXACT_532_EVIDENCE_COPIES_REQUIRED_HOLD",n,head,disputes,high)
   observed=[]
   for c,source,receipt in zip(claims,sources,receipts):
    try:
     s=source_state(source,self.ops,self.pin,self.original,self.frozen)
     if not isinstance(receipt,bytes) or not 0<len(receipt)<=MAX_PROOF:
      raise Quarantine("INVALID_532_RECEIPT_BYTES_HOLD")
     current=anchor_at(source,c.anchored_count)
     if current!=c.anchored_tip:
      raise Quarantine("532_SIGNED_CHECKPOINT_PREFIX_FORK_HOLD")
     if high and (s[1]<high or anchor_at(source,high)!=prior_anchor):
      raise Quarantine("532_HISTORICAL_SOURCE_ROLLBACK_HOLD")
    except Quarantine as e:return hold(e.code,n,head,disputes,high)
    expected=(c.source_sha256,c.source_count,c.source_tip,c.source_disputes,
      c.anchored_count,c.anchored_tip,c.purported_offhost_receipt_sha256,
      c.purported_offhost_receipt_length)
    actual=(*s,c.anchored_count,current,sha256(receipt).hexdigest(),len(receipt))
    if actual!=expected:return hold("532_SIGNED_EVIDENCE_FORK_HOLD",n,head,disputes,high)
    observed.append(actual)
   same=observed[0]==observed[1]
   if same and claims[0].anchored_count<high:
    return hold("532_CHECKPOINT_ROLLBACK_HOLD",n,head,disputes,high)
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda c:c.administrator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return hold("532_LINE_OVER_BUDGET_HOLD",n,head,disputes,high)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_532_WRITE_HOLD",n,head,disputes,high)
   os.fsync(fd)
   return hold("RETAINED_532_DISPUTE_HOLD" if not same else
    "LOCAL_CHECKPOINT_MIRROR_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],disputes+int(not same),claims[0].anchored_count if same else high)
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return hold("532_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def consume(self,claims,sources,receipts,*,expected_head):
  return self._run(claims,sources,receipts,expected_head=expected_head)
