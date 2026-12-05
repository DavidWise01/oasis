"""AETHER-534 — durable enrollment receipt and dual cross-readback quarantine.

Claims and all source bytes are caller-injected; this code does not perform
network acquisition or prove independent administration. Authority always HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"533"))
from prefix533 import replay as replay533,Custodian,GAPS,ZERO,canonical,digest,Quarantine
HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512;LINE=16384;SOURCE=CAP*LINE;FRAME=32768
def hold(reason,n=0,tip=ZERO,high=0,disputes=0):
 return {"phase":"AETHER-534","classification":reason,"records":n,"tip":tip,
 "retained_prefix_highwater":high,"retained_disputes":disputes,
 "independent_enrollment_receipts":0,"external_highwater_readbacks":0,
 "cross_domain_finality_verified":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class EnrollmentReadback:
 custodian:str
 claimed_domain:str
 epoch:int
 nonce:str
 parent:str
 enrollment_pin:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 prefix_count:int
 prefix_tip:str
 enrollment_receipt_sha256:str
 enrollment_receipt_length:int
 remote_readback_sha256:str
 remote_readback_length:int
 historical_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-534-ENROLLMENT-READBACK-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(EnrollmentReadback.__dataclass_fields__)-{"signature"}|{"protocol"}
def valid(x,custodians,pin,original,frozen):
 if not isinstance(x,EnrollmentReadback):return False
 c=next((c for c in custodians if c.identity==x.custodian),None)
 if c is None:return False
 if (x.claimed_domain!=c.domain_claim or not isinstance(x.nonce,str) or len(x.nonce)<24
  or type(x.epoch) is not int or not 0<x.epoch<=1000000000
  or type(x.source_count) is not int or not 0<x.source_count<=CAP
  or type(x.source_disputes) is not int or x.source_disputes<0
  or type(x.prefix_count) is not int or not 0<x.prefix_count<=x.source_count
  or type(x.enrollment_receipt_length) is not int or not 0<x.enrollment_receipt_length<=FRAME
  or type(x.remote_readback_length) is not int or not 0<x.remote_readback_length<=FRAME
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (
   x.parent,x.source_sha256,x.source_tip,x.prefix_tip,
   x.enrollment_receipt_sha256,x.remote_readback_sha256))
  or x.enrollment_pin!=pin or x.historical_zip_pin!=original
  or x.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(c.public_key).verify(x.signature,canonical(x.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,custodians,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE:
  raise Quarantine("EXACT_SIGNED_533_SOURCE_REQUIRED_HOLD")
 try:n,head,disputes,*_=replay533(raw,custodians,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_533_ANCESTRY_HOLD") from e
 return sha256(raw).hexdigest(),n,head,disputes
def prefix_at(raw,n):
 if type(n) is not int or n<=0:raise Quarantine("INVALID_534_PREFIX_COUNT_HOLD")
 lines=raw[:-1].split(b"\n")
 if n>len(lines):raise Quarantine("534_PREFIX_BEYOND_HISTORY_HOLD")
 try:return json.loads(lines[n-1])["digest"]
 except (ValueError,KeyError,TypeError) as e:raise Quarantine("INVALID_534_PREFIX_RECORD_HOLD") from e
def frame(raw):
 if not isinstance(raw,bytes) or not 0<len(raw)<=FRAME:
  raise Quarantine("EXACT_BOUNDED_534_RECEIPT_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def replay(raw,custodians,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_534_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("534_CAPACITY_HOLD")
 tip=ZERO;disputes=0;high=0;anchor=ZERO;epochs={c.identity:0 for c in custodians};nonces=set()
 for index,line in enumerate(lines):
  try:
   if not line or len(line)>LINE:raise Quarantine("INVALID_534_LINE_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("534_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("534_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("event")
   claims=[]
   for entry in row["claims"]:
    if not isinstance(entry,dict) or set(entry)!={"payload","signature_hex"}:
     raise ValueError("claim")
    p=entry["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-534-ENROLLMENT-READBACK-v1":
     raise ValueError("payload")
    c=EnrollmentReadback(**{k:v for k,v in p.items() if k!="protocol"},
      signature=bytes.fromhex(entry["signature_hex"]))
    if not valid(c,custodians,pin,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_534_SIGNATURE_HOLD")
    if c.parent!=tip:raise Quarantine("HISTORICAL_534_PARENT_FORK_HOLD")
    if c.epoch<=epochs[c.custodian] or c.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_534_CHALLENGE_HOLD")
    nonces.add(c.nonce);epochs[c.custodian]=c.epoch;claims.append(c)
   if {c.custodian for c in claims}!={c.identity for c in custodians}:
    raise Quarantine("HISTORICAL_534_CUSTODIAN_ALIAS_HOLD")
   fields=("source_sha256","source_count","source_tip","source_disputes","prefix_count",
    "prefix_tip","enrollment_receipt_sha256","enrollment_receipt_length",
    "remote_readback_sha256","remote_readback_length")
   same=tuple(getattr(claims[0],k) for k in fields)==tuple(getattr(claims[1],k) for k in fields)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_534_DISPUTE_HOLD")
   if same:
    c=claims[0]
    if c.prefix_count<high or (high and c.prefix_count==high and c.prefix_tip!=anchor):
     raise Quarantine("HISTORICAL_534_HIGHWATER_ROLLBACK_HOLD")
    high=c.prefix_count;anchor=c.prefix_tip
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("534_DIGEST_FORK_HOLD")
   tip=row["digest"]
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_534_JOURNAL_HOLD")
 return len(lines),tip,disputes,high,anchor,epochs,nonces
class EnrollmentLedger:
 def __init__(self,path,custodians,*,original_zip_pin,frozen_sha256):
  if (not isinstance(custodians,(list,tuple)) or len(custodians)!=2
   or not all(isinstance(c,Custodian) and c.enrollment_sha256==c.enrollment() for c in custodians)
   or len({c.identity for c in custodians})!=2 or len({c.domain_claim for c in custodians})!=2
   or len({c.public_key for c in custodians})!=2
   or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_zip_pin,frozen_sha256))):
   raise ValueError("invalid custodian enrollment")
  self.path=Path(path);self.custodians=tuple(custodians)
  self.pin=digest(sorted(c.enrollment_sha256 for c in custodians))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE:raise Quarantine("534_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<n:
   block=os.read(fd,min(65536,n-len(data)))
   if not block:raise Quarantine("INTERRUPTED_534_READ_HOLD")
   data.extend(block)
  return bytes(data)
 def _run(self,claims=None,sources=None,enrollments=None,readbacks=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,disputes,high,anchor,epochs,nonces=replay(
    self._read(fd),self.custodians,self.pin,self.original,self.frozen)
   if expected_tip is not None and expected_tip!=tip:
    return hold("STALE_534_EXPECTED_TIP_HOLD",n,tip,high,disputes)
   if claims is None:return hold("RETAINED_534_DISPUTE_HOLD" if disputes
    else "LOCAL_534_REPLAY_HOLD",n,tip,high,disputes)
   if expected_tip is None:return hold("534_EXPECTED_TIP_REQUIRED_HOLD",n,tip,high,disputes)
   if n>=CAP:return hold("534_CAPACITY_HOLD",n,tip,high,disputes)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    valid(x,self.custodians,self.pin,self.original,self.frozen) for x in claims):
    return hold("TWO_SIGNED_534_READBACKS_REQUIRED_HOLD",n,tip,high,disputes)
   if {x.custodian for x in claims}!={c.identity for c in self.custodians}:
    return hold("534_CUSTODIAN_ALIAS_HOLD",n,tip,high,disputes)
   if len({x.nonce for x in claims})!=2 or any(x.nonce in nonces or x.epoch<=epochs[x.custodian] for x in claims):
    return hold("REPLAYED_534_CHALLENGE_HOLD",n,tip,high,disputes)
   if any(x.parent!=tip for x in claims):
    return hold("SIGNED_534_PARENT_FORK_HOLD",n,tip,high,disputes)
   if any(not isinstance(x,(list,tuple)) or len(x)!=2 for x in (sources,enrollments,readbacks)):
    return hold("TWO_EXACT_534_EVIDENCE_COPIES_REQUIRED_HOLD",n,tip,high,disputes)
   observed=[]
   for x,raw,enrollment,readback in zip(claims,sources,enrollments,readbacks):
    try:
     s=source_state(raw,self.custodians,self.pin,self.original,self.frozen)
     prefix=prefix_at(raw,x.prefix_count)
     a=frame(enrollment);b=frame(readback)
     if prefix!=x.prefix_tip:raise Quarantine("SIGNED_534_PREFIX_FORK_HOLD")
     if high and (s[1]<high or prefix_at(raw,high)!=anchor):
      raise Quarantine("534_HISTORICAL_PREFIX_ROLLBACK_HOLD")
    except Quarantine as e:return hold(e.code,n,tip,high,disputes)
    actual=(*s,x.prefix_count,prefix,*a,*b)
    expected=(x.source_sha256,x.source_count,x.source_tip,x.source_disputes,
     x.prefix_count,x.prefix_tip,x.enrollment_receipt_sha256,x.enrollment_receipt_length,
     x.remote_readback_sha256,x.remote_readback_length)
    if actual!=expected:return hold("SIGNED_534_EVIDENCE_MISMATCH_HOLD",n,tip,high,disputes)
    observed.append(actual)
   same=observed[0]==observed[1]
   if same and claims[0].prefix_count<high:
    return hold("534_CHECKPOINT_ROLLBACK_HOLD",n,tip,high,disputes)
   body={"index":n,"previous":tip,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda c:c.custodian)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return hold("534_LINE_OVER_BUDGET_HOLD",n,tip,high,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_534_WRITE_HOLD",n,tip,high,disputes)
   os.fsync(fd)
   return hold("RETAINED_534_DISPUTE_HOLD" if not same else
    "LOCAL_ENROLLMENT_READBACK_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],claims[0].prefix_count if same else high,disputes+int(not same))
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return hold("534_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._run(expected_tip=expected_tip)
 def consume(self,claims,sources,enrollments,readbacks,*,expected_tip):
  return self._run(claims,sources,enrollments,readbacks,expected_tip=expected_tip)
