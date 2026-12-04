"""AETHER-519 — bounded original-ZIP byte challenges and persistent source consumption.

No external network acquisition is performed. Caller-supplied ZIP bytes are
fixtures, not the historical AETHER-444 ZIP. Equal signed mirrors never confer
independent custody. Every verdict remains HOLD.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,io,json,os,re,sys,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"518"))
from responses import replay as replay518, Respondent, GAPS, ZERO
HEX=re.compile(r"^[a-f0-9]{64}$")
CAP=512;MAX_LINE=16384;MAX_SOURCE=CAP*MAX_LINE;MAX_ZIP=2*1024*1024
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def result(reason,n=0,tip=ZERO,mismatches=0,consumed=0):
 return {"phase":"AETHER-519","classification":reason,"records":n,"head":tip,
 "retained_mismatches":mismatches,"consumed_challenges":consumed,
 "real_external_zip_acquisitions":0,"independently_held_tip_verified":False,
 "original_444_zip_observed":False,"independent_custodians":0,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class ZipWitness:
 identity:str
 endpoint_claim:str
 nonce:str
 epoch:int
 parent:str
 source_digest:str
 source_count:int
 source_tip:str
 observed_zip_sha256:str
 observed_zip_length:int
 claimed_original_zip_sha256:str
 claimed_external_tip:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-519-ORIGINAL-ZIP-CHALLENGE-v1",
   "identity":self.identity,"endpoint_claim":self.endpoint_claim,"nonce":self.nonce,
   "epoch":self.epoch,"parent":self.parent,"source_digest":self.source_digest,
   "source_count":self.source_count,"source_tip":self.source_tip,
   "observed_zip_sha256":self.observed_zip_sha256,
   "observed_zip_length":self.observed_zip_length,
   "claimed_original_zip_sha256":self.claimed_original_zip_sha256,
   "claimed_external_tip":self.claimed_external_tip,"frozen_sha256":self.frozen_sha256}
def validate_zip(z):
 if not isinstance(z,bytes) or not 0<len(z)<=MAX_ZIP:raise Quarantine("EXACT_BOUNDED_ZIP_BYTES_REQUIRED_HOLD")
 try:
  with zipfile.ZipFile(io.BytesIO(z)) as archive:
   items=archive.infolist()
   if not items or len(items)>128 or any(i.flag_bits&1 or i.file_size>MAX_ZIP
        or i.filename.startswith("/") or ".." in i.filename.split("/")
        or "\\" in i.filename for i in items):
    raise Quarantine("UNSAFE_OR_ENCRYPTED_ZIP_HOLD")
   for item in items:
    if item.is_dir():continue
    with archive.open(item) as handle:
     data=handle.read(MAX_ZIP+1)
    if len(data)!=item.file_size or len(data)>MAX_ZIP:
     raise Quarantine("ZIP_DECOMPRESSION_BOUND_HOLD")
 except Quarantine:raise
 except (zipfile.BadZipFile,OSError,RuntimeError,ValueError,EOFError) as e:
  raise Quarantine("MALFORMED_ZIP_BYTES_HOLD") from e
 return sha256(z).hexdigest(),len(z)
def check_signature(c,respondents,frozen):
 if not isinstance(c,ZipWitness):return False
 w=next((w for w in respondents if w.identity==c.identity),None)
 if w is None:return False
 if (not isinstance(c.endpoint_claim,str) or not c.endpoint_claim
   or not isinstance(c.nonce,str) or len(c.nonce)<24
   or type(c.epoch) is not int or not 0<c.epoch<=1000000000
   or type(c.source_count) is not int or not 0<c.source_count<=CAP
   or type(c.observed_zip_length) is not int or not 0<c.observed_zip_length<=MAX_ZIP
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
      (c.parent,c.source_digest,c.source_tip,c.observed_zip_sha256,
      c.claimed_original_zip_sha256,c.claimed_external_tip))
   or c.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(w.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,respondents,source_original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:raise Quarantine("EXACT_RESPONSE_HISTORY_REQUIRED_HOLD")
 try:
  count,tip,*_=replay518(raw,respondents,source_original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_RESPONSE_HISTORY_HOLD") from e
 return sha256(raw).hexdigest(),count,tip

def scan(raw,respondents,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("INTERRUPTED_ZIP_CONSUMPTION_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("ZIP_CONSUMPTION_CAPACITY_HOLD")
 head=ZERO;mis=0;consumed=0;high={w.identity:0 for w in respondents};nonces=set()
 for idx,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_ZIP_RECEIPT_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:raise ValueError("fields")
   if type(row["index"]) is not int or row["index"]!=idx:raise Quarantine("ZIP_RECEIPT_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("ZIP_RECEIPT_PARENT_FORK_HOLD")
   if row["kind"] not in ("LOCAL_ZIP_MATCH","ZIP_MISMATCH","SOURCE_DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for signed in row["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:raise ValueError("signed")
    payload=signed["payload"]
    if not isinstance(payload,dict) or set(payload)!={"protocol","identity","endpoint_claim","nonce","epoch","parent","source_digest","source_count","source_tip","observed_zip_sha256","observed_zip_length","claimed_original_zip_sha256","claimed_external_tip","frozen_sha256"} or payload["protocol"]!="AETHER-519-ORIGINAL-ZIP-CHALLENGE-v1":raise ValueError("payload")
    c=ZipWitness(**{k:v for k,v in payload.items() if k!="protocol"},signature=bytes.fromhex(signed["signature_hex"]))
    if not check_signature(c,respondents,frozen):raise Quarantine("INVALID_HISTORICAL_ZIP_SIGNATURE_HOLD")
    if c.parent!=head:raise Quarantine("HISTORICAL_ZIP_PARENT_SUBSTITUTION_HOLD")
    if c.nonce in nonces or c.epoch<=high[c.identity]:raise Quarantine("CONSUMED_HISTORICAL_ZIP_CHALLENGE_HOLD")
    high[c.identity]=c.epoch;nonces.add(c.nonce);claims.append(c)
   if {c.identity for c in claims}!={w.identity for w in respondents}:raise Quarantine("DUPLICATE_HISTORICAL_ZIP_RESPONDENT_HOLD")
   a,b=claims
   same_source=(a.source_digest,a.source_count,a.source_tip)==(
     b.source_digest,b.source_count,b.source_tip)
   same_zip=(a.observed_zip_sha256,a.observed_zip_length)==(
     b.observed_zip_sha256,b.observed_zip_length)
   match=same_source and same_zip and all(
     c.observed_zip_sha256==c.claimed_original_zip_sha256 for c in claims)
   kind="LOCAL_ZIP_MATCH" if match else "ZIP_MISMATCH" if same_source else "SOURCE_DISPUTE"
   if row["kind"]!=kind:raise Quarantine("MISCLASSIFIED_HISTORICAL_ZIP_CHALLENGE_HOLD")
   if kind!="LOCAL_ZIP_MATCH":mis+=1
   consumed+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("ZIP_RECEIPT_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_ZIP_CONSUMPTION_JOURNAL_HOLD")
 return len(rows),head,mis,consumed,high,nonces

class ZipConsumption:
 def __init__(self,path,respondents,*,source_original_sha256,frozen_sha256,claimed_original_zip_sha256):
  if (not isinstance(respondents,(tuple,list)) or len(respondents)!=2
   or not all(isinstance(w,Respondent) and w.enrollment_sha256==w.pin() for w in respondents)
   or len({w.identity for w in respondents})!=2
   or len({w.public_key for w in respondents})!=2
   or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
     (source_original_sha256,frozen_sha256,claimed_original_zip_sha256))):
   raise ValueError("invalid immutable ZIP enrollment")
  self.path=Path(path);self.respondents=tuple(respondents)
  self.source_original=source_original_sha256;self.frozen=frozen_sha256
  self.claimed_zip=claimed_original_zip_sha256
 def _read(self,fd):
  count=os.fstat(fd).st_size
  if count>CAP*MAX_LINE:raise Quarantine("ZIP_CONSUMPTION_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);out=bytearray()
  while len(out)<count:
   x=os.read(fd,min(65536,count-len(out)))
   if not x:raise Quarantine("INTERRUPTED_ZIP_READ_HOLD")
   out.extend(x)
  return bytes(out)
 def _run(self,claims=None,source=None,zip_copies=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,mismatches,consumed,high,nonces=scan(self._read(fd),self.respondents,self.frozen)
   if expected_tip is not None and tip!=expected_tip:return result("STALE_ZIP_HIGHWATER_TIP_HOLD",n,tip,mismatches,consumed)
   if claims is None:return result("PERSISTENT_ZIP_MISMATCH_HOLD" if mismatches else "LOCAL_ZIP_CONSUMPTION_REPLAY_HOLD",n,tip,mismatches,consumed)
   if expected_tip is None:return result("EXPECTED_ZIP_TIP_REQUIRED_HOLD",n,tip,mismatches,consumed)
   if n>=CAP:return result("ZIP_CONSUMPTION_CAPACITY_HOLD",n,tip,mismatches,consumed)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
     check_signature(c,self.respondents,self.frozen) for c in claims):
    return result("TWO_SIGNED_ZIP_RESPONSES_REQUIRED_HOLD",n,tip,mismatches,consumed)
   if {c.identity for c in claims}!={w.identity for w in self.respondents}:
    return result("DUPLICATE_ZIP_RESPONDENT_HOLD",n,tip,mismatches,consumed)
   if (claims[0].nonce==claims[1].nonce or len({c.endpoint_claim for c in claims})!=2
     or any(c.epoch<=high[c.identity] or c.nonce in nonces for c in claims)):
    return result("REPLAYED_OR_ALIASED_ZIP_CHALLENGE_HOLD",n,tip,mismatches,consumed)
   if any(c.parent!=tip for c in claims):
    return result("SIGNED_ZIP_PARENT_FORK_HOLD",n,tip,mismatches,consumed)
   if any(c.claimed_original_zip_sha256!=self.claimed_zip for c in claims):
    return result("UNENROLLED_ZIP_IDENTITY_HOLD",n,tip,mismatches,consumed)
   try:source_tuple=source_state(source,self.respondents,self.source_original,self.frozen)
   except Quarantine as e:return result(e.code,n,tip,mismatches,consumed)
   if not isinstance(zip_copies,(tuple,list)) or len(zip_copies)!=2:
    return result("TWO_EXACT_ZIP_COPIES_REQUIRED_HOLD",n,tip,mismatches,consumed)
   exact=[]
   for c,z in zip(claims,zip_copies):
    try:z_hash,z_length=validate_zip(z)
    except Quarantine as e:return result(e.code,n,tip,mismatches,consumed)
    if (c.source_digest,c.source_count,c.source_tip)!=source_tuple or (
      c.observed_zip_sha256,c.observed_zip_length)!=(z_hash,z_length):
     return result("SIGNED_ZIP_SOURCE_BYTE_FORK_HOLD",n,tip,mismatches,consumed)
    exact.append((z_hash,z_length))
   matches=exact[0]==exact[1] and all(v[0]==self.claimed_zip for v in exact)
   kind="LOCAL_ZIP_MATCH" if matches else "ZIP_MISMATCH"
   body={"index":n,"previous":tip,"kind":kind,"claims":[
     {"payload":c.payload(),"signature_hex":c.signature.hex()}
       for c in sorted(claims,key=lambda v:v.identity)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return result("ZIP_RECEIPT_LINE_OVER_BUDGET_HOLD",n,tip,mismatches,consumed)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return result("INTERRUPTED_ZIP_RECEIPT_WRITE_HOLD",n,tip,mismatches,consumed)
   os.fsync(fd)
   return result("LOCAL_MATCHED_ZIP_FIXTURE_CUSTODY_UNVERIFIED_HOLD" if matches else
    "PERSISTENT_ZIP_MISMATCH_HOLD",n+1,row["digest"],mismatches+int(not matches),consumed+1)
  except Quarantine as e:return result(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return result("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._run(expected_tip=expected_tip)
 def consume(self,claims,source,zip_copies,*,expected_tip):
  return self._run(claims,source,zip_copies,expected_tip=expected_tip)
