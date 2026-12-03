"""AETHER-504: dual-signed evidence-absence certificates, append-only local HOLD.

An absence certificate is *not* proof of an independent custodian, original ZIP
readback, or externally retained historical anchor. All outcomes remain HOLD.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"503"))
from gaps import scan_history,GAPS,Bad as GapError
ZERO="0"*64
HEX=re.compile(r"^[0-9a-f]{64}$")
MAX=512
MAX_LINE=16384
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,count=0,head=ZERO,certificates=0,conflicts=0):
 return {"phase":"AETHER-504","classification":code,"ledger_records":count,
  "ledger_tip":head,"absence_certificates":certificates,"retained_conflicts":conflicts,
  "unresolved_evidence_gaps":list(GAPS),"external_custody_admitted":False,
  "independently_retained_anchor_verified":False,"original_444_zip_observed":False,
  "independent_custodians_verified":0,"accepted_witnesses":0,
  "recovery_authorized":False,"historical_repair_authorized":False,
  "authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Keeper:
 custodian:str
 domain:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def payload(self):
  return {"protocol":"AETHER-504-ENROLL-v1","custodian":self.custodian,
    "domain":self.domain,"key_id":self.key_id,"public_key":self.public_key.hex()}
 def digest(self):return digest(self.payload())
@dataclass(frozen=True)
class Claim:
 custodian:str
 domain:str
 key_id:str
 round_id:str
 session:str
 nonce:str
 artifact_id:int
 original_sha256:str
 frozen_sha256:str
 gap_ledger_tip:str
 gap_ledger_count:int
 unresolved_gaps:tuple
 assertion:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-504-ABSENCE-v1","custodian":self.custodian,
   "domain":self.domain,"key_id":self.key_id,"round_id":self.round_id,
   "session":self.session,"nonce":self.nonce,"artifact_id":self.artifact_id,
   "original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256,
   "gap_ledger_tip":self.gap_ledger_tip,"gap_ledger_count":self.gap_ledger_count,
   "unresolved_gaps":list(self.unresolved_gaps),"assertion":self.assertion}

def keepers_valid(keepers):
 return (isinstance(keepers,(list,tuple)) and len(keepers)==2 and
  all(isinstance(k,Keeper) and all(isinstance(x,str) and bool(x) for x in (k.custodian,k.domain,k.key_id))
    and isinstance(k.public_key,bytes) and len(k.public_key)==32
    and k.enrollment_sha256==k.digest() for k in keepers) and
  all(getattr(keepers[0],name)!=getattr(keepers[1],name) for name in
       ("custodian","domain","key_id","public_key")))
def valid_claim(c,keepers,artifact,original,frozen):
 if not isinstance(c,Claim):return False
 k=next((k for k in keepers if k.custodian==c.custodian),None)
 if k is None or (c.domain,c.key_id)!=(k.domain,k.key_id):return False
 if (type(c.artifact_id) is not int or c.artifact_id!=artifact
  or c.original_sha256!=original or c.frozen_sha256!=frozen
  or c.assertion!="ABSENCE_NOT_AUTHORITY"
  or c.unresolved_gaps!=GAPS
  or type(c.gap_ledger_count) is not int or c.gap_ledger_count<0
  or not isinstance(c.gap_ledger_tip,str) or not HEX.fullmatch(c.gap_ledger_tip)
  or not isinstance(c.round_id,str) or len(c.round_id)<16
  or not isinstance(c.session,str) or len(c.session)<8
  or not isinstance(c.nonce,str) or len(c.nonce)<24):return False
 try:
  Ed25519PublicKey.from_public_bytes(k.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False

def historical_scan(raw,keepers,artifact,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("INTERRUPTED_CERTIFICATE_LINE_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>MAX:raise Quarantine("CERTIFICATE_CAPACITY_HOLD")
 head=ZERO;rounds=set();sessions=set();nonces=set();certs=0;conflicts=0
 last_gap_count=0;last_gap_head=ZERO
 for i,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_CERTIFICATE_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","round_id","claims","digest"}:raise ValueError("record")
   if type(row["index"]) is not int or row["index"]!=i:raise Quarantine("CERTIFICATE_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("CERTIFICATE_ANCESTRY_FORK_HOLD")
   if row["kind"] not in ("ABSENCE","CONFLICT"):raise ValueError("kind")
   if row["round_id"] in rounds:raise Quarantine("CONSUMED_CERTIFICATE_ROUND_HOLD")
   claims=row["claims"]
   if not isinstance(claims,list) or len(claims)!=2:raise ValueError("claims")
   decoded=[]
   for value in claims:
    if not isinstance(value,dict) or set(value)!={"payload","signature_hex"}:raise ValueError("signed")
    payload=value["payload"]
    if not isinstance(payload,dict) or set(payload)!={"protocol","custodian","domain","key_id","round_id","session","nonce","artifact_id","original_sha256","frozen_sha256","gap_ledger_tip","gap_ledger_count","unresolved_gaps","assertion"} or payload["protocol"]!="AETHER-504-ABSENCE-v1":raise ValueError("payload")
    claim=Claim(**{k:(tuple(v) if k=="unresolved_gaps" else v) for k,v in payload.items() if k!="protocol"},signature=bytes.fromhex(value["signature_hex"]))
    if not valid_claim(claim,keepers,artifact,original,frozen):raise Quarantine("INVALID_HISTORICAL_CERTIFICATE_SIGNATURE_HOLD")
    if claim.round_id!=row["round_id"]:raise Quarantine("CERTIFICATE_ROUND_FORK_HOLD")
    token=(claim.custodian,claim.session)
    if token in sessions or claim.nonce in nonces:raise Quarantine("CERTIFICATE_NONCE_REPLAY_HOLD")
    sessions.add(token);nonces.add(claim.nonce);decoded.append(claim)
   if {x.custodian for x in decoded}!={k.custodian for k in keepers}:raise Quarantine("TWO_CUSTODIANS_REQUIRED_HOLD")
   snapshots={(x.gap_ledger_tip,x.gap_ledger_count) for x in decoded}
   if row["kind"]=="ABSENCE" and len(snapshots)!=1:raise Quarantine("UNDISCLOSED_SIGNED_FORK_HOLD")
   if row["kind"]=="CONFLICT" and len(snapshots)==1:raise Quarantine("FALSE_HISTORICAL_CONFLICT_HOLD")
   for c in decoded:
    if c.gap_ledger_count<last_gap_count:raise Quarantine("HISTORICAL_GAP_ROLLBACK_HOLD")
   if row["kind"]=="ABSENCE":
    new_tip,new_count=next(iter(snapshots))
    if new_count==last_gap_count and certs and new_tip!=last_gap_head:
     raise Quarantine("HISTORICAL_GAP_TIP_FORK_HOLD")
    last_gap_head=new_tip;last_gap_count=new_count;certs+=1
   else:conflicts+=1
   body={k:row[k] for k in ("index","previous","kind","round_id","claims")}
   if row["digest"]!=digest(body):raise Quarantine("CERTIFICATE_DIGEST_FORK_HOLD")
   head=row["digest"];rounds.add(row["round_id"])
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_CERTIFICATE_LEDGER_HOLD")
 return len(lines),head,rounds,sessions,nonces,certs,conflicts,last_gap_count,last_gap_head

class Certificates:
 def __init__(self,path,keepers,*,artifact_id,original_sha256,frozen_sha256):
  if not keepers_valid(keepers) or type(artifact_id) is not int or artifact_id<1 or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_sha256,frozen_sha256)):
   raise ValueError("invalid immutable evidence pins")
  self.path=Path(path);self.keepers=tuple(keepers)
  self.artifact=artifact_id;self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  length=os.fstat(fd).st_size
  if length>MAX*MAX_LINE:raise Quarantine("CERTIFICATE_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<length:
   part=os.read(fd,min(65536,length-len(buf)))
   if not part:raise Quarantine("INTERRUPTED_CERTIFICATE_READ_HOLD")
   buf.extend(part)
  return bytes(buf)
 def _operate(self,claims=None,*,gap_bytes=None,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   state=historical_scan(self._read(fd),self.keepers,self.artifact,self.original,self.frozen)
   n,head,rounds,sessions,nonces,certs,conflicts,last_count,last_tip=state
   if expected_head is not None and expected_head!=head:return hold("EXPECTED_CERTIFICATE_HEAD_FORK_HOLD",n,head,certs,conflicts)
   if claims is None:return hold("RETAINED_CERTIFICATE_CONFLICT_HOLD" if conflicts else "LOCAL_ABSENCE_CERTIFICATE_PARITY_HOLD",n,head,certs,conflicts)
   if expected_head is None:return hold("EXPECTED_CERTIFICATE_HEAD_REQUIRED_HOLD",n,head,certs,conflicts)
   if n>=MAX:return hold("CERTIFICATE_CAPACITY_HOLD",n,head,certs,conflicts)
   if not isinstance(gap_bytes,bytes):return hold("EVIDENCE_GAP_BYTES_REQUIRED_HOLD",n,head,certs,conflicts)
   try:gap_count,gap_tip,source_count,source_tip,source_forks=scan_history(gap_bytes)
   except GapError:return hold("CORRUPTED_EVIDENCE_GAP_HISTORY_HOLD",n,head,certs,conflicts)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(valid_claim(c,self.keepers,self.artifact,self.original,self.frozen) for c in claims):
    return hold("TWO_VALID_ABSENCE_SIGNATURES_REQUIRED_HOLD",n,head,certs,conflicts)
   if {c.custodian for c in claims}!={k.custodian for k in self.keepers}:
    return hold("TWO_CUSTODIANS_REQUIRED_HOLD",n,head,certs,conflicts)
   if len({c.round_id for c in claims})!=1:return hold("CROSS_CUSTODIAN_ROUND_FORK_HOLD",n,head,certs,conflicts)
   rid=claims[0].round_id
   if rid in rounds or any((c.custodian,c.session) in sessions or c.nonce in nonces for c in claims) or claims[0].nonce==claims[1].nonce:
    return hold("CONSUMED_ABSENCE_CHALLENGE_HOLD",n,head,certs,conflicts)
   if any(c.gap_ledger_count<last_count for c in claims):
    return hold("HISTORICAL_GAP_ROLLBACK_HOLD",n,head,certs,conflicts)
   expected=(gap_tip,gap_count)
   snapshots={(c.gap_ledger_tip,c.gap_ledger_count) for c in claims}
   conflict=len(snapshots)!=1 or next(iter(snapshots))!=expected
   kind="CONFLICT" if conflict else "ABSENCE"
   if conflict is False and certs and gap_count==last_count and gap_tip!=last_tip:
    return hold("HISTORICAL_GAP_TIP_FORK_HOLD",n,head,certs,conflicts)
   # An authenticated contrary claim is retained, never silently promoted.
   payload=[{"payload":c.payload(),"signature_hex":c.signature.hex()} for c in sorted(claims,key=lambda x:x.custodian)]
   body={"index":n,"previous":head,"kind":kind,"round_id":rid,"claims":payload}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("INVALID_CERTIFICATE_LINE_HOLD",n,head,certs,conflicts)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_CERTIFICATE_WRITE_HOLD",n,head,certs,conflicts)
   os.fsync(fd)
   return hold("RETAINED_CERTIFICATE_CONFLICT_HOLD" if conflict else "DUAL_SIGNED_ABSENCE_RETAINED_HOLD",n+1,row["digest"],certs+int(not conflict),conflicts+int(conflict))
  except Quarantine as err:return hold(err.code)
  except (OSError,ValueError,TypeError):return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def certify(self,claims,*,gap_bytes,expected_head):return self._operate(claims,gap_bytes=gap_bytes,expected_head=expected_head)
