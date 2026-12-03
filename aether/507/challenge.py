"""AETHER-507 — witnessed custody-inventory byte challenges, offline and fail closed.

Historical certificate inventory is parsed through AETHER-506. Signed witnesses
bind nonce/session and SHA-256 of exact bytes plus lineage. A valid signature or
mirrored fixture never constitutes independent externally administered custody.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"506"))
from inventory import scan_inventory,Attestor,Source,GAPS,ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
MAX_LINE=16384
MAX_SOURCE=CAP*MAX_LINE
def canonical(x):
 return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def verdict(code,n=0,head=ZERO,forks=0):
 return {"phase":"AETHER-507","classification":code,"records":n,"head":head,
 "preserved_forks":forks,"unresolved_evidence_gaps":list(GAPS),
 "actual_external_acquisitions":0,"independently_operated_witnesses":0,
 "independent_archive_custody_verified":False,"accepted_witnesses":0,
 "original_444_zip_observed":False,"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Witness:
 identity:str
 domain:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def pin(self):
  return digest({"protocol":"AETHER-507-WITNESS-v1","identity":self.identity,
   "domain":self.domain,"key_id":self.key_id,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Claim:
 identity:str
 domain:str
 key_id:str
 epoch:str
 nonce:str
 artifact_id:int
 original_sha256:str
 frozen_sha256:str
 inventory_sha256:str
 inventory_length:int
 inventory_tip:str
 inventory_records:int
 inventory_forks:int
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-507-CLAIM-v1","identity":self.identity,
   "domain":self.domain,"key_id":self.key_id,"epoch":self.epoch,"nonce":self.nonce,
   "artifact_id":self.artifact_id,"original_sha256":self.original_sha256,
   "frozen_sha256":self.frozen_sha256,"inventory_sha256":self.inventory_sha256,
   "inventory_length":self.inventory_length,"inventory_tip":self.inventory_tip,
   "inventory_records":self.inventory_records,"inventory_forks":self.inventory_forks}
def valid_witnesses(w):
 return (isinstance(w,(tuple,list)) and len(w)==2 and all(
  isinstance(x,Witness) and all(isinstance(v,str) and bool(v) for v in (x.identity,x.domain,x.key_id))
  and isinstance(x.public_key,bytes) and len(x.public_key)==32
  and x.enrollment_sha256==x.pin() for x in w)
  and all(getattr(w[0],f)!=getattr(w[1],f) for f in ("identity","domain","key_id","public_key")))
def valid_claim(c,w,artifact,original,frozen):
 if not isinstance(c,Claim):return False
 p=next((x for x in w if x.identity==c.identity),None)
 if p is None or (p.domain,p.key_id)!=(c.domain,c.key_id):return False
 if (type(c.artifact_id) is not int or c.artifact_id!=artifact
  or c.original_sha256!=original or c.frozen_sha256!=frozen
  or not isinstance(c.epoch,str) or len(c.epoch)<8
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or not isinstance(c.inventory_sha256,str) or not HEX.fullmatch(c.inventory_sha256)
  or not isinstance(c.inventory_tip,str) or not HEX.fullmatch(c.inventory_tip)
  or type(c.inventory_length) is not int or not 0<c.inventory_length<=MAX_SOURCE
  or type(c.inventory_records) is not int or c.inventory_records<1
  or type(c.inventory_forks) is not int or c.inventory_forks<0):return False
 try:
  Ed25519PublicKey.from_public_bytes(p.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def scan(raw,w,artifact,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_WITNESS_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("WITNESS_JOURNAL_CAPACITY_HOLD")
 tip=ZERO;forks=0;consumed_epochs=set();consumed_nonces=set();last_count=0
 for i,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_WITNESS_RECORD_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:raise ValueError("record")
   if type(row["index"]) is not int or row["index"]!=i:raise Quarantine("WITNESS_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("WITNESS_PARENT_FORK_HOLD")
   if row["kind"] not in ("PARITY","FORK"):raise ValueError("kind")
   payloads=row["claims"]
   if not isinstance(payloads,list) or len(payloads)!=2:raise ValueError("claims")
   claims=[]
   for item in payloads:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("claim")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!={
      "protocol","identity","domain","key_id","epoch","nonce","artifact_id",
      "original_sha256","frozen_sha256","inventory_sha256","inventory_length",
      "inventory_tip","inventory_records","inventory_forks"
     } or p["protocol"]!="AETHER-507-CLAIM-v1":raise ValueError("payload")
    c=Claim(**{k:v for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not valid_claim(c,w,artifact,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_WITNESS_SIGNATURE_HOLD")
    if (c.identity,c.epoch) in consumed_epochs or c.nonce in consumed_nonces:
     raise Quarantine("CONSUMED_HISTORICAL_WITNESS_CHALLENGE_HOLD")
    consumed_epochs.add((c.identity,c.epoch));consumed_nonces.add(c.nonce);claims.append(c)
   if {c.identity for c in claims}!={x.identity for x in w}:
    raise Quarantine("MISSING_HISTORICAL_WITNESS_HOLD")
   snapshots={(c.inventory_sha256,c.inventory_length,c.inventory_tip,c.inventory_records,c.inventory_forks) for c in claims}
   if (row["kind"]=="PARITY")!=(len(snapshots)==1):raise Quarantine("UNDISCLOSED_HISTORICAL_FORK_HOLD")
   if row["kind"]=="PARITY":
    c=claims[0]
    if c.inventory_records<last_count:raise Quarantine("HISTORICAL_INVENTORY_ROLLBACK_HOLD")
    last_count=c.inventory_records
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=row["digest"]:raise Quarantine("HISTORICAL_WITNESS_DIGEST_FORK_HOLD")
   tip=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_WITNESS_JOURNAL_HOLD")
 return len(lines),tip,forks,consumed_epochs,consumed_nonces,last_count

class CustodyChallenge:
 def __init__(self,path,witnesses,attestors,sources,*,artifact_id,original_sha256,frozen_sha256):
  if (not valid_witnesses(witnesses) or len(attestors)!=2 or len(sources)!=2 or
    type(artifact_id) is not int or artifact_id<1 or
    not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_sha256,frozen_sha256))):
   raise ValueError("untrusted witness enrollment")
  self.path=Path(path);self.witnesses=tuple(witnesses);self.attestors=tuple(attestors)
  self.sources=tuple(sources);self.artifact=artifact_id;self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*MAX_LINE:raise Quarantine("WITNESS_JOURNAL_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);out=bytearray()
  while len(out)<size:
   b=os.read(fd,min(65536,size-len(out)))
   if not b:raise Quarantine("INTERRUPTED_WITNESS_READ_HOLD")
   out.extend(b)
  return bytes(out)
 def _run(self,claims=None,copies=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,forks,epochs,nonces,last_count=scan(self._read(fd),self.witnesses,self.artifact,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return verdict("EXPECTED_HISTORICAL_WITNESS_FORK_HOLD",n,head,forks)
   if claims is None:
    return verdict("RETAINED_SIGNED_WITNESS_FORK_HOLD" if forks else "LOCAL_WITNESS_REPLAY_HOLD",n,head,forks)
   if expected_head is None:return verdict("EXPECTED_WITNESS_HEAD_REQUIRED_HOLD",n,head,forks)
   if n>=CAP:return verdict("WITNESS_JOURNAL_CAPACITY_HOLD",n,head,forks)
   if (not isinstance(copies,(list,tuple)) or len(copies)!=2 or not all(
    isinstance(b,bytes) and 0<len(b)<=MAX_SOURCE for b in copies)):
    return verdict("TWO_EXACT_INVENTORY_COPIES_REQUIRED_HOLD",n,head,forks)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    valid_claim(c,self.witnesses,self.artifact,self.original,self.frozen) for c in claims):
    return verdict("TWO_AUTHENTICATED_WITNESS_CLAIMS_REQUIRED_HOLD",n,head,forks)
   if {c.identity for c in claims}!={w.identity for w in self.witnesses}:
    return verdict("TWO_WITNESS_IDENTITIES_REQUIRED_HOLD",n,head,forks)
   if any((c.identity,c.epoch) in epochs or c.nonce in nonces for c in claims) or claims[0].nonce==claims[1].nonce:
    return verdict("CONSUMED_WITNESS_CHALLENGE_HOLD",n,head,forks)
   observations=[]
   for c,b in zip(claims,copies):
    try:count,tip,source_count,source_tip,source_forks,*_=scan_inventory(
      b,self.attestors,self.artifact,self.original,self.frozen)
    except Exception:return verdict("CORRUPTED_INVENTORY_COPY_HOLD",n,head,forks)
    observed=(sha256(b).hexdigest(),len(b),tip,count,source_forks)
    if (c.inventory_sha256,c.inventory_length,c.inventory_tip,c.inventory_records,c.inventory_forks)!=observed:
     return verdict("SIGNED_INVENTORY_BYTE_MISMATCH_HOLD",n,head,forks)
    observations.append(observed)
   kind="PARITY" if observations[0]==observations[1] else "FORK"
   if kind=="PARITY" and observations[0][3]<last_count:
    return verdict("HISTORICAL_INVENTORY_ROLLBACK_HOLD",n,head,forks)
   signed=[{"payload":c.payload(),"signature_hex":c.signature.hex()} for c in sorted(claims,key=lambda x:x.identity)]
   body={"index":n,"previous":head,"kind":kind,"claims":signed}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return verdict("INVALID_WITNESS_RECORD_HOLD",n,head,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_WITNESS_WRITE_HOLD",n,head,forks)
   os.fsync(fd)
   return verdict("RETAINED_SIGNED_WITNESS_FORK_HOLD" if kind=="FORK" else
     "SYNTHETIC_WITNESS_PARITY_CUSTODY_UNPROVEN_HOLD",n+1,row["digest"],forks+(kind=="FORK"))
  except Quarantine as q:return verdict(q.code)
  except (OSError,TypeError,ValueError,KeyError):
   return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def challenge(self,claims,copies,*,expected_head):return self._run(claims,copies,expected_head=expected_head)
