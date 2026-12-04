"""AETHER-527 — injected TLS transcript evidence and durable archive-retention claims.

This module does not open sockets, negotiate TLS, or read the original 444 ZIP.
All TLS and archival evidence is caller-supplied. Every verdict remains HOLD.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
import fcntl,json,os,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"526"))
from exchange526 import replay as scan526,Operator,GAPS,ZERO
HEX=re.compile(r"^[a-f0-9]{64}$")
CAP=512;LINE=16384;SOURCE=CAP*LINE;MAX_FRAME=131072
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def verdict(code,count=0,tip=ZERO,used=0,disputes=0):
 return {"phase":"AETHER-527","classification":code,"records":count,"tip":tip,
 "consumed_challenges":used,"retained_disputes":disputes,
 "real_tls_handshakes":0,"independent_certificate_verification":False,
 "offhost_archive_retention_verified":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,reason):self.reason=reason;super().__init__(reason)
@dataclass(frozen=True)
class TLSClaim:
 operator:str
 endpoint_claim:str
 nonce:str
 epoch:int
 prior_tip:str
 source_sha256:str
 source_length:int
 source_count:int
 source_head:str
 source_disputes:int
 tls_transcript_sha256:str
 tls_transcript_length:int
 certificate_claim_sha256:str
 certificate_claim_length:int
 retention_receipt_sha256:str
 retention_receipt_length:int
 claimed_remote_highwater:str
 original_zip_claim:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-527-TLS-RETENTION-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(TLSClaim.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")
def valid(c,operators,original,frozen):
 if not isinstance(c,TLSClaim):return False
 o=next((o for o in operators if o.identity==c.operator),None)
 if o is None:return False
 if (not isinstance(c.endpoint_claim,str) or not c.endpoint_claim.startswith("https://")
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or type(c.source_length) is not int or not 0<c.source_length<=SOURCE
  or type(c.source_count) is not int or not 0<c.source_count<=CAP
  or type(c.source_disputes) is not int or c.source_disputes<0
  or any(type(getattr(c,k)) is not int or not 0<getattr(c,k)<=MAX_FRAME for k in
    ("tls_transcript_length","certificate_claim_length","retention_receipt_length"))
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (
   c.prior_tip,c.source_sha256,c.source_head,c.tls_transcript_sha256,
   c.certificate_claim_sha256,c.retention_receipt_sha256,c.claimed_remote_highwater))
  or c.original_zip_claim!=original or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(o.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def state(raw,operators,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE:
  raise Quarantine("EXACT_526_SOURCE_REQUIRED_HOLD")
 try:
  n,tip,used,disputes,*_=scan526(raw,operators,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_526_SOURCE_ANCESTRY_HOLD") from e
 return sha256(raw).hexdigest(),len(raw),n,tip,disputes
def frame(raw):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_FRAME:
  raise Quarantine("EXACT_BOUNDED_TLS_EVIDENCE_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def replay(data,operators,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("TRUNCATED_TLS_LEDGER_HOLD")
 rows=data[:-1].split(b"\n") if data else []
 if len(rows)>CAP:raise Quarantine("TLS_CAPACITY_HOLD")
 head=ZERO;used=0;disputes=0;high={o.identity:0 for o in operators};nonces=set()
 for i,line in enumerate(rows):
  if not line or len(line)>LINE:raise Quarantine("INVALID_TLS_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:
    raise Quarantine("TLS_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("TLS_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   cs=[]
   for entry in row["claims"]:
    if not isinstance(entry,dict) or set(entry)!={"payload","signature_hex"}:
     raise ValueError("entry")
    p=entry["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-527-TLS-RETENTION-v1":
     raise ValueError("payload")
    c=TLSClaim(**{k:v for k,v in p.items() if k!="protocol"},
     signature=bytes.fromhex(entry["signature_hex"]))
    if not valid(c,operators,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_TLS_SIGNATURE_HOLD")
    if c.prior_tip!=head:raise Quarantine("HISTORICAL_TLS_PARENT_FORK_HOLD")
    if c.nonce in nonces or c.epoch<=high[c.operator]:
     raise Quarantine("CONSUMED_HISTORICAL_TLS_CHALLENGE_HOLD")
    high[c.operator]=c.epoch;nonces.add(c.nonce);cs.append(c)
   if {c.operator for c in cs}!={o.identity for o in operators}:
    raise Quarantine("HISTORICAL_TLS_OPERATOR_ALIAS_HOLD")
   keys=("source_sha256","source_length","source_count","source_head",
    "source_disputes","tls_transcript_sha256","tls_transcript_length",
    "certificate_claim_sha256","certificate_claim_length","retention_receipt_sha256",
    "retention_receipt_length","claimed_remote_highwater")
   equal=tuple(getattr(cs[0],k) for k in keys)==tuple(getattr(cs[1],k) for k in keys)
   if (row["kind"]=="MIRROR")!=equal:
    raise Quarantine("MISCLASSIFIED_HISTORICAL_TLS_DISPUTE_HOLD")
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("TLS_DIGEST_FORK_HOLD")
   head=row["digest"];used+=1;disputes+=int(not equal)
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_TLS_LEDGER_HOLD")
 return len(rows),head,used,disputes,high,nonces

class TLSLedger:
 def __init__(self,path,operators,*,enrollment_pin,original_zip_claim,frozen_sha256):
  if (not isinstance(operators,(list,tuple)) or len(operators)!=2
   or not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in operators)
   or len({o.identity for o in operators})!=2 or len({o.public_key for o in operators})!=2
   or enrollment_pin!=digest(sorted(o.enrollment_sha256 for o in operators))
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
     (enrollment_pin,original_zip_claim,frozen_sha256))):
   raise ValueError("invalid historical TLS operator enrollment")
  self.path=Path(path);self.ops=tuple(operators);self.pin=enrollment_pin
  self.original=original_zip_claim;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE:raise Quarantine("TLS_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);parts=bytearray()
  while len(parts)<n:
   p=os.read(fd,min(65536,n-len(parts)))
   if not p:raise Quarantine("INTERRUPTED_TLS_READ_HOLD")
   parts.extend(p)
  return bytes(parts)
 def _run(self,claims=None,sources=None,handshakes=None,certificates=None,receipts=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,used,disputes,high,nonces=replay(self._read(fd),self.ops,self.original,self.frozen)
   if expected_tip is not None and expected_tip!=tip:
    return verdict("STALE_EXPECTED_TLS_TIP_HOLD",n,tip,used,disputes)
   if claims is None:return verdict("RETAINED_TLS_DISPUTE_HOLD" if disputes
    else "LOCAL_TLS_REPLAY_HOLD",n,tip,used,disputes)
   if expected_tip is None:return verdict("EXPECTED_TLS_TIP_REQUIRED_HOLD",n,tip,used,disputes)
   if n>=CAP:return verdict("TLS_CAPACITY_HOLD",n,tip,used,disputes)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
     valid(c,self.ops,self.original,self.frozen) for c in claims):
    return verdict("TWO_SIGNED_TLS_CLAIMS_REQUIRED_HOLD",n,tip,used,disputes)
   if {c.operator for c in claims}!={o.identity for o in self.ops}:
    return verdict("TWO_TLS_OPERATORS_REQUIRED_HOLD",n,tip,used,disputes)
   if (len({c.endpoint_claim for c in claims})!=2 or len({c.nonce for c in claims})!=2
     or any(c.epoch<=high[c.operator] or c.nonce in nonces for c in claims)):
    return verdict("REPLAYED_OR_ALIASED_TLS_CHALLENGE_HOLD",n,tip,used,disputes)
   if any(c.prior_tip!=tip for c in claims):
    return verdict("SIGNED_TLS_PARENT_FORK_HOLD",n,tip,used,disputes)
   inputs=(sources,handshakes,certificates,receipts)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in inputs):
    return verdict("TWO_COMPLETE_TLS_EVIDENCE_COPIES_REQUIRED_HOLD",n,tip,used,disputes)
   observations=[]
   for c,source,tls,cert,receipt in zip(claims,*inputs):
    try:
     s=state(source,self.ops,self.pin,self.original,self.frozen)
     t=frame(tls);k=frame(cert);r=frame(receipt)
    except Quarantine as e:return verdict(e.reason,n,tip,used,disputes)
    observed=(*s,*t,*k,*r,c.claimed_remote_highwater)
    expected=(c.source_sha256,c.source_length,c.source_count,c.source_head,
     c.source_disputes,c.tls_transcript_sha256,c.tls_transcript_length,
     c.certificate_claim_sha256,c.certificate_claim_length,
     c.retention_receipt_sha256,c.retention_receipt_length,c.claimed_remote_highwater)
    if observed!=expected:return verdict("SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD",n,tip,used,disputes)
    observations.append(observed)
   same=observations[0]==observations[1]
   body={"index":n,"previous":tip,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
     for c in sorted(claims,key=lambda c:c.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return verdict("TLS_LINE_OVER_BUDGET_HOLD",n,tip,used,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_TLS_WRITE_HOLD",n,tip,used,disputes)
   os.fsync(fd)
   return verdict("RETAINED_TLS_DISPUTE_HOLD" if not same else
    "LOCAL_TLS_MIRROR_NOT_EXTERNAL_CUSTODY_HOLD",n+1,row["digest"],
    used+1,disputes+int(not same))
  except Quarantine as e:return verdict(e.reason)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):
   return verdict("TLS_STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._run(expected_tip=expected_tip)
 def record(self,claims,sources,handshakes,certificates,receipts,*,expected_tip):
  return self._run(claims,sources,handshakes,certificates,receipts,expected_tip=expected_tip)
