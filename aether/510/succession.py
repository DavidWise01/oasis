"""AETHER-510 — signed peer-certificate pin succession & frozen transcript replay.

A peer TLS certificate cannot itself sign a pin rotation with an Ed25519
operator key: this records only operator-signed rotation *claims*. No
independently retained evidence, original ZIP acquisition or custody admission.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"509"))
from transcripts import scan as scan509, Operator, GAPS, ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
MAX=512
MAX_LINE=16384
MAX_TRANSCRIPT=MAX*MAX_LINE
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def hold(reason,n=0,head=ZERO,forks=0):
 return {"phase":"AETHER-510","classification":reason,"records":n,"head":head,
  "retained_forks":forks,"independent_operator_verified":False,
  "external_anchor_readback_verified":False,"original_444_zip_observed":False,
  "unresolved_evidence_gaps":list(GAPS),"accepted_witnesses":0,
  "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Rotation:
 identity:str
 key_id:str
 epoch:str
 nonce:str
 previous_certificate_sha256:str
 successor_certificate_sha256:str
 transcript_sha256:str
 transcript_head:str
 transcript_records:int
 original_zip_sha256:str
 frozen_head_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-510-PIN-SUCCESSION-v1",
    "identity":self.identity,"key_id":self.key_id,
    "epoch":self.epoch,"nonce":self.nonce,
    "previous_certificate_sha256":self.previous_certificate_sha256,
    "successor_certificate_sha256":self.successor_certificate_sha256,
    "transcript_sha256":self.transcript_sha256,
    "transcript_head":self.transcript_head,
    "transcript_records":self.transcript_records,
    "original_zip_sha256":self.original_zip_sha256,
    "frozen_head_sha256":self.frozen_head_sha256}
def valid_operator_set(operators):
 return (isinstance(operators,(tuple,list)) and len(operators)==2 and
   all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment()
      and len(o.public_key)==32 for o in operators) and
   all(getattr(operators[0],k)!=getattr(operators[1],k) for k in
      ("identity","key_id","public_key","claimed_administrator")))
def verify_rotation(r,operators,original,frozen):
 if not isinstance(r,Rotation):return False
 op=next((x for x in operators if x.identity==r.identity),None)
 if op is None or r.key_id!=op.key_id:return False
 if (not isinstance(r.epoch,str) or len(r.epoch)<8 or
     not isinstance(r.nonce,str) or len(r.nonce)<24 or
     r.original_zip_sha256!=original or r.frozen_head_sha256!=frozen or
     type(r.transcript_records) is not int or r.transcript_records<1 or
     not all(isinstance(v,str) and HEX.fullmatch(v) for v in
       (r.previous_certificate_sha256,r.successor_certificate_sha256,
        r.transcript_sha256,r.transcript_head))):return False
 try:
  Ed25519PublicKey.from_public_bytes(op.public_key).verify(r.signature,canonical(r.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def replay(data,operators,pins,original,frozen):
 if data and not data.endswith(b"\n"):raise Quarantine("TRUNCATED_PIN_LEDGER_HOLD")
 lines=data[:-1].split(b"\n") if data else []
 if len(lines)>MAX:raise Quarantine("PIN_LEDGER_CAPACITY_HOLD")
 head=ZERO;forks=0;epochs=set();nonces=set()
 active=dict(pins);used=set(pins.values());old_transcript_count=0;old_transcript_head=ZERO
 for index,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_PIN_LEDGER_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:raise ValueError("fields")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("PIN_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("PIN_PARENT_FORK_HOLD")
   if row["kind"] not in ("SUCCESSION","FORK"):raise ValueError("kind")
   signed=row["claims"]
   if not isinstance(signed,list) or len(signed)!=2:raise ValueError("claims")
   claims=[]
   for item in signed:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("item")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!={"protocol","identity","key_id","epoch","nonce",
      "previous_certificate_sha256","successor_certificate_sha256","transcript_sha256",
      "transcript_head","transcript_records","original_zip_sha256","frozen_head_sha256"
     } or p["protocol"]!="AETHER-510-PIN-SUCCESSION-v1":raise ValueError("payload")
    claim=Rotation(**{k:v for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not verify_rotation(claim,operators,original,frozen):raise Quarantine("INVALID_HISTORICAL_PIN_SIGNATURE_HOLD")
    if (claim.identity,claim.epoch) in epochs or claim.nonce in nonces:
     raise Quarantine("REUSED_PIN_SUCCESSION_CHALLENGE_HOLD")
    epochs.add((claim.identity,claim.epoch));nonces.add(claim.nonce);claims.append(claim)
   if {c.identity for c in claims}!={o.identity for o in operators}:raise Quarantine("MISSING_HISTORICAL_OPERATOR_HOLD")
   observations={(c.transcript_sha256,c.transcript_head,c.transcript_records) for c in claims}
   correct=(len(observations)==1 and all(c.previous_certificate_sha256==active[c.identity]
    and c.successor_certificate_sha256 not in used
    and c.successor_certificate_sha256!=c.previous_certificate_sha256 for c in claims)
    and len({c.successor_certificate_sha256 for c in claims})==2
    and claims[0].transcript_records>old_transcript_count)
   if (row["kind"]=="SUCCESSION")!=correct:
    raise Quarantine("MISCLASSIFIED_HISTORICAL_PIN_FORK_HOLD")
   if correct:
    for c in claims:
     active[c.identity]=c.successor_certificate_sha256
     used.add(c.successor_certificate_sha256)
    old_transcript_count=claims[0].transcript_records
    old_transcript_head=claims[0].transcript_head
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("PIN_LEDGER_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_PIN_LEDGER_HOLD")
 return len(lines),head,forks,epochs,nonces,active,used,old_transcript_count,old_transcript_head

class PinSuccession:
 def __init__(self,path,operators,initial_pins,*,original_zip_sha256,frozen_head_sha256):
  if not valid_operator_set(operators):raise ValueError("invalid pinned operators")
  if (not isinstance(initial_pins,dict) or set(initial_pins)!={o.identity for o in operators}
    or not all(isinstance(v,str) and HEX.fullmatch(v) for v in initial_pins.values())
    or len(set(initial_pins.values()))!=2
    or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_zip_sha256,frozen_head_sha256))):
   raise ValueError("invalid frozen certificate enrollments")
  self.path=Path(path);self.operators=tuple(operators);self.pins=dict(initial_pins)
  self.original=original_zip_sha256;self.frozen=frozen_head_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>MAX*MAX_LINE:raise Quarantine("PIN_LEDGER_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<size:
   b=os.read(fd,min(65536,size-len(buf)))
   if not b:raise Quarantine("INTERRUPTED_PIN_READ_HOLD")
   buf.extend(b)
  return bytes(buf)
 def _operate(self,claims=None,transcript=None,*,expected_head=None,expected_transcript_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,forks,epochs,nonces,active,used,old_count,old_tip=replay(
     self._read(fd),self.operators,self.pins,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("EXPECTED_PIN_LEDGER_HEAD_FORK_HOLD",n,head,forks)
   if claims is None:return hold("RETAINED_PIN_SUCCESSION_FORK_HOLD" if forks else "LOCAL_PIN_SUCCESSION_REPLAY_HOLD",n,head,forks)
   if expected_head is None:return hold("EXPECTED_PIN_ANCHOR_REQUIRED_HOLD",n,head,forks)
   if n>=MAX:return hold("PIN_LEDGER_CAPACITY_HOLD",n,head,forks)
   if not isinstance(transcript,bytes) or not 0<len(transcript)<=MAX_TRANSCRIPT:
    return hold("EXACT_FROZEN_TRANSCRIPT_BYTES_REQUIRED_HOLD",n,head,forks)
   try:count,tip,*_=scan509(transcript,self.operators,self.original,self.frozen)
   except Exception:return hold("INVALID_FROZEN_TRANSCRIPT_ANCESTRY_HOLD",n,head,forks)
   if expected_transcript_head is not None and expected_transcript_head!=tip:
    return hold("EXTERNAL_TRANSCRIPT_ANCHOR_FORK_HOLD",n,head,forks)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
    verify_rotation(c,self.operators,self.original,self.frozen) for c in claims):
    return hold("TWO_VALID_PIN_ROTATION_SIGNATURES_REQUIRED_HOLD",n,head,forks)
   if {c.identity for c in claims}!={o.identity for o in self.operators}:
    return hold("TWO_DISTINCT_OPERATORS_REQUIRED_HOLD",n,head,forks)
   if claims[0].nonce==claims[1].nonce or any(
     (c.identity,c.epoch) in epochs or c.nonce in nonces for c in claims):
    return hold("CONSUMED_PIN_ROTATION_CHALLENGE_HOLD",n,head,forks)
   if count<=old_count:return hold("FROZEN_TRANSCRIPT_REPLAY_OR_ROLLBACK_HOLD",n,head,forks)
   if old_count:
    lines=transcript[:-1].split(b"\n")
    if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
     return hold("FROZEN_TRANSCRIPT_PREFIX_FORK_HOLD",n,head,forks)
   expected=(sha256(transcript).hexdigest(),tip,count)
   matches=all((c.transcript_sha256,c.transcript_head,c.transcript_records)==expected for c in claims)
   safe_pins=(all(c.previous_certificate_sha256==active[c.identity] and
        c.successor_certificate_sha256 not in used and
        c.successor_certificate_sha256!=c.previous_certificate_sha256 for c in claims)
       and claims[0].successor_certificate_sha256!=claims[1].successor_certificate_sha256)
   kind="SUCCESSION" if matches and safe_pins else "FORK"
   body={"index":n,"previous":head,"kind":kind,
     "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
       for c in sorted(claims,key=lambda c:c.identity)]}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("INVALID_PIN_LEDGER_LINE_HOLD",n,head,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_PIN_WRITE_HOLD",n,head,forks)
   os.fsync(fd)
   return hold("RETAINED_PIN_SUCCESSION_FORK_HOLD" if kind=="FORK" else
     "SIGNED_PIN_SUCCESSION_CUSTODY_UNPROVEN_HOLD",n+1,row["digest"],forks+int(kind=="FORK"))
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def rotate(self,claims,transcript,*,expected_head,expected_transcript_head=None):
  return self._operate(claims,transcript,expected_head=expected_head,expected_transcript_head=expected_transcript_head)
