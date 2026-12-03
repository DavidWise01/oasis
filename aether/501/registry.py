"""AETHER-501: durable enrollment and consumed signed-tip challenge registry.

Local, append-only JSONL with SHA-256 ancestry and cooperating process flock.
No automatic repair of interrupted writes or forks. Signing keys and simulated
custodians are caller-owned, so independent custody and authority remain HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
HEX=re.compile(r"^[0-9a-f]{64}$")
ZERO="0"*64
CAP=1024
LINE_MAX=8192
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,head=ZERO,count=0,conflicts=0):
 return {"phase":"AETHER-501","classification":code,"head":head,"records":count,"conflicts":conflicts,
   "external_readback_verified":False,"independent_custodian_verified":False,
   "accepted_witnesses":0,"recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class Enrollment:
 custodian:str
 domain:str
 key_id:str
 public_key:bytes
 def payload(self):
  return {"custodian":self.custodian,"domain":self.domain,"key_id":self.key_id,"public_key":self.public_key.hex()}
 def fingerprint(self):return digest({"protocol":"AETHER-501-ENROLL-v1",**self.payload()})
@dataclass(frozen=True)
class Tip:
 custodian:str
 key_id:str
 session:str
 nonce:str
 artifact_id:int
 original_sha256:str
 frozen_sha256:str
 journal_tip:str
 events:int
 commits:int
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-501-TIP-v1","custodian":self.custodian,"key_id":self.key_id,
    "session":self.session,"nonce":self.nonce,"artifact_id":self.artifact_id,
    "original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256,
    "journal_tip":self.journal_tip,"events":self.events,"commits":self.commits}
def valid_enrollment(e):
 return isinstance(e,Enrollment) and all(isinstance(x,str) and bool(x) for x in (e.custodian,e.domain,e.key_id)) and isinstance(e.public_key,bytes) and len(e.public_key)==32
def valid_tip(t,e,artifact,original,frozen):
 if not isinstance(t,Tip) or t.custodian!=e.custodian or t.key_id!=e.key_id:return False
 if type(t.artifact_id) is not int or t.artifact_id!=artifact:return False
 if t.original_sha256!=original or t.frozen_sha256!=frozen:return False
 if not isinstance(t.journal_tip,str) or not HEX.fullmatch(t.journal_tip):return False
 if type(t.events) is not int or type(t.commits) is not int or t.events<0 or t.commits<0:return False
 if not isinstance(t.session,str) or len(t.session)<8 or not isinstance(t.nonce,str) or len(t.nonce)<24:return False
 try:
  Ed25519PublicKey.from_public_bytes(e.public_key).verify(t.signature,canonical(t.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
def scan(raw,artifact,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("INTERRUPTED_LINE_QUARANTINE_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("REGISTRY_CAPACITY_HOLD")
 tip=ZERO;enroll={};domains=set();keys=set();consumed=set();conflicts=[]
 for index,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_RECORD_SIZE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","data","digest"}:raise ValueError("noncanonical")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("HISTORICAL_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("HISTORICAL_PARENT_FORK_HOLD")
   if row["digest"]!=digest({k:row[k] for k in ("index","previous","kind","data")}):raise Quarantine("HISTORICAL_DIGEST_FORK_HOLD")
   payload=row["data"]
   if not isinstance(payload,dict):raise ValueError("payload")
   if row["kind"]=="ENROLL":
    if set(payload)!={"custodian","domain","key_id","public_key"}:raise ValueError("enroll-fields")
    e=Enrollment(payload["custodian"],payload["domain"],payload["key_id"],bytes.fromhex(payload["public_key"]))
    if not valid_enrollment(e):raise ValueError("enrollment")
    if e.custodian in enroll:
     if enroll[e.custodian]!=e:raise Quarantine("SUBSTITUTED_ENROLLMENT_HISTORY_HOLD")
     raise Quarantine("DUPLICATE_ENROLLMENT_HOLD")
    if e.domain in domains or e.public_key in keys:raise Quarantine("CLONED_CUSTODIAN_HOLD")
    enroll[e.custodian]=e;domains.add(e.domain);keys.add(e.public_key)
   elif row["kind"] in ("CONSUME","FORK"):
    if set(payload)!={"receipt","signature_hex"}:raise ValueError("tip-fields")
    r=payload["receipt"]
    if not isinstance(r,dict) or set(r)!={"protocol","custodian","key_id","session","nonce","artifact_id","original_sha256","frozen_sha256","journal_tip","events","commits"} or r["protocol"]!="AETHER-501-TIP-v1":
     raise ValueError("receipt")
    t=Tip(**{k:v for k,v in r.items() if k!="protocol"},signature=bytes.fromhex(payload["signature_hex"]))
    e=enroll.get(t.custodian)
    if e is None or not valid_tip(t,e,artifact,original,frozen):raise Quarantine("INVALID_HISTORICAL_SIGNATURE_HOLD")
    identity=(t.custodian,t.session)
    if identity in consumed or any(n==t.nonce for _,_,n in consumed):
     raise Quarantine("CHALLENGE_CONSUMPTION_REPLAY_HOLD")
    consumed.add((t.custodian,t.session,t.nonce))
    if row["kind"]=="FORK":conflicts.append(t.journal_tip)
   else:raise ValueError("kind")
   tip=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_REGISTRY_HOLD")
 return len(lines),tip,enroll,consumed,conflicts
class Registry:
 def __init__(self,path,*,artifact_id,original_sha256,frozen_sha256):
  if type(artifact_id) is not int or artifact_id<1 or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_sha256,frozen_sha256)):
   raise ValueError("immutable ancestry")
  self.path=Path(path);self.artifact=artifact_id;self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE_MAX:raise Quarantine("REGISTRY_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET)
  pieces=[];remaining=size
  while remaining:
   block=os.read(fd,min(65536,remaining))
   if not block:raise Quarantine("INTERRUPTED_READ_HOLD")
   pieces.append(block);remaining-=len(block)
  return b"".join(pieces)
 def _operate(self,kind=None,obj=None,*,expected_head=None,expected_count=None,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if kind else fcntl.LOCK_SH)
   count,head,enroll,consumed,conflicts=scan(self._read(fd),self.artifact,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("EXPECTED_ANCHOR_FORK_HOLD",head,count,len(conflicts))
   if expected_count is not None and expected_count!=count:return hold("STALE_REGISTRY_SNAPSHOT_HOLD",head,count,len(conflicts))
   if kind is None:
    return hold("HISTORICAL_FORK_RETAINED_HOLD" if conflicts else "LOCAL_REGISTRY_PARITY_CUSTODY_UNPROVEN_HOLD",head,count,len(conflicts))
   if expected_head is None or expected_count is None:return hold("EXPECTED_ANCHOR_REQUIRED_HOLD",head,count,len(conflicts))
   if count>=CAP:return hold("REGISTRY_CAPACITY_HOLD",head,count,len(conflicts))
   if kind=="ENROLL":
    if not valid_enrollment(obj):return hold("INVALID_ENROLLMENT_HOLD",head,count,len(conflicts))
    if obj.custodian in enroll:return hold("ENROLLMENT_IMMUTABLE_HOLD",head,count,len(conflicts))
    if any(obj.domain==e.domain or obj.public_key==e.public_key for e in enroll.values()):
     return hold("CLONED_CUSTODIAN_HOLD",head,count,len(conflicts))
    payload=obj.payload()
   elif kind in ("CONSUME","FORK"):
    e=enroll.get(getattr(obj,"custodian",None))
    if e is None or not valid_tip(obj,e,self.artifact,self.original,self.frozen):
     return hold("INVALID_SIGNED_TIP_HOLD",head,count,len(conflicts))
    if any(i==obj.custodian and (s==obj.session or n==obj.nonce) for i,s,n in consumed):
     return hold("CONSUMED_CHALLENGE_REPLAY_HOLD",head,count,len(conflicts))
    if kind=="CONSUME" and conflicts:return hold("HISTORICAL_FORK_RETAINED_HOLD",head,count,len(conflicts))
    if kind=="CONSUME" and expected_tip!=obj.journal_tip:
     return hold("SIGNED_TIP_CONFLICT_REQUIRES_FORK_HOLD",head,count,len(conflicts))
    if kind=="FORK" and expected_tip==obj.journal_tip:
     return hold("NO_CONFLICT_TO_PRESERVE_HOLD",head,count,len(conflicts))
    payload={"receipt":obj.payload(),"signature_hex":obj.signature.hex()}
   else:return hold("INVALID_RECORD_KIND_HOLD",head,count,len(conflicts))
   body={"index":count,"previous":head,"kind":kind,"data":payload}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return hold("INVALID_RECORD_SIZE_HOLD",head,count,len(conflicts))
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_WRITE_HOLD",head,count,len(conflicts))
   os.fsync(fd)
   return hold("HISTORICAL_FORK_RETAINED_HOLD" if kind=="FORK" else "PERSISTENT_RECORD_APPENDED_CUSTODY_UNPROVEN_HOLD",row["digest"],count+1,len(conflicts)+(kind=="FORK"))
  except Quarantine as q:return hold(q.code)
  except (OSError,ValueError,TypeError):return hold("STORAGE_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def replay(self,*,expected_head=None,expected_count=None):
  return self._operate(expected_head=expected_head,expected_count=expected_count)
 def enroll(self,obj,*,expected_head,expected_count):
  return self._operate("ENROLL",obj,expected_head=expected_head,expected_count=expected_count)
 def consume(self,obj,*,expected_head,expected_count,expected_tip):
  return self._operate("CONSUME",obj,expected_head=expected_head,expected_count=expected_count,expected_tip=expected_tip)
 def preserve_fork(self,obj,*,expected_head,expected_count,expected_tip):
  return self._operate("FORK",obj,expected_head=expected_head,expected_count=expected_count,expected_tip=expected_tip)
