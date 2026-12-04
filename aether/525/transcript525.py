"""AETHER-525: signed remote-readback transcript claims and persistent handshake.

Offline evidence verification: all bytes, endpoints and signing keys originate in
caller-owned fixtures. This does not perform remote networking or attest actual
independent source administration. No authority promotion path exists.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"524"))
from manifest524 import scan as scan524,Operator,GAPS,ZERO
CAP=512;LINE_MAX=16384;SOURCE_MAX=CAP*LINE_MAX
HEX=re.compile(r"^[a-f0-9]{64}$")
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def verdict(code,n=0,head=ZERO,used=0,forks=0):
 return {"phase":"AETHER-525","classification":code,"records":n,"head":head,
  "consumed_challenges":used,"retained_disputes":forks,"external_network_readbacks":0,
  "external_operator_independence_verified":False,"independent_highwater_verified":False,
  "original_444_zip_observed":False,"accepted_witnesses":0,
  "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
  "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Transcript:
 operator:str
 claimed_source_uri:str
 handshake_nonce:str
 epoch:int
 previous_head:str
 operator_enrollment_pin:str
 request_sha256:str
 source_sha256:str
 source_length:int
 source_count:int
 source_head:str
 source_disputes:int
 signed_remote_highwater_claim:str
 historical_zip_claim:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-525-READBACK-TRANSCRIPT-v1","operator":self.operator,
   "claimed_source_uri":self.claimed_source_uri,"handshake_nonce":self.handshake_nonce,
   "epoch":self.epoch,"previous_head":self.previous_head,
   "operator_enrollment_pin":self.operator_enrollment_pin,
   "request_sha256":self.request_sha256,"source_sha256":self.source_sha256,
   "source_length":self.source_length,"source_count":self.source_count,
   "source_head":self.source_head,"source_disputes":self.source_disputes,
   "signed_remote_highwater_claim":self.signed_remote_highwater_claim,
   "historical_zip_claim":self.historical_zip_claim,"frozen_sha256":self.frozen_sha256}
FIELDS=set(Transcript.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")
def valid(t,operators,enrollment_pin,original,frozen):
 if not isinstance(t,Transcript):return False
 o=next((x for x in operators if x.identity==t.operator),None)
 if o is None:return False
 if (not isinstance(t.claimed_source_uri,str) or not t.claimed_source_uri.startswith("https://")
    or not isinstance(t.handshake_nonce,str) or len(t.handshake_nonce)<24
    or type(t.epoch) is not int or not 0<t.epoch<=1000000000
    or type(t.source_length) is not int or not 0<t.source_length<=SOURCE_MAX
    or type(t.source_count) is not int or not 0<t.source_count<=CAP
    or type(t.source_disputes) is not int or t.source_disputes<0
    or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
      (t.previous_head,t.request_sha256,t.source_sha256,t.source_head,
       t.signed_remote_highwater_claim))
    or t.operator_enrollment_pin!=enrollment_pin
    or t.historical_zip_claim!=original or t.frozen_sha256!=frozen):
  return False
 try:
  Ed25519PublicKey.from_public_bytes(o.public_key).verify(t.signature,canonical(t.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,operators,collector_pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
  raise Quarantine("EXACT_524_SOURCE_REQUIRED_HOLD")
 try:
  n,head,used,forks,*_=scan524(raw,operators,collector_pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_524_HISTORY_HOLD") from e
 return sha256(raw).hexdigest(),len(raw),n,head,forks
def replay(raw,operators,enrollment_pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_TRANSCRIPT_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("TRANSCRIPT_CAPACITY_HOLD")
 head=ZERO;used=0;forks=0
 epochs={o.identity:0 for o in operators};nonces=set()
 old_count=0;old_head=ZERO
 for i,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_TRANSCRIPT_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:
    raise Quarantine("TRANSCRIPT_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("TRANSCRIPT_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("claim")
    payload=item["payload"]
    if (not isinstance(payload,dict) or set(payload)!=FIELDS
      or payload["protocol"]!="AETHER-525-READBACK-TRANSCRIPT-v1"):raise ValueError("payload")
    t=Transcript(**{k:v for k,v in payload.items() if k!="protocol"},
       signature=bytes.fromhex(item["signature_hex"]))
    if not valid(t,operators,enrollment_pin,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_TRANSCRIPT_SIGNATURE_HOLD")
    if t.previous_head!=head:raise Quarantine("HISTORICAL_HANDSHAKE_PARENT_FORK_HOLD")
    if t.epoch<=epochs[t.operator] or t.handshake_nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_HANDSHAKE_HOLD")
    epochs[t.operator]=t.epoch;nonces.add(t.handshake_nonce);claims.append(t)
   if {t.operator for t in claims}!={o.identity for o in operators}:
    raise Quarantine("HISTORICAL_OPERATOR_ALIAS_HOLD")
   a,b=claims
   same=(a.request_sha256,a.source_sha256,a.source_length,a.source_count,
      a.source_head,a.source_disputes,a.signed_remote_highwater_claim)==(
      b.request_sha256,b.source_sha256,b.source_length,b.source_count,
      b.source_head,b.source_disputes,b.signed_remote_highwater_claim)
   if (row["kind"]=="MIRROR")!=same:
    raise Quarantine("MISCLASSIFIED_HISTORICAL_TRANSCRIPT_HOLD")
   if same:
    if a.source_count<old_count or (old_count and
       a.source_count==old_count and a.source_head!=old_head):
     raise Quarantine("HISTORICAL_TRANSCRIPT_ROLLBACK_HOLD")
    old_count=a.source_count;old_head=a.source_head
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("TRANSCRIPT_DIGEST_FORK_HOLD")
   head=row["digest"];used+=1
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_TRANSCRIPT_JOURNAL_HOLD")
 return len(lines),head,used,forks,epochs,nonces,old_count,old_head
class TranscriptLedger:
 def __init__(self,path,operators,*,collector_pin,original_zip_sha256,frozen_sha256):
  if (not isinstance(operators,(list,tuple)) or len(operators)!=2
    or not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in operators)
    or len({o.identity for o in operators})!=2
    or len({o.public_key for o in operators})!=2
    or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
      (collector_pin,original_zip_sha256,frozen_sha256))):
   raise ValueError("invalid frozen source operator enrollment")
  self.path=Path(path);self.ops=tuple(operators);self.collector_pin=collector_pin
  self.original=original_zip_sha256;self.frozen=frozen_sha256
  self.enrollment_pin=digest(sorted(o.enrollment_sha256 for o in self.ops))
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE_MAX:raise Quarantine("TRANSCRIPT_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<n:
   block=os.read(fd,min(65536,n-len(buf)))
   if not block:raise Quarantine("INTERRUPTED_TRANSCRIPT_READ_HOLD")
   buf.extend(block)
  return bytes(buf)
 def _operate(self,claims=None,copies=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,used,forks,epochs,nonces,old_count,old_head=replay(
     self._read(fd),self.ops,self.enrollment_pin,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return verdict("EXPECTED_TRANSCRIPT_HEAD_FORK_HOLD",n,head,used,forks)
   if claims is None:return verdict(
     "RETAINED_TRANSCRIPT_DISPUTE_HOLD" if forks else "LOCAL_TRANSCRIPT_REPLAY_HOLD",
     n,head,used,forks)
   if expected_head is None:return verdict("EXPECTED_TRANSCRIPT_HEAD_REQUIRED_HOLD",n,head,used,forks)
   if n>=CAP:return verdict("TRANSCRIPT_CAPACITY_HOLD",n,head,used,forks)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
      valid(t,self.ops,self.enrollment_pin,self.original,self.frozen) for t in claims):
    return verdict("TWO_SIGNED_TRANSCRIPTS_REQUIRED_HOLD",n,head,used,forks)
   if {t.operator for t in claims}!={o.identity for o in self.ops}:
    return verdict("TWO_OPERATOR_IDENTITIES_REQUIRED_HOLD",n,head,used,forks)
   if (len({t.claimed_source_uri for t in claims})!=2
     or len({t.handshake_nonce for t in claims})!=2
     or any(t.epoch<=epochs[t.operator] or t.handshake_nonce in nonces for t in claims)):
    return verdict("REPLAYED_OR_ALIASED_HANDSHAKE_HOLD",n,head,used,forks)
   if any(t.previous_head!=head for t in claims):
    return verdict("SIGNED_HANDSHAKE_PARENT_FORK_HOLD",n,head,used,forks)
   if not isinstance(copies,(list,tuple)) or len(copies)!=2:
    return verdict("TWO_EXACT_SOURCE_READBACK_COPIES_REQUIRED_HOLD",n,head,used,forks)
   observations=[]
   for t,raw in zip(claims,copies):
    try:s=source_state(raw,self.ops,self.collector_pin,self.original,self.frozen)
    except Quarantine as e:return verdict(e.code,n,head,used,forks)
    if s!=(t.source_sha256,t.source_length,t.source_count,t.source_head,t.source_disputes):
     return verdict("SIGNED_TRANSCRIPT_SOURCE_MISMATCH_HOLD",n,head,used,forks)
    observations.append((t.request_sha256,*s,t.signed_remote_highwater_claim))
   same=observations[0]==observations[1]
   if same and observations[0][3]<old_count:
    return verdict("TRANSCRIPT_SOURCE_ROLLBACK_HOLD",n,head,used,forks)
   if same and old_count:
    for raw in copies:
     rows=raw[:-1].split(b"\n")
     if len(rows)<old_count or json.loads(rows[old_count-1])["digest"]!=old_head:
      return verdict("TRANSCRIPT_SOURCE_PREFIX_FORK_HOLD",n,head,used,forks)
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":t.payload(),"signature_hex":t.signature.hex()}
       for t in sorted(claims,key=lambda t:t.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return verdict("TRANSCRIPT_LINE_OVER_BUDGET_HOLD",n,head,used,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):
    return verdict("INTERRUPTED_TRANSCRIPT_WRITE_HOLD",n,head,used,forks)
   os.fsync(fd)
   return verdict("RETAINED_TRANSCRIPT_DISPUTE_HOLD" if not same else
      "LOCAL_REMOTE_TRANSCRIPT_MIRROR_CUSTODY_UNPROVEN_HOLD",
      n+1,row["digest"],used+1,forks+int(not same))
  except Quarantine as e:return verdict(e.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):
   return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def record(self,claims,copies,*,expected_head):
  return self._operate(claims,copies,expected_head=expected_head)
