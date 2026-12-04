"""AETHER-528 — certificate path qualification and claimed source acquisition.

The certificate validation below is real cryptographic path checking against an
EXPLICIT CALLER-SUPPLIED trust root, not independent PKI custody. Source bytes,
trust roots and observed networking are offline fixtures. This library does not
initiate a remote connection and every authority verdict remains HOLD.
"""
from dataclasses import dataclass
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from urllib.parse import urlsplit
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.x509.verification import PolicyBuilder,Store,VerificationError
from cryptography.x509 import DNSName
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"527"))
from tls527 import replay as replay527,Operator,GAPS,ZERO
CAP=512;MAX_LINE=16384;MAX_HISTORY=CAP*MAX_LINE;MAX_PAYLOAD=2*1024*1024;MAX_CERT=32768
HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def hold(code,count=0,tip=ZERO,used=0,disputes=0):
 return {"phase":"AETHER-528","classification":code,"records":count,"tip":tip,
 "consumed_challenges":used,"retained_disputes":disputes,
 "live_network_acquisitions":0,"independently_trusted_cert_path":False,
 "offhost_retention_verified":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class CertificateEvidence:
 hostname:str
 leaf_pem:bytes
 root_pem:bytes
 acquired_at_utc:str
 def verify(self):
  # A caller-created root proves only a chain under that caller's own trust.
  if (not isinstance(self.hostname,str) or not self.hostname or
     not isinstance(self.leaf_pem,bytes) or not 0<len(self.leaf_pem)<=MAX_CERT or
     not isinstance(self.root_pem,bytes) or not 0<len(self.root_pem)<=MAX_CERT):
   raise Quarantine("INVALID_CERTIFICATE_INPUT_HOLD")
  try:
   instant=datetime.fromisoformat(self.acquired_at_utc)
   if instant.tzinfo is None:raise ValueError("timezone missing")
   instant=instant.astimezone(timezone.utc)
   root=x509.load_pem_x509_certificate(self.root_pem)
   leaf=x509.load_pem_x509_certificate(self.leaf_pem)
   verifier=PolicyBuilder().store(Store([root])).time(instant).build_server_verifier(DNSName(self.hostname))
   verifier.verify(leaf,[])
  except (ValueError,TypeError,VerificationError,OverflowError) as e:
   raise Quarantine("CERTIFICATE_PATH_OR_HOSTNAME_HOLD") from e
  return sha256(self.leaf_pem).hexdigest(),sha256(self.root_pem).hexdigest()
@dataclass(frozen=True)
class Acquisition:
 operator:str
 endpoint_claim:str
 nonce:str
 epoch:int
 prior_tip:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 payload_sha256:str
 payload_length:int
 leaf_sha256:str
 root_sha256:str
 claimed_external_highwater:str
 original_zip_claim:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-528-PKI-ACQUISITION-v1",**{
   k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(Acquisition.__dataclass_fields__)-{"signature"}
FIELDS.add("protocol")
def valid(a,ops,original,frozen):
 if not isinstance(a,Acquisition):return False
 op=next((o for o in ops if o.identity==a.operator),None)
 if op is None:return False
 try:
  u=urlsplit(a.endpoint_claim)
  if u.scheme!="https" or not u.hostname or u.username or u.password or u.fragment:
   return False
 except (ValueError,TypeError,AttributeError):return False
 if (not isinstance(a.nonce,str) or len(a.nonce)<24 or
  type(a.epoch) is not int or not 0<a.epoch<=1000000000 or
  type(a.source_count) is not int or not 0<a.source_count<=CAP or
  type(a.source_disputes) is not int or a.source_disputes<0 or
  type(a.payload_length) is not int or not 0<a.payload_length<=MAX_PAYLOAD or
  not all(isinstance(h,str) and HEX.fullmatch(h) for h in (
   a.prior_tip,a.source_sha256,a.source_tip,a.payload_sha256,
   a.leaf_sha256,a.root_sha256,a.claimed_external_highwater)) or
  a.original_zip_claim!=original or a.frozen_sha256!=frozen):return False
 try:
  Ed25519PublicKey.from_public_bytes(op.public_key).verify(a.signature,canonical(a.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def history(raw,ops,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_HISTORY:
  raise Quarantine("EXACT_527_HISTORY_REQUIRED_HOLD")
 try:
  n,tip,used,disputes,*_=replay527(raw,ops,original,frozen)
 except Exception as e:raise Quarantine("INVALID_527_SIGNED_HISTORY_HOLD") from e
 return sha256(raw).hexdigest(),n,tip,disputes
def inspect_journal(raw,ops,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_528_JOURNAL_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("528_CAPACITY_HOLD")
 head=ZERO;used=0;disputes=0;epochs={o.identity:0 for o in ops};nonces=set()
 for i,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_528_ROW_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:
    raise Quarantine("528_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("528_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for signed in row["claims"]:
    if not isinstance(signed,dict) or set(signed)!={"payload","signature_hex"}:
     raise ValueError("signed")
    p=signed["payload"]
    if not isinstance(p,dict) or set(p)!=FIELDS or p["protocol"]!="AETHER-528-PKI-ACQUISITION-v1":
     raise ValueError("protocol")
    a=Acquisition(**{k:v for k,v in p.items() if k!="protocol"},
      signature=bytes.fromhex(signed["signature_hex"]))
    if not valid(a,ops,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_528_SIGNATURE_HOLD")
    if a.prior_tip!=head:raise Quarantine("HISTORICAL_528_PARENT_FORK_HOLD")
    if a.nonce in nonces or a.epoch<=epochs[a.operator]:
     raise Quarantine("CONSUMED_HISTORICAL_528_NONCE_HOLD")
    epochs[a.operator]=a.epoch;nonces.add(a.nonce);claims.append(a)
   if {a.operator for a in claims}!={o.identity for o in ops}:
    raise Quarantine("HISTORICAL_528_OPERATOR_ALIAS_HOLD")
   fields=("source_sha256","source_count","source_tip","source_disputes",
     "payload_sha256","payload_length","leaf_sha256","root_sha256",
     "claimed_external_highwater")
   equal=tuple(getattr(claims[0],k) for k in fields)==tuple(
     getattr(claims[1],k) for k in fields)
   if (row["kind"]=="MIRROR")!=equal:
    raise Quarantine("MISCLASSIFIED_528_DISPUTE_HOLD")
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("528_DIGEST_FORK_HOLD")
   head=row["digest"];used+=1;disputes+=int(not equal)
  except Quarantine:raise
  except (KeyError,ValueError,TypeError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_528_JOURNAL_HOLD")
 return len(rows),head,used,disputes,epochs,nonces
class AcquisitionLedger:
 def __init__(self,path,ops,*,original_zip_claim,frozen_sha256):
  if (not isinstance(ops,(list,tuple)) or len(ops)!=2 or
   not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in ops) or
   len({o.identity for o in ops})!=2 or len({o.public_key for o in ops})!=2 or
   not all(isinstance(h,str) and HEX.fullmatch(h) for h in
    (original_zip_claim,frozen_sha256))):
   raise ValueError("invalid frozen 528 enrollment")
  self.path=Path(path);self.ops=tuple(ops);self.original=original_zip_claim;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*MAX_LINE:raise Quarantine("528_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);out=bytearray()
  while len(out)<n:
   part=os.read(fd,min(65536,n-len(out)))
   if not part:raise Quarantine("INTERRUPTED_528_READ_HOLD")
   out.extend(part)
  return bytes(out)
 def _operate(self,claims=None,sources=None,bodies=None,evidence=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,used,disputes,epochs,nonces=inspect_journal(
    self._read(fd),self.ops,self.original,self.frozen)
   if expected_tip is not None and expected_tip!=tip:
    return hold("STALE_528_EXPECTED_TIP_HOLD",n,tip,used,disputes)
   if claims is None:return hold("RETAINED_528_DISPUTE_HOLD" if disputes
    else "LOCAL_528_REPLAY_HOLD",n,tip,used,disputes)
   if expected_tip is None:return hold("EXPECTED_528_TIP_REQUIRED_HOLD",n,tip,used,disputes)
   if n>=CAP:return hold("528_CAPACITY_HOLD",n,tip,used,disputes)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
    valid(a,self.ops,self.original,self.frozen) for a in claims):
    return hold("TWO_SIGNED_528_CLAIMS_REQUIRED_HOLD",n,tip,used,disputes)
   if {a.operator for a in claims}!={o.identity for o in self.ops}:
    return hold("TWO_528_OPERATORS_REQUIRED_HOLD",n,tip,used,disputes)
   if (len({a.endpoint_claim for a in claims})!=2
    or len({a.nonce for a in claims})!=2
    or any(a.epoch<=epochs[a.operator] or a.nonce in nonces for a in claims)):
    return hold("REPLAYED_OR_ALIASED_528_CHALLENGE_HOLD",n,tip,used,disputes)
   if any(a.prior_tip!=tip for a in claims):
    return hold("SIGNED_528_PARENT_FORK_HOLD",n,tip,used,disputes)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in (sources,bodies,evidence)):
    return hold("TWO_528_EVIDENCE_COPIES_REQUIRED_HOLD",n,tip,used,disputes)
   observations=[]
   for a,source,body,cert in zip(claims,sources,bodies,evidence):
    try:
     s=history(source,self.ops,self.original,self.frozen)
     if not isinstance(body,bytes) or not 0<len(body)<=MAX_PAYLOAD:
      raise Quarantine("EXACT_528_PAYLOAD_REQUIRED_HOLD")
     if not isinstance(cert,CertificateEvidence):
      raise Quarantine("CERTIFICATE_EVIDENCE_REQUIRED_HOLD")
     host=urlsplit(a.endpoint_claim).hostname
     if cert.hostname!=host:raise Quarantine("SIGNED_528_CERT_ENDPOINT_MISMATCH_HOLD")
     leaf_sha,root_sha=cert.verify()
    except Quarantine as e:return hold(e.code,n,tip,used,disputes)
    expected=(*s,sha256(body).hexdigest(),len(body),leaf_sha,root_sha)
    actual=(a.source_sha256,a.source_count,a.source_tip,a.source_disputes,
       a.payload_sha256,a.payload_length,a.leaf_sha256,a.root_sha256)
    if expected!=actual:
     return hold("SIGNED_528_SOURCE_OR_CERT_FORK_HOLD",n,tip,used,disputes)
    observations.append((*expected,a.claimed_external_highwater))
   same=observations[0]==observations[1]
   body={"index":n,"previous":tip,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":a.payload(),"signature_hex":a.signature.hex()}
     for a in sorted(claims,key=lambda a:a.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("528_ROW_OVER_BUDGET_HOLD",n,tip,used,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_528_WRITE_HOLD",n,tip,used,disputes)
   os.fsync(fd)
   return hold("RETAINED_528_DISPUTE_HOLD" if not same else
     "CALLER_TRUSTED_PKI_MIRROR_NO_EXTERNAL_CUSTODY_HOLD",
     n+1,row["digest"],used+1,disputes+int(not same))
  except Quarantine as e:return hold(e.code)
  except (OSError,ValueError,TypeError,KeyError,UnicodeError):
   return hold("528_STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def submit(self,claims,sources,bodies,evidence,*,expected_tip):
  return self._operate(claims,sources,bodies,evidence,expected_tip=expected_tip)
