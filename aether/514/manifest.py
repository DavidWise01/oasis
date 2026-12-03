"""AETHER-514 — signed readback manifest, nonce high-water and custody dispute quarantine.

OFFLINE evidence only. Caller-supplied copies and two locally generated signing
keys never establish independently administered external custody.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import importlib.util,fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

p=Path(__file__).resolve().parents[1]/"513"/"offhost.py"
spec=importlib.util.spec_from_file_location("aether513_checkpoint_source",p)
pre=importlib.util.module_from_spec(spec);sys.modules[spec.name]=pre;spec.loader.exec_module(pre)
scan513=pre.scan
Keeper=pre.Keeper
GAPS=pre.GAPS
ZERO=pre.ZERO
CAP=512
MAX_LINE=16384
SOURCE_MAX=CAP*MAX_LINE
HEX=re.compile(r"^[a-f0-9]{64}$")
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,n=0,tip=ZERO,forks=0,highwater=0):
 return {"phase":"AETHER-514","classification":code,"records":n,"head":tip,
 "retained_forks":forks,"nonce_highwater":highwater,
 "external_independent_receipts":0,"independent_custody_verified":False,
 "original_444_zip_observed":False,"unresolved_evidence_gaps":list(GAPS),
 "accepted_witnesses":0,"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Manifest:
 identity:str
 domain:str
 round:int
 nonce:str
 source_sha256:str
 source_length:int
 source_count:int
 source_tip:str
 source_forks:int
 original_sha256:str
 frozen_sha256:str
 external_anchor_claim:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-514-MANIFEST-v1","identity":self.identity,
   "domain":self.domain,"round":self.round,"nonce":self.nonce,
   "source_sha256":self.source_sha256,"source_length":self.source_length,
   "source_count":self.source_count,"source_tip":self.source_tip,
   "source_forks":self.source_forks,"original_sha256":self.original_sha256,
   "frozen_sha256":self.frozen_sha256,
   "external_anchor_claim":self.external_anchor_claim}
def keepers_valid(k):
 return (isinstance(k,(list,tuple)) and len(k)==2 and all(
   isinstance(x,Keeper) and x.enrollment_sha256==x.enrollment()
   and isinstance(x.public_key,bytes) and len(x.public_key)==32 for x in k)
  and all(getattr(k[0],f)!=getattr(k[1],f) for f in ("identity","domain","public_key")))
def valid(m,keepers,original,frozen):
 if not isinstance(m,Manifest):return False
 k=next((x for x in keepers if x.identity==m.identity),None)
 if k is None or m.domain!=k.domain:return False
 if (type(m.round) is not int or m.round<1 or m.round>1000000000
  or not isinstance(m.nonce,str) or len(m.nonce)<24
  or type(m.source_length) is not int or not 0<m.source_length<=SOURCE_MAX
  or type(m.source_count) is not int or not 0<m.source_count<=CAP
  or type(m.source_forks) is not int or m.source_forks<0
  or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
   (m.source_sha256,m.source_tip,m.external_anchor_claim))
  or m.original_sha256!=original or m.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(k.public_key).verify(m.signature,canonical(m.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def scan(data,keepers,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("TRUNCATED_MANIFEST_JOURNAL_HOLD")
 rows=data[:-1].split(b"\n") if data else []
 if len(rows)>CAP:raise Quarantine("MANIFEST_CAPACITY_HOLD")
 head=ZERO;forks=0;highwater={k.identity:0 for k in keepers};nonces=set()
 old_count=0;old_tip=ZERO
 for index,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_MANIFEST_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("record")
   if type(row["index"]) is not int or row["index"]!=index:
    raise Quarantine("MANIFEST_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("MANIFEST_PARENT_FORK_HOLD")
   if row["kind"] not in ("PARITY","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("claim")
    p=item["payload"]
    fields={"protocol","identity","domain","round","nonce","source_sha256","source_length",
      "source_count","source_tip","source_forks","original_sha256","frozen_sha256","external_anchor_claim"}
    if not isinstance(p,dict) or set(p)!=fields or p["protocol"]!="AETHER-514-MANIFEST-v1":
     raise ValueError("payload")
    m=Manifest(**{k:v for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not valid(m,keepers,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_MANIFEST_SIGNATURE_HOLD")
    if m.round<=highwater[m.identity] or m.nonce in nonces:
     raise Quarantine("REPLAYED_NONCE_OR_ROUND_HOLD")
    highwater[m.identity]=m.round;nonces.add(m.nonce);claims.append(m)
   if {m.identity for m in claims}!={k.identity for k in keepers}:
    raise Quarantine("DUPLICATE_KEEPER_IDENTITY_HOLD")
   a,b=claims
   equal=(a.source_sha256,a.source_length,a.source_count,a.source_tip,a.source_forks,a.external_anchor_claim)==(
       b.source_sha256,b.source_length,b.source_count,b.source_tip,b.source_forks,b.external_anchor_claim)
   if (row["kind"]=="PARITY")!=equal:raise Quarantine("MISCLASSIFIED_MANIFEST_DISPUTE_HOLD")
   if equal:
    if a.source_count<old_count or (old_count and a.source_count==old_count and a.source_tip!=old_tip):
     raise Quarantine("HISTORICAL_MANIFEST_ROLLBACK_HOLD")
    old_count=a.source_count;old_tip=a.source_tip
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=row["digest"]:raise Quarantine("MANIFEST_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_MANIFEST_JOURNAL_HOLD")
 return len(rows),head,forks,highwater,nonces,old_count,old_tip
class ManifestRegistry:
 def __init__(self,path,keepers,*,original_sha256,frozen_sha256):
  if not keepers_valid(keepers) or not all(isinstance(x,str) and HEX.fullmatch(x)
   for x in (original_sha256,frozen_sha256)):
   raise ValueError("untrusted keeper enrollment or custody pins")
  self.path=Path(path);self.keepers=tuple(keepers);self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  length=os.fstat(fd).st_size
  if length>CAP*MAX_LINE:raise Quarantine("MANIFEST_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);raw=bytearray()
  while len(raw)<length:
   part=os.read(fd,min(65536,length-len(raw)))
   if not part:raise Quarantine("INTERRUPTED_MANIFEST_READ_HOLD")
   raw.extend(part)
  return bytes(raw)
 def _operate(self,claims=None,copies=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,forks,high,nonces,old_count,old_tip=scan(
    self._read(fd),self.keepers,self.original,self.frozen)
   max_high=max(high.values())
   if expected_head is not None and expected_head!=head:
    return hold("EXPECTED_MANIFEST_HEAD_FORK_HOLD",n,head,forks,max_high)
   if claims is None:
    return hold("RETAINED_CUSTODY_DISPUTE_HOLD" if forks else "LOCAL_MANIFEST_REPLAY_HOLD",n,head,forks,max_high)
   if expected_head is None:return hold("EXPECTED_MANIFEST_ANCHOR_REQUIRED_HOLD",n,head,forks,max_high)
   if n>=CAP:return hold("MANIFEST_CAPACITY_HOLD",n,head,forks,max_high)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
    valid(m,self.keepers,self.original,self.frozen) for m in claims):
    return hold("TWO_SIGNED_MANIFESTS_REQUIRED_HOLD",n,head,forks,max_high)
   if {m.identity for m in claims}!={k.identity for k in self.keepers}:
    return hold("TWO_KEEPER_IDENTITIES_REQUIRED_HOLD",n,head,forks,max_high)
   if any(m.round<=high[m.identity] or m.nonce in nonces for m in claims) or claims[0].nonce==claims[1].nonce:
    return hold("CONSUMED_NONCE_OR_HIGHWATER_HOLD",n,head,forks,max_high)
   if not isinstance(copies,(tuple,list)) or len(copies)!=2:
    return hold("TWO_EXACT_MANIFEST_READBACKS_REQUIRED_HOLD",n,head,forks,max_high)
   observations=[]
   for m,raw in zip(claims,copies):
    if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
     return hold("EXACT_OFFHOST_BYTES_REQUIRED_HOLD",n,head,forks,max_high)
    try:count,tip,oldforks,*_=scan513(raw,self.keepers,self.original,self.frozen)
    except Exception:return hold("INVALID_SIGNED_OFFHOST_HISTORY_HOLD",n,head,forks,max_high)
    observed=(sha256(raw).hexdigest(),len(raw),count,tip,oldforks)
    if observed!=(m.source_sha256,m.source_length,m.source_count,m.source_tip,m.source_forks):
     return hold("SIGNED_MANIFEST_SOURCE_MISMATCH_HOLD",n,head,forks,max_high)
    observations.append(observed+(m.external_anchor_claim,))
   parity=observations[0]==observations[1]
   if parity and observations[0][2]<old_count:
    return hold("MANIFEST_SOURCE_ROLLBACK_HOLD",n,head,forks,max_high)
   if parity and old_count:
    for raw in copies:
     lines=raw[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
      return hold("MANIFEST_HISTORICAL_PREFIX_FORK_HOLD",n,head,forks,max_high)
   kind="PARITY" if parity else "DISPUTE"
   body={"index":n,"previous":head,"kind":kind,
    "claims":[{"payload":m.payload(),"signature_hex":m.signature.hex()}
      for m in sorted(claims,key=lambda v:v.identity)]}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("MANIFEST_LINE_OVER_BUDGET_HOLD",n,head,forks,max_high)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_MANIFEST_WRITE_HOLD",n,head,forks,max_high)
   os.fsync(fd)
   return hold("RETAINED_CUSTODY_DISPUTE_HOLD" if not parity else
      "SYNTHETIC_MANIFEST_PARITY_CUSTODY_UNPROVEN_HOLD",
      n+1,row["digest"],forks+int(not parity),
      max(m.round for m in claims))
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,UnicodeError,KeyError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def record(self,claims,copies,*,expected_head):return self._operate(claims,copies,expected_head=expected_head)
