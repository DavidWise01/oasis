"""AETHER-518 — one-use signed tip responses and strict off-host custody quarantine.

This phase accepts injected bytes only. Signed keys and endpoint labels never
constitute proof of externally administered retention. No successful admission
or repair path exists, including when the two responses agree.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"517"))
from nomirror import scan as scan517, Operator, GAPS, ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
LINE_MAX=16384
SOURCE_MAX=CAP*LINE_MAX

def canonical(v):
 return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,n=0,tip=ZERO,mirrors=0,disputes=0,highwater=0):
 return {"phase":"AETHER-518","classification":code,"records":n,"tip":tip,
  "retained_mirror_challenges":mirrors,"retained_disputes":disputes,
  "challenge_highwater":highwater,"real_external_responses":0,
  "independent_custodian_verified":False,"offhost_tip_verified":False,
  "original_444_zip_observed":False,"accepted_witnesses":0,
  "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
  "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)

@dataclass(frozen=True)
class Respondent:
 identity:str
 claimed_domain:str
 public_key:bytes
 enrollment_sha256:str
 def pin(self):
  return digest({"protocol":"AETHER-518-RESPONDENT-v1","identity":self.identity,
    "claimed_domain":self.claimed_domain,"public_key":self.public_key.hex()})

@dataclass(frozen=True)
class Response:
 identity:str
 endpoint_claim:str
 epoch:int
 nonce:str
 previous_challenge_tip:str
 source_sha256:str
 source_length:int
 source_count:int
 source_tip:str
 source_mirrors:int
 source_disputes:int
 original_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-518-TIP-RESPONSE-v1","identity":self.identity,
   "endpoint_claim":self.endpoint_claim,"epoch":self.epoch,"nonce":self.nonce,
   "previous_challenge_tip":self.previous_challenge_tip,
   "source_sha256":self.source_sha256,"source_length":self.source_length,
   "source_count":self.source_count,"source_tip":self.source_tip,
   "source_mirrors":self.source_mirrors,"source_disputes":self.source_disputes,
   "original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256}

def valid_enrollment(respondents,operators):
 return (isinstance(respondents,(list,tuple)) and len(respondents)==2
   and all(isinstance(w,Respondent) and isinstance(w.public_key,bytes)
    and len(w.public_key)==32 and w.enrollment_sha256==w.pin()
    and isinstance(w.identity,str) and w.identity
    and isinstance(w.claimed_domain,str) and w.claimed_domain for w in respondents)
   and all(getattr(respondents[0],k)!=getattr(respondents[1],k)
     for k in ("identity","claimed_domain","public_key"))
   and {w.identity for w in respondents}.isdisjoint({o.identity for o in operators})
   and all(w.public_key not in {o.public_key for o in operators} for w in respondents))

def verify(r,respondents,original,frozen):
 if not isinstance(r,Response):return False
 w=next((w for w in respondents if w.identity==r.identity),None)
 if w is None:return False
 if (not isinstance(r.endpoint_claim,str) or not r.endpoint_claim
   or type(r.epoch) is not int or not 0<r.epoch<=1000000000
   or not isinstance(r.nonce,str) or len(r.nonce)<24
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
    (r.previous_challenge_tip,r.source_sha256,r.source_tip))
   or type(r.source_length) is not int or not 0<r.source_length<=SOURCE_MAX
   or type(r.source_count) is not int or not 0<r.source_count<=CAP
   or type(r.source_mirrors) is not int or r.source_mirrors<0
   or type(r.source_disputes) is not int or r.source_disputes<0
   or r.original_sha256!=original or r.frozen_sha256!=frozen):
  return False
 try:
  Ed25519PublicKey.from_public_bytes(w.public_key).verify(r.signature,canonical(r.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):
  return False

def inspect_source(raw,operators,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
  raise Quarantine("EXACT_NO_MIRROR_SOURCE_REQUIRED_HOLD")
 try:
  n,tip,mirrors,disputes,*_=scan517(raw,operators,original,frozen)
 except Exception as e:
  raise Quarantine("INVALID_PREDECESSOR_SIGNATURE_ANCESTRY_HOLD") from e
 return (sha256(raw).hexdigest(),len(raw),n,tip,mirrors,disputes)

def replay(data,respondents,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("INTERRUPTED_RESPONSE_JOURNAL_HOLD")
 lines=data[:-1].split(b"\n") if data else []
 if len(lines)>CAP:raise Quarantine("RESPONSE_CAPACITY_HOLD")
 tip=ZERO;mirrors=0;disputes=0;high={w.identity:0 for w in respondents};nonces=set()
 last_count=0;last_tip=ZERO
 fields={"protocol","identity","endpoint_claim","epoch","nonce","previous_challenge_tip",
  "source_sha256","source_length","source_count","source_tip","source_mirrors",
  "source_disputes","original_sha256","frozen_sha256"}
 for i,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_RESPONSE_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:
    raise Quarantine("RESPONSE_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("RESPONSE_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:
    raise ValueError("claims")
   claims=[]
   for signed in row["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:
     raise ValueError("signed")
    p=signed["payload"]
    if not isinstance(p,dict) or set(p)!=fields or p["protocol"]!="AETHER-518-TIP-RESPONSE-v1":
     raise ValueError("fields")
    r=Response(**{k:v for k,v in p.items() if k!="protocol"},
       signature=bytes.fromhex(signed["signature_hex"]))
    if not verify(r,respondents,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_RESPONSE_SIGNATURE_HOLD")
    if r.previous_challenge_tip!=tip:
     raise Quarantine("HISTORICAL_RESPONSE_TIP_SUBSTITUTION_HOLD")
    if r.epoch<=high[r.identity] or r.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_RESPONSE_HOLD")
    high[r.identity]=r.epoch;nonces.add(r.nonce);claims.append(r)
   if {r.identity for r in claims}!={w.identity for w in respondents}:
    raise Quarantine("HISTORICAL_RESPONDENT_ALIAS_HOLD")
   x,y=claims
   equal=(x.source_sha256,x.source_length,x.source_count,x.source_tip,
     x.source_mirrors,x.source_disputes)==(y.source_sha256,y.source_length,
     y.source_count,y.source_tip,y.source_mirrors,y.source_disputes)
   if (row["kind"]=="MIRROR")!=equal:
    raise Quarantine("MISCLASSIFIED_RESPONSE_DISPUTE_HOLD")
   if equal:
    if x.source_count<last_count or (last_count and
      x.source_count==last_count and x.source_tip!=last_tip):
     raise Quarantine("HISTORICAL_RESPONSE_SOURCE_ROLLBACK_HOLD")
    last_count=x.source_count;last_tip=x.source_tip;mirrors+=1
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=row["digest"]:
    raise Quarantine("RESPONSE_DIGEST_FORK_HOLD")
   tip=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_RESPONSE_JOURNAL_HOLD")
 return len(lines),tip,mirrors,disputes,high,nonces,last_count,last_tip

class ResponseLedger:
 def __init__(self,path,respondents,operators,*,original_sha256,frozen_sha256):
  if (not isinstance(operators,(list,tuple)) or len(operators)!=2
   or not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in operators)
   or len({o.identity for o in operators})!=2
   or not valid_enrollment(respondents,operators)
   or not all(isinstance(v,str) and HEX.fullmatch(v)
     for v in (original_sha256,frozen_sha256))):
   raise ValueError("untrusted response enrollment")
  self.path=Path(path);self.respondents=tuple(respondents);self.ops=tuple(operators)
  self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  length=os.fstat(fd).st_size
  if length>CAP*LINE_MAX:raise Quarantine("RESPONSE_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<length:
   part=os.read(fd,min(65536,length-len(buf)))
   if not part:raise Quarantine("INTERRUPTED_RESPONSE_READ_HOLD")
   buf.extend(part)
  return bytes(buf)
 def _operate(self,claims=None,copies=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,mirrors,disputes,high,nonces,old_count,old_tip=replay(
    self._read(fd),self.respondents,self.original,self.frozen)
   hw=max(high.values())
   if expected_tip is not None and expected_tip!=tip:
    return hold("EXPECTED_RESPONSE_TIP_FORK_HOLD",n,tip,mirrors,disputes,hw)
   if claims is None:
    return hold("RETAINED_RESPONSE_DISPUTE_HOLD" if disputes else "LOCAL_RESPONSE_REPLAY_HOLD",
      n,tip,mirrors,disputes,hw)
   if expected_tip is None:
    return hold("EXPECTED_RESPONSE_TIP_REQUIRED_HOLD",n,tip,mirrors,disputes,hw)
   if n>=CAP:return hold("RESPONSE_CAPACITY_HOLD",n,tip,mirrors,disputes,hw)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    verify(r,self.respondents,self.original,self.frozen) for r in claims):
    return hold("TWO_SIGNED_RESPONSES_REQUIRED_HOLD",n,tip,mirrors,disputes,hw)
   if {r.identity for r in claims}!={w.identity for w in self.respondents}:
    return hold("TWO_RESPONDENT_IDENTITIES_REQUIRED_HOLD",n,tip,mirrors,disputes,hw)
   if (len({r.endpoint_claim for r in claims})!=2
    or len({r.nonce for r in claims})!=2
    or any(r.epoch<=high[r.identity] or r.nonce in nonces for r in claims)):
    return hold("ALIASED_OR_REPLAYED_RESPONSE_HOLD",n,tip,mirrors,disputes,hw)
   if any(r.previous_challenge_tip!=tip for r in claims):
    return hold("SIGNED_PRIOR_RESPONSE_TIP_FORK_HOLD",n,tip,mirrors,disputes,hw)
   if not isinstance(copies,(list,tuple)) or len(copies)!=2:
    return hold("TWO_EXACT_SOURCE_COPIES_REQUIRED_HOLD",n,tip,mirrors,disputes,hw)
   observed=[]
   for r,raw in zip(claims,copies):
    try:state=inspect_source(raw,self.ops,self.original,self.frozen)
    except Quarantine as e:return hold(e.code,n,tip,mirrors,disputes,hw)
    if state!=(r.source_sha256,r.source_length,r.source_count,r.source_tip,
      r.source_mirrors,r.source_disputes):
     return hold("SIGNED_RESPONSE_BYTE_OR_ANCESTRY_FORK_HOLD",n,tip,mirrors,disputes,hw)
    observed.append(state)
   same=observed[0]==observed[1]
   if same and observed[0][2]<old_count:
    return hold("SIGNED_SOURCE_ROLLBACK_HOLD",n,tip,mirrors,disputes,hw)
   if same and old_count:
    for raw in copies:
     lines=raw[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
      return hold("SIGNED_SOURCE_PREFIX_FORK_HOLD",n,tip,mirrors,disputes,hw)
   body={"index":n,"previous":tip,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":r.payload(),"signature_hex":r.signature.hex()}
      for r in sorted(claims,key=lambda r:r.identity)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return hold("RESPONSE_LINE_OVER_BUDGET_HOLD",n,tip,mirrors,disputes,hw)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_RESPONSE_WRITE_HOLD",n,tip,mirrors,disputes,hw)
   os.fsync(fd)
   return hold("RETAINED_RESPONSE_DISPUTE_HOLD" if not same else
    "SIGNED_MIRROR_RESPONSE_CUSTODY_UNPROVEN_HOLD",n+1,row["digest"],
    mirrors+int(same),disputes+int(not same),max(r.epoch for r in claims))
  except Quarantine as e:return hold(e.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def submit(self,claims,copies,*,expected_tip):
  return self._operate(claims,copies,expected_tip=expected_tip)
