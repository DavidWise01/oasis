"""AETHER-523 — operator-attested source acquisition and challenge finality.

All inputs are caller-injected OFFLINE fixtures. No HTTP acquisition, independent
administration, or original AETHER-444 ZIP readback is performed. Authority HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"522"))
from highwater import scan as scan522, Custodian, GAPS, ZERO
CAP=512;MAX_LINE=16384;MAX_SOURCE=CAP*MAX_LINE
HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(reason,n=0,tip=ZERO,consumed=0,disputes=0):
 return {"phase":"AETHER-523","classification":reason,"records":n,"tip":tip,
 "consumed_challenges":consumed,"retained_disputes":disputes,
 "independently_collected_sources":0,"external_operator_control_verified":False,
 "offhost_finality_verified":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,reason):self.reason=reason;super().__init__(reason)
@dataclass(frozen=True)
class Collector:
 identity:str
 domain:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-523-COLLECTOR-v1","identity":self.identity,
   "domain":self.domain,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Receipt:
 identity:str
 endpoint_claim:str
 epoch:int
 nonce:str
 previous_tip:str
 source_sha256:str
 source_length:int
 source_count:int
 source_tip:str
 source_disputes:int
 historical_anchor_claim:str
 original_zip_claim:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-523-COLLECTION-v1","identity":self.identity,
   "endpoint_claim":self.endpoint_claim,"epoch":self.epoch,"nonce":self.nonce,
   "previous_tip":self.previous_tip,"source_sha256":self.source_sha256,
   "source_length":self.source_length,"source_count":self.source_count,
   "source_tip":self.source_tip,"source_disputes":self.source_disputes,
   "historical_anchor_claim":self.historical_anchor_claim,
   "original_zip_claim":self.original_zip_claim,"frozen_sha256":self.frozen_sha256}
FIELDS=set(Receipt.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")
def check_enrollment(collectors,custodians):
 return (isinstance(collectors,(list,tuple)) and len(collectors)==2
 and isinstance(custodians,(list,tuple)) and len(custodians)==2
 and all(isinstance(k,Custodian) and k.enrollment_sha256==k.enrollment() for k in custodians)
 and all(isinstance(c,Collector) and isinstance(c.public_key,bytes) and len(c.public_key)==32
   and c.enrollment_sha256==c.enrollment() and isinstance(c.identity,str) and c.identity
   and isinstance(c.domain,str) and c.domain for c in collectors)
 and len({c.identity for c in collectors})==2
 and len({c.domain for c in collectors})==2
 and len({c.public_key for c in collectors})==2
 and {c.identity for c in collectors}.isdisjoint({k.identity for k in custodians})
 and all(c.public_key not in {k.public_key for k in custodians} for c in collectors))
def verified(r,collectors,original,frozen):
 if not isinstance(r,Receipt):return False
 c=next((x for x in collectors if x.identity==r.identity),None)
 if c is None:return False
 if (not isinstance(r.endpoint_claim,str) or not r.endpoint_claim
  or type(r.epoch) is not int or not 0<r.epoch<=1000000000
  or not isinstance(r.nonce,str) or len(r.nonce)<24
  or type(r.source_length) is not int or not 0<r.source_length<=MAX_SOURCE
  or type(r.source_count) is not int or not 0<r.source_count<=CAP
  or type(r.source_disputes) is not int or r.source_disputes<0
  or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
    (r.previous_tip,r.source_sha256,r.source_tip,r.historical_anchor_claim))
  or r.original_zip_claim!=original or r.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(c.public_key).verify(r.signature,canonical(r.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,custodians,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:
  raise Quarantine("EXACT_522_SOURCE_REQUIRED_HOLD")
 try:
  n,tip,used,disputes,*_=scan522(raw,custodians,original,frozen)
 except Exception as e:raise Quarantine("INVALID_522_SIGNED_SOURCE_HOLD") from e
 return sha256(raw).hexdigest(),len(raw),n,tip,disputes
def replay(raw,collectors,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_COLLECTION_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("COLLECTION_CAPACITY_HOLD")
 tip=ZERO;used=0;disputes=0;high={c.identity:0 for c in collectors};nonces=set()
 old_count=0;old_tip=ZERO
 for i,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_COLLECTION_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:raise Quarantine("COLLECTION_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("COLLECTION_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for signed in row["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:raise ValueError("claim")
    p=signed["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-523-COLLECTION-v1":
     raise ValueError("payload")
    c=Receipt(**{k:v for k,v in p.items() if k!="protocol"},
       signature=bytes.fromhex(signed["signature_hex"]))
    if not verified(c,collectors,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_COLLECTOR_SIGNATURE_HOLD")
    if c.previous_tip!=tip:raise Quarantine("HISTORICAL_COLLECTOR_PARENT_FORK_HOLD")
    if c.epoch<=high[c.identity] or c.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_COLLECTION_CHALLENGE_HOLD")
    high[c.identity]=c.epoch;nonces.add(c.nonce);claims.append(c)
   if {c.identity for c in claims}!={c.identity for c in collectors}:
    raise Quarantine("HISTORICAL_COLLECTOR_ALIAS_HOLD")
   a,b=claims
   same=(a.source_sha256,a.source_length,a.source_count,a.source_tip,a.source_disputes,a.historical_anchor_claim)==(b.source_sha256,b.source_length,b.source_count,b.source_tip,b.source_disputes,b.historical_anchor_claim)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_COLLECTION_DISPUTE_HOLD")
   if same:
    if a.source_count<old_count or (old_count and a.source_count==old_count and a.source_tip!=old_tip):
     raise Quarantine("HISTORICAL_COLLECTION_ROLLBACK_HOLD")
    old_count=a.source_count;old_tip=a.source_tip
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("COLLECTION_DIGEST_FORK_HOLD")
   tip=row["digest"];used+=1
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_COLLECTION_JOURNAL_HOLD")
 return len(lines),tip,used,disputes,high,nonces,old_count,old_tip
class CollectionLedger:
 def __init__(self,path,collectors,custodians,*,original_zip_claim,frozen_sha256):
  if (not check_enrollment(collectors,custodians) or not all(
    isinstance(v,str) and HEX.fullmatch(v) for v in (original_zip_claim,frozen_sha256))):
   raise ValueError("invalid frozen collector enrollment")
  self.path=Path(path);self.collectors=tuple(collectors);self.custodians=tuple(custodians)
  self.original=original_zip_claim;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*MAX_LINE:raise Quarantine("COLLECTION_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<n:
   part=os.read(fd,min(65536,n-len(data)))
   if not part:raise Quarantine("INTERRUPTED_COLLECTION_READ_HOLD")
   data.extend(part)
  return bytes(data)
 def _operate(self,receipts=None,sources=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if receipts is not None else fcntl.LOCK_SH)
   n,tip,used,disputes,high,nonces,old_count,old_tip=replay(
     self._read(fd),self.collectors,self.original,self.frozen)
   if expected_tip is not None and expected_tip!=tip:
    return hold("EXPECTED_COLLECTION_TIP_FORK_HOLD",n,tip,used,disputes)
   if receipts is None:return hold(
     "RETAINED_COLLECTION_DISPUTE_HOLD" if disputes else "LOCAL_COLLECTION_REPLAY_HOLD",
     n,tip,used,disputes)
   if expected_tip is None:return hold("EXPECTED_COLLECTION_TIP_REQUIRED_HOLD",n,tip,used,disputes)
   if n>=CAP:return hold("COLLECTION_CAPACITY_HOLD",n,tip,used,disputes)
   if not isinstance(receipts,(list,tuple)) or len(receipts)!=2 or not all(
     verified(r,self.collectors,self.original,self.frozen) for r in receipts):
    return hold("TWO_SIGNED_COLLECTION_RECEIPTS_REQUIRED_HOLD",n,tip,used,disputes)
   if {r.identity for r in receipts}!={c.identity for c in self.collectors}:
    return hold("TWO_COLLECTOR_IDENTITIES_REQUIRED_HOLD",n,tip,used,disputes)
   if (len({r.endpoint_claim for r in receipts})!=2 or len({r.nonce for r in receipts})!=2
     or any(r.epoch<=high[r.identity] or r.nonce in nonces for r in receipts)):
    return hold("ALIASED_OR_CONSUMED_COLLECTION_CHALLENGE_HOLD",n,tip,used,disputes)
   if any(r.previous_tip!=tip for r in receipts):
    return hold("SIGNED_COLLECTION_PARENT_FORK_HOLD",n,tip,used,disputes)
   if not isinstance(sources,(list,tuple)) or len(sources)!=2:
    return hold("TWO_EXACT_COLLECTION_SOURCES_REQUIRED_HOLD",n,tip,used,disputes)
   states=[]
   for r,raw in zip(receipts,sources):
    try:s=source_state(raw,self.custodians,self.original,self.frozen)
    except Quarantine as e:return hold(e.reason,n,tip,used,disputes)
    if s!=(r.source_sha256,r.source_length,r.source_count,r.source_tip,r.source_disputes):
     return hold("SIGNED_COLLECTION_SOURCE_FORK_HOLD",n,tip,used,disputes)
    states.append(s+(r.historical_anchor_claim,))
   match=states[0]==states[1]
   if match and states[0][2]<old_count:
    return hold("COLLECTION_SOURCE_ROLLBACK_HOLD",n,tip,used,disputes)
   if match and old_count:
    for raw in sources:
     lines=raw[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
      return hold("COLLECTION_SOURCE_PREFIX_FORK_HOLD",n,tip,used,disputes)
   body={"index":n,"previous":tip,"kind":"MIRROR" if match else "DISPUTE",
    "claims":[{"payload":r.payload(),"signature_hex":r.signature.hex()} for r in sorted(receipts,key=lambda r:r.identity)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("COLLECTION_LINE_OVER_BUDGET_HOLD",n,tip,used,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_COLLECTION_WRITE_HOLD",n,tip,used,disputes)
   os.fsync(fd)
   return hold("RETAINED_COLLECTION_DISPUTE_HOLD" if not match else
     "SIMULATED_COLLECTION_MIRROR_CUSTODY_UNPROVEN_HOLD",
     n+1,row["digest"],used+1,disputes+int(not match))
  except Quarantine as e:return hold(e.reason)
  except (OSError,ValueError,KeyError,TypeError,UnicodeError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def consume(self,receipts,sources,*,expected_tip):return self._operate(receipts,sources,expected_tip=expected_tip)
