"""AETHER-530 — trust-bootstrap manifests and retained challenge readback.

No network calls are made. An injected archive and asserted remote checkpoint
remain locally controlled. One-use local challenges never confer custody.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"529"))
from channel529 import replay as replay529,Operator,GAPS,ZERO,canonical,digest,Quarantine
CAP=512;MAX_LINE=16384;MAX_SOURCE=CAP*MAX_LINE;MAX_ARCHIVE=2*1024*1024;MAX_ANCHOR=32768
HEX=re.compile(r"^[0-9a-f]{64}$")
def hold(reason,n=0,head=ZERO,disputes=0):
 return {"phase":"AETHER-530","classification":reason,"records":n,"head":head,
 "retained_disputes":disputes,"real_network_acquisitions":0,
 "independent_trust_bootstrap_verified":False,
 "remote_highwater_authenticated":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class Witness:
 operator:str
 claimed_origin:str
 epoch:int
 nonce:str
 previous_head:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 archive_sha256:str
 archive_length:int
 claimed_anchor_sha256:str
 claimed_anchor_length:int
 operator_enrollment_pin:str
 original_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-530-TRUST-BOOTSTRAP-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(Witness.__dataclass_fields__)-{"signature"}|{"protocol"}
def valid(w,ops,pin,original,frozen):
 if not isinstance(w,Witness):return False
 o=next((o for o in ops if o.identity==w.operator),None)
 if o is None:return False
 if (not isinstance(w.claimed_origin,str) or not w.claimed_origin.startswith("https://")
  or not isinstance(w.nonce,str) or len(w.nonce)<24
  or type(w.epoch) is not int or not 0<w.epoch<=1000000000
  or type(w.source_count) is not int or not 0<w.source_count<=CAP
  or type(w.source_disputes) is not int or w.source_disputes<0
  or type(w.archive_length) is not int or not 0<w.archive_length<=MAX_ARCHIVE
  or type(w.claimed_anchor_length) is not int or not 0<w.claimed_anchor_length<=MAX_ANCHOR
  or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (
    w.previous_head,w.source_sha256,w.source_tip,w.archive_sha256,w.claimed_anchor_sha256))
  or w.operator_enrollment_pin!=pin or w.original_zip_pin!=original
  or w.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(o.public_key).verify(w.signature,canonical(w.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,ops,pins,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:
  raise Quarantine("EXACT_529_SOURCE_REQUIRED_HOLD")
 try:
  n,head,disputes,*_=replay529(raw,ops,pins,original,frozen)
 except Exception as exc:raise Quarantine("INVALID_SIGNED_529_SOURCE_HOLD") from exc
 return sha256(raw).hexdigest(),n,head,disputes
def bytes_state(raw,max_bytes):
 if not isinstance(raw,bytes) or not 0<len(raw)<=max_bytes:
  raise Quarantine("EXACT_BOUNDED_530_BYTES_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def replay(raw,ops,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_530_LEDGER_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("530_CAPACITY_HOLD")
 head=ZERO;disputes=0;epochs={o.identity:0 for o in ops};nonces=set()
 for index,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_530_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("row shape")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("530_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("530_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("event")
   witnesses=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("claim")
    data=item["payload"]
    if not isinstance(data,dict) or set(data)!=FIELDS or data["protocol"]!="AETHER-530-TRUST-BOOTSTRAP-v1":
     raise ValueError("payload")
    w=Witness(**{k:v for k,v in data.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not valid(w,ops,pin,original,frozen):raise Quarantine("INVALID_HISTORICAL_530_SIGNATURE_HOLD")
    if w.previous_head!=head:raise Quarantine("HISTORICAL_530_PARENT_FORK_HOLD")
    if w.nonce in nonces or w.epoch<=epochs[w.operator]:raise Quarantine("CONSUMED_HISTORICAL_530_CHALLENGE_HOLD")
    nonces.add(w.nonce);epochs[w.operator]=w.epoch;witnesses.append(w)
   if {w.operator for w in witnesses}!={o.identity for o in ops}:raise Quarantine("HISTORICAL_530_OPERATOR_ALIAS_HOLD")
   keys=("source_sha256","source_count","source_tip","source_disputes","archive_sha256","archive_length","claimed_anchor_sha256","claimed_anchor_length")
   match=tuple(getattr(witnesses[0],k) for k in keys)==tuple(getattr(witnesses[1],k) for k in keys)
   if (row["kind"]=="MIRROR")!=match:raise Quarantine("MISCLASSIFIED_530_DISPUTE_HOLD")
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("530_DIGEST_FORK_HOLD")
   head=row["digest"];disputes+=int(not match)
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_530_LEDGER_HOLD")
 return len(lines),head,disputes,epochs,nonces
class BootstrapLedger:
 def __init__(self,path,ops,*,pinned_root_hashes,original_zip_pin,frozen_sha256):
  if (not isinstance(ops,(list,tuple)) or len(ops)!=2
   or not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in ops)
   or len({o.identity for o in ops})!=2 or len({o.public_key for o in ops})!=2
   or not isinstance(pinned_root_hashes,(set,frozenset)) or not pinned_root_hashes
   or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
      list(pinned_root_hashes)+[original_zip_pin,frozen_sha256])):
   raise ValueError("invalid bootstrap enrollment")
  self.path=Path(path);self.ops=tuple(ops);self.pins=frozenset(pinned_root_hashes)
  self.pin=digest(sorted(o.enrollment_sha256 for o in ops))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*MAX_LINE:raise Quarantine("530_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);parts=bytearray()
  while len(parts)<size:
   p=os.read(fd,min(65536,size-len(parts)))
   if not p:raise Quarantine("INTERRUPTED_530_READ_HOLD")
   parts.extend(p)
  return bytes(parts)
 def _run(self,claims=None,sources=None,archives=None,anchors=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,epochs,nonces=replay(self._read(fd),self.ops,self.pin,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("STALE_530_HEAD_HOLD",n,head,disputes)
   if claims is None:return hold("RETAINED_530_DISPUTE_HOLD" if disputes else "LOCAL_530_REPLAY_HOLD",n,head,disputes)
   if expected_head is None:return hold("530_EXPECTED_HEAD_REQUIRED_HOLD",n,head,disputes)
   if n>=CAP:return hold("530_CAPACITY_HOLD",n,head,disputes)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(valid(w,self.ops,self.pin,self.original,self.frozen) for w in claims):
    return hold("TWO_SIGNED_530_WITNESSES_REQUIRED_HOLD",n,head,disputes)
   if {w.operator for w in claims}!={o.identity for o in self.ops}:return hold("530_OPERATOR_ALIAS_HOLD",n,head,disputes)
   if (len({w.claimed_origin for w in claims})!=2 or len({w.nonce for w in claims})!=2
    or any(w.epoch<=epochs[w.operator] or w.nonce in nonces for w in claims)):
    return hold("REPLAYED_OR_ALIASED_530_CHALLENGE_HOLD",n,head,disputes)
   if any(w.previous_head!=head for w in claims):return hold("SIGNED_530_PARENT_FORK_HOLD",n,head,disputes)
   if any(not isinstance(x,(list,tuple)) or len(x)!=2 for x in (sources,archives,anchors)):
    return hold("TWO_530_EVIDENCE_COPIES_REQUIRED_HOLD",n,head,disputes)
   observed=[]
   for w,source,archive,anchor in zip(claims,sources,archives,anchors):
    try:
     s=source_state(source,self.ops,self.pins,self.original,self.frozen)
     a=bytes_state(archive,MAX_ARCHIVE);p=bytes_state(anchor,MAX_ANCHOR)
    except Quarantine as exc:return hold(exc.code,n,head,disputes)
    if (*s,*a,*p)!=(w.source_sha256,w.source_count,w.source_tip,w.source_disputes,
       w.archive_sha256,w.archive_length,w.claimed_anchor_sha256,w.claimed_anchor_length):
     return hold("SIGNED_530_BYTE_FORK_HOLD",n,head,disputes)
    observed.append((*s,*a,*p))
   same=observed[0]==observed[1]
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":w.payload(),"signature_hex":w.signature.hex()}
     for w in sorted(claims,key=lambda w:w.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("530_LINE_OVER_BUDGET_HOLD",n,head,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_530_WRITE_HOLD",n,head,disputes)
   os.fsync(fd)
   return hold("RETAINED_530_DISPUTE_HOLD" if not same else
     "CALLER_ROOT_BOOTSTRAP_CUSTODY_UNPROVEN_HOLD",n+1,row["digest"],disputes+int(not same))
  except Quarantine as exc:return hold(exc.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return hold("530_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def consume(self,claims,sources,archives,anchors,*,expected_head):
  return self._run(claims,sources,archives,anchors,expected_head=expected_head)
