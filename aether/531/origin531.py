"""AETHER-531 — transparent archive-origin claims and cross-domain high-water finality.

All evidence is caller supplied. The verifier has NO network/remote custody
interface. Distinct keys and domains are local assertions; authority stays HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"530"))
from bootstrap530 import replay as replay530,Operator,GAPS,ZERO,canonical,digest,Quarantine
CAP=512;LINE=16384;MAX_HISTORY=CAP*LINE;MAX_ARCHIVE=2*1024*1024;MAX_PROOF=32768
HEX=re.compile(r"^[0-9a-f]{64}$")
def verdict(reason,n=0,head=ZERO,disputes=0):
 return {"phase":"AETHER-531","classification":reason,"records":n,"head":head,
  "retained_disputes":disputes,"independent_remote_origin_attestations":0,
  "independent_trust_bootstrap":False,"cross_domain_finality_verified":False,
  "original_444_zip_observed":False,"accepted_witnesses":0,
  "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
  "historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class OriginReceipt:
 operator:str
 domain_claim:str
 nonce:str
 epoch:int
 parent:str
 source_sha256:str
 source_count:int
 source_head:str
 source_disputes:int
 archive_sha256:str
 archive_length:int
 bootstrap_proof_sha256:str
 bootstrap_proof_length:int
 highwater_sha256:str
 highwater_length:int
 operator_pin:str
 original_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-531-ORIGIN-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(OriginReceipt.__dataclass_fields__)-{"signature"}|{"protocol"}
def verified(c,ops,pin,original,frozen):
 if not isinstance(c,OriginReceipt):return False
 o=next((x for x in ops if x.identity==c.operator),None)
 if o is None:return False
 if (not isinstance(c.domain_claim,str) or not c.domain_claim.startswith("https://")
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or type(c.source_count) is not int or not 0<c.source_count<=CAP
  or type(c.source_disputes) is not int or c.source_disputes<0
  or type(c.archive_length) is not int or not 0<c.archive_length<=MAX_ARCHIVE
  or type(c.bootstrap_proof_length) is not int or not 0<c.bootstrap_proof_length<=MAX_PROOF
  or type(c.highwater_length) is not int or not 0<c.highwater_length<=MAX_PROOF
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (
   c.parent,c.source_sha256,c.source_head,c.archive_sha256,
   c.bootstrap_proof_sha256,c.highwater_sha256))
  or c.operator_pin!=pin or c.original_pin!=original or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(o.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def source_state(raw,ops,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_HISTORY:
  raise Quarantine("EXACT_SIGNED_530_SOURCE_REQUIRED_HOLD")
 try:n,head,disputes,*_=replay530(raw,ops,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_530_ANCESTRY_HOLD") from e
 return sha256(raw).hexdigest(),n,head,disputes
def frame(raw,max_len):
 if not isinstance(raw,bytes) or not 0<len(raw)<=max_len:
  raise Quarantine("BOUNDED_ORIGIN_PROOF_BYTES_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def scan(raw,ops,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_531_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("531_CAPACITY_HOLD")
 head=ZERO;disputes=0;epochs={o.identity:0 for o in ops};nonces=set()
 for index,line in enumerate(lines):
  try:
   if not line or len(line)>LINE:raise Quarantine("INVALID_531_ROW_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=index:
    raise Quarantine("531_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("531_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("event")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:
     raise ValueError("claim")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-531-ORIGIN-v1":
     raise ValueError("payload")
    r=OriginReceipt(**{k:v for k,v in p.items() if k!="protocol"},
      signature=bytes.fromhex(item["signature_hex"]))
    if not verified(r,ops,pin,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_531_SIGNATURE_HOLD")
    if r.parent!=head:raise Quarantine("HISTORICAL_531_PARENT_FORK_HOLD")
    if r.epoch<=epochs[r.operator] or r.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_531_NONCE_HOLD")
    epochs[r.operator]=r.epoch;nonces.add(r.nonce);claims.append(r)
   if {r.operator for r in claims}!={o.identity for o in ops}:
    raise Quarantine("HISTORICAL_531_OPERATOR_ALIAS_HOLD")
   fields=("source_sha256","source_count","source_head","source_disputes",
    "archive_sha256","archive_length","bootstrap_proof_sha256","bootstrap_proof_length",
    "highwater_sha256","highwater_length")
   same=tuple(getattr(claims[0],k) for k in fields)==tuple(getattr(claims[1],k) for k in fields)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_531_DISPUTE_HOLD")
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("531_DIGEST_FORK_HOLD")
   head=row["digest"];disputes+=int(not same)
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_531_JOURNAL_HOLD")
 return len(lines),head,disputes,epochs,nonces
class OriginLedger:
 def __init__(self,path,operators,*,original_zip_pin,frozen_sha256):
  if (not isinstance(operators,(list,tuple)) or len(operators)!=2
   or not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in operators)
   or len({o.identity for o in operators})!=2 or len({o.public_key for o in operators})!=2
   or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_zip_pin,frozen_sha256))):
   raise ValueError("invalid enrollment")
  self.path=Path(path);self.ops=tuple(operators)
  self.pin=digest(sorted(o.enrollment_sha256 for o in operators))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE:raise Quarantine("531_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);chunks=bytearray()
  while len(chunks)<size:
   block=os.read(fd,min(65536,size-len(chunks)))
   if not block:raise Quarantine("INTERRUPTED_531_READ_HOLD")
   chunks.extend(block)
  return bytes(chunks)
 def _operate(self,claims=None,sources=None,archives=None,bootstraps=None,highwaters=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,epochs,nonces=scan(self._read(fd),self.ops,self.pin,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return verdict("STALE_531_HEAD_HOLD",n,head,disputes)
   if claims is None:return verdict("RETAINED_531_DISPUTE_HOLD" if disputes else "LOCAL_531_REPLAY_HOLD",n,head,disputes)
   if expected_head is None:return verdict("531_EXPECTED_HEAD_REQUIRED_HOLD",n,head,disputes)
   if n>=CAP:return verdict("531_CAPACITY_HOLD",n,head,disputes)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(verified(c,self.ops,self.pin,self.original,self.frozen) for c in claims):
    return verdict("TWO_SIGNED_531_RECEIPTS_REQUIRED_HOLD",n,head,disputes)
   if {c.operator for c in claims}!={o.identity for o in self.ops}:return verdict("531_OPERATOR_ALIAS_HOLD",n,head,disputes)
   if (len({c.domain_claim for c in claims})!=2 or len({c.nonce for c in claims})!=2
    or any(c.epoch<=epochs[c.operator] or c.nonce in nonces for c in claims)):
    return verdict("REPLAYED_OR_ALIASED_531_CHALLENGE_HOLD",n,head,disputes)
   if any(c.parent!=head for c in claims):return verdict("SIGNED_531_PARENT_FORK_HOLD",n,head,disputes)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in
     (sources,archives,bootstraps,highwaters)):
    return verdict("TWO_EXACT_531_EVIDENCE_COPIES_REQUIRED_HOLD",n,head,disputes)
   observed=[]
   for c,source,archive,bootstrap,highwater in zip(claims,sources,archives,bootstraps,highwaters):
    try:
     s=source_state(source,self.ops,self.pin,self.original,self.frozen)
     a=frame(archive,MAX_ARCHIVE);b=frame(bootstrap,MAX_PROOF);h=frame(highwater,MAX_PROOF)
    except Quarantine as e:return verdict(e.code,n,head,disputes)
    actual=(*s,*a,*b,*h)
    expected=(c.source_sha256,c.source_count,c.source_head,c.source_disputes,
      c.archive_sha256,c.archive_length,c.bootstrap_proof_sha256,c.bootstrap_proof_length,
      c.highwater_sha256,c.highwater_length)
    if actual!=expected:return verdict("SIGNED_531_BYTE_FORK_HOLD",n,head,disputes)
    observed.append(actual)
   same=observed[0]==observed[1]
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda c:c.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return verdict("531_LINE_OVER_BUDGET_HOLD",n,head,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_531_WRITE_HOLD",n,head,disputes)
   os.fsync(fd)
   return verdict("RETAINED_531_DISPUTE_HOLD" if not same else "LOCAL_ORIGIN_MIRROR_CUSTODY_UNPROVEN_HOLD",
     n+1,row["digest"],disputes+int(not same))
  except Quarantine as e:return verdict(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return verdict("531_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def consume(self,claims,sources,archives,bootstraps,highwaters,*,expected_head):
  return self._operate(claims,sources,archives,bootstraps,highwaters,expected_head=expected_head)
