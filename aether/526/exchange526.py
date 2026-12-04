"""AETHER-526 — byte-bound request/response transcript and atomic local challenge.

All HTTP messages, alleged TLS metadata and external high-water bytes are
injected fixture bytes. This module DOES NOT access a network or establish
independent custody. Its signed readbacks and race qualification always HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"525"))
from transcript525 import replay as replay525,Operator,GAPS,ZERO
CAP=512;LINE_MAX=16384;SOURCE_MAX=CAP*LINE_MAX;FRAME_MAX=131072;ANCHOR_MAX=16384
HEX=re.compile(r"^[a-f0-9]{64}$")
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def verdict(code,n=0,head=ZERO,used=0,disputes=0):
 return {"phase":"AETHER-526","classification":code,"records":n,"head":head,
 "consumed_challenges":used,"retained_disputes":disputes,
 "real_remote_http_exchanges":0,"remote_tls_peer_authenticated":False,
 "independent_external_anchor_verified":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,
 "authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Exchange:
 operator:str
 endpoint_claim:str
 challenge_nonce:str
 epoch:int
 previous_head:str
 operator_enrollment_pin:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 request_sha256:str
 request_length:int
 response_sha256:str
 response_length:int
 highwater_sha256:str
 highwater_length:int
 original_zip_claim:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-526-BYTE-EXCHANGE-v1","operator":self.operator,
    "endpoint_claim":self.endpoint_claim,"challenge_nonce":self.challenge_nonce,
    "epoch":self.epoch,"previous_head":self.previous_head,
    "operator_enrollment_pin":self.operator_enrollment_pin,
    "source_sha256":self.source_sha256,"source_count":self.source_count,
    "source_tip":self.source_tip,"source_disputes":self.source_disputes,
    "request_sha256":self.request_sha256,"request_length":self.request_length,
    "response_sha256":self.response_sha256,"response_length":self.response_length,
    "highwater_sha256":self.highwater_sha256,"highwater_length":self.highwater_length,
    "original_zip_claim":self.original_zip_claim,"frozen_sha256":self.frozen_sha256}
FIELDS=set(Exchange.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")
def verify(e,operators,pin,original,frozen):
 if not isinstance(e,Exchange):return False
 o=next((o for o in operators if o.identity==e.operator),None)
 if o is None:return False
 if (not isinstance(e.endpoint_claim,str) or not e.endpoint_claim.startswith("https://")
  or not isinstance(e.challenge_nonce,str) or len(e.challenge_nonce)<24
  or type(e.epoch) is not int or not 0<e.epoch<=1000000000
  or type(e.source_count) is not int or not 0<e.source_count<=CAP
  or type(e.source_disputes) is not int or e.source_disputes<0
  or type(e.request_length) is not int or not 0<e.request_length<=FRAME_MAX
  or type(e.response_length) is not int or not 0<e.response_length<=FRAME_MAX
  or type(e.highwater_length) is not int or not 0<e.highwater_length<=ANCHOR_MAX
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
    (e.previous_head,e.source_sha256,e.source_tip,e.request_sha256,
     e.response_sha256,e.highwater_sha256))
  or e.operator_enrollment_pin!=pin or e.original_zip_claim!=original
  or e.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(o.public_key).verify(e.signature,canonical(e.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,operators,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
  raise Quarantine("EXACT_525_SOURCE_REQUIRED_HOLD")
 try:
  n,head,used,disputes,*_=replay525(raw,operators,pin,original,frozen)
 except Exception as exc:
  raise Quarantine("INVALID_SIGNED_525_HISTORY_HOLD") from exc
 return sha256(raw).hexdigest(),n,head,disputes
def frame_state(raw,max_size):
 if not isinstance(raw,bytes) or not 0<len(raw)<=max_size:
  raise Quarantine("EXACT_BOUNDED_FRAME_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def replay(raw,operators,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_EXCHANGE_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("EXCHANGE_CAPACITY_HOLD")
 head=ZERO;used=0;disputes=0;high={o.identity:0 for o in operators};nonces=set()
 old_count=0;old_head=ZERO
 for i,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_EXCHANGE_LINE_HOLD")
  try:
   r=json.loads(line)
   if canonical(r)!=line or set(r)!={"index","previous","kind","claims","digest"}:
    raise ValueError("record")
   if type(r["index"]) is not int or r["index"]!=i:
    raise Quarantine("EXCHANGE_INDEX_FORK_HOLD")
   if r["previous"]!=head:raise Quarantine("EXCHANGE_PARENT_FORK_HOLD")
   if r["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(r["claims"],list) or len(r["claims"])!=2:raise ValueError("claims")
   claims=[]
   for signed in r["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:
     raise ValueError("signed")
    payload=signed["payload"]
    if not isinstance(payload,dict) or set(payload)!=FIELDS or payload["protocol"]!="AETHER-526-BYTE-EXCHANGE-v1":
     raise ValueError("payload")
    e=Exchange(**{k:v for k,v in payload.items() if k!="protocol"},
      signature=bytes.fromhex(signed["signature_hex"]))
    if not verify(e,operators,pin,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_EXCHANGE_SIGNATURE_HOLD")
    if e.previous_head!=head:raise Quarantine("HISTORICAL_EXCHANGE_PARENT_FORK_HOLD")
    if e.epoch<=high[e.operator] or e.challenge_nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_EXCHANGE_CHALLENGE_HOLD")
    high[e.operator]=e.epoch;nonces.add(e.challenge_nonce);claims.append(e)
   if {e.operator for e in claims}!={o.identity for o in operators}:
    raise Quarantine("HISTORICAL_EXCHANGE_OPERATOR_ALIAS_HOLD")
   a,b=claims
   keys=("source_sha256","source_count","source_tip","source_disputes",
    "request_sha256","request_length","response_sha256","response_length",
    "highwater_sha256","highwater_length")
   match=tuple(a.payload()[k] for k in keys)==tuple(b.payload()[k] for k in keys)
   if (r["kind"]=="MIRROR")!=match:
    raise Quarantine("MISCLASSIFIED_EXCHANGE_DISPUTE_HOLD")
   if match:
    if a.source_count<old_count or (old_count and a.source_count==old_count
      and a.source_tip!=old_head):
     raise Quarantine("HISTORICAL_EXCHANGE_SOURCE_ROLLBACK_HOLD")
    old_count=a.source_count;old_head=a.source_tip
   else:disputes+=1
   body={k:r[k] for k in ("index","previous","kind","claims")}
   if r["digest"]!=digest(body):raise Quarantine("EXCHANGE_DIGEST_FORK_HOLD")
   head=r["digest"];used+=1
  except Quarantine:raise
  except (ValueError,KeyError,TypeError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_EXCHANGE_JOURNAL_HOLD")
 return len(lines),head,used,disputes,high,nonces,old_count,old_head
class ExchangeLedger:
 def __init__(self,path,operators,*,operator_enrollment_pin,original_zip_claim,frozen_sha256):
  if (not isinstance(operators,(list,tuple)) or len(operators)!=2
   or not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in operators)
   or len({o.identity for o in operators})!=2
   or len({o.public_key for o in operators})!=2
   or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
      (operator_enrollment_pin,original_zip_claim,frozen_sha256))
   or operator_enrollment_pin!=digest(sorted(o.enrollment_sha256 for o in operators))):
   raise ValueError("invalid frozen operator enrollment")
  self.path=Path(path);self.ops=tuple(operators);self.pin=operator_enrollment_pin
  self.original=original_zip_claim;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE_MAX:raise Quarantine("EXCHANGE_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<n:
   part=os.read(fd,min(65536,n-len(buf)))
   if not part:raise Quarantine("INTERRUPTED_EXCHANGE_READ_HOLD")
   buf.extend(part)
  return bytes(buf)
 def _run(self,claims=None,sources=None,requests=None,responses=None,anchors=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,used,disputes,high,nonces,old_count,old_head=replay(
    self._read(fd),self.ops,self.pin,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return verdict("EXPECTED_EXCHANGE_HEAD_FORK_HOLD",n,head,used,disputes)
   if claims is None:return verdict(
    "RETAINED_EXCHANGE_DISPUTE_HOLD" if disputes else "LOCAL_EXCHANGE_REPLAY_HOLD",
    n,head,used,disputes)
   if expected_head is None:return verdict("EXPECTED_EXCHANGE_HEAD_REQUIRED_HOLD",n,head,used,disputes)
   if n>=CAP:return verdict("EXCHANGE_CAPACITY_HOLD",n,head,used,disputes)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    verify(e,self.ops,self.pin,self.original,self.frozen) for e in claims):
    return verdict("TWO_SIGNED_EXCHANGES_REQUIRED_HOLD",n,head,used,disputes)
   if {e.operator for e in claims}!={o.identity for o in self.ops}:
    return verdict("TWO_EXCHANGE_OPERATORS_REQUIRED_HOLD",n,head,used,disputes)
   if (len({e.endpoint_claim for e in claims})!=2
     or len({e.challenge_nonce for e in claims})!=2
     or any(e.epoch<=high[e.operator] or e.challenge_nonce in nonces for e in claims)):
    return verdict("REPLAYED_OR_ALIASED_EXCHANGE_HOLD",n,head,used,disputes)
   if any(e.previous_head!=head for e in claims):
    return verdict("SIGNED_EXCHANGE_PARENT_FORK_HOLD",n,head,used,disputes)
   inputs=(sources,requests,responses,anchors)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in inputs):
    return verdict("EXACT_TWO_SOURCES_AND_FRAMES_REQUIRED_HOLD",n,head,used,disputes)
   observations=[]
   for e,source,req,resp,anchor in zip(claims,*inputs):
    try:
     s=source_state(source,self.ops,self.pin,self.original,self.frozen)
     q=frame_state(req,FRAME_MAX);r=frame_state(resp,FRAME_MAX)
     a=frame_state(anchor,ANCHOR_MAX)
    except Quarantine as exc:return verdict(exc.code,n,head,used,disputes)
    if (*s,*q,*r,*a)!=(e.source_sha256,e.source_count,e.source_tip,e.source_disputes,
     e.request_sha256,e.request_length,e.response_sha256,e.response_length,
     e.highwater_sha256,e.highwater_length):
     return verdict("SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD",n,head,used,disputes)
    observations.append((*s,*q,*r,*a))
   same=observations[0]==observations[1]
   if same and observations[0][1]<old_count:
    return verdict("EXCHANGE_SOURCE_ROLLBACK_HOLD",n,head,used,disputes)
   if same and old_count:
    for raw in sources:
     rows=raw[:-1].split(b"\n")
     if len(rows)<old_count or json.loads(rows[old_count-1])["digest"]!=old_head:
      return verdict("EXCHANGE_SOURCE_PREFIX_FORK_HOLD",n,head,used,disputes)
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":e.payload(),"signature_hex":e.signature.hex()}
      for e in sorted(claims,key=lambda e:e.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return verdict("EXCHANGE_LINE_OVER_BUDGET_HOLD",n,head,used,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_EXCHANGE_WRITE_HOLD",n,head,used,disputes)
   os.fsync(fd)
   return verdict("RETAINED_EXCHANGE_DISPUTE_HOLD" if not same else
    "SIGNED_LOCAL_HTTP_MIRROR_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],used+1,disputes+int(not same))
  except Quarantine as exc:return verdict(exc.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def consume(self,claims,sources,requests,responses,anchors,*,expected_head):
  return self._run(claims,sources,requests,responses,anchors,expected_head=expected_head)
