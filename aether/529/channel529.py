"""AETHER-529 — pinned-root readback and off-host retention gate.

No live connection or independent root provisioning occurs in this module.
The pinned roots and the retained checkpoint are caller-supplied evidence.
All decisions remain HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"528"))
from pki528 import CertificateEvidence,inspect_journal,Operator,GAPS,ZERO,canonical,digest,Quarantine
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
HEX=re.compile(r"^[a-f0-9]{64}$")
CAP=512;MAX_LINE=16384;MAX_HISTORY=CAP*MAX_LINE;MAX_ARCHIVE=2*1024*1024
def history(raw,ops,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_HISTORY:
  raise Quarantine("EXACT_528_SOURCE_REQUIRED_HOLD")
 try:
  count,tip,used,disputes,*_=inspect_journal(raw,ops,original,frozen)
 except Exception as e:
  raise Quarantine("INVALID_528_SIGNED_HISTORY_HOLD") from e
 return sha256(raw).hexdigest(),count,tip,disputes

def hold(code,n=0,head=ZERO,disputes=0):
 return {"phase":"AETHER-529","classification":code,"records":n,"head":head,
 "retained_disputes":disputes,"real_network_connections":0,
 "independently_pinned_root_verified":False,
 "remote_retention_authenticated":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class Channel:
 operator:str
 endpoint:str
 nonce:str
 epoch:int
 parent:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 archive_sha256:str
 archive_length:int
 tls_root_sha256:str
 claimed_retention_tip:str
 original_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-529-CHANNEL-v1",**{k:getattr(self,k) for k in self.__dataclass_fields__ if k!="signature"}}
FIELDS=set(Channel.__dataclass_fields__)-{"signature"}|{"protocol"}
def valid(c,ops,pins,original,frozen):
 if not isinstance(c,Channel):return False
 op=next((o for o in ops if o.identity==c.operator),None)
 if op is None:return False
 if (not isinstance(c.endpoint,str) or not c.endpoint.startswith("https://")
  or not isinstance(c.nonce,str) or len(c.nonce)<24
  or type(c.epoch) is not int or not 0<c.epoch<=1000000000
  or type(c.source_count) is not int or not 0<c.source_count<=CAP
  or type(c.source_disputes) is not int or c.source_disputes<0
  or type(c.archive_length) is not int or not 0<c.archive_length<=MAX_ARCHIVE
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
   (c.parent,c.source_sha256,c.source_tip,c.archive_sha256,c.tls_root_sha256,c.claimed_retention_tip))
  or c.tls_root_sha256 not in pins or c.original_zip_pin!=original or c.frozen_sha256!=frozen):
  return False
 try:
  Ed25519PublicKey.from_public_bytes(op.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def replay(raw,ops,pins,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_529_JOURNAL_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("529_CAPACITY_HOLD")
 head=ZERO;nonces=set();high={o.identity:0 for o in ops};disputes=0
 for index,line in enumerate(rows):
  try:
   if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_529_LINE_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:raise ValueError()
   if row["index"]!=index or type(row["index"]) is not int:raise Quarantine("529_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("529_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or len(row["claims"])!=2:raise ValueError()
   claims=[]
   for item in row["claims"]:
    if set(item)!={"payload","signature_hex"} or set(item["payload"])!=FIELDS:raise ValueError()
    if item["payload"]["protocol"]!="AETHER-529-CHANNEL-v1":raise ValueError()
    c=Channel(**{k:v for k,v in item["payload"].items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not valid(c,ops,pins,original,frozen):raise Quarantine("INVALID_529_SIGNATURE_HOLD")
    if c.parent!=head:raise Quarantine("529_SIGNED_PARENT_FORK_HOLD")
    if c.nonce in nonces or c.epoch<=high[c.operator]:raise Quarantine("529_CONSUMED_CHALLENGE_HOLD")
    nonces.add(c.nonce);high[c.operator]=c.epoch;claims.append(c)
   if {c.operator for c in claims}!={o.identity for o in ops}:raise Quarantine("529_OPERATOR_ALIAS_HOLD")
   keys=("source_sha256","source_count","source_tip","source_disputes","archive_sha256","archive_length","tls_root_sha256","claimed_retention_tip")
   matching=tuple(getattr(claims[0],k) for k in keys)==tuple(getattr(claims[1],k) for k in keys)
   if (row["kind"]=="MIRROR")!=matching:raise Quarantine("529_EVENT_MISCLASSIFIED_HOLD")
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("529_DIGEST_FORK_HOLD")
   disputes+=int(not matching);head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_529_JOURNAL_HOLD")
 return len(rows),head,disputes,high,nonces
class ChannelLedger:
 def __init__(self,path,ops,*,pinned_root_hashes,original_zip_pin,frozen_sha256):
  if (not isinstance(ops,(tuple,list)) or len(ops)!=2
   or not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in ops)
   or len({o.identity for o in ops})!=2 or len({o.public_key for o in ops})!=2
   or not isinstance(pinned_root_hashes,(set,frozenset)) or not pinned_root_hashes
   or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
    list(pinned_root_hashes)+[original_zip_pin,frozen_sha256])):
   raise ValueError("invalid pin enrollment")
  self.path=Path(path);self.ops=tuple(ops);self.pins=frozenset(pinned_root_hashes)
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*MAX_LINE:raise Quarantine("529_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<size:
   block=os.read(fd,min(65536,size-len(data)))
   if not block:raise Quarantine("INTERRUPTED_529_READ_HOLD")
   data.extend(block)
  return bytes(data)
 def _run(self,claims=None,sources=None,archives=None,certificates=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,disputes,epochs,nonces=replay(self._read(fd),self.ops,self.pins,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("STALE_529_HEAD_HOLD",n,head,disputes)
   if claims is None:return hold("RETAINED_529_DISPUTE_HOLD" if disputes else "LOCAL_529_REPLAY_HOLD",n,head,disputes)
   if expected_head is None:return hold("529_EXPECTED_HEAD_REQUIRED_HOLD",n,head,disputes)
   if n>=CAP:return hold("529_CAPACITY_HOLD",n,head,disputes)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(valid(c,self.ops,self.pins,self.original,self.frozen) for c in claims):
    return hold("TWO_SIGNED_529_CHANNELS_REQUIRED_HOLD",n,head,disputes)
   if {c.operator for c in claims}!={o.identity for o in self.ops}:return hold("529_OPERATOR_ALIAS_HOLD",n,head,disputes)
   if len({c.endpoint for c in claims})!=2 or len({c.nonce for c in claims})!=2 or any(c.epoch<=epochs[c.operator] or c.nonce in nonces for c in claims):
    return hold("529_REPLAYED_CHALLENGE_HOLD",n,head,disputes)
   if any(c.parent!=head for c in claims):return hold("529_SIGNED_PARENT_FORK_HOLD",n,head,disputes)
   if any(not isinstance(v,(tuple,list)) or len(v)!=2 for v in (sources,archives,certificates)):
    return hold("TWO_EXACT_529_EVIDENCE_COPIES_REQUIRED_HOLD",n,head,disputes)
   seen=[]
   for c,source,archive,cert in zip(claims,sources,archives,certificates):
    try:
     s=history(source,self.ops,self.original,self.frozen)
     if not isinstance(archive,bytes) or not 0<len(archive)<=MAX_ARCHIVE:raise Quarantine("INVALID_529_ARCHIVE_BYTES_HOLD")
     if not isinstance(cert,CertificateEvidence):raise Quarantine("MISSING_529_CERTIFICATE_EVIDENCE_HOLD")
     if c.endpoint.split("/")[2]!=cert.hostname:raise Quarantine("529_CERT_HOSTNAME_FORK_HOLD")
     _,root=cert.verify()
     if root not in self.pins:raise Quarantine("529_ROOT_NOT_PINNED_HOLD")
    except Quarantine as e:return hold(e.code,n,head,disputes)
    obs=(*s,sha256(archive).hexdigest(),len(archive),root,c.claimed_retention_tip)
    if obs!=(c.source_sha256,c.source_count,c.source_tip,c.source_disputes,
      c.archive_sha256,c.archive_length,c.tls_root_sha256,c.claimed_retention_tip):
     return hold("529_SIGNED_EVIDENCE_FORK_HOLD",n,head,disputes)
    seen.append(obs)
   same=seen[0]==seen[1]
   body={"index":n,"previous":head,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()} for c in sorted(claims,key=lambda c:c.operator)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("529_ROW_OVER_BUDGET_HOLD",n,head,disputes)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_529_WRITE_HOLD",n,head,disputes)
   os.fsync(fd)
   return hold("RETAINED_529_DISPUTE_HOLD" if not same else "PINNED_LOCAL_CHANNEL_NO_INDEPENDENT_CUSTODY_HOLD",
    n+1,row["digest"],disputes+int(not same))
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return hold("529_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def consume(self,claims,sources,archives,certificates,*,expected_head):
  return self._run(claims,sources,archives,certificates,expected_head=expected_head)
