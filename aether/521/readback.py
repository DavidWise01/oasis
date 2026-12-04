"""AETHER-521: signed original-archive readback claims and cross-process finality gates.

No actual network access occurs. Claimed externally hosted readbacks are injected
fixtures. A signed mirror is never proof of separate administration. All paths HOLD.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"520"))
from acquisition import scan as scan520,validate_zip,Respondent,GAPS,ZERO
HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512;MAX_LINE=16384;MAX_SOURCE=CAP*MAX_LINE
def canonical(o):return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(o):return sha256(canonical(o)).hexdigest()
def verdict(code,n=0,head=ZERO,used=0,conflicts=0):
 return {"phase":"AETHER-521","classification":code,"records":n,"head":head,
 "consumed_challenges":used,"retained_conflicts":conflicts,
 "independent_remote_readbacks":0,"authenticated_external_control":False,
 "historical_444_zip_observed":False,"independent_anchor_verified":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Keeper:
 identity:str
 claimed_domain:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-521-KEEPER-v1",
   "identity":self.identity,"claimed_domain":self.claimed_domain,
   "public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Readback:
 keeper:str
 endpoint_claim:str
 epoch:int
 nonce:str
 parent:str
 acquired_source_sha256:str
 source_records:int
 source_head:str
 archive_sha256:str
 archive_length:int
 claimed_historical_original_zip_sha256:str
 claimed_external_highwater:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-521-READBACK-v1","keeper":self.keeper,
   "endpoint_claim":self.endpoint_claim,"epoch":self.epoch,"nonce":self.nonce,
   "parent":self.parent,"acquired_source_sha256":self.acquired_source_sha256,
   "source_records":self.source_records,"source_head":self.source_head,
   "archive_sha256":self.archive_sha256,"archive_length":self.archive_length,
   "claimed_historical_original_zip_sha256":self.claimed_historical_original_zip_sha256,
   "claimed_external_highwater":self.claimed_external_highwater,
   "frozen_sha256":self.frozen_sha256}
FIELDS=set(Readback.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")
def enrolled(keepers,respondents):
 return (isinstance(keepers,(tuple,list)) and len(keepers)==2
   and all(isinstance(k,Keeper) and isinstance(k.public_key,bytes)
    and len(k.public_key)==32 and k.enrollment_sha256==k.enrollment()
    and isinstance(k.identity,str) and k.identity
    and isinstance(k.claimed_domain,str) and k.claimed_domain for k in keepers)
   and len({k.identity for k in keepers})==2
   and len({k.claimed_domain for k in keepers})==2
   and len({k.public_key for k in keepers})==2
   and {k.identity for k in keepers}.isdisjoint({r.identity for r in respondents})
   and all(k.public_key not in {r.public_key for r in respondents} for k in keepers))
def verify(c,keepers,frozen,original_pin):
 if not isinstance(c,Readback):return False
 k=next((k for k in keepers if k.identity==c.keeper),None)
 if k is None:return False
 if (not isinstance(c.endpoint_claim,str) or not c.endpoint_claim
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.source_records) is not int or not 0<c.source_records<=CAP
  or type(c.archive_length) is not int or not 0<c.archive_length<=2*1024*1024
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
     (c.parent,c.acquired_source_sha256,c.source_head,
       c.archive_sha256,c.claimed_historical_original_zip_sha256,
       c.claimed_external_highwater))
  or c.claimed_historical_original_zip_sha256!=original_pin
  or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(k.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def scan(raw,keepers,frozen,original_pin):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_READBACK_LEDGER_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("READBACK_CAPACITY_HOLD")
 head=ZERO;used=0;conflicts=0;high={k.identity:0 for k in keepers};nonces=set()
 for index,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_READBACK_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:raise ValueError("record")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("READBACK_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("READBACK_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","CONFLICT"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("item")
    payload=item["payload"]
    if not isinstance(payload,dict) or set(payload)!=FIELDS or payload["protocol"]!="AETHER-521-READBACK-v1":raise ValueError("payload")
    claim=Readback(**{k:v for k,v in payload.items() if k!="protocol"},
      signature=bytes.fromhex(item["signature_hex"]))
    if not verify(claim,keepers,frozen,original_pin):raise Quarantine("INVALID_HISTORICAL_KEEPER_SIGNATURE_HOLD")
    if claim.parent!=head:raise Quarantine("HISTORICAL_READBACK_PARENT_FORK_HOLD")
    if claim.epoch<=high[claim.keeper] or claim.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_READBACK_CHALLENGE_HOLD")
    high[claim.keeper]=claim.epoch;nonces.add(claim.nonce);claims.append(claim)
   if {c.keeper for c in claims}!={k.identity for k in keepers}:raise Quarantine("HISTORICAL_KEEPER_ALIAS_HOLD")
   a,b=claims
   equal=(a.acquired_source_sha256,a.source_records,a.source_head,a.archive_sha256,
     a.archive_length,a.claimed_external_highwater)==(
     b.acquired_source_sha256,b.source_records,b.source_head,b.archive_sha256,
     b.archive_length,b.claimed_external_highwater)
   if (row["kind"]=="MIRROR")!=equal:raise Quarantine("MISCLASSIFIED_READBACK_CONFLICT_HOLD")
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("READBACK_DIGEST_FORK_HOLD")
   head=row["digest"];used+=1;conflicts+=int(not equal)
  except Quarantine:raise
  except (ValueError,KeyError,TypeError,UnicodeError,OverflowError):raise Quarantine("CORRUPTED_READBACK_LEDGER_HOLD")
 return len(lines),head,used,conflicts,high,nonces

class ReadbackLedger:
 def __init__(self,path,keepers,respondents,*,frozen_sha256,claimed_original_zip_sha256):
  if (not isinstance(respondents,(list,tuple)) or len(respondents)!=2
   or not all(isinstance(r,Respondent) and r.enrollment_sha256==r.pin() for r in respondents)
   or not enrolled(keepers,respondents)
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
     (frozen_sha256,claimed_original_zip_sha256))):raise ValueError("untrusted readback enrollment")
  self.path=Path(path);self.keepers=tuple(keepers);self.respondents=tuple(respondents)
  self.frozen=frozen_sha256;self.original_pin=claimed_original_zip_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*MAX_LINE:raise Quarantine("READBACK_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<n:
   block=os.read(fd,min(65536,n-len(buf)))
   if not block:raise Quarantine("INTERRUPTED_READBACK_READ_HOLD")
   buf.extend(block)
  return bytes(buf)
 def _operate(self,claims=None,sources=None,archives=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,used,conflicts,high,nonces=scan(self._read(fd),self.keepers,self.frozen,self.original_pin)
   if expected_head is not None and expected_head!=head:return verdict("EXPECTED_READBACK_HEAD_FORK_HOLD",n,head,used,conflicts)
   if claims is None:return verdict("RETAINED_READBACK_CONFLICT_HOLD" if conflicts else "LOCAL_READBACK_REPLAY_HOLD",n,head,used,conflicts)
   if expected_head is None:return verdict("EXPECTED_READBACK_HEAD_REQUIRED_HOLD",n,head,used,conflicts)
   if n>=CAP:return verdict("READBACK_CAPACITY_HOLD",n,head,used,conflicts)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
      verify(c,self.keepers,self.frozen,self.original_pin) for c in claims):
    return verdict("TWO_SIGNED_READBACK_CLAIMS_REQUIRED_HOLD",n,head,used,conflicts)
   if {c.keeper for c in claims}!={k.identity for k in self.keepers}:
    return verdict("TWO_KEEPER_IDENTITIES_REQUIRED_HOLD",n,head,used,conflicts)
   if (len({c.endpoint_claim for c in claims})!=2 or
     len({c.nonce for c in claims})!=2 or
     any(c.epoch<=high[c.keeper] or c.nonce in nonces for c in claims)):
    return verdict("ALIASED_OR_CONSUMED_READBACK_HOLD",n,head,used,conflicts)
   if any(c.parent!=head for c in claims):return verdict("SIGNED_PREVIOUS_READBACK_HEAD_FORK_HOLD",n,head,used,conflicts)
   if (not isinstance(sources,(list,tuple)) or len(sources)!=2
     or not isinstance(archives,(list,tuple)) or len(archives)!=2):
    return verdict("TWO_SOURCE_AND_ARCHIVE_COPIES_REQUIRED_HOLD",n,head,used,conflicts)
   observed=[]
   for c,source,archive in zip(claims,sources,archives):
    if not isinstance(source,bytes) or not 0<len(source)<=MAX_SOURCE:
     return verdict("EXACT_SIGNED_520_SOURCE_REQUIRED_HOLD",n,head,used,conflicts)
    try:sn,stip,*_=scan520(source,self.respondents,self.frozen)
    except Exception:return verdict("INVALID_SIGNED_520_ANCESTRY_HOLD",n,head,used,conflicts)
    try:archive_sha,archive_len=validate_zip(archive)
    except Exception:return verdict("INVALID_BOUNDED_ARCHIVE_HOLD",n,head,used,conflicts)
    if ((c.acquired_source_sha256,c.source_records,c.source_head,c.archive_sha256,c.archive_length)
      !=(sha256(source).hexdigest(),sn,stip,archive_sha,archive_len)):
     return verdict("SIGNED_READBACK_BYTE_FORK_HOLD",n,head,used,conflicts)
    observed.append((sha256(source).hexdigest(),sn,stip,archive_sha,archive_len,c.claimed_external_highwater))
   same=observed[0]==observed[1]
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "CONFLICT",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()} for c in sorted(claims,key=lambda c:c.keeper)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return verdict("READBACK_LINE_OVER_BUDGET_HOLD",n,head,used,conflicts)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_READBACK_WRITE_HOLD",n,head,used,conflicts)
   os.fsync(fd)
   return verdict("LOCAL_ARCHIVE_MIRROR_CUSTODY_UNPROVEN_HOLD" if same else
      "RETAINED_READBACK_CONFLICT_HOLD",n+1,row["digest"],used+1,conflicts+int(not same))
  except Quarantine as e:return verdict(e.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def record(self,claims,sources,archives,*,expected_head):
  return self._operate(claims,sources,archives,expected_head=expected_head)
