"""AETHER-513: off-host checkpoint CLAIM reconciliation, revocation inheritance.

All bytes and signatures are supplied by the caller. The 'off-host' endpoint
is a signed *claim*, not proof of independently administered remote custody.
No code path authorizes restoration, finality, repair or accepted witnesses.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import importlib.util,fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

# Import the exact predecessor without its generic 'readback' module name.
_spec=importlib.util.spec_from_file_location("aether512_frozen_reader",Path(__file__).resolve().parents[1]/"512"/"readback.py")
_previous=importlib.util.module_from_spec(_spec)
sys.modules[_spec.name]=_previous
_spec.loader.exec_module(_previous)
scan512=_previous.replay
Keeper=_previous.Keeper
GAPS=_previous.GAPS
ZERO=_previous.ZERO
CAP=512
LINE_MAX=16384
SOURCE_MAX=CAP*LINE_MAX
HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,count=0,tip=ZERO,forks=0,revocations=0):
 return {"phase":"AETHER-513","classification":code,"records":count,
 "journal_tip":tip,"retained_forks":forks,"inherited_revocations":revocations,
 "independently_acquired_offhost_receipts":0,"independent_custody_verified":False,
 "original_444_zip_observed":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Checkpoint:
 identity:str
 endpoint_label:str
 epoch:str
 nonce:str
 readback_sha256:str
 readback_length:int
 readback_count:int
 readback_head:str
 inherited_revocations:tuple
 original_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-513-OFFHOST-CLAIM-v1","identity":self.identity,
   "endpoint_label":self.endpoint_label,"epoch":self.epoch,"nonce":self.nonce,
   "readback_sha256":self.readback_sha256,
   "readback_length":self.readback_length,"readback_count":self.readback_count,
   "readback_head":self.readback_head,
   "inherited_revocations":list(self.inherited_revocations),
   "original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256}
def valid_keepers(keepers):
 return (isinstance(keepers,(tuple,list)) and len(keepers)==2 and all(
  isinstance(k,Keeper) and k.enrollment_sha256==k.enrollment()
  and isinstance(k.public_key,bytes) and len(k.public_key)==32 for k in keepers)
  and all(getattr(keepers[0],v)!=getattr(keepers[1],v) for v in
   ("identity","domain","public_key")))
def verified(c,keepers,original,frozen):
 if not isinstance(c,Checkpoint):return False
 k=next((k for k in keepers if k.identity==c.identity),None)
 if k is None:return False
 if (not isinstance(c.endpoint_label,str) or not c.endpoint_label
   or not isinstance(c.epoch,str) or len(c.epoch)<8
   or not isinstance(c.nonce,str) or len(c.nonce)<24
   or not isinstance(c.readback_sha256,str) or not HEX.fullmatch(c.readback_sha256)
   or not isinstance(c.readback_head,str) or not HEX.fullmatch(c.readback_head)
   or type(c.readback_length) is not int or not 0<c.readback_length<=SOURCE_MAX
   or type(c.readback_count) is not int or not 0<c.readback_count<=CAP
   or not isinstance(c.inherited_revocations,tuple)
   or not all(isinstance(i,str) and i for i in c.inherited_revocations)
   or tuple(sorted(set(c.inherited_revocations)))!=c.inherited_revocations
   or c.original_sha256!=original or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(k.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def scan(raw,keepers,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_CHECKPOINT_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("CHECKPOINT_CAPACITY_HOLD")
 head=ZERO;forks=0;used_epoch=set();used_nonce=set();old_count=0;old_head=ZERO;revoked=set()
 claim_fields={"protocol","identity","endpoint_label","epoch","nonce",
  "readback_sha256","readback_length","readback_count","readback_head",
  "inherited_revocations","original_sha256","frozen_sha256"}
 for i,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_CHECKPOINT_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("record fields")
   if type(row["index"]) is not int or row["index"]!=i:
    raise Quarantine("CHECKPOINT_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("CHECKPOINT_PARENT_FORK_HOLD")
   if row["kind"] not in ("PARITY","FORK"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   recovered=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("item")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!=claim_fields or p["protocol"]!="AETHER-513-OFFHOST-CLAIM-v1":
     raise ValueError("payload")
    claim=Checkpoint(**{k:tuple(v) if k=="inherited_revocations" else v
      for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not verified(claim,keepers,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_KEEPER_SIGNATURE_HOLD")
    if (claim.identity,claim.epoch) in used_epoch or claim.nonce in used_nonce:
     raise Quarantine("CONSUMED_HISTORICAL_KEEPER_CHALLENGE_HOLD")
    used_epoch.add((claim.identity,claim.epoch));used_nonce.add(claim.nonce);recovered.append(claim)
   if {c.identity for c in recovered}!={k.identity for k in keepers}:
    raise Quarantine("MISSING_HISTORICAL_KEEPER_HOLD")
   values={(c.readback_sha256,c.readback_length,c.readback_count,
     c.readback_head,c.inherited_revocations) for c in recovered}
   if (row["kind"]=="PARITY")!=(len(values)==1):
    raise Quarantine("MISCLASSIFIED_SIGNED_CHECKPOINT_FORK_HOLD")
   if row["kind"]=="PARITY":
    c=recovered[0]
    if c.readback_count<old_count or not revoked.issubset(c.inherited_revocations):
     raise Quarantine("HISTORICAL_REVOCATION_ROLLBACK_HOLD")
    if old_count and c.readback_count==old_count and c.readback_head!=old_head:
     raise Quarantine("HISTORICAL_SOURCE_HEAD_FORK_HOLD")
    old_count=c.readback_count;old_head=c.readback_head
    revoked=set(c.inherited_revocations)
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("CHECKPOINT_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_CHECKPOINT_JOURNAL_HOLD")
 return len(lines),head,forks,used_epoch,used_nonce,old_count,old_head,revoked

class ExternalCheckpoint:
 def __init__(self,path,keepers,*,original_sha256,frozen_sha256):
  if not valid_keepers(keepers) or not all(isinstance(h,str) and HEX.fullmatch(h)
   for h in (original_sha256,frozen_sha256)):
   raise ValueError("invalid frozen enrollment")
  self.path=Path(path);self.keepers=tuple(keepers)
  self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  count=os.fstat(fd).st_size
  if count>CAP*LINE_MAX:raise Quarantine("CHECKPOINT_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<count:
   b=os.read(fd,min(65536,count-len(data)))
   if not b:raise Quarantine("INTERRUPTED_CHECKPOINT_READ_HOLD")
   data.extend(b)
  return bytes(data)
 def _run(self,claims=None,copies=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,forks,epochs,nonces,old_count,old_tip,revoked=scan(
     self._read(fd),self.keepers,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return hold("EXPECTED_CHECKPOINT_HEAD_FORK_HOLD",n,head,forks,len(revoked))
   if claims is None:return hold(
     "RETAINED_SIGNED_CHECKPOINT_FORK_HOLD" if forks else "LOCAL_CHECKPOINT_REPLAY_HOLD",
     n,head,forks,len(revoked))
   if expected_head is None:return hold("EXPECTED_CHECKPOINT_HEAD_REQUIRED_HOLD",n,head,forks,len(revoked))
   if n>=CAP:return hold("CHECKPOINT_CAPACITY_HOLD",n,head,forks,len(revoked))
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
    verified(c,self.keepers,self.original,self.frozen) for c in claims):
    return hold("TWO_SIGNED_OFFHOST_CLAIMS_REQUIRED_HOLD",n,head,forks,len(revoked))
   if {c.identity for c in claims}!={k.identity for k in self.keepers}:
    return hold("TWO_KEEPER_IDENTITIES_REQUIRED_HOLD",n,head,forks,len(revoked))
   if (len({c.endpoint_label for c in claims})!=2 or claims[0].nonce==claims[1].nonce
     or any((c.identity,c.epoch) in epochs or c.nonce in nonces for c in claims)):
    return hold("ALIASED_OR_CONSUMED_KEEPER_CHALLENGE_HOLD",n,head,forks,len(revoked))
   if not isinstance(copies,(tuple,list)) or len(copies)!=2:
    return hold("TWO_EXACT_READBACK_COPIES_REQUIRED_HOLD",n,head,forks,len(revoked))
   states=[]
   for c,b in zip(claims,copies):
    if not isinstance(b,bytes) or not 0<len(b)<=SOURCE_MAX:
     return hold("EXACT_READBACK_BYTES_REQUIRED_HOLD",n,head,forks,len(revoked))
    try:count,tip,source_forks,*rest=scan512(b,self.keepers,self.original,self.frozen)
    except Exception:return hold("INVALID_SIGNED_READBACK_SOURCE_HOLD",n,head,forks,len(revoked))
    inherited=tuple(sorted(rest[2])) # scan512 rest: epochs,nonces,revoked,old_count,old_head
    observed=(sha256(b).hexdigest(),len(b),count,tip,inherited)
    declared=(c.readback_sha256,c.readback_length,c.readback_count,
      c.readback_head,c.inherited_revocations)
    if observed!=declared:return hold("SIGNED_OFFHOST_SOURCE_MISMATCH_HOLD",n,head,forks,len(revoked))
    states.append(observed)
   match=states[0]==states[1]
   if match and (states[0][2]<old_count or not revoked.issubset(set(states[0][4]))):
    return hold("REVOKED_LINEAGE_ROLLBACK_HOLD",n,head,forks,len(revoked))
   if match and old_count:
    for b in copies:
     lines=b[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
      return hold("ORIGINAL_SOURCE_PREFIX_FORK_HOLD",n,head,forks,len(revoked))
   kind="PARITY" if match else "FORK"
   body={"index":n,"previous":head,"kind":kind,
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda c:c.identity)]}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return hold("CHECKPOINT_RECORD_OVER_BUDGET_HOLD",n,head,forks,len(revoked))
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_CHECKPOINT_WRITE_HOLD",n,head,forks,len(revoked))
   os.fsync(fd)
   return hold("RETAINED_SIGNED_CHECKPOINT_FORK_HOLD" if kind=="FORK" else
    "SIGNED_OFFHOST_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],forks+int(kind=="FORK"),
    len(states[0][4]) if match else len(revoked))
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def submit(self,claims,copies,*,expected_head):return self._run(claims,copies,expected_head=expected_head)
