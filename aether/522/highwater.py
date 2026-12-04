"""AETHER-522 — signed high-water proof challenge and custodian-enrollment separation.

Local verification only. All high-water bytes and signatures are supplied by the
initiating process. Claimed domains and different keys are NOT proof of outside
custody. No branch returns authority beyond HOLD.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"521"))
# AETHER-521 has generic readback.py; use a unique module identity to avoid
# predecessor imports of identically named modules.
import importlib.util
if "aether521_readback_impl" in sys.modules:
 _old=sys.modules["aether521_readback_impl"]
else:
 _spec=importlib.util.spec_from_file_location("aether521_readback_impl",Path(__file__).resolve().parents[1]/"521"/"readback.py")
 _old=importlib.util.module_from_spec(_spec)
 sys.modules[_spec.name]=_old
 _spec.loader.exec_module(_old)
prior_scan=_old.scan
PriorKeeper=_old.Keeper
GAPS=_old.GAPS
ZERO=_old.ZERO
HEX=re.compile(r"^[a-f0-9]{64}$")
CAP=512
MAX_LINE=16384
MAX_SOURCE=CAP*MAX_LINE
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,count=0,head=ZERO,consumed=0,forks=0):
 return {"phase":"AETHER-522","classification":code,"records":count,
 "head":head,"consumed_challenges":consumed,"retained_disputes":forks,
 "independently_acquired_highwater_proofs":0,
 "separate_custodian_administration_verified":False,
 "externally_retained_history_verified":False,
 "original_444_zip_observed":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,
 "authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Custodian:
 identity:str
 domain_claim:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-522-CUSTODIAN-ENROLLMENT-v1",
   "identity":self.identity,"domain_claim":self.domain_claim,
   "public_key":self.public_key.hex()})
@dataclass(frozen=True)
class HighWaterProof:
 custodian:str
 endpoint_claim:str
 nonce:str
 epoch:int
 previous_522_sha256:str
 source_521_sha256:str
 source_521_count:int
 source_521_tip:str
 source_521_disputes:int
 externally_claimed_tip:str
 claimed_original_zip_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-522-HIGHWATER-v1",
    "custodian":self.custodian,"endpoint_claim":self.endpoint_claim,
    "nonce":self.nonce,"epoch":self.epoch,
    "previous_522_sha256":self.previous_522_sha256,
    "source_521_sha256":self.source_521_sha256,
    "source_521_count":self.source_521_count,
    "source_521_tip":self.source_521_tip,
    "source_521_disputes":self.source_521_disputes,
    "externally_claimed_tip":self.externally_claimed_tip,
    "claimed_original_zip_sha256":self.claimed_original_zip_sha256,
    "frozen_sha256":self.frozen_sha256}
FIELDS=set(HighWaterProof.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")
def enrollments(keepers,custodians):
 return (isinstance(keepers,(list,tuple)) and len(keepers)==2
    and all(isinstance(k,PriorKeeper) and k.enrollment_sha256==k.enrollment() for k in keepers)
    and isinstance(custodians,(list,tuple)) and len(custodians)==2
    and all(isinstance(c,Custodian) and isinstance(c.public_key,bytes)
      and len(c.public_key)==32 and c.enrollment_sha256==c.enrollment()
      and isinstance(c.identity,str) and c.identity and
      isinstance(c.domain_claim,str) and c.domain_claim for c in custodians)
    and len({c.identity for c in custodians})==2
    and len({c.public_key for c in custodians})==2
    and len({c.domain_claim for c in custodians})==2
    and {c.identity for c in custodians}.isdisjoint({k.identity for k in keepers})
    and all(c.public_key not in {k.public_key for k in keepers} for c in custodians))
def verify(p,custodians,original,frozen):
 if not isinstance(p,HighWaterProof):return False
 c=next((c for c in custodians if c.identity==p.custodian),None)
 if c is None:return False
 if (not isinstance(p.endpoint_claim,str) or not p.endpoint_claim
  or not isinstance(p.nonce,str) or len(p.nonce)<24
  or type(p.epoch) is not int or not 0<p.epoch<=1000000000
  or type(p.source_521_count) is not int or not 0<p.source_521_count<=CAP
  or type(p.source_521_disputes) is not int or p.source_521_disputes<0
  or not all(isinstance(h,str) and HEX.fullmatch(h) for h in (
    p.previous_522_sha256,p.source_521_sha256,p.source_521_tip,p.externally_claimed_tip))
  or p.claimed_original_zip_sha256!=original or p.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(c.public_key).verify(p.signature,canonical(p.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,keepers,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:
  raise Quarantine("EXACT_521_SOURCE_REQUIRED_HOLD")
 try:
  count,tip,used,forks,*_=prior_scan(raw,keepers,frozen,original)
 except Exception as e:
  raise Quarantine("INVALID_SIGNED_521_HISTORY_HOLD") from e
 return (sha256(raw).hexdigest(),count,tip,forks)
def scan(data,custodians,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("INTERRUPTED_HIGHWATER_JOURNAL_HOLD")
 rows=data[:-1].split(b"\n") if data else []
 if len(rows)>CAP:raise Quarantine("HIGHWATER_CAPACITY_HOLD")
 head=ZERO;used=0;forks=0;epochs={c.identity:0 for c in custodians};nonces=set()
 old_count=0;old_tip=ZERO
 for i,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_HIGHWATER_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:
    raise Quarantine("HIGHWATER_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("HIGHWATER_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("signed")
    payload=item["payload"]
    if not isinstance(payload,dict) or set(payload)!=FIELDS or payload["protocol"]!="AETHER-522-HIGHWATER-v1":
     raise ValueError("payload")
    p=HighWaterProof(**{k:v for k,v in payload.items() if k!="protocol"},
      signature=bytes.fromhex(item["signature_hex"]))
    if not verify(p,custodians,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_HIGHWATER_SIGNATURE_HOLD")
    if p.previous_522_sha256!=head:
     raise Quarantine("HISTORICAL_HIGHWATER_PARENT_SUBSTITUTION_HOLD")
    if p.epoch<=epochs[p.custodian] or p.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_HIGHWATER_CHALLENGE_HOLD")
    epochs[p.custodian]=p.epoch;nonces.add(p.nonce);claims.append(p)
   if {p.custodian for p in claims}!={c.identity for c in custodians}:
    raise Quarantine("HISTORICAL_CUSTODIAN_ALIAS_HOLD")
   a,b=claims
   match=(a.source_521_sha256,a.source_521_count,a.source_521_tip,
     a.source_521_disputes,a.externally_claimed_tip)==(
     b.source_521_sha256,b.source_521_count,b.source_521_tip,
     b.source_521_disputes,b.externally_claimed_tip)
   if (row["kind"]=="MIRROR")!=match:
    raise Quarantine("MISCLASSIFIED_HIGHWATER_DISPUTE_HOLD")
   if match:
    if a.source_521_count<old_count or (old_count and
      a.source_521_count==old_count and a.source_521_tip!=old_tip):
     raise Quarantine("HISTORICAL_HIGHWATER_ROLLBACK_HOLD")
    old_count=a.source_521_count;old_tip=a.source_521_tip
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("HIGHWATER_DIGEST_FORK_HOLD")
   head=row["digest"];used+=1
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_HIGHWATER_JOURNAL_HOLD")
 return len(rows),head,used,forks,epochs,nonces,old_count,old_tip
class HighWaterLedger:
 def __init__(self,path,custodians,keepers,*,claimed_original_zip_sha256,frozen_sha256):
  if (not enrollments(keepers,custodians) or
    not all(isinstance(v,str) and HEX.fullmatch(v)
    for v in (claimed_original_zip_sha256,frozen_sha256))):
   raise ValueError("invalid historical enrollment")
  self.path=Path(path);self.custodians=tuple(custodians);self.keepers=tuple(keepers)
  self.original=claimed_original_zip_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*MAX_LINE:raise Quarantine("HIGHWATER_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<n:
   part=os.read(fd,min(65536,n-len(data)))
   if not part:raise Quarantine("INTERRUPTED_HIGHWATER_READ_HOLD")
   data.extend(part)
  return bytes(data)
 def _run(self,proofs=None,copies=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if proofs is not None else fcntl.LOCK_SH)
   n,head,used,forks,epochs,nonces,old_count,old_tip=scan(
    self._read(fd),self.custodians,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return hold("EXPECTED_HIGHWATER_HEAD_FORK_HOLD",n,head,used,forks)
   if proofs is None:return hold(
    "RETAINED_HIGHWATER_DISPUTE_HOLD" if forks else "LOCAL_HIGHWATER_REPLAY_HOLD",
    n,head,used,forks)
   if expected_head is None:return hold("EXPECTED_HIGHWATER_HEAD_REQUIRED_HOLD",n,head,used,forks)
   if n>=CAP:return hold("HIGHWATER_CAPACITY_HOLD",n,head,used,forks)
   if not isinstance(proofs,(list,tuple)) or len(proofs)!=2 or not all(
      verify(p,self.custodians,self.original,self.frozen) for p in proofs):
    return hold("TWO_SIGNED_HIGHWATER_PROOFS_REQUIRED_HOLD",n,head,used,forks)
   if {p.custodian for p in proofs}!={c.identity for c in self.custodians}:
    return hold("TWO_DISTINCT_CUSTODIANS_REQUIRED_HOLD",n,head,used,forks)
   if (len({p.endpoint_claim for p in proofs})!=2
     or len({p.nonce for p in proofs})!=2
     or any(p.epoch<=epochs[p.custodian] or p.nonce in nonces for p in proofs)):
    return hold("ALIASED_OR_CONSUMED_HIGHWATER_CHALLENGE_HOLD",n,head,used,forks)
   if any(p.previous_522_sha256!=head for p in proofs):
    return hold("SIGNED_HIGHWATER_PARENT_FORK_HOLD",n,head,used,forks)
   if not isinstance(copies,(list,tuple)) or len(copies)!=2:
    return hold("TWO_EXACT_521_SOURCE_COPIES_REQUIRED_HOLD",n,head,used,forks)
   observed=[]
   for p,raw in zip(proofs,copies):
    try:state=source_state(raw,self.keepers,self.original,self.frozen)
    except Quarantine as e:return hold(e.code,n,head,used,forks)
    if state!=(p.source_521_sha256,p.source_521_count,p.source_521_tip,
       p.source_521_disputes):
     return hold("SIGNED_HIGHWATER_SOURCE_FORK_HOLD",n,head,used,forks)
    observed.append(state+(p.externally_claimed_tip,))
   mirror=observed[0]==observed[1]
   if mirror and observed[0][1]<old_count:
    return hold("SOURCE_POPULATION_ROLLBACK_HOLD",n,head,used,forks)
   if mirror and old_count:
    for raw in copies:
     rows=raw[:-1].split(b"\n")
     if len(rows)<old_count or json.loads(rows[old_count-1])["digest"]!=old_tip:
      return hold("HISTORICAL_521_SOURCE_PREFIX_FORK_HOLD",n,head,used,forks)
   body={"index":n,"previous":head,"kind":"MIRROR" if mirror else "DISPUTE",
    "claims":[{"payload":p.payload(),"signature_hex":p.signature.hex()}
       for p in sorted(proofs,key=lambda p:p.custodian)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("HIGHWATER_LINE_OVER_BUDGET_HOLD",n,head,used,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):
    return hold("INTERRUPTED_HIGHWATER_WRITE_HOLD",n,head,used,forks)
   os.fsync(fd)
   return hold("RETAINED_HIGHWATER_DISPUTE_HOLD" if not mirror else
      "SIGNED_HIGHWATER_MIRROR_CUSTODY_UNPROVEN_HOLD",
      n+1,row["digest"],used+1,forks+int(not mirror))
  except Quarantine as e:return hold(e.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def append(self,proofs,copies,*,expected_head):
  return self._run(proofs,copies,expected_head=expected_head)
