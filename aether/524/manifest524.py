"""AETHER-524 — operator-scoped high-water manifest and original archive challenge.

All supplied source histories and original-ZIP candidates are offline fixtures.
A valid Ed25519 signature and distinct operator keys do not establish
independently administered custody. Every classification remains HOLD.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl, io, json, os, re, sys, zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"523"))
from collection523 import replay as replay523, Collector, GAPS, ZERO
CAP=512
MAX_LINE=16384
MAX_SOURCE=CAP*MAX_LINE
MAX_ZIP=2*1024*1024
HEX=re.compile(r"^[a-f0-9]{64}$")
def canonical(x):
 return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def verdict(code,n=0,tip=ZERO,consumed=0,disputes=0,mirrors=0):
 return {"phase":"AETHER-524","classification":code,"records":n,"head":tip,
 "consumed_challenges":consumed,"retained_disputes":disputes,
 "retained_mirrors":mirrors,"external_manifest_readbacks":0,
 "independent_operator_control_verified":False,
 "historically_original_archive_verified":False,
 "externally_retained_highwater_verified":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,reason):super().__init__(reason);self.reason=reason

@dataclass(frozen=True)
class Operator:
 identity:str
 domain:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-524-OPERATOR-v1","identity":self.identity,
    "domain":self.domain,"public_key":self.public_key.hex()})

@dataclass(frozen=True)
class Manifest:
 operator:str
 endpoint_claim:str
 epoch:int
 nonce:str
 parent:str
 collector_enrollment_sha256:str
 acquired_source_sha256:str
 acquired_source_length:int
 acquired_source_count:int
 acquired_source_tip:str
 acquired_source_disputes:int
 candidate_zip_sha256:str
 candidate_zip_length:int
 claimed_historical_zip_sha256:str
 claimed_remote_highwater:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-524-MANIFEST-v1","operator":self.operator,
    "endpoint_claim":self.endpoint_claim,"epoch":self.epoch,
    "nonce":self.nonce,"parent":self.parent,
    "collector_enrollment_sha256":self.collector_enrollment_sha256,
    "acquired_source_sha256":self.acquired_source_sha256,
    "acquired_source_length":self.acquired_source_length,
    "acquired_source_count":self.acquired_source_count,
    "acquired_source_tip":self.acquired_source_tip,
    "acquired_source_disputes":self.acquired_source_disputes,
    "candidate_zip_sha256":self.candidate_zip_sha256,
    "candidate_zip_length":self.candidate_zip_length,
    "claimed_historical_zip_sha256":self.claimed_historical_zip_sha256,
    "claimed_remote_highwater":self.claimed_remote_highwater,
    "frozen_sha256":self.frozen_sha256}
FIELDS=set(Manifest.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")

def enrolled(operators,collectors):
 return (isinstance(operators,(list,tuple)) and len(operators)==2
 and isinstance(collectors,(list,tuple)) and len(collectors)==2
 and all(isinstance(c,Collector) and c.enrollment_sha256==c.enrollment() for c in collectors)
 and all(isinstance(o,Operator) and isinstance(o.public_key,bytes) and
    len(o.public_key)==32 and o.enrollment_sha256==o.enrollment() and
    isinstance(o.identity,str) and o.identity and
    isinstance(o.domain,str) and o.domain for o in operators)
 and len({o.identity for o in operators})==2
 and len({o.domain for o in operators})==2
 and len({o.public_key for o in operators})==2
 and {o.identity for o in operators}.isdisjoint({c.identity for c in collectors})
 and all(o.public_key not in {c.public_key for c in collectors} for o in operators))
def verify(m,operators,collector_pin,original,frozen):
 if not isinstance(m,Manifest):return False
 operator=next((o for o in operators if o.identity==m.operator),None)
 if operator is None:return False
 if (not isinstance(m.endpoint_claim,str) or not m.endpoint_claim
  or not isinstance(m.nonce,str) or len(m.nonce)<24
  or type(m.epoch) is not int or not 0<m.epoch<=1000000000
  or type(m.acquired_source_length) is not int or not 0<m.acquired_source_length<=MAX_SOURCE
  or type(m.acquired_source_count) is not int or not 0<m.acquired_source_count<=CAP
  or type(m.acquired_source_disputes) is not int or m.acquired_source_disputes<0
  or type(m.candidate_zip_length) is not int or not 0<m.candidate_zip_length<=MAX_ZIP
  or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (
   m.parent,m.acquired_source_sha256,m.acquired_source_tip,
   m.candidate_zip_sha256,m.claimed_remote_highwater))
  or m.collector_enrollment_sha256!=collector_pin
  or m.claimed_historical_zip_sha256!=original or m.frozen_sha256!=frozen):
  return False
 try:
  Ed25519PublicKey.from_public_bytes(operator.public_key).verify(m.signature,canonical(m.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def zip_state(b):
 if not isinstance(b,bytes) or not 0<len(b)<=MAX_ZIP:
  raise Quarantine("EXACT_BOUNDED_ARCHIVE_REQUIRED_HOLD")
 try:
  with zipfile.ZipFile(io.BytesIO(b)) as archive:
   items=archive.infolist()
   if not items or len(items)>128:raise Quarantine("UNSAFE_ARCHIVE_SHAPE_HOLD")
   total=0
   for item in items:
    name=item.filename
    if (not name or name.startswith("/") or
      "\\" in name or ".." in name.split("/") or item.flag_bits&1
      or item.file_size>MAX_ZIP):
     raise Quarantine("UNSAFE_ARCHIVE_SHAPE_HOLD")
    total+=item.file_size
    if total>MAX_ZIP:raise Quarantine("UNSAFE_ARCHIVE_SIZE_HOLD")
    if not item.is_dir():
     with archive.open(item) as handle:
      contents=handle.read(MAX_ZIP+1)
     if len(contents)!=item.file_size:raise Quarantine("UNSAFE_ARCHIVE_SIZE_HOLD")
 except Quarantine:raise
 except (zipfile.BadZipFile,RuntimeError,ValueError,EOFError,OSError) as e:
  raise Quarantine("INVALID_CANDIDATE_ZIP_HOLD") from e
 return sha256(b).hexdigest(),len(b)
def source_state(raw,collectors,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:
  raise Quarantine("EXACT_523_SOURCE_REQUIRED_HOLD")
 try:
  count,tip,used,disputes,*_=replay523(raw,collectors,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_523_HISTORY_HOLD") from e
 return sha256(raw).hexdigest(),len(raw),count,tip,disputes
def scan(raw,operators,collector_pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_MANIFEST_JOURNAL_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("MANIFEST_CAPACITY_HOLD")
 head=ZERO;used=0;disputes=0;mirrors=0
 epochs={o.identity:0 for o in operators};nonces=set()
 source_count=0;source_head=ZERO
 for index,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_MANIFEST_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("record")
   if type(row["index"]) is not int or row["index"]!=index:
    raise Quarantine("MANIFEST_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("MANIFEST_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for signed in row["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:
     raise ValueError("signed")
    payload=signed["payload"]
    if (not isinstance(payload,dict) or set(payload)!=FIELDS
      or payload["protocol"]!="AETHER-524-MANIFEST-v1"):raise ValueError("payload")
    m=Manifest(**{k:v for k,v in payload.items() if k!="protocol"},
     signature=bytes.fromhex(signed["signature_hex"]))
    if not verify(m,operators,collector_pin,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_MANIFEST_SIGNATURE_HOLD")
    if m.parent!=head:raise Quarantine("HISTORICAL_MANIFEST_PARENT_FORK_HOLD")
    if m.epoch<=epochs[m.operator] or m.nonce in nonces:
     raise Quarantine("CONSUMED_HISTORICAL_MANIFEST_CHALLENGE_HOLD")
    epochs[m.operator]=m.epoch;nonces.add(m.nonce);claims.append(m)
   if {m.operator for m in claims}!={o.identity for o in operators}:
    raise Quarantine("HISTORICAL_OPERATOR_ALIAS_HOLD")
   a,b=claims
   equal=tuple(a.payload()[k] for k in ("acquired_source_sha256","acquired_source_length",
     "acquired_source_count","acquired_source_tip","acquired_source_disputes",
     "candidate_zip_sha256","candidate_zip_length","claimed_remote_highwater"))==tuple(
       b.payload()[k] for k in ("acquired_source_sha256","acquired_source_length",
     "acquired_source_count","acquired_source_tip","acquired_source_disputes",
     "candidate_zip_sha256","candidate_zip_length","claimed_remote_highwater"))
   if (row["kind"]=="MIRROR")!=equal:
    raise Quarantine("MISCLASSIFIED_HISTORICAL_MANIFEST_HOLD")
   if equal:
    if a.acquired_source_count<source_count or (
      source_count and a.acquired_source_count==source_count and a.acquired_source_tip!=source_head):
     raise Quarantine("HISTORICAL_MANIFEST_SOURCE_ROLLBACK_HOLD")
    source_count=a.acquired_source_count;source_head=a.acquired_source_tip;mirrors+=1
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("MANIFEST_DIGEST_FORK_HOLD")
   head=row["digest"];used+=1
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_MANIFEST_JOURNAL_HOLD")
 return len(rows),head,used,disputes,mirrors,epochs,nonces,source_count,source_head

class ManifestLedger:
 def __init__(self,path,operators,collectors,*,original_zip_sha256,frozen_sha256):
  if (not enrolled(operators,collectors) or not all(
    isinstance(x,str) and HEX.fullmatch(x) for x in
    (original_zip_sha256,frozen_sha256))):
   raise ValueError("invalid immutable operator enrollment")
  self.path=Path(path);self.ops=tuple(operators);self.collectors=tuple(collectors)
  self.original=original_zip_sha256;self.frozen=frozen_sha256
  self.collector_pin=digest(sorted([c.enrollment_sha256 for c in self.collectors]))
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*MAX_LINE:raise Quarantine("MANIFEST_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<n:
   block=os.read(fd,min(65536,n-len(data)))
   if not block:raise Quarantine("INTERRUPTED_MANIFEST_READ_HOLD")
   data.extend(block)
  return bytes(data)
 def _run(self,claims=None,sources=None,zips=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,used,disputes,mirrors,epochs,nonces,old_count,old_head=scan(
    self._read(fd),self.ops,self.collector_pin,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return verdict("EXPECTED_MANIFEST_HEAD_FORK_HOLD",n,head,used,disputes,mirrors)
   if claims is None:return verdict("RETAINED_MANIFEST_DISPUTE_HOLD" if disputes
     else "LOCAL_MANIFEST_REPLAY_HOLD",n,head,used,disputes,mirrors)
   if expected_head is None:
    return verdict("EXPECTED_MANIFEST_HEAD_REQUIRED_HOLD",n,head,used,disputes,mirrors)
   if n>=CAP:return verdict("MANIFEST_CAPACITY_HOLD",n,head,used,disputes,mirrors)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
      verify(m,self.ops,self.collector_pin,self.original,self.frozen) for m in claims):
    return verdict("TWO_SIGNED_OPERATOR_MANIFESTS_REQUIRED_HOLD",n,head,used,disputes,mirrors)
   if {m.operator for m in claims}!={o.identity for o in self.ops}:
    return verdict("TWO_OPERATOR_IDENTITIES_REQUIRED_HOLD",n,head,used,disputes,mirrors)
   if (len({m.endpoint_claim for m in claims})!=2
     or len({m.nonce for m in claims})!=2
     or any(m.epoch<=epochs[m.operator] or m.nonce in nonces for m in claims)):
    return verdict("ALIASED_OR_CONSUMED_MANIFEST_CHALLENGE_HOLD",n,head,used,disputes,mirrors)
   if any(m.parent!=head for m in claims):
    return verdict("SIGNED_MANIFEST_PARENT_FORK_HOLD",n,head,used,disputes,mirrors)
   if not isinstance(sources,(list,tuple)) or len(sources)!=2 or not isinstance(zips,(list,tuple)) or len(zips)!=2:
    return verdict("TWO_SOURCES_AND_CANDIDATE_ARCHIVES_REQUIRED_HOLD",n,head,used,disputes,mirrors)
   observed=[]
   for m,raw,z in zip(claims,sources,zips):
    try:s=source_state(raw,self.collectors,self.original,self.frozen)
    except Quarantine as q:return verdict(q.reason,n,head,used,disputes,mirrors)
    try:archive=zip_state(z)
    except Quarantine as q:return verdict(q.reason,n,head,used,disputes,mirrors)
    if s!=(m.acquired_source_sha256,m.acquired_source_length,m.acquired_source_count,
       m.acquired_source_tip,m.acquired_source_disputes) or archive!=(
       m.candidate_zip_sha256,m.candidate_zip_length):
     return verdict("SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD",n,head,used,disputes,mirrors)
    observed.append(s+archive+(m.claimed_remote_highwater,))
   same=observed[0]==observed[1]
   if same and observed[0][2]<old_count:
    return verdict("HISTORICAL_SOURCE_POPULATION_ROLLBACK_HOLD",n,head,used,disputes,mirrors)
   if same and old_count:
    for raw in sources:
     lines=raw[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_head:
      return verdict("HISTORICAL_SOURCE_PREFIX_FORK_HOLD",n,head,used,disputes,mirrors)
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":m.payload(),"signature_hex":m.signature.hex()}
       for m in sorted(claims,key=lambda m:m.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return verdict("MANIFEST_LINE_OVER_BUDGET_HOLD",n,head,used,disputes,mirrors)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_MANIFEST_WRITE_HOLD",n,head,used,disputes,mirrors)
   os.fsync(fd)
   return verdict("RETAINED_MANIFEST_DISPUTE_HOLD" if not same else
    "LOCAL_OPERATOR_MIRROR_CUSTODY_UNPROVEN_HOLD",
    n+1,row["digest"],used+1,disputes+int(not same),mirrors+int(same))
  except Quarantine as q:return verdict(q.reason)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return verdict("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def consume(self,claims,sources,zips,*,expected_head):
  return self._run(claims,sources,zips,expected_head=expected_head)
