"""AETHER-537 — witness enrollment custody and externally claimed checkpoint.

This is an OFFLINE verifier. Source, enrollment, and checkpoint evidence is caller
provided; independent custody is not established. Always fail closed to HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
import fcntl,json,os,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"536"))
from witness536 import replay as replay536,Witness,GAPS,ZERO,canonical,digest,Quarantine
CAP=512;LINE=16384;SOURCE_MAX=CAP*LINE;PROOF_MAX=32768
HEX=re.compile(r"^[0-9a-f]{64}$")
def verdict(code,n=0,head=ZERO,disputes=0,high=0):
 return {"phase":"AETHER-537","classification":code,"records":n,"head":head,
 "retained_disputes":disputes,"retained_highwater":high,
 "externally_authenticated_witness_enrollments":0,
 "independently_acquired_remote_checkpoints":0,
 "cross_domain_immutable_finality":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class WitnessCustody:
 witness:str
 claimed_external_domain:str
 nonce:str
 epoch:int
 prior_head:str
 witness_set_pin:str
 source_sha256:str
 source_count:int
 source_head:str
 source_disputes:int
 checkpoint_count:int
 checkpoint_digest:str
 enrollment_receipt_sha256:str
 enrollment_receipt_length:int
 remote_checkpoint_sha256:str
 remote_checkpoint_length:int
 original_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-537-CUSTODY-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(WitnessCustody.__dataclass_fields__)-{"signature"}|{"protocol"}
def verified(c,witnesses,pin,original,frozen):
 if not isinstance(c,WitnessCustody):return False
 w=next((w for w in witnesses if w.identity==c.witness),None)
 if w is None:return False
 if (not isinstance(c.claimed_external_domain,str) or not c.claimed_external_domain.startswith("https://")
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or type(c.source_count) is not int or not 0<c.source_count<=CAP
  or type(c.source_disputes) is not int or c.source_disputes<0
  or type(c.checkpoint_count) is not int or not 0<c.checkpoint_count<=c.source_count
  or any(type(getattr(c,k)) is not int or not 0<getattr(c,k)<=PROOF_MAX for k in
   ("enrollment_receipt_length","remote_checkpoint_length"))
  or not all(isinstance(h,str) and HEX.fullmatch(h) for h in (
   c.prior_head,c.source_sha256,c.source_head,c.checkpoint_digest,
   c.enrollment_receipt_sha256,c.remote_checkpoint_sha256))
  or c.witness_set_pin!=pin or c.original_zip_pin!=original
  or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(w.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,witnesses,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
  raise Quarantine("EXACT_SIGNED_536_SOURCE_REQUIRED_HOLD")
 try:n,head,disputes,*_=replay536(raw,witnesses,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_536_SOURCE_HOLD") from e
 return sha256(raw).hexdigest(),n,head,disputes
def prefix_at(raw,n):
 if type(n) is not int or n<1:raise Quarantine("INVALID_537_PREFIX_HOLD")
 rows=raw[:-1].split(b"\n")
 if n>len(rows):raise Quarantine("537_PREFIX_EXCEEDS_SOURCE_HOLD")
 try:return json.loads(rows[n-1])["digest"]
 except (ValueError,TypeError,KeyError) as e:raise Quarantine("INVALID_537_PREFIX_ROW_HOLD") from e
def frame(raw):
 if not isinstance(raw,bytes) or not 0<len(raw)<=PROOF_MAX:
  raise Quarantine("EXACT_537_PROOF_BYTES_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def scan(raw,witnesses,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_537_JOURNAL_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("537_CAPACITY_HOLD")
 head=ZERO;high=0;anchor=ZERO;disputes=0;epochs={w.identity:0 for w in witnesses};nonces=set()
 for index,line in enumerate(rows):
  try:
   if not line or len(line)>LINE:raise Quarantine("INVALID_537_LINE_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=index:
    raise Quarantine("537_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("537_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("event")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("claim")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-537-CUSTODY-v1":
     raise ValueError("payload")
    c=WitnessCustody(**{k:v for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not verified(c,witnesses,pin,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_537_SIGNATURE_HOLD")
    if c.prior_head!=head:raise Quarantine("HISTORICAL_537_PARENT_FORK_HOLD")
    if c.nonce in nonces or c.epoch<=epochs[c.witness]:
     raise Quarantine("CONSUMED_HISTORICAL_537_NONCE_HOLD")
    nonces.add(c.nonce);epochs[c.witness]=c.epoch;claims.append(c)
   if {c.witness for c in claims}!={w.identity for w in witnesses}:
    raise Quarantine("HISTORICAL_537_WITNESS_ALIAS_HOLD")
   fields=("source_sha256","source_count","source_head","source_disputes",
    "checkpoint_count","checkpoint_digest",
    "enrollment_receipt_sha256","enrollment_receipt_length",
    "remote_checkpoint_sha256","remote_checkpoint_length")
   same=tuple(getattr(claims[0],k) for k in fields)==tuple(getattr(claims[1],k) for k in fields)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_537_DISPUTE_HOLD")
   if same:
    c=claims[0]
    if c.checkpoint_count<high or (high and c.checkpoint_count==high and c.checkpoint_digest!=anchor):
     raise Quarantine("HISTORICAL_537_HIGHWATER_ROLLBACK_HOLD")
    high=c.checkpoint_count;anchor=c.checkpoint_digest
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("537_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_537_JOURNAL_HOLD")
 return len(rows),head,disputes,high,anchor,epochs,nonces
class CustodyLedger:
 def __init__(self,path,witnesses,*,original_zip_pin,frozen_sha256):
  if (not isinstance(witnesses,(tuple,list)) or len(witnesses)!=2
   or not all(isinstance(w,Witness) and w.enrollment_sha256==w.enrollment() for w in witnesses)
   or len({w.identity for w in witnesses})!=2
   or len({w.domain_claim for w in witnesses})!=2
   or len({w.public_key for w in witnesses})!=2
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_zip_pin,frozen_sha256))):
   raise ValueError("invalid witness enrollment")
  self.path=Path(path);self.witnesses=tuple(witnesses)
  self.pin=digest(sorted(w.enrollment_sha256 for w in witnesses))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE:raise Quarantine("537_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);out=bytearray()
  while len(out)<size:
   b=os.read(fd,min(65536,size-len(out)))
   if not b:raise Quarantine("INTERRUPTED_537_READ_HOLD")
   out.extend(b)
  return bytes(out)
 def _operate(self,claims=None,sources=None,enrollments=None,checkpoints=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,high,anchor,epochs,nonces=scan(self._read(fd),self.witnesses,self.pin,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return verdict("STALE_537_EXPECTED_HEAD_HOLD",n,head,disputes,high)
   if claims is None:return verdict("RETAINED_537_DISPUTE_HOLD" if disputes else "LOCAL_537_REPLAY_HOLD",n,head,disputes,high)
   if expected_head is None:return verdict("537_EXPECTED_HEAD_REQUIRED_HOLD",n,head,disputes,high)
   if n>=CAP:return verdict("537_CAPACITY_HOLD",n,head,disputes,high)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
     verified(c,self.witnesses,self.pin,self.original,self.frozen) for c in claims):
    return verdict("TWO_SIGNED_537_CUSTODY_CLAIMS_REQUIRED_HOLD",n,head,disputes,high)
   if {c.witness for c in claims}!={w.identity for w in self.witnesses}:
    return verdict("TWO_537_WITNESSES_REQUIRED_HOLD",n,head,disputes,high)
   if (len({c.claimed_external_domain for c in claims})!=2 or len({c.nonce for c in claims})!=2
    or any(c.epoch<=epochs[c.witness] or c.nonce in nonces for c in claims)):
    return verdict("REPLAYED_OR_ALIASED_537_CHALLENGE_HOLD",n,head,disputes,high)
   if any(c.prior_head!=head for c in claims):return verdict("SIGNED_537_PARENT_FORK_HOLD",n,head,disputes,high)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in (sources,enrollments,checkpoints)):
    return verdict("TWO_EXACT_537_COPIES_REQUIRED_HOLD",n,head,disputes,high)
   observed=[]
   for c,source,enrollment,checkpoint in zip(claims,sources,enrollments,checkpoints):
    try:
     s=source_state(source,self.witnesses,self.pin,self.original,self.frozen)
     prefix=prefix_at(source,c.checkpoint_count)
     a=frame(enrollment);b=frame(checkpoint)
     if prefix!=c.checkpoint_digest:raise Quarantine("SIGNED_537_PREFIX_FORK_HOLD")
     if high and (s[1]<high or prefix_at(source,high)!=anchor):
      raise Quarantine("537_HISTORICAL_SOURCE_ROLLBACK_HOLD")
    except Quarantine as e:return verdict(e.code,n,head,disputes,high)
    actual=(*s,c.checkpoint_count,prefix,*a,*b)
    expected=(c.source_sha256,c.source_count,c.source_head,c.source_disputes,
     c.checkpoint_count,c.checkpoint_digest,
     c.enrollment_receipt_sha256,c.enrollment_receipt_length,
     c.remote_checkpoint_sha256,c.remote_checkpoint_length)
    if actual!=expected:return verdict("SIGNED_537_EVIDENCE_FORK_HOLD",n,head,disputes,high)
    observed.append(actual)
   same=observed[0]==observed[1]
   if same and claims[0].checkpoint_count<high:
    return verdict("537_CHECKPOINT_ROLLBACK_HOLD",n,head,disputes,high)
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()} for c in sorted(claims,key=lambda c:c.witness)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return verdict("537_ROW_OVER_BUDGET_HOLD",n,head,disputes,high)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_537_WRITE_HOLD",n,head,disputes,high)
   os.fsync(fd)
   return verdict("RETAINED_537_DISPUTE_HOLD" if not same else
    "LOCAL_WITNESS_CUSTODY_CLAIM_UNPROVEN_HOLD",n+1,row["digest"],
    disputes+int(not same),claims[0].checkpoint_count if same else high)
  except Quarantine as e:return verdict(e.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):
   return verdict("537_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def consume(self,claims,sources,enrollments,checkpoints,*,expected_head):
  return self._operate(claims,sources,enrollments,checkpoints,expected_head=expected_head)
