"""AETHER-505 — offline two-source certificate byte readback and provenance quarantine.

The sources are caller-injected fixtures, not real independent remote custodians.
Exactly matching signed readbacks can prove only fixture parity, never custody.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl, json, os, re, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"504"))
from certificates import historical_scan, Keeper, GAPS
ZERO="0"*64
HEX=re.compile(r"^[a-f0-9]{64}$")
MAX_CERT=2*1024*1024
CAP=512
LINE_MAX=16384
def canonical(value):
 return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(value):return sha256(canonical(value)).hexdigest()
def outcome(code,records=0,tip=ZERO,forks=0):
 return {"phase":"AETHER-505","classification":code,"records":records,
    "history_tip":tip,"forks":forks,"independent_endpoint_custody_verified":False,
    "external_network_readbacks":0,"original_444_zip_observed":False,
    "unresolved_evidence_gaps":list(GAPS),"accepted_witnesses":0,
    "recovery_authorized":False,"historical_repair_authorized":False,
    "authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Source:
 custodian:str
 domain:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-505-SOURCE-v1","custodian":self.custodian,
    "domain":self.domain,"key_id":self.key_id,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Readback:
 custodian:str
 domain:str
 key_id:str
 session:str
 nonce:str
 certificate_sha256:str
 certificate_length:int
 certificate_tip:str
 certificate_records:int
 original_zip_sha256:str
 frozen_head_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-505-READBACK-v1","custodian":self.custodian,
   "domain":self.domain,"key_id":self.key_id,"session":self.session,"nonce":self.nonce,
   "certificate_sha256":self.certificate_sha256,
   "certificate_length":self.certificate_length,
   "certificate_tip":self.certificate_tip,
   "certificate_records":self.certificate_records,
   "original_zip_sha256":self.original_zip_sha256,
   "frozen_head_sha256":self.frozen_head_sha256}
def valid_sources(sources):
 return (isinstance(sources,(tuple,list)) and len(sources)==2 and
   all(isinstance(s,Source) and all(isinstance(x,str) and bool(x.strip()) for x in
   (s.custodian,s.domain,s.key_id)) and isinstance(s.public_key,bytes)
   and len(s.public_key)==32 and s.enrollment_sha256==s.enrollment() for s in sources)
   and all(getattr(sources[0],field)!=getattr(sources[1],field) for field in
   ("custodian","domain","key_id","public_key")))
def valid_attestation(a,sources,original,frozen):
 if not isinstance(a,Readback):return False
 p=next((s for s in sources if s.custodian==a.custodian),None)
 if p is None or (a.domain,a.key_id)!=(p.domain,p.key_id):return False
 if (not isinstance(a.session,str) or len(a.session)<8 or
   not isinstance(a.nonce,str) or len(a.nonce)<24 or
   not all(isinstance(x,str) and HEX.fullmatch(x) for x in (a.certificate_sha256,a.certificate_tip))
   or type(a.certificate_length) is not int or not 0<a.certificate_length<=MAX_CERT
   or type(a.certificate_records) is not int or a.certificate_records<1
   or a.original_zip_sha256!=original or a.frozen_head_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(p.public_key).verify(a.signature,canonical(a.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def replay(raw,sources,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_HISTORICAL_LINE_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("CAPACITY_EXHAUSTED_HOLD")
 tip=ZERO;forks=0;consumed=set();nonces=set()
 for i,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_HISTORICAL_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("record fields")
   if type(row["index"]) is not int or row["index"]!=i:raise Quarantine("HISTORICAL_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("HISTORICAL_PARENT_FORK_HOLD")
   if row["kind"] not in ("PARITY","FORK"):raise ValueError("kind")
   signed=row["claims"]
   if not isinstance(signed,list) or len(signed)!=2:raise ValueError("claims")
   claims=[]
   for item in signed:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("signed claim")
    payload=item["payload"]
    if not isinstance(payload,dict) or set(payload)!={"protocol","custodian","domain","key_id","session","nonce",
       "certificate_sha256","certificate_length","certificate_tip","certificate_records",
       "original_zip_sha256","frozen_head_sha256"} or payload["protocol"]!="AETHER-505-READBACK-v1":
     raise ValueError("attestation")
    a=Readback(**{k:v for k,v in payload.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not valid_attestation(a,sources,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_SIGNATURE_HOLD")
    if (a.custodian,a.session) in consumed or a.nonce in nonces:
     raise Quarantine("CONSUMED_READBACK_REPLAY_HOLD")
    consumed.add((a.custodian,a.session));nonces.add(a.nonce);claims.append(a)
   if {a.custodian for a in claims}!={s.custodian for s in sources}:
    raise Quarantine("TWO_CUSTODIANS_REQUIRED_HOLD")
   values={(a.certificate_sha256,a.certificate_length,a.certificate_tip,a.certificate_records) for a in claims}
   if (row["kind"]=="PARITY")!=(len(values)==1):
    raise Quarantine("MISCLASSIFIED_HISTORICAL_FORK_HOLD")
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=row["digest"]:raise Quarantine("HISTORICAL_DIGEST_FORK_HOLD")
   if row["kind"]=="FORK":forks+=1
   tip=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,OverflowError,UnicodeError):
   raise Quarantine("CORRUPTED_HISTORICAL_READBACK_HOLD")
 return len(lines),tip,forks,consumed,nonces

class ArchiveReadbacks:
 def __init__(self,path,sources,*,artifact_id,original_zip_sha256,frozen_head_sha256):
  if not valid_sources(sources) or type(artifact_id) is not int or artifact_id<1 or not all(
   isinstance(x,str) and HEX.fullmatch(x) for x in (original_zip_sha256,frozen_head_sha256)):
   raise ValueError("invalid immutable enrollment")
  self.path=Path(path);self.sources=tuple(sources)
  self.artifact=artifact_id;self.original=original_zip_sha256;self.frozen=frozen_head_sha256
 def _file(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE_MAX:raise Quarantine("CAPACITY_EXHAUSTED_HOLD")
  os.lseek(fd,0,os.SEEK_SET);b=bytearray()
  while len(b)<size:
   part=os.read(fd,min(size-len(b),65536))
   if not part:raise Quarantine("INTERRUPTED_READ_HOLD")
   b.extend(part)
  return bytes(b)
 def _run(self,claims=None,certificate_bytes=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,forks,consumed,nonces=replay(self._file(fd),self.sources,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return outcome("EXPECTED_READBACK_ANCHOR_FORK_HOLD",n,head,forks)
   if claims is None:return outcome("RETAINED_SIGNED_READBACK_FORK_HOLD" if forks else "LOCAL_READBACK_PARITY_HOLD",n,head,forks)
   if expected_head is None:return outcome("EXPECTED_READBACK_ANCHOR_REQUIRED_HOLD",n,head,forks)
   if n>=CAP:return outcome("CAPACITY_EXHAUSTED_HOLD",n,head,forks)
   if not isinstance(certificate_bytes,(list,tuple)) or len(certificate_bytes)!=2 or not all(
    isinstance(b,bytes) and 0<len(b)<=MAX_CERT for b in certificate_bytes):
    return outcome("TWO_CERTIFICATE_BYTE_READBACKS_REQUIRED_HOLD",n,head,forks)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    valid_attestation(a,self.sources,self.original,self.frozen) for a in claims):
    return outcome("TWO_VALID_SIGNED_READBACKS_REQUIRED_HOLD",n,head,forks)
   if {a.custodian for a in claims}!={s.custodian for s in self.sources}:
    return outcome("TWO_CUSTODIANS_REQUIRED_HOLD",n,head,forks)
   if (len({a.nonce for a in claims})!=2 or any(
       (a.custodian,a.session) in consumed or a.nonce in nonces for a in claims)):
    return outcome("REPLAYED_READBACK_CHALLENGE_HOLD",n,head,forks)
   observations=[]
   keeper_list=[Keeper(s.custodian,s.domain,s.key_id,s.public_key,
      sha256(canonical({"protocol":"AETHER-504-ENROLL-v1","custodian":s.custodian,
       "domain":s.domain,"key_id":s.key_id,"public_key":s.public_key.hex()})).hexdigest()) for s in self.sources]
   for claim,b in zip(claims,certificate_bytes):
    try:
     count,ctip,*_=historical_scan(b,keeper_list,self.artifact,self.original,self.frozen)
    except Exception:return outcome("CORRUPTED_CERTIFICATE_SOURCE_HOLD",n,head,forks)
    if (claim.certificate_sha256!=sha256(b).hexdigest() or claim.certificate_length!=len(b)
      or claim.certificate_tip!=ctip or claim.certificate_records!=count):
     return outcome("SIGNED_READBACK_BYTES_MISMATCH_HOLD",n,head,forks)
    observations.append((sha256(b).hexdigest(),len(b),ctip,count))
   is_fork=len(set(observations))!=1
   kind="FORK" if is_fork else "PARITY"
   signed=[{"payload":a.payload(),"signature_hex":a.signature.hex()} for a in sorted(claims,key=lambda x:x.custodian)]
   body={"index":n,"previous":head,"kind":kind,"claims":signed}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return outcome("INVALID_HISTORICAL_LINE_HOLD",n,head,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return outcome("INTERRUPTED_WRITE_HOLD",n,head,forks)
   os.fsync(fd)
   return outcome("RETAINED_SIGNED_READBACK_FORK_HOLD" if is_fork else
     "SYNTHETIC_CERTIFICATE_PARITY_CUSTODY_UNPROVEN_HOLD",n+1,row["digest"],forks+int(is_fork))
  except Quarantine as err:return outcome(err.code)
  except (OSError,TypeError,ValueError):return outcome("STORAGE_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def record(self,claims,certificate_bytes,*,expected_head):
  return self._run(claims,certificate_bytes,expected_head=expected_head)
