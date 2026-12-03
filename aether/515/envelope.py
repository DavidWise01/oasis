"""AETHER-515 — signed external acquisition envelope, inherited nonce high-water.

This module accepts *caller-supplied* source bytes. Network ownership and independent
custody are not inferred from a URL, Ed25519 key, witness label, or mirror copy.
All classifications remain HOLD, including locally matching signed envelopes.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"514"))
from manifest import scan as scan514,Keeper,GAPS,ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
MAX_LINE=16384
MAX_SOURCE=CAP*MAX_LINE
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def verdict(code,count=0,tip=ZERO,disputes=0,highwater=0):
 return {"phase":"AETHER-515","classification":code,"ledger_records":count,"ledger_tip":tip,
  "retained_disputes":disputes,"source_nonce_highwater":highwater,
  "observed_external_acquisitions":0,"independent_operator_control_verified":False,
  "original_444_zip_observed":False,"accepted_witnesses":0,
  "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
  "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Envelope:
 keeper_id:str
 domain:str
 endpoint_claim:str
 session:str
 challenge_nonce:str
 epoch:int
 source_sha256:str
 source_bytes:int
 source_count:int
 source_tip:str
 source_disputes:int
 nonce_highwater:int
 original_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-515-ACQUISITION-v1","keeper_id":self.keeper_id,
   "domain":self.domain,"endpoint_claim":self.endpoint_claim,"session":self.session,
   "challenge_nonce":self.challenge_nonce,"epoch":self.epoch,
   "source_sha256":self.source_sha256,"source_bytes":self.source_bytes,
   "source_count":self.source_count,"source_tip":self.source_tip,
   "source_disputes":self.source_disputes,"nonce_highwater":self.nonce_highwater,
   "original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256}
def valid_enrollment(keepers):
 return (isinstance(keepers,(tuple,list)) and len(keepers)==2
  and all(isinstance(k,Keeper) and isinstance(k.public_key,bytes) and
   len(k.public_key)==32 and k.enrollment_sha256==k.enrollment() for k in keepers)
  and all(getattr(keepers[0],key)!=getattr(keepers[1],key) for key in
   ("identity","domain","public_key")))
def verify(e,keepers,original,frozen):
 if not isinstance(e,Envelope):return False
 k=next((k for k in keepers if k.identity==e.keeper_id),None)
 if k is None or e.domain!=k.domain:return False
 if (not isinstance(e.endpoint_claim,str) or not e.endpoint_claim or
  not isinstance(e.session,str) or len(e.session)<8 or
  not isinstance(e.challenge_nonce,str) or len(e.challenge_nonce)<24 or
  type(e.epoch) is not int or not 0<e.epoch<=1000000000 or
  type(e.source_bytes) is not int or not 0<e.source_bytes<=MAX_SOURCE or
  type(e.source_count) is not int or not 0<e.source_count<=CAP or
  type(e.source_disputes) is not int or e.source_disputes<0 or
  type(e.nonce_highwater) is not int or e.nonce_highwater<1 or
  not all(isinstance(s,str) and HEX.fullmatch(s) for s in
   (e.source_sha256,e.source_tip)) or
  e.original_sha256!=original or e.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(k.public_key).verify(e.signature,canonical(e.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def source_state(data,keepers,original,frozen):
 if not isinstance(data,bytes) or not 0<len(data)<=MAX_SOURCE:
  raise Quarantine("EXACT_SOURCE_BYTES_REQUIRED_HOLD")
 try:
  n,head,disputes,high,nonces,*_=scan514(data,keepers,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_MANIFEST_SOURCE_HOLD") from e
 return (sha256(data).hexdigest(),len(data),n,head,disputes,high)
def scan(data,keepers,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("TRUNCATED_ENVELOPE_JOURNAL_HOLD")
 lines=data[:-1].split(b"\n") if data else []
 if len(lines)>CAP:raise Quarantine("ENVELOPE_CAPACITY_HOLD")
 head=ZERO;disputes=0;epochs={k.identity:0 for k in keepers}
 high={k.identity:0 for k in keepers};sessions=set();nonces=set();last_count=0;last_tip=ZERO
 fields={"protocol","keeper_id","domain","endpoint_claim","session","challenge_nonce","epoch",
    "source_sha256","source_bytes","source_count","source_tip","source_disputes",
    "nonce_highwater","original_sha256","frozen_sha256"}
 for index,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_ENVELOPE_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("fields")
   if type(row["index"]) is not int or row["index"]!=index:
    raise Quarantine("ENVELOPE_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("ENVELOPE_PARENT_FORK_HOLD")
   if row["kind"] not in ("LOCAL_PARITY","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("item")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!=fields or p["protocol"]!="AETHER-515-ACQUISITION-v1":
     raise ValueError("payload")
    e=Envelope(**{k:v for k,v in p.items() if k!="protocol"},
      signature=bytes.fromhex(item["signature_hex"]))
    if not verify(e,keepers,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_ENVELOPE_SIGNATURE_HOLD")
    if e.epoch<=epochs[e.keeper_id] or e.nonce_highwater<high[e.keeper_id] or (
     e.keeper_id,e.session) in sessions or e.challenge_nonce in nonces:
     raise Quarantine("REPLAYED_EPOCH_NONCE_OR_HIGHWATER_HOLD")
    epochs[e.keeper_id]=e.epoch
    high[e.keeper_id]=e.nonce_highwater
    sessions.add((e.keeper_id,e.session));nonces.add(e.challenge_nonce)
    claims.append(e)
   if {e.keeper_id for e in claims}!={k.identity for k in keepers}:
    raise Quarantine("HISTORICAL_KEEPER_ALIAS_HOLD")
   values={(e.source_sha256,e.source_bytes,e.source_count,
     e.source_tip,e.source_disputes,e.nonce_highwater) for e in claims}
   if (row["kind"]=="LOCAL_PARITY")!=(len(values)==1):
    raise Quarantine("MISCLASSIFIED_ENVELOPE_DISPUTE_HOLD")
   if row["kind"]=="LOCAL_PARITY":
    e=claims[0]
    if e.source_count<last_count or (last_count and
        e.source_count==last_count and e.source_tip!=last_tip):
     raise Quarantine("HISTORICAL_SOURCE_ROLLBACK_HOLD")
    last_count=e.source_count;last_tip=e.source_tip
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=row["digest"]:raise Quarantine("ENVELOPE_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_ENVELOPE_JOURNAL_HOLD")
 return len(lines),head,disputes,epochs,high,sessions,nonces,last_count,last_tip

class AcquisitionLedger:
 def __init__(self,path,keepers,*,original_sha256,frozen_sha256):
  if not valid_enrollment(keepers) or not all(isinstance(x,str) and HEX.fullmatch(x)
   for x in (original_sha256,frozen_sha256)):
   raise ValueError("invalid immutable acquisition enrollment")
  self.path=Path(path);self.keepers=tuple(keepers)
  self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*MAX_LINE:raise Quarantine("ENVELOPE_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<size:
   chunk=os.read(fd,min(65536,size-len(data)))
   if not chunk:raise Quarantine("INTERRUPTED_ENVELOPE_READ_HOLD")
   data.extend(chunk)
  return bytes(data)
 def _operate(self,claims=None,copies=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,epochs,high,sessions,nonces,last_count,last_tip=scan(
     self._read(fd),self.keepers,self.original,self.frozen)
   hw=max(high.values())
   if expected_tip is not None and expected_tip!=head:
    return verdict("EXPECTED_ENVELOPE_TIP_FORK_HOLD",n,head,disputes,hw)
   if claims is None:return verdict(
    "RETAINED_ACQUISITION_DISPUTE_HOLD" if disputes else "LOCAL_ENVELOPE_REPLAY_HOLD",n,head,disputes,hw)
   if expected_tip is None:return verdict("EXPECTED_ENVELOPE_TIP_REQUIRED_HOLD",n,head,disputes,hw)
   if n>=CAP:return verdict("ENVELOPE_CAPACITY_HOLD",n,head,disputes,hw)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    verify(e,self.keepers,self.original,self.frozen) for e in claims):
    return verdict("TWO_AUTHENTICATED_ENVELOPES_REQUIRED_HOLD",n,head,disputes,hw)
   if {e.keeper_id for e in claims}!={k.identity for k in self.keepers}:
    return verdict("TWO_DISTINCT_KEEPERS_REQUIRED_HOLD",n,head,disputes,hw)
   if (len({e.endpoint_claim for e in claims})!=2 or
    len({e.challenge_nonce for e in claims})!=2 or
    any(e.epoch<=epochs[e.keeper_id] or e.nonce_highwater<high[e.keeper_id] or
      (e.keeper_id,e.session) in sessions or e.challenge_nonce in nonces for e in claims)):
    return verdict("ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD",n,head,disputes,hw)
   if not isinstance(copies,(tuple,list)) or len(copies)!=2:
    return verdict("TWO_SOURCE_ACQUISITION_COPIES_REQUIRED_HOLD",n,head,disputes,hw)
   observed=[]
   for e,raw in zip(claims,copies):
    try:state=source_state(raw,self.keepers,self.original,self.frozen)
    except Quarantine as q:return verdict(q.code,n,head,disputes,hw)
    actual=(state[0],state[1],state[2],state[3],state[4],state[5][e.keeper_id])
    claimed=(e.source_sha256,e.source_bytes,e.source_count,e.source_tip,
       e.source_disputes,e.nonce_highwater)
    if actual!=claimed:
     return verdict("SIGNED_ENVELOPE_SOURCE_MISMATCH_HOLD",n,head,disputes,hw)
    observed.append(actual)
   parity=observed[0]==observed[1]
   if parity and observed[0][2]<last_count:
    return verdict("SOURCE_HISTORY_ROLLBACK_HOLD",n,head,disputes,hw)
   if parity and last_count:
    for raw in copies:
     rows=raw[:-1].split(b"\n")
     if len(rows)<last_count or json.loads(rows[last_count-1])["digest"]!=last_tip:
      return verdict("SOURCE_HISTORICAL_PREFIX_FORK_HOLD",n,head,disputes,hw)
   kind="LOCAL_PARITY" if parity else "DISPUTE"
   body={"index":n,"previous":head,"kind":kind,
    "claims":[{"payload":e.payload(),"signature_hex":e.signature.hex()}
      for e in sorted(claims,key=lambda e:e.keeper_id)]}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return verdict("ENVELOPE_LINE_OVER_BUDGET_HOLD",n,head,disputes,hw)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_ENVELOPE_WRITE_HOLD",n,head,disputes,hw)
   os.fsync(fd)
   return verdict("RETAINED_ACQUISITION_DISPUTE_HOLD" if not parity else
     "SYNTHETIC_ACQUISITION_PARITY_CUSTODY_UNPROVEN_HOLD",
     n+1,row["digest"],disputes+int(not parity),max(e.nonce_highwater for e in claims))
  except Quarantine as q:return verdict(q.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def append(self,claims,copies,*,expected_tip):
  return self._operate(claims,copies,expected_tip=expected_tip)
