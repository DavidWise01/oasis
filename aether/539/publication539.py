"""AETHER-539 — offline publication proof + out-of-band witness claims.

All sources are caller injected. This deliberately has no network reader and never
promotes a signed fixture to independent archival custody.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"538"))
from origin538 import scan as scan538,Witness,GAPS,ZERO,canonical,digest,Quarantine
CAP=512;LINE=16384;SOURCE_MAX=CAP*LINE;FRAME=32768
HEX=re.compile(r"^[a-f0-9]{64}$")
def hold(reason,n=0,head=ZERO,disputes=0,high=0):
 return {"phase":"AETHER-539","classification":reason,"records":n,"head":head,
  "retained_disputes":disputes,"retained_highwater":high,
  "out_of_band_witness_enrollment_authenticated":False,
  "historical_external_publications_verified":0,
  "externally_acquired_archive_readbacks":0,
  "original_444_zip_observed":False,"accepted_witnesses":0,
  "unresolved_evidence_gaps":list(GAPS),
  "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class Publisher:
 identity:str
 domain_claim:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-539-PUBLISHER-ENROLL-v1","identity":self.identity,
   "domain_claim":self.domain_claim,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class PublicationClaim:
 publisher:str
 claimed_publication_uri:str
 epoch:int
 nonce:str
 parent:str
 source_sha256:str
 source_count:int
 source_head:str
 source_disputes:int
 checkpoint_count:int
 checkpoint_digest:str
 publication_sha256:str
 publication_length:int
 witness_enrollment_sha256:str
 witness_enrollment_length:int
 archive_readback_sha256:str
 archive_readback_length:int
 publisher_set_pin:str
 original_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-539-PUBLICATION-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(PublicationClaim.__dataclass_fields__)-{"signature"}|{"protocol"}
def enrollment_ok(publishers,witnesses):
 return (isinstance(publishers,(list,tuple)) and len(publishers)==2
  and isinstance(witnesses,(list,tuple)) and len(witnesses)==2
  and all(isinstance(p,Publisher) and isinstance(p.identity,str) and p.identity
   and isinstance(p.domain_claim,str) and p.domain_claim
   and isinstance(p.public_key,bytes) and len(p.public_key)==32
   and p.enrollment_sha256==p.enrollment() for p in publishers)
  and len({p.identity for p in publishers})==2
  and len({p.domain_claim for p in publishers})==2
  and len({p.public_key for p in publishers})==2
  and {p.identity for p in publishers}.isdisjoint({w.identity for w in witnesses})
  and all(p.public_key!=w.public_key for p in publishers for w in witnesses))
def signed(c,publishers,pin,original,frozen):
 if not isinstance(c,PublicationClaim):return False
 p=next((p for p in publishers if p.identity==c.publisher),None)
 if p is None:return False
 if (not isinstance(c.claimed_publication_uri,str) or not c.claimed_publication_uri.startswith("https://")
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or type(c.source_count) is not int or not 0<c.source_count<=CAP
  or type(c.source_disputes) is not int or c.source_disputes<0
  or type(c.checkpoint_count) is not int or not 0<c.checkpoint_count<=c.source_count
  or any(type(getattr(c,k)) is not int or not 0<getattr(c,k)<=FRAME for k in
   ("publication_length","witness_enrollment_length","archive_readback_length"))
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (
    c.parent,c.source_sha256,c.source_head,c.checkpoint_digest,c.publication_sha256,
    c.witness_enrollment_sha256,c.archive_readback_sha256))
  or c.publisher_set_pin!=pin or c.original_zip_pin!=original
  or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(p.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,witnesses,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
  raise Quarantine("EXACT_538_SIGNED_SOURCE_REQUIRED_HOLD")
 try:n,head,disputes,*_=scan538(raw,witnesses,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_538_ANCESTRY_HOLD") from e
 return sha256(raw).hexdigest(),n,head,disputes
def prefix_at(raw,count):
 if type(count) is not int or count<1:raise Quarantine("INVALID_539_PREFIX_INDEX_HOLD")
 lines=raw[:-1].split(b"\n")
 if count>len(lines):raise Quarantine("539_PREFIX_OUT_OF_RANGE_HOLD")
 try:return json.loads(lines[count-1])["digest"]
 except (TypeError,ValueError,KeyError) as e:raise Quarantine("INVALID_539_PREFIX_RECORD_HOLD") from e
def frame(raw):
 if not isinstance(raw,bytes) or not 0<len(raw)<=FRAME:
  raise Quarantine("EXACT_539_BYTES_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def replay(raw,publishers,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_539_JOURNAL_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("539_CAPACITY_HOLD")
 head=ZERO;disputes=0;high=0;anchor=ZERO
 epochs={p.identity:0 for p in publishers};nonces=set()
 for index,line in enumerate(rows):
  try:
   if not line or len(line)>LINE:raise Quarantine("INVALID_539_ROW_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("539_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("539_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("kind")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("entry")
    data=item["payload"]
    if not isinstance(data,dict) or set(data)!=FIELDS or data["protocol"]!="AETHER-539-PUBLICATION-v1":
     raise ValueError("claim")
    c=PublicationClaim(**{k:v for k,v in data.items() if k!="protocol"},
     signature=bytes.fromhex(item["signature_hex"]))
    if not signed(c,publishers,pin,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_539_SIGNATURE_HOLD")
    if c.parent!=head:raise Quarantine("HISTORICAL_539_PARENT_FORK_HOLD")
    if c.nonce in nonces or c.epoch<=epochs[c.publisher]:
     raise Quarantine("CONSUMED_HISTORICAL_539_CHALLENGE_HOLD")
    nonces.add(c.nonce);epochs[c.publisher]=c.epoch;claims.append(c)
   if {c.publisher for c in claims}!={p.identity for p in publishers}:
    raise Quarantine("HISTORICAL_539_PUBLISHER_ALIAS_HOLD")
   keys=("source_sha256","source_count","source_head","source_disputes",
    "checkpoint_count","checkpoint_digest","publication_sha256","publication_length",
    "witness_enrollment_sha256","witness_enrollment_length",
    "archive_readback_sha256","archive_readback_length")
   same=tuple(getattr(claims[0],k) for k in keys)==tuple(getattr(claims[1],k) for k in keys)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_539_DISPUTE_HOLD")
   if same:
    c=claims[0]
    if c.checkpoint_count<high or (high and c.checkpoint_count==high and c.checkpoint_digest!=anchor):
     raise Quarantine("HISTORICAL_539_HIGHWATER_ROLLBACK_HOLD")
    high=c.checkpoint_count;anchor=c.checkpoint_digest
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("539_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_539_JOURNAL_HOLD")
 return len(rows),head,disputes,high,anchor,epochs,nonces
class PublicationLedger:
 def __init__(self,path,publishers,witnesses,*,original_zip_pin,frozen_sha256):
  if (not enrollment_ok(publishers,witnesses)
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_zip_pin,frozen_sha256))):
   raise ValueError("invalid claimed publisher enrollment")
  self.path=Path(path);self.publishers=tuple(publishers);self.witnesses=tuple(witnesses)
  self.pin=digest(sorted(p.enrollment_sha256 for p in publishers))
  self.witness_pin=digest(sorted(w.enrollment_sha256 for w in witnesses))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE:raise Quarantine("539_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);out=bytearray()
  while len(out)<n:
   b=os.read(fd,min(65536,n-len(out)))
   if not b:raise Quarantine("INTERRUPTED_539_READ_HOLD")
   out.extend(b)
  return bytes(out)
 def _operate(self,claims=None,sources=None,publications=None,enrollments=None,archives=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,high,anchor,epochs,nonces=replay(self._read(fd),self.publishers,self.pin,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("STALE_539_EXPECTED_HEAD_HOLD",n,head,disputes,high)
   if claims is None:return hold("RETAINED_539_DISPUTE_HOLD" if disputes else "LOCAL_539_REPLAY_HOLD",n,head,disputes,high)
   if expected_head is None:return hold("539_EXPECTED_HEAD_REQUIRED_HOLD",n,head,disputes,high)
   if n>=CAP:return hold("539_CAPACITY_HOLD",n,head,disputes,high)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(signed(c,self.publishers,self.pin,self.original,self.frozen) for c in claims):
    return hold("TWO_SIGNED_539_PUBLICATIONS_REQUIRED_HOLD",n,head,disputes,high)
   if {c.publisher for c in claims}!={p.identity for p in self.publishers}:
    return hold("TWO_539_PUBLISHERS_REQUIRED_HOLD",n,head,disputes,high)
   if (len({c.claimed_publication_uri for c in claims})!=2 or len({c.nonce for c in claims})!=2
     or any(c.nonce in nonces or c.epoch<=epochs[c.publisher] for c in claims)):
    return hold("REPLAYED_OR_ALIASED_539_CHALLENGE_HOLD",n,head,disputes,high)
   if any(c.parent!=head for c in claims):return hold("SIGNED_539_PARENT_FORK_HOLD",n,head,disputes,high)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in
     (sources,publications,enrollments,archives)):
    return hold("TWO_EXACT_539_EVIDENCE_COPIES_REQUIRED_HOLD",n,head,disputes,high)
   observed=[]
   for c,raw,pub,enrollment,archive in zip(claims,sources,publications,enrollments,archives):
    try:
     s=source_state(raw,self.witnesses,self.witness_pin,self.original,self.frozen)
     prefix=prefix_at(raw,c.checkpoint_count)
     a=frame(pub);b=frame(enrollment);d=frame(archive)
     if prefix!=c.checkpoint_digest:raise Quarantine("SIGNED_539_PREFIX_FORK_HOLD")
     if high and (s[1]<high or prefix_at(raw,high)!=anchor):
      raise Quarantine("539_HISTORICAL_SOURCE_ROLLBACK_HOLD")
    except Quarantine as e:return hold(e.code,n,head,disputes,high)
    actual=(*s,c.checkpoint_count,prefix,*a,*b,*d)
    expected=(c.source_sha256,c.source_count,c.source_head,c.source_disputes,
      c.checkpoint_count,c.checkpoint_digest,c.publication_sha256,c.publication_length,
      c.witness_enrollment_sha256,c.witness_enrollment_length,
      c.archive_readback_sha256,c.archive_readback_length)
    if actual!=expected:return hold("SIGNED_539_EVIDENCE_FORK_HOLD",n,head,disputes,high)
    observed.append(actual)
   same=observed[0]==observed[1]
   if same and claims[0].checkpoint_count<high:
    return hold("539_CHECKPOINT_ROLLBACK_HOLD",n,head,disputes,high)
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda c:c.publisher)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return hold("539_ROW_OVER_BUDGET_HOLD",n,head,disputes,high)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_539_WRITE_HOLD",n,head,disputes,high)
   os.fsync(fd)
   return hold("RETAINED_539_DISPUTE_HOLD" if not same else "LOCAL_PUBLICATION_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],disputes+int(not same),claims[0].checkpoint_count if same else high)
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return hold("539_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def consume(self,claims,sources,publications,enrollments,archives,*,expected_head):
  return self._operate(claims,sources,publications,enrollments,archives,expected_head=expected_head)
