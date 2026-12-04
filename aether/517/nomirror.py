"""AETHER-517 — persistent operator evidence challenge and no-mirror admission gate.

All presented bytes are caller-supplied. Two signatures, domains, or host labels
cannot prove independent operators. Mirrored copies are explicitly quarantined.
No network acquisition or historical ZIP possession occurs in this phase.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,json,os,re,sys,importlib.util
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
# Retain 516's class identity with the historical fixture.
_source_name="aether516_operator_inventory"
if _source_name not in sys.modules:
 _spec=importlib.util.spec_from_file_location(_source_name,Path(__file__).resolve().parents[1]/"516"/"inventory.py")
 _module=importlib.util.module_from_spec(_spec)
 sys.modules[_source_name]=_module
 _spec.loader.exec_module(_module)
_pre=sys.modules[_source_name]
replay516,Operator,Keeper,GAPS,ZERO=_pre.replay,_pre.Operator,_pre.Keeper,_pre.GAPS,_pre.ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
LINE_MAX=16384
SOURCE_MAX=CAP*LINE_MAX
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def verdict(code,n=0,head=ZERO,mirrors=0,disputes=0,highwater=0):
 return {"phase":"AETHER-517","classification":code,"records":n,"tip":head,
 "retained_mirror_events":mirrors,"retained_disputes":disputes,
 "operator_highwater":highwater,"external_acquisitions":0,
 "independent_source_operator_verified":False,"external_tip_anchor_verified":False,
 "original_444_zip_observed":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Challenge:
 operator_id:str
 key_id:str
 endpoint_claim:str
 epoch:int
 nonce:str
 prior_inventory_sha256:str
 acquisition_sha256:str
 acquisition_length:int
 acquisition_count:int
 acquisition_tip:str
 acquisition_disputes:int
 previous_external_anchor_claim:str
 original_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-517-OPERATOR-CHALLENGE-v1",
   "operator_id":self.operator_id,"key_id":self.key_id,
   "endpoint_claim":self.endpoint_claim,"epoch":self.epoch,"nonce":self.nonce,
   "prior_inventory_sha256":self.prior_inventory_sha256,
   "acquisition_sha256":self.acquisition_sha256,
   "acquisition_length":self.acquisition_length,
   "acquisition_count":self.acquisition_count,
   "acquisition_tip":self.acquisition_tip,
   "acquisition_disputes":self.acquisition_disputes,
   "previous_external_anchor_claim":self.previous_external_anchor_claim,
   "original_sha256":self.original_sha256,
   "frozen_sha256":self.frozen_sha256}
def operator_enrollments(operators,keepers):
 return (isinstance(operators,(tuple,list)) and len(operators)==2
   and all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment()
     and isinstance(o.public_key,bytes) and len(o.public_key)==32 for o in operators)
   and len({o.identity for o in operators})==2
   and len({o.public_key for o in operators})==2
   and len({o.domain for o in operators})==2
   and len({o.key_id for o in operators})==2
   and {o.identity for o in operators}.isdisjoint({k.identity for k in keepers})
   and all(o.public_key not in {k.public_key for k in keepers} for o in operators))
def valid(c,operators,original,frozen):
 if not isinstance(c,Challenge):return False
 o=next((o for o in operators if o.identity==c.operator_id),None)
 if o is None or c.key_id!=o.key_id:return False
 if (not isinstance(c.endpoint_claim,str) or not c.endpoint_claim
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.acquisition_length) is not int or not 0<c.acquisition_length<=SOURCE_MAX
  or type(c.acquisition_count) is not int or not 0<c.acquisition_count<=CAP
  or type(c.acquisition_disputes) is not int or c.acquisition_disputes<0
  or not all(isinstance(h,str) and HEX.fullmatch(h) for h in
    (c.prior_inventory_sha256,c.acquisition_sha256,c.acquisition_tip,
     c.previous_external_anchor_claim))
  or c.original_sha256!=original or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(o.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False

def source_state(raw,operators,keepers,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
  raise Quarantine("EXACT_SIGNED_INVENTORY_BYTES_REQUIRED_HOLD")
 try:
  n,tip,disputes,epochs,nonces,sessions,*_=replay516(raw,operators,keepers,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_OPERATOR_INVENTORY_HOLD") from e
 return sha256(raw).hexdigest(),len(raw),n,tip,disputes

def scan(data,operators,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("INTERRUPTED_NO_MIRROR_JOURNAL_HOLD")
 lines=data[:-1].split(b"\n") if data else []
 if len(lines)>CAP:raise Quarantine("NO_MIRROR_CAPACITY_HOLD")
 head=ZERO;mirror=0;disputes=0
 high={o.identity:0 for o in operators};nonces=set()
 old_count=0;old_tip=ZERO
 fields={"protocol","operator_id","key_id","endpoint_claim","epoch","nonce",
  "prior_inventory_sha256","acquisition_sha256","acquisition_length",
  "acquisition_count","acquisition_tip","acquisition_disputes",
  "previous_external_anchor_claim","original_sha256","frozen_sha256"}
 for i,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_NO_MIRROR_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("fields")
   if type(row["index"]) is not int or row["index"]!=i:
    raise Quarantine("NO_MIRROR_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("NO_MIRROR_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for signed in row["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:
     raise ValueError("claim")
    p=signed["payload"]
    if not isinstance(p,dict) or set(p)!=fields or p["protocol"]!="AETHER-517-OPERATOR-CHALLENGE-v1":
     raise ValueError("payload")
    c=Challenge(**{k:v for k,v in p.items() if k!="protocol"},
      signature=bytes.fromhex(signed["signature_hex"]))
    if not valid(c,operators,original,frozen):
     raise Quarantine("HISTORICAL_OPERATOR_CHALLENGE_SIGNATURE_FORK_HOLD")
    if c.epoch<=high[c.operator_id] or c.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_OPERATOR_NONCE_HOLD")
    if c.prior_inventory_sha256!=row["previous"]:
     raise Quarantine("HISTORICAL_CHALLENGE_PARENT_SUBSTITUTION_HOLD")
    high[c.operator_id]=c.epoch;nonces.add(c.nonce);claims.append(c)
   if {c.operator_id for c in claims}!={o.identity for o in operators}:
    raise Quarantine("HISTORICAL_OPERATOR_IDENTITY_ALIAS_HOLD")
   x,y=claims
   match=(x.acquisition_sha256,x.acquisition_length,x.acquisition_count,
    x.acquisition_tip,x.acquisition_disputes)==(y.acquisition_sha256,
    y.acquisition_length,y.acquisition_count,y.acquisition_tip,y.acquisition_disputes)
   if (row["kind"]=="MIRROR")!=match:
    raise Quarantine("MISCLASSIFIED_HISTORICAL_MIRROR_HOLD")
   if match:
    if x.acquisition_count<old_count or (old_count and
      x.acquisition_count==old_count and x.acquisition_tip!=old_tip):
     raise Quarantine("HISTORICAL_SOURCE_ROLLBACK_HOLD")
    old_count=x.acquisition_count;old_tip=x.acquisition_tip;mirror+=1
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=row["digest"]:raise Quarantine("NO_MIRROR_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_NO_MIRROR_JOURNAL_HOLD")
 return len(lines),head,mirror,disputes,high,nonces,old_count,old_tip

class NoMirrorLedger:
 def __init__(self,path,operators,keepers,*,original_sha256,frozen_sha256):
  if (not isinstance(keepers,(tuple,list)) or len(keepers)!=2
    or not all(isinstance(k,Keeper) and k.enrollment_sha256==k.enrollment() for k in keepers)
    or not operator_enrollments(operators,keepers)
    or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_sha256,frozen_sha256))):
   raise ValueError("invalid frozen operator and keeper enrollment")
  self.path=Path(path);self.ops=tuple(operators);self.keepers=tuple(keepers)
  self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE_MAX:raise Quarantine("NO_MIRROR_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<n:
   v=os.read(fd,min(65536,n-len(buf)))
   if not v:raise Quarantine("INTERRUPTED_NO_MIRROR_READ_HOLD")
   buf.extend(v)
  return bytes(buf)
 def _operate(self,claims=None,copies=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,mirrors,disputes,high,nonces,old_count,old_tip=scan(
    self._read(fd),self.ops,self.original,self.frozen)
   hw=max(high.values())
   if expected_tip is not None and expected_tip!=head:
    return verdict("EXPECTED_NO_MIRROR_TIP_FORK_HOLD",n,head,mirrors,disputes,hw)
   if claims is None:return verdict(
    "RETAINED_NO_MIRROR_DISPUTE_HOLD" if disputes else "LOCAL_NO_MIRROR_REPLAY_HOLD",
    n,head,mirrors,disputes,hw)
   if expected_tip is None:
    return verdict("EXPECTED_NO_MIRROR_TIP_REQUIRED_HOLD",n,head,mirrors,disputes,hw)
   if n>=CAP:return verdict("NO_MIRROR_CAPACITY_HOLD",n,head,mirrors,disputes,hw)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    valid(c,self.ops,self.original,self.frozen) for c in claims):
    return verdict("TWO_SIGNED_CHALLENGES_REQUIRED_HOLD",n,head,mirrors,disputes,hw)
   if {c.operator_id for c in claims}!={o.identity for o in self.ops}:
    return verdict("TWO_OPERATOR_IDENTITIES_REQUIRED_HOLD",n,head,mirrors,disputes,hw)
   if (len({c.endpoint_claim for c in claims})!=2
     or len({c.nonce for c in claims})!=2
     or any(c.epoch<=high[c.operator_id] or c.nonce in nonces for c in claims)):
    return verdict("ALIased_OR_CONSUMED_CHALLENGE_HOLD",n,head,mirrors,disputes,hw)
   if any(c.prior_inventory_sha256!=head for c in claims):
    return verdict("SIGNED_PREVIOUS_TIP_SUBSTITUTION_HOLD",n,head,mirrors,disputes,hw)
   if not isinstance(copies,(tuple,list)) or len(copies)!=2:
    return verdict("TWO_SOURCE_COPIES_REQUIRED_HOLD",n,head,mirrors,disputes,hw)
   observed=[]
   for c,raw in zip(claims,copies):
    try:s=source_state(raw,self.ops,self.keepers,self.original,self.frozen)
    except Quarantine as q:return verdict(q.code,n,head,mirrors,disputes,hw)
    if s!=(c.acquisition_sha256,c.acquisition_length,c.acquisition_count,
       c.acquisition_tip,c.acquisition_disputes):
     return verdict("SIGNED_ACQUISITION_BYTE_FORK_HOLD",n,head,mirrors,disputes,hw)
    observed.append(s)
   match=observed[0]==observed[1]
   if match and observed[0][2]<old_count:
    return verdict("ORIGINAL_ACQUISITION_ROLLBACK_HOLD",n,head,mirrors,disputes,hw)
   if match and old_count:
    for raw in copies:
     lines=raw[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
      return verdict("ORIGINAL_ACQUISITION_PREFIX_FORK_HOLD",n,head,mirrors,disputes,hw)
   kind="MIRROR" if match else "DISPUTE"
   body={"index":n,"previous":head,"kind":kind,
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda z:z.operator_id)]}
   r={**body,"digest":digest(body)};line=canonical(r)+b"\n"
   if len(line)>LINE_MAX:return verdict("NO_MIRROR_LINE_OVER_BUDGET_HOLD",n,head,mirrors,disputes,hw)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_NO_MIRROR_WRITE_HOLD",n,head,mirrors,disputes,hw)
   os.fsync(fd)
   return verdict("RETAINED_NO_MIRROR_DISPUTE_HOLD" if not match else
    "MIRRORED_BYTES_NO_INDEPENDENT_CUSTODY_HOLD",
    n+1,r["digest"],mirrors+int(match),disputes+int(not match),max(c.epoch for c in claims))
  except Quarantine as q:return verdict(q.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def challenge(self,claims,copies,*,expected_tip):
  return self._operate(claims,copies,expected_tip=expected_tip)
