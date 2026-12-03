"""AETHER-516 — operator-bound acquisition attestations and prefix-challenge inventory.

Every observation is caller-injected and LOCAL: signed distinct operator claims
do not establish distinct administration, external acquisition, or old ZIP custody.
All decisions HOLD, even when both operator attestations match.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"515"))
from envelope import scan as scan515,Keeper,GAPS,ZERO
HEX=re.compile(r"^[a-f0-9]{64}$")
CAP=512
MAX_LINE=16384
MAX_SOURCE=CAP*MAX_LINE
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def verdict(code,n=0,head=ZERO,disputes=0,epoch=0):
 return {"phase":"AETHER-516","classification":code,"records":n,"head":head,
   "retained_disputes":disputes,"operator_epoch_highwater":epoch,
   "live_external_acquisitions":0,"operator_independence_verified":False,
   "independent_anchor_verified":False,"original_444_zip_observed":False,
   "unresolved_evidence_gaps":list(GAPS),"accepted_witnesses":0,
   "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Operator:
 identity:str
 domain:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-516-OPERATOR-v1","identity":self.identity,
      "domain":self.domain,"key_id":self.key_id,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Attestation:
 operator_id:str
 key_id:str
 claimed_endpoint:str
 epoch:int
 nonce:str
 session:str
 keeper_id:str
 source_sha256:str
 source_length:int
 source_count:int
 source_head:str
 source_disputes:int
 inherited_keeper_epoch:int
 original_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-516-OPERATOR-ACQUISITION-v1",
    "operator_id":self.operator_id,"key_id":self.key_id,
    "claimed_endpoint":self.claimed_endpoint,"epoch":self.epoch,
    "nonce":self.nonce,"session":self.session,"keeper_id":self.keeper_id,
    "source_sha256":self.source_sha256,"source_length":self.source_length,
    "source_count":self.source_count,"source_head":self.source_head,
    "source_disputes":self.source_disputes,
    "inherited_keeper_epoch":self.inherited_keeper_epoch,
    "original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256}
def operators_valid(ops,keepers):
 return (isinstance(ops,(list,tuple)) and len(ops)==2
    and all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment()
      and isinstance(o.public_key,bytes) and len(o.public_key)==32
      and all(isinstance(v,str) and v for v in (o.identity,o.domain,o.key_id)) for o in ops)
    and all(getattr(ops[0],k)!=getattr(ops[1],k)
      for k in ("identity","domain","key_id","public_key"))
    and {o.identity for o in ops}.isdisjoint({k.identity for k in keepers})
    and all(o.public_key not in {k.public_key for k in keepers} for o in ops))
def verify(a,ops,original,frozen):
 if not isinstance(a,Attestation):return False
 o=next((x for x in ops if x.identity==a.operator_id),None)
 if o is None or o.key_id!=a.key_id:return False
 if (not isinstance(a.claimed_endpoint,str) or not a.claimed_endpoint
   or type(a.epoch) is not int or not 0<a.epoch<=1000000000
   or not isinstance(a.nonce,str) or len(a.nonce)<24
   or not isinstance(a.session,str) or len(a.session)<8
   or not isinstance(a.keeper_id,str) or not a.keeper_id
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
     (a.source_sha256,a.source_head))
   or type(a.source_length) is not int or not 0<a.source_length<=MAX_SOURCE
   or type(a.source_count) is not int or not 0<a.source_count<=CAP
   or type(a.source_disputes) is not int or a.source_disputes<0
   or type(a.inherited_keeper_epoch) is not int or a.inherited_keeper_epoch<0
   or a.original_sha256!=original or a.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(o.public_key).verify(a.signature,canonical(a.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def state(data,keepers,original,frozen):
 if not isinstance(data,bytes) or not 0<len(data)<=MAX_SOURCE:
  raise Quarantine("EXACT_ACQUISITION_EVIDENCE_REQUIRED_HOLD")
 try:
  count,head,disputes,epochs,high,*_=scan515(data,keepers,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_ENVELOPE_ANCESTRY_HOLD") from e
 return sha256(data).hexdigest(),len(data),count,head,disputes,epochs
def replay(data,ops,keepers,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("TRUNCATED_OPERATOR_INVENTORY_HOLD")
 lines=data[:-1].split(b"\n") if data else []
 if len(lines)>CAP:raise Quarantine("OPERATOR_INVENTORY_CAPACITY_HOLD")
 head=ZERO;disputes=0;epochs={o.identity:0 for o in ops};nonces=set();sessions=set()
 old_count=0;old_tip=ZERO
 fields={"protocol","operator_id","key_id","claimed_endpoint","epoch","nonce","session",
   "keeper_id","source_sha256","source_length","source_count","source_head",
   "source_disputes","inherited_keeper_epoch","original_sha256","frozen_sha256"}
 for i,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_OPERATOR_INVENTORY_LINE_HOLD")
  try:
   r=json.loads(line)
   if canonical(r)!=line or set(r)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(r["index"]) is not int or r["index"]!=i:
    raise Quarantine("OPERATOR_INVENTORY_INDEX_FORK_HOLD")
   if r["previous"]!=head:raise Quarantine("OPERATOR_INVENTORY_PARENT_FORK_HOLD")
   if r["kind"] not in ("LOCAL_PARITY","DISPUTE"):raise ValueError("kind")
   if not isinstance(r["claims"],list) or len(r["claims"])!=2:raise ValueError("claims")
   claims=[]
   for signed in r["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:raise ValueError("signed")
    p=signed["payload"]
    if not isinstance(p,dict) or set(p)!=fields or p["protocol"]!="AETHER-516-OPERATOR-ACQUISITION-v1":
     raise ValueError("fields")
    a=Attestation(**{k:v for k,v in p.items() if k!="protocol"},
       signature=bytes.fromhex(signed["signature_hex"]))
    if not verify(a,ops,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_OPERATOR_SIGNATURE_HOLD")
    if (a.epoch<=epochs[a.operator_id] or a.nonce in nonces
        or (a.operator_id,a.session) in sessions):
     raise Quarantine("CONSUMED_HISTORICAL_OPERATOR_CHALLENGE_HOLD")
    epochs[a.operator_id]=a.epoch;nonces.add(a.nonce)
    sessions.add((a.operator_id,a.session));claims.append(a)
   if {a.operator_id for a in claims}!={o.identity for o in ops}:
    raise Quarantine("HISTORICAL_OPERATOR_ALIAS_HOLD")
   equal=len({(a.source_sha256,a.source_length,a.source_count,a.source_head,
    a.source_disputes) for a in claims})==1
   if (r["kind"]=="LOCAL_PARITY")!=equal:
    raise Quarantine("MISCLASSIFIED_OPERATOR_DISPUTE_HOLD")
   if equal:
    a=claims[0]
    if a.source_count<old_count or (old_count and
      a.source_count==old_count and a.source_head!=old_tip):
     raise Quarantine("HISTORICAL_ACQUISITION_ROLLBACK_HOLD")
    old_count=a.source_count;old_tip=a.source_head
   else:disputes+=1
   body={k:r[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=r["digest"]:raise Quarantine("OPERATOR_INVENTORY_DIGEST_FORK_HOLD")
   head=r["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_OPERATOR_INVENTORY_HOLD")
 return len(lines),head,disputes,epochs,nonces,sessions,old_count,old_tip
class Inventory:
 def __init__(self,path,operators,keepers,*,original_sha256,frozen_sha256):
  if (not isinstance(keepers,(list,tuple)) or len(keepers)!=2
   or not all(isinstance(k,Keeper) and k.enrollment_sha256==k.enrollment() for k in keepers)
   or len({k.identity for k in keepers})!=2
   or not operators_valid(operators,keepers)
   or not all(isinstance(v,str) and HEX.fullmatch(v)
    for v in (original_sha256,frozen_sha256))):
   raise ValueError("untrusted immutable enrollment")
  self.path=Path(path);self.operators=tuple(operators);self.keepers=tuple(keepers)
  self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  length=os.fstat(fd).st_size
  if length>CAP*MAX_LINE:raise Quarantine("OPERATOR_INVENTORY_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<length:
   b=os.read(fd,min(65536,length-len(buf)))
   if not b:raise Quarantine("INTERRUPTED_OPERATOR_INVENTORY_READ_HOLD")
   buf.extend(b)
  return bytes(buf)
 def _operate(self,claims=None,copies=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,epochs,nonces,sessions,old_count,old_tip=replay(
    self._read(fd),self.operators,self.keepers,self.original,self.frozen)
   hi=max(epochs.values())
   if expected_tip is not None and expected_tip!=head:
    return verdict("EXPECTED_OPERATOR_INVENTORY_TIP_FORK_HOLD",n,head,disputes,hi)
   if claims is None:return verdict(
    "RETAINED_OPERATOR_DISPUTE_HOLD" if disputes else "LOCAL_OPERATOR_INVENTORY_REPLAY_HOLD",
    n,head,disputes,hi)
   if expected_tip is None:return verdict("EXPECTED_OPERATOR_INVENTORY_TIP_REQUIRED_HOLD",n,head,disputes,hi)
   if n>=CAP:return verdict("OPERATOR_INVENTORY_CAPACITY_HOLD",n,head,disputes,hi)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
      verify(a,self.operators,self.original,self.frozen) for a in claims):
    return verdict("TWO_SIGNED_OPERATOR_ATTESTATIONS_REQUIRED_HOLD",n,head,disputes,hi)
   if {a.operator_id for a in claims}!={o.identity for o in self.operators}:
    return verdict("TWO_DISTINCT_OPERATORS_REQUIRED_HOLD",n,head,disputes,hi)
   if (len({a.claimed_endpoint for a in claims})!=2
      or len({a.nonce for a in claims})!=2
      or any(a.epoch<=epochs[a.operator_id] or a.nonce in nonces
       or (a.operator_id,a.session) in sessions for a in claims)):
    return verdict("ALIASED_OR_REPLAYED_OPERATOR_CHALLENGE_HOLD",n,head,disputes,hi)
   if any(a.keeper_id not in {k.identity for k in self.keepers} for a in claims):
    return verdict("UNRECOGNIZED_HISTORICAL_KEEPER_HOLD",n,head,disputes,hi)
   if not isinstance(copies,(tuple,list)) or len(copies)!=2:
    return verdict("TWO_EXACT_OPERATOR_SOURCE_COPIES_REQUIRED_HOLD",n,head,disputes,hi)
   observed=[]
   for a,raw in zip(claims,copies):
    try:s=state(raw,self.keepers,self.original,self.frozen)
    except Quarantine as q:return verdict(q.code,n,head,disputes,hi)
    if (a.source_sha256,a.source_length,a.source_count,a.source_head,a.source_disputes,
     a.inherited_keeper_epoch)!=(s[0],s[1],s[2],s[3],s[4],s[5][a.keeper_id]):
     return verdict("SIGNED_OPERATOR_SOURCE_MISMATCH_HOLD",n,head,disputes,hi)
    observed.append(s[:5])
   match=observed[0]==observed[1]
   if match and observed[0][2]<old_count:
    return verdict("HISTORICAL_OPERATOR_SOURCE_ROLLBACK_HOLD",n,head,disputes,hi)
   if match and old_count:
    for raw in copies:
     lines=raw[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
      return verdict("HISTORICAL_OPERATOR_SOURCE_PREFIX_FORK_HOLD",n,head,disputes,hi)
   kind="LOCAL_PARITY" if match else "DISPUTE"
   body={"index":n,"previous":head,"kind":kind,
    "claims":[{"payload":a.payload(),"signature_hex":a.signature.hex()}
      for a in sorted(claims,key=lambda v:v.operator_id)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return verdict("OPERATOR_INVENTORY_LINE_OVER_BUDGET_HOLD",n,head,disputes,hi)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_OPERATOR_INVENTORY_WRITE_HOLD",n,head,disputes,hi)
   os.fsync(fd)
   return verdict("RETAINED_OPERATOR_DISPUTE_HOLD" if not match else
    "SYNTHETIC_OPERATOR_PARITY_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],disputes+int(not match),max(a.epoch for a in claims))
  except Quarantine as q:return verdict(q.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):
   return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def record(self,claims,copies,*,expected_tip):return self._operate(claims,copies,expected_tip=expected_tip)
