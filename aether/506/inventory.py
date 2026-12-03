"""AETHER-506: cross-run signed inventory over AETHER-505 certified readback history.

Local parity only. Fixture signers and claimed anchor copies are not independent
external custody; no verdict ever grants authority, recovery or repair.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"505"))
from readback import replay as source_replay, Source, GAPS, ZERO

HEX=re.compile(r"^[a-f0-9]{64}$")
MAX_RECORDS=512
MAX_LINE=16384
MAX_SOURCE=512*16384
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def hashobj(v):return sha256(canonical(v)).hexdigest()
def result(code,count=0,head=ZERO,source_count=0,forks=0):
 return dict(phase="AETHER-506",classification=code,inventory_records=count,inventory_tip=head,
  source_records=source_count,source_forks=forks,unresolved_evidence_gaps=list(GAPS),
  original_444_zip_observed=False,independent_historical_anchor_verified=False,
  independently_operated_custodians=0,accepted_witnesses=0,authority="HOLD",
  recovery_authorized=False,historical_repair_authorized=False)
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Attestor:
 identity:str
 domain:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def digest(self):return hashobj(dict(protocol="AETHER-506-ENROLL-v1",identity=self.identity,
   domain=self.domain,key_id=self.key_id,public_key=self.public_key.hex()))
@dataclass(frozen=True)
class Checkpoint:
 identity:str
 domain:str
 key_id:str
 epoch:str
 challenge:str
 artifact_id:int
 original_sha256:str
 frozen_sha256:str
 source_tip:str
 source_count:int
 source_forks:int
 source_bytes_sha256:str
 signature:bytes
 def payload(self):
  return dict(protocol="AETHER-506-CHECKPOINT-v1",identity=self.identity,domain=self.domain,
    key_id=self.key_id,epoch=self.epoch,challenge=self.challenge,
    artifact_id=self.artifact_id,original_sha256=self.original_sha256,
    frozen_sha256=self.frozen_sha256,source_tip=self.source_tip,
    source_count=self.source_count,source_forks=self.source_forks,
    source_bytes_sha256=self.source_bytes_sha256)
def valid_attestors(items):
 return (isinstance(items,(list,tuple)) and len(items)==2
  and all(isinstance(a,Attestor) and all(isinstance(x,str) and x for x in
  (a.identity,a.domain,a.key_id)) and isinstance(a.public_key,bytes)
  and len(a.public_key)==32 and a.enrollment_sha256==a.digest() for a in items)
  and all(getattr(items[0],f)!=getattr(items[1],f) for f in
  ("identity","domain","key_id","public_key")))
def valid_checkpoint(c,attestors,artifact,original,frozen):
 if not isinstance(c,Checkpoint):return False
 a=next((a for a in attestors if a.identity==c.identity),None)
 if a is None or (c.domain,c.key_id)!=(a.domain,a.key_id):return False
 if (type(c.artifact_id) is not int or c.artifact_id!=artifact
    or c.original_sha256!=original or c.frozen_sha256!=frozen
    or not isinstance(c.epoch,str) or len(c.epoch)<8
    or not isinstance(c.challenge,str) or len(c.challenge)<24
    or not isinstance(c.source_tip,str) or not HEX.fullmatch(c.source_tip)
    or not isinstance(c.source_bytes_sha256,str) or not HEX.fullmatch(c.source_bytes_sha256)
    or type(c.source_count) is not int or c.source_count<1
    or type(c.source_forks) is not int or c.source_forks<0):return False
 try:
  Ed25519PublicKey.from_public_bytes(a.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def scan_inventory(data,attestors,artifact,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("INTERRUPTED_INVENTORY_LINE_HOLD")
 rows=data[:-1].split(b"\n") if data else []
 if len(rows)>MAX_RECORDS:raise Quarantine("INVENTORY_CAPACITY_HOLD")
 head=ZERO;count=0;source_count=0;source_tip=ZERO;source_forks=0
 epochs=set();challenges=set();forks=0
 for index,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_INVENTORY_RECORD_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","source_prefix_sha256","claims","digest"}:
    raise ValueError("record")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("INVENTORY_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("INVENTORY_PARENT_FORK_HOLD")
   if row["kind"] not in ("MATCH","FORK"):raise ValueError("kind")
   claims=row["claims"]
   if not isinstance(claims,list) or len(claims)!=2:raise ValueError("claims")
   recovered=[]
   for item in claims:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("claim")
    payload=item["payload"]
    fields={"protocol","identity","domain","key_id","epoch","challenge",
       "artifact_id","original_sha256","frozen_sha256","source_tip",
       "source_count","source_forks","source_bytes_sha256"}
    if not isinstance(payload,dict) or set(payload)!=fields or payload["protocol"]!="AETHER-506-CHECKPOINT-v1":
     raise ValueError("payload")
    c=Checkpoint(**{k:v for k,v in payload.items() if k!="protocol"},
      signature=bytes.fromhex(item["signature_hex"]))
    if not valid_checkpoint(c,attestors,artifact,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_ANCHOR_SIGNATURE_HOLD")
    if (c.identity,c.epoch) in epochs or c.challenge in challenges:
     raise Quarantine("CONSUMED_CHECKPOINT_REPLAY_HOLD")
    epochs.add((c.identity,c.epoch));challenges.add(c.challenge);recovered.append(c)
   if {c.identity for c in recovered}!={a.identity for a in attestors}:
    raise Quarantine("MISSING_ATTESTOR_HISTORY_HOLD")
   observations={(c.source_tip,c.source_count,c.source_forks,c.source_bytes_sha256) for c in recovered}
   if (row["kind"]=="MATCH")!=(len(observations)==1):
    raise Quarantine("MISCLASSIFIED_SIGNED_FORK_HOLD")
   if row["kind"]=="MATCH":
    c=recovered[0]
    if c.source_count<=source_count or c.source_forks<source_forks:
     raise Quarantine("HISTORICAL_SOURCE_ROLLBACK_HOLD")
    if not isinstance(row["source_prefix_sha256"],str) or not HEX.fullmatch(row["source_prefix_sha256"]):
     raise ValueError("prefix")
    source_count=c.source_count;source_tip=c.source_tip;source_forks=c.source_forks
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","source_prefix_sha256","claims")}
   if row["digest"]!=hashobj(body):raise Quarantine("INVENTORY_DIGEST_FORK_HOLD")
   head=row["digest"];count+=1
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPT_INVENTORY_HOLD")
 return count,head,source_count,source_tip,source_forks,epochs,challenges,forks

class Inventory:
 def __init__(self,path,sources,attestors,*,artifact_id,original_sha256,frozen_sha256):
  if (not valid_attestors(attestors) or not isinstance(sources,(list,tuple))
     or len(sources)!=2 or not all(isinstance(s,Source) and s.enrollment_sha256==s.enrollment() for s in sources)
     or len({s.custodian for s in sources})!=2
     or type(artifact_id) is not int or artifact_id<1
     or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_sha256,frozen_sha256))):
   raise ValueError("untrusted immutable enrollment")
  self.path=Path(path);self.sources=tuple(sources);self.attestors=tuple(attestors)
  self.artifact=artifact_id;self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>MAX_RECORDS*MAX_LINE:raise Quarantine("INVENTORY_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<size:
   block=os.read(fd,min(65536,size-len(data)))
   if not block:raise Quarantine("INTERRUPTED_INVENTORY_READ_HOLD")
   data.extend(block)
  return bytes(data)
 def _operate(self,claims=None,source_bytes=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,old_count,old_tip,old_forks,epochs,consumed,forks=scan_inventory(
      self._read(fd),self.attestors,self.artifact,self.original,self.frozen)
   if expected_tip is not None and expected_tip!=head:
    return result("EXPECTED_INVENTORY_ANCHOR_FORK_HOLD",n,head,old_count,forks)
   if claims is None:return result(
     "RETAINED_SIGNED_INVENTORY_FORK_HOLD" if forks else "LOCAL_INVENTORY_PARITY_HOLD",
     n,head,old_count,forks)
   if expected_tip is None:return result("EXPECTED_INVENTORY_ANCHOR_REQUIRED_HOLD",n,head,old_count,forks)
   if n>=MAX_RECORDS:return result("INVENTORY_CAPACITY_HOLD",n,head,old_count,forks)
   if not isinstance(source_bytes,bytes) or not 0<len(source_bytes)<=MAX_SOURCE:
    return result("SOURCE_READBACK_BYTES_REQUIRED_HOLD",n,head,old_count,forks)
   try:
    now_count,now_tip,now_forks,_,_=source_replay(source_bytes,self.sources,self.original,self.frozen)
   except Exception:return result("INVALID_SIGNED_SOURCE_HISTORY_HOLD",n,head,old_count,forks)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
     valid_checkpoint(c,self.attestors,self.artifact,self.original,self.frozen) for c in claims):
    return result("TWO_SIGNED_CHECKPOINTS_REQUIRED_HOLD",n,head,old_count,forks)
   if {c.identity for c in claims}!={a.identity for a in self.attestors}:
    return result("TWO_ATTESTORS_REQUIRED_HOLD",n,head,old_count,forks)
   if any((c.identity,c.epoch) in epochs or c.challenge in consumed for c in claims) or claims[0].challenge==claims[1].challenge:
    return result("CONSUMED_ANCHOR_CHALLENGE_HOLD",n,head,old_count,forks)
   if now_count<=old_count:return result("SOURCE_ROLLBACK_OR_REPLAY_HOLD",n,head,old_count,forks)
   source_lines=source_bytes[:-1].split(b"\n")
   if old_count and (len(source_lines)<old_count or json.loads(source_lines[old_count-1])["digest"]!=old_tip):
    return result("HISTORICAL_SOURCE_PREFIX_FORK_HOLD",n,head,old_count,forks)
   if now_forks<old_forks:return result("SIGNED_SOURCE_FORK_ERASURE_HOLD",n,head,old_count,forks)
   expected=(now_tip,now_count,now_forks,sha256(source_bytes).hexdigest())
   observations={(c.source_tip,c.source_count,c.source_forks,c.source_bytes_sha256) for c in claims}
   fork=observations!={expected}
   kind="FORK" if fork else "MATCH"
   signed=[{"payload":c.payload(),"signature_hex":c.signature.hex()} for c in sorted(claims,key=lambda x:x.identity)]
   prefix_digest=sha256(b"".join(source_lines[:old_count])).hexdigest() if old_count else sha256(b"").hexdigest()
   body={"index":n,"previous":head,"kind":kind,"source_prefix_sha256":prefix_digest,"claims":signed}
   row={**body,"digest":hashobj(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return result("INVALID_INVENTORY_RECORD_HOLD",n,head,old_count,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return result("INTERRUPTED_INVENTORY_WRITE_HOLD",n,head,old_count,forks)
   os.fsync(fd)
   return result("RETAINED_SIGNED_INVENTORY_FORK_HOLD" if fork else
     "LOCAL_ANCHOR_PARITY_CUSTODY_UNPROVEN_HOLD",n+1,row["digest"],now_count,forks+int(fork))
  except Quarantine as e:return result(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return result("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def append(self,claims,source_bytes,*,expected_tip):
  return self._operate(claims,source_bytes,expected_tip=expected_tip)
