"""AETHER-536 — witness signed checkpoint cross-readback, local replay finality.

This module has no network client. Witness keys, URLs and bytes are caller-owned.
Signed fixtures never establish independent administration or off-host history.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"535"))
from reciprocal535 import replay as replay535,Custodian,GAPS,ZERO,canonical,digest,Quarantine
CAP=512;LINE=16384;MAX_HISTORY=CAP*LINE;MAX_FRAME=32768
HEX=re.compile(r"^[a-f0-9]{64}$")
def verdict(code,n=0,tip=ZERO,disputes=0,high=0):
 return {"phase":"AETHER-536","classification":code,"records":n,"tip":tip,
 "retained_disputes":disputes,"retained_highwater":high,
 "independent_witnesses_authenticated":0,"remote_checkpoints_acquired":0,
 "offhost_history_immutable":False,"cross_machine_finality":False,
 "original_444_zip_observed":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class Witness:
 identity:str
 domain_claim:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-536-WITNESS-ENROLLMENT-v1",
    "identity":self.identity,"domain_claim":self.domain_claim,
    "public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Challenge:
 witness:str
 claimed_readback_uri:str
 nonce:str
 epoch:int
 parent:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 checkpoint_count:int
 checkpoint_tip:str
 own_readback_sha256:str
 own_readback_length:int
 peer_readback_sha256:str
 peer_readback_length:int
 witness_set_pin:str
 original_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-536-CROSS-READBACK-v1",**{
    k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(Challenge.__dataclass_fields__)-{"signature"}|{"protocol"}
def enrolled(witnesses,custodians):
 return (isinstance(witnesses,(tuple,list)) and len(witnesses)==2
  and isinstance(custodians,(tuple,list)) and len(custodians)==2
  and all(isinstance(w,Witness) and isinstance(w.identity,str) and w.identity
   and isinstance(w.domain_claim,str) and w.domain_claim
   and isinstance(w.public_key,bytes) and len(w.public_key)==32
   and w.enrollment_sha256==w.enrollment() for w in witnesses)
  and len({w.identity for w in witnesses})==2
  and len({w.domain_claim for w in witnesses})==2
  and len({w.public_key for w in witnesses})==2
  and {w.identity for w in witnesses}.isdisjoint({c.identity for c in custodians})
  and all(w.public_key!=c.public_key for w in witnesses for c in custodians))
def valid(q,witnesses,pin,original,frozen):
 if not isinstance(q,Challenge):return False
 w=next((w for w in witnesses if w.identity==q.witness),None)
 if w is None:return False
 if (not isinstance(q.claimed_readback_uri,str) or not q.claimed_readback_uri.startswith("https://")
  or not isinstance(q.nonce,str) or len(q.nonce)<24
  or type(q.epoch) is not int or not 0<q.epoch<=1000000000
  or type(q.source_count) is not int or not 0<q.source_count<=CAP
  or type(q.source_disputes) is not int or q.source_disputes<0
  or type(q.checkpoint_count) is not int or not 0<q.checkpoint_count<=q.source_count
  or any(type(getattr(q,k)) is not int or not 0<getattr(q,k)<=MAX_FRAME for k in
    ("own_readback_length","peer_readback_length"))
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
    (q.parent,q.source_sha256,q.source_tip,q.checkpoint_tip,
     q.own_readback_sha256,q.peer_readback_sha256))
  or q.witness_set_pin!=pin or q.original_zip_pin!=original
  or q.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(w.public_key).verify(q.signature,canonical(q.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,custodians,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_HISTORY:
  raise Quarantine("EXACT_SIGNED_535_SOURCE_REQUIRED_HOLD")
 try:n,tip,disputes,*_=replay535(raw,custodians,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_535_ANCESTRY_HOLD") from e
 return sha256(raw).hexdigest(),n,tip,disputes
def prefix_at(raw,count):
 if type(count) is not int or count<1:raise Quarantine("INVALID_536_PREFIX_INDEX_HOLD")
 rows=raw[:-1].split(b"\n")
 if count>len(rows):raise Quarantine("536_PREFIX_BEYOND_HISTORY_HOLD")
 try:return json.loads(rows[count-1])["digest"]
 except (ValueError,KeyError,TypeError) as e:raise Quarantine("INVALID_536_PREFIX_RECORD_HOLD") from e
def frame(raw):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_FRAME:
  raise Quarantine("EXACT_BOUNDED_536_READBACK_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def replay(raw,witnesses,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_536_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("536_CAPACITY_HOLD")
 tip=ZERO;disputes=0;high=0;anchor=ZERO;epochs={w.identity:0 for w in witnesses};nonces=set()
 for index,line in enumerate(lines):
  try:
   if not line or len(line)>LINE:raise Quarantine("INVALID_536_ROW_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("row")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("536_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("536_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("claims")
   claims=[]
   for entry in row["claims"]:
    if not isinstance(entry,dict) or set(entry)!={"payload","signature_hex"}:raise ValueError("signed")
    payload=entry["payload"]
    if not isinstance(payload,dict) or set(payload)!=FIELDS or payload["protocol"]!="AETHER-536-CROSS-READBACK-v1":raise ValueError("protocol")
    q=Challenge(**{k:v for k,v in payload.items() if k!="protocol"},signature=bytes.fromhex(entry["signature_hex"]))
    if not valid(q,witnesses,pin,original,frozen):raise Quarantine("INVALID_HISTORICAL_536_SIGNATURE_HOLD")
    if q.parent!=tip:raise Quarantine("HISTORICAL_536_PARENT_FORK_HOLD")
    if q.epoch<=epochs[q.witness] or q.nonce in nonces:raise Quarantine("CONSUMED_HISTORICAL_536_CHALLENGE_HOLD")
    epochs[q.witness]=q.epoch;nonces.add(q.nonce);claims.append(q)
   if {q.witness for q in claims}!={w.identity for w in witnesses}:raise Quarantine("HISTORICAL_536_WITNESS_ALIAS_HOLD")
   a,b=claims
   if ((a.peer_readback_sha256,a.peer_readback_length)!=(b.own_readback_sha256,b.own_readback_length)
     or (b.peer_readback_sha256,b.peer_readback_length)!=(a.own_readback_sha256,a.own_readback_length)):
    raise Quarantine("HISTORICAL_536_CROSS_READBACK_FORK_HOLD")
   keys=("source_sha256","source_count","source_tip","source_disputes","checkpoint_count","checkpoint_tip")
   same=tuple(getattr(a,k) for k in keys)==tuple(getattr(b,k) for k in keys)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_536_DISPUTE_HOLD")
   if same:
    if a.checkpoint_count<high or (high and a.checkpoint_count==high and a.checkpoint_tip!=anchor):
     raise Quarantine("HISTORICAL_536_HIGHWATER_ROLLBACK_HOLD")
    high=a.checkpoint_count;anchor=a.checkpoint_tip
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("536_DIGEST_FORK_HOLD")
   tip=row["digest"]
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_536_JOURNAL_HOLD")
 return len(lines),tip,disputes,high,anchor,epochs,nonces
class WitnessLedger:
 def __init__(self,path,witnesses,custodians,*,original_zip_pin,frozen_sha256):
  if not enrolled(witnesses,custodians) or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_zip_pin,frozen_sha256)):
   raise ValueError("invalid simulated witness enrollment")
  self.path=Path(path);self.witnesses=tuple(witnesses);self.custodians=tuple(custodians)
  self.pin=digest(sorted(w.enrollment_sha256 for w in witnesses))
  self.custodian_pin=digest(sorted(c.enrollment_sha256 for c in custodians))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE:raise Quarantine("536_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<n:
   part=os.read(fd,min(65536,n-len(data)))
   if not part:raise Quarantine("INTERRUPTED_536_READ_HOLD")
   data.extend(part)
  return bytes(data)
 def _run(self,claims=None,sources=None,own=None,peer=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,disputes,high,anchor,epochs,nonces=replay(self._read(fd),self.witnesses,self.pin,self.original,self.frozen)
   if expected_tip is not None and expected_tip!=tip:return verdict("STALE_536_EXPECTED_TIP_HOLD",n,tip,disputes,high)
   if claims is None:return verdict("RETAINED_536_DISPUTE_HOLD" if disputes else "LOCAL_536_REPLAY_HOLD",n,tip,disputes,high)
   if expected_tip is None:return verdict("536_EXPECTED_TIP_REQUIRED_HOLD",n,tip,disputes,high)
   if n>=CAP:return verdict("536_CAPACITY_HOLD",n,tip,disputes,high)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(valid(q,self.witnesses,self.pin,self.original,self.frozen) for q in claims):
    return verdict("TWO_SIGNED_536_CHALLENGES_REQUIRED_HOLD",n,tip,disputes,high)
   if {q.witness for q in claims}!={w.identity for w in self.witnesses}:
    return verdict("TWO_536_WITNESSES_REQUIRED_HOLD",n,tip,disputes,high)
   if (len({q.claimed_readback_uri for q in claims})!=2 or len({q.nonce for q in claims})!=2
    or any(q.nonce in nonces or q.epoch<=epochs[q.witness] for q in claims)):
    return verdict("REPLAYED_OR_ALIASED_536_CHALLENGE_HOLD",n,tip,disputes,high)
   if any(q.parent!=tip for q in claims):return verdict("SIGNED_536_PARENT_FORK_HOLD",n,tip,disputes,high)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in (sources,own,peer)):
    return verdict("TWO_EXACT_536_EVIDENCE_COPIES_REQUIRED_HOLD",n,tip,disputes,high)
   observations=[]
   for q,raw,o,p in zip(claims,sources,own,peer):
    try:
     state=source_state(raw,self.custodians,self.custodian_pin,self.original,self.frozen)
     prefix=prefix_at(raw,q.checkpoint_count)
     a=frame(o);b=frame(p)
     if prefix!=q.checkpoint_tip:raise Quarantine("SIGNED_536_PREFIX_FORK_HOLD")
     if high and (state[1]<high or prefix_at(raw,high)!=anchor):
      raise Quarantine("536_HISTORICAL_HIGHWATER_ROLLBACK_HOLD")
    except Quarantine as e:return verdict(e.code,n,tip,disputes,high)
    actual=(*state,q.checkpoint_count,prefix,*a,*b)
    expected=(q.source_sha256,q.source_count,q.source_tip,q.source_disputes,
      q.checkpoint_count,q.checkpoint_tip,q.own_readback_sha256,q.own_readback_length,
      q.peer_readback_sha256,q.peer_readback_length)
    if actual!=expected:return verdict("SIGNED_536_EVIDENCE_FORK_HOLD",n,tip,disputes,high)
    observations.append(actual)
   if (observations[0][8:10]!=observations[1][6:8] or observations[1][8:10]!=observations[0][6:8]):
    return verdict("536_CROSS_READBACK_FORK_HOLD",n,tip,disputes,high)
   same=observations[0][:6]==observations[1][:6]
   if same and claims[0].checkpoint_count<high:
    return verdict("536_CHECKPOINT_ROLLBACK_HOLD",n,tip,disputes,high)
   body={"index":n,"previous":tip,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":q.payload(),"signature_hex":q.signature.hex()} for q in sorted(claims,key=lambda q:q.witness)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return verdict("536_LINE_OVER_BUDGET_HOLD",n,tip,disputes,high)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_536_WRITE_HOLD",n,tip,disputes,high)
   os.fsync(fd)
   return verdict("RETAINED_536_DISPUTE_HOLD" if not same else "LOCAL_WITNESS_MIRROR_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],disputes+int(not same),claims[0].checkpoint_count if same else high)
  except Quarantine as e:return verdict(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return verdict("536_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._run(expected_tip=expected_tip)
 def consume(self,claims,sources,own,peer,*,expected_tip):
  return self._run(claims,sources,own,peer,expected_tip=expected_tip)
