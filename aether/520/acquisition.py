"""AETHER-520: original ZIP acquisition envelopes and one-use witness consumption.

This is an OFFLINE qualification boundary, not an HTTP client. Neither caller
supplied bytes, named remote endpoints nor signed hashes prove independent
historical custody. All verdicts are HOLD; no external source is invented.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"519"))
from zip_consumption import scan as scan519, validate_zip, Respondent, GAPS, ZERO
HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512;MAX_LINE=16384;MAX_SOURCE=CAP*MAX_LINE
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,n=0,tip=ZERO,consumed=0,conflicts=0):
 return {"phase":"AETHER-520","classification":code,"records":n,"head":tip,
  "consumed_challenges":consumed,"retained_conflicts":conflicts,
  "observed_external_zip_acquisitions":0,"externally_authenticated_anchor":False,
  "independent_source_control_verified":False,"historical_444_zip_observed":False,
  "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
  "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Attestation:
 identity:str
 endpoint_claim:str
 epoch:int
 challenge_nonce:str
 parent_sha256:str
 source_sha256:str
 source_records:int
 source_tip:str
 zip_sha256:str
 zip_length:int
 externally_claimed_anchor:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-520-ZIP-ACQUISITION-v1","identity":self.identity,
    "endpoint_claim":self.endpoint_claim,"epoch":self.epoch,
    "challenge_nonce":self.challenge_nonce,"parent_sha256":self.parent_sha256,
    "source_sha256":self.source_sha256,"source_records":self.source_records,
    "source_tip":self.source_tip,"zip_sha256":self.zip_sha256,
    "zip_length":self.zip_length,"externally_claimed_anchor":self.externally_claimed_anchor,
    "frozen_sha256":self.frozen_sha256}
FIELDS={"protocol","identity","endpoint_claim","epoch","challenge_nonce","parent_sha256","source_sha256",
 "source_records","source_tip","zip_sha256","zip_length","externally_claimed_anchor","frozen_sha256"}
def valid_claim(c,respondents,frozen):
 if not isinstance(c,Attestation):return False
 w=next((w for w in respondents if w.identity==c.identity),None)
 if w is None:return False
 if (not isinstance(c.endpoint_claim,str) or not c.endpoint_claim
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or not isinstance(c.challenge_nonce,str) or len(c.challenge_nonce)<24
  or type(c.source_records) is not int or not 0<c.source_records<=CAP
  or type(c.zip_length) is not int or not 0<c.zip_length<=2*1024*1024
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (
    c.parent_sha256,c.source_sha256,c.source_tip,c.zip_sha256,c.externally_claimed_anchor))
  or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(w.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def scan(raw,respondents,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_ACQUISITION_JOURNAL_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("ACQUISITION_CAPACITY_HOLD")
 head=ZERO;consumed=0;conflicts=0
 epochs={w.identity:0 for w in respondents};nonces=set()
 for i,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_ACQUISITION_LINE_HOLD")
  try:
   r=json.loads(line)
   if canonical(r)!=line or set(r)!={"index","previous","kind","claims","digest"}:raise ValueError("record")
   if type(r["index"]) is not int or r["index"]!=i:raise Quarantine("ACQUISITION_INDEX_FORK_HOLD")
   if r["previous"]!=head:raise Quarantine("ACQUISITION_PARENT_FORK_HOLD")
   if r["kind"] not in ("LOCAL_MIRROR","CONFLICT"):raise ValueError("kind")
   if not isinstance(r["claims"],list) or len(r["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in r["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("item")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-520-ZIP-ACQUISITION-v1":raise ValueError("payload")
    c=Attestation(**{k:v for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not valid_claim(c,respondents,frozen):raise Quarantine("INVALID_HISTORICAL_ACQUISITION_SIGNATURE_HOLD")
    if c.parent_sha256!=head:raise Quarantine("HISTORICAL_ACQUISITION_PARENT_SUBSTITUTION_HOLD")
    if c.epoch<=epochs[c.identity] or c.challenge_nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_ACQUISITION_CHALLENGE_HOLD")
    epochs[c.identity]=c.epoch;nonces.add(c.challenge_nonce);claims.append(c)
   if {c.identity for c in claims}!={w.identity for w in respondents}:
    raise Quarantine("HISTORICAL_RESPONDENT_ALIAS_HOLD")
   a,b=claims
   same=(a.source_sha256,a.source_records,a.source_tip,a.zip_sha256,a.zip_length,
     a.externally_claimed_anchor)==(b.source_sha256,b.source_records,b.source_tip,
     b.zip_sha256,b.zip_length,b.externally_claimed_anchor)
   if (r["kind"]=="LOCAL_MIRROR")!=same:
    raise Quarantine("MISCLASSIFIED_HISTORICAL_ACQUISITION_HOLD")
   if not same:conflicts+=1
   body={k:r[k] for k in ("index","previous","kind","claims")}
   if digest(body)!=r["digest"]:raise Quarantine("ACQUISITION_DIGEST_FORK_HOLD")
   head=r["digest"];consumed+=1
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_ACQUISITION_JOURNAL_HOLD")
 return len(rows),head,consumed,conflicts,epochs,nonces

class AcquisitionLedger:
 def __init__(self,path,respondents,*,source_original_sha256,frozen_sha256):
  if (not isinstance(respondents,(list,tuple)) or len(respondents)!=2
    or not all(isinstance(w,Respondent) and w.enrollment_sha256==w.pin() for w in respondents)
    or len({w.identity for w in respondents})!=2
    or len({w.public_key for w in respondents})!=2
    or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (source_original_sha256,frozen_sha256))):
   raise ValueError("invalid pinned respondent enrollment")
  self.path=Path(path);self.respondents=tuple(respondents)
  self.original=source_original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*MAX_LINE:raise Quarantine("ACQUISITION_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<n:
   part=os.read(fd,min(65536,n-len(data)))
   if not part:raise Quarantine("INTERRUPTED_ACQUISITION_READ_HOLD")
   data.extend(part)
  return bytes(data)
 def _operate(self,claims=None,source=None,zips=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,consumed,conflicts,epochs,nonces=scan(self._read(fd),self.respondents,self.frozen)
   if expected_tip is not None and tip!=expected_tip:return hold("EXPECTED_ACQUISITION_TIP_FORK_HOLD",n,tip,consumed,conflicts)
   if claims is None:return hold("RETAINED_ACQUISITION_CONFLICT_HOLD" if conflicts else "LOCAL_ACQUISITION_REPLAY_HOLD",n,tip,consumed,conflicts)
   if expected_tip is None:return hold("EXPECTED_ACQUISITION_TIP_REQUIRED_HOLD",n,tip,consumed,conflicts)
   if n>=CAP:return hold("ACQUISITION_CAPACITY_HOLD",n,tip,consumed,conflicts)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
      valid_claim(c,self.respondents,self.frozen) for c in claims):
    return hold("TWO_SIGNED_ACQUISITION_CLAIMS_REQUIRED_HOLD",n,tip,consumed,conflicts)
   if {c.identity for c in claims}!={w.identity for w in self.respondents}:
    return hold("TWO_DISTINCT_ACQUISITION_IDENTITIES_REQUIRED_HOLD",n,tip,consumed,conflicts)
   if (len({c.endpoint_claim for c in claims})!=2 or len({c.challenge_nonce for c in claims})!=2
     or any(c.epoch<=epochs[c.identity] or c.challenge_nonce in nonces for c in claims)):
    return hold("REPLAYED_OR_ALIASED_ACQUISITION_HOLD",n,tip,consumed,conflicts)
   if any(c.parent_sha256!=tip for c in claims):
    return hold("SIGNED_ACQUISITION_PARENT_FORK_HOLD",n,tip,consumed,conflicts)
   if not isinstance(source,bytes) or not 0<len(source)<=MAX_SOURCE:
    return hold("EXACT_519_SOURCE_REQUIRED_HOLD",n,tip,consumed,conflicts)
   try:count,source_tip,*_=scan519(source,self.respondents,self.frozen)
   except Exception:return hold("INVALID_519_SIGNED_SOURCE_HISTORY_HOLD",n,tip,consumed,conflicts)
   if not isinstance(zips,(list,tuple)) or len(zips)!=2:
    return hold("TWO_ACQUISITION_ZIP_COPIES_REQUIRED_HOLD",n,tip,consumed,conflicts)
   observations=[]
   for c,z in zip(claims,zips):
    try:zsha,zlen=validate_zip(z)
    except Exception:return hold("INVALID_BOUNDED_ZIP_BYTES_HOLD",n,tip,consumed,conflicts)
    if (c.source_sha256,c.source_records,c.source_tip)!=(sha256(source).hexdigest(),count,source_tip) or (
      c.zip_sha256,c.zip_length)!=(zsha,zlen):
     return hold("SIGNED_ACQUISITION_BYTES_FORK_HOLD",n,tip,consumed,conflicts)
    observations.append((zsha,zlen,c.externally_claimed_anchor))
   same=observations[0]==observations[1]
   body={"index":n,"previous":tip,"kind":"LOCAL_MIRROR" if same else "CONFLICT",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda c:c.identity)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("ACQUISITION_LINE_OVER_BUDGET_HOLD",n,tip,consumed,conflicts)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_ACQUISITION_WRITE_HOLD",n,tip,consumed,conflicts)
   os.fsync(fd)
   return hold("LOCAL_MIRROR_ZIP_ACQUISITION_UNVERIFIED_HOLD" if same else
     "RETAINED_ACQUISITION_CONFLICT_HOLD",n+1,row["digest"],consumed+1,conflicts+int(not same))
  except Quarantine as e:return hold(e.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def record(self,claims,source,zips,*,expected_tip):
  return self._operate(claims,source,zips,expected_tip=expected_tip)
