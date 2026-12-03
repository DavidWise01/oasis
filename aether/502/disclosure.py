"""AETHER-502: offline signed disclosure and frozen-tip challenge.

Locally retained append-only disclosure log. Two nominal custodians sign a
challenge binding the AETHER-501 registry head and any historical fork count.
No independent external retention is asserted. All classifications HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"501"))
from registry import scan as scan501
HEX=re.compile(r"^[0-9a-f]{64}$")
ZERO="0"*64
CAP=1024
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def hashobj(x):return sha256(canonical(x)).hexdigest()
@dataclass(frozen=True)
class Pin:
 custodian:str
 domain:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):return hashobj({"protocol":"AETHER-502-ENROLL-v1","custodian":self.custodian,"domain":self.domain,"key_id":self.key_id,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Claim:
 custodian:str
 domain:str
 key_id:str
 session:str
 nonce:str
 artifact_id:int
 original_sha256:str
 frozen_sha256:str
 registry_head:str
 registry_records:int
 fork_count:int
 signature:bytes
 def payload(self):return {"protocol":"AETHER-502-DISCLOSE-v1","custodian":self.custodian,"domain":self.domain,"key_id":self.key_id,"session":self.session,"nonce":self.nonce,"artifact_id":self.artifact_id,"original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256,"registry_head":self.registry_head,"registry_records":self.registry_records,"fork_count":self.fork_count}
def hold(code,records=0,tip=ZERO,disputes=0):
 return {"phase":"AETHER-502","classification":code,"disclosures":records,"disclosure_tip":tip,"conflicts":disputes,"independently_retained_checkpoint":False,"external_custodians_verified":0,"original_444_zip_observed":False,"accepted_witnesses":0,"recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
def pins_valid(pins):
 return isinstance(pins,(tuple,list)) and len(pins)==2 and all(isinstance(p,Pin) and isinstance(p.custodian,str) and p.custodian and isinstance(p.domain,str) and p.domain and isinstance(p.key_id,str) and p.key_id and isinstance(p.public_key,bytes) and len(p.public_key)==32 and p.enrollment_sha256==p.enrollment() for p in pins) and all(getattr(pins[0],v)!=getattr(pins[1],v) for v in ("custodian","domain","key_id","public_key"))
def verify_claim(c,pins,artifact,original,frozen):
 if not isinstance(c,Claim):return False
 p=next((p for p in pins if p.custodian==c.custodian),None)
 if p is None or (p.domain,p.key_id)!=(c.domain,c.key_id):return False
 if not isinstance(c.session,str) or len(c.session)<8 or not isinstance(c.nonce,str) or len(c.nonce)<24:return False
 if c.artifact_id!=artifact or type(c.artifact_id) is not int or c.original_sha256!=original or c.frozen_sha256!=frozen:return False
 if not isinstance(c.registry_head,str) or not HEX.fullmatch(c.registry_head):return False
 if type(c.registry_records) is not int or c.registry_records<0 or type(c.fork_count) is not int or c.fork_count<0:return False
 try:
  Ed25519PublicKey.from_public_bytes(p.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (ValueError,TypeError,InvalidSignature,AttributeError):return False
def replay(raw,pins,artifact,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_DISCLOSURE_LINE_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("DISCLOSURE_CAPACITY_HOLD")
 previous=ZERO;consumed=set();nonces=set();forks=0
 for i,line in enumerate(rows):
  if not line or len(line)>8192:raise Quarantine("INVALID_DISCLOSURE_SIZE_HOLD")
  try:
   r=json.loads(line)
   if canonical(r)!=line or set(r)!={"index","previous","kind","claim","signature_hex","digest"}:raise ValueError("fields")
   if type(r["index"]) is not int or r["index"]!=i:raise Quarantine("DISCLOSURE_INDEX_FORK_HOLD")
   if r["previous"]!=previous:raise Quarantine("DISCLOSURE_PARENT_FORK_HOLD")
   payload=r["claim"]
   if not isinstance(payload,dict) or set(payload)!={"protocol","custodian","domain","key_id","session","nonce","artifact_id","original_sha256","frozen_sha256","registry_head","registry_records","fork_count"} or payload["protocol"]!="AETHER-502-DISCLOSE-v1":raise ValueError("payload")
   c=Claim(**{k:v for k,v in payload.items() if k!="protocol"},signature=bytes.fromhex(r["signature_hex"]))
   if not verify_claim(c,pins,artifact,original,frozen):raise Quarantine("INVALID_SIGNED_DISCLOSURE_HOLD")
   identity=(c.custodian,c.session)
   if identity in consumed or c.nonce in nonces:raise Quarantine("REPLAYED_DISCLOSURE_CHALLENGE_HOLD")
   consumed.add((c.custodian,c.session));nonces.add(c.nonce)
   if r["kind"] not in ("MATCH","FORK"):raise ValueError("kind")
   if r["kind"]=="FORK":forks+=1
   body={k:r[k] for k in ("index","previous","kind","claim","signature_hex")}
   if r["digest"]!=hashobj(body):raise Quarantine("DISCLOSURE_DIGEST_FORK_HOLD")
   previous=r["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_DISCLOSURE_HOLD")
 return len(rows),previous,consumed,nonces,forks
class Disclosure:
 def __init__(self,path,pins,*,artifact_id,original_sha256,frozen_sha256):
  if not pins_valid(pins) or type(artifact_id) is not int or artifact_id<1 or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_sha256,frozen_sha256)):raise ValueError("immutable pins")
  self.path=Path(path);self.pins=tuple(pins);self.artifact=artifact_id;self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*8192:raise Quarantine("DISCLOSURE_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<size:
   part=os.read(fd,min(65536,size-len(data)))
   if not part:raise Quarantine("TRUNCATED_DISCLOSURE_LINE_HOLD")
   data.extend(part)
  return bytes(data)
 def _run(self,claim=None,*,expected_head=None,registry_bytes=None,expected_registry_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claim is not None else fcntl.LOCK_SH)
   count,head,consumed,nonces,forks=replay(self._read(fd),self.pins,self.artifact,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("EXPECTED_DISCLOSURE_TIP_FORK_HOLD",count,head,forks)
   if claim is None:return hold("HISTORICAL_FORK_DISCLOSED_HOLD" if forks else "LOCAL_DISCLOSURE_REPLAY_HOLD",count,head,forks)
   if expected_head is None:return hold("EXPECTED_DISCLOSURE_TIP_REQUIRED_HOLD",count,head,forks)
   if count>=CAP:return hold("DISCLOSURE_CAPACITY_HOLD",count,head,forks)
   if not verify_claim(claim,self.pins,self.artifact,self.original,self.frozen):return hold("INVALID_SIGNED_DISCLOSURE_HOLD",count,head,forks)
   if (claim.custodian,claim.session) in consumed or claim.nonce in nonces:
    return hold("CONSUMED_DISCLOSURE_REPLAY_HOLD",count,head,forks)
   if not isinstance(registry_bytes,bytes):return hold("REGISTRY_BYTES_REQUIRED_HOLD",count,head,forks)
   try:
    rcount,rhead,enroll,used,rconflicts=scan501(registry_bytes,self.artifact,self.original,self.frozen)
   except Exception:return hold("INVALID_OR_CORRUPTED_REGISTRY_HOLD",count,head,forks)
   if expected_registry_head is not None and rhead!=expected_registry_head:return hold("EXTERNALLY_CLAIMED_REGISTRY_FORK_HOLD",count,head,forks)
   is_fork=(claim.registry_head,claim.registry_records,claim.fork_count)!=(rhead,rcount,len(rconflicts))
   kind="FORK" if is_fork else "MATCH"
   body={"index":count,"previous":head,"kind":kind,"claim":claim.payload(),"signature_hex":claim.signature.hex()}
   row={**body,"digest":hashobj(body)}
   data=canonical(row)+b"\n"
   if len(data)>8192:return hold("INVALID_DISCLOSURE_SIZE_HOLD",count,head,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,data)!=len(data):return hold("INTERRUPTED_DISCLOSURE_WRITE_HOLD",count,head,forks)
   os.fsync(fd)
   return hold("HISTORICAL_FORK_DISCLOSED_HOLD" if is_fork else "SIGNED_DISCLOSURE_RETAINED_CUSTODY_UNPROVEN_HOLD",count+1,row["digest"],forks+int(is_fork))
  except Quarantine as q:return hold(q.code)
  except (OSError,TypeError,ValueError):return hold("STORAGE_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def append(self,claim,*,expected_head,registry_bytes,expected_registry_head=None):
  return self._run(claim,expected_head=expected_head,registry_bytes=registry_bytes,expected_registry_head=expected_registry_head)
