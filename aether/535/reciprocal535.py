"""AETHER-535 — reciprocal high-water readback and frozen source challenge.

Offline local fixtures only. A pair of signer keys and independently named URLs
do not constitute independent administrators or remote readback. Always HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"534"))
from enrollment534 import replay as replay534,Custodian,GAPS,ZERO,canonical,digest,Quarantine
CAP=512;LINE=16384;MAX_SOURCE=CAP*LINE;FRAME=32768
HEX=re.compile(r"^[0-9a-f]{64}$")
def verdict(code,n=0,tip=ZERO,disputes=0,high=0):
 return {"phase":"AETHER-535","classification":code,"records":n,"tip":tip,
 "retained_disputes":disputes,"retained_highwater":high,
 "authenticated_external_custodians":0,"verified_remote_acquisitions":0,
 "cross_domain_finality":False,"original_444_zip_observed":False,
 "accepted_witnesses":0,"unresolved_evidence_gaps":list(GAPS),
 "recovery_authorized":False,"historical_repair_authorized":False,"authority":"HOLD"}
@dataclass(frozen=True)
class ReciprocalReceipt:
 custodian:str
 origin_claim:str
 nonce:str
 epoch:int
 parent:str
 enrollment_pin:str
 source_sha256:str
 source_count:int
 source_tip:str
 source_disputes:int
 checkpoint_count:int
 checkpoint_tip:str
 own_receipt_sha256:str
 own_receipt_length:int
 peer_receipt_sha256:str
 peer_receipt_length:int
 original_zip_pin:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-535-RECIPROCAL-v1",**{
    key:getattr(self,key) for key in self.__dataclass_fields__ if key!="signature"}}
FIELDS=set(ReciprocalReceipt.__dataclass_fields__)-{"signature"}|{"protocol"}
def valid(r,custodians,pin,original,frozen):
 if not isinstance(r,ReciprocalReceipt):return False
 custodian=next((c for c in custodians if c.identity==r.custodian),None)
 if custodian is None:return False
 if (not isinstance(r.origin_claim,str) or not r.origin_claim.startswith("https://")
  or not isinstance(r.nonce,str) or len(r.nonce)<24
  or type(r.epoch) is not int or not 0<r.epoch<=1000000000
  or type(r.source_count) is not int or not 0<r.source_count<=CAP
  or type(r.source_disputes) is not int or r.source_disputes<0
  or type(r.checkpoint_count) is not int or not 0<r.checkpoint_count<=r.source_count
  or any(type(getattr(r,k)) is not int or not 0<getattr(r,k)<=FRAME for k in
    ("own_receipt_length","peer_receipt_length"))
  or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (
    r.parent,r.source_sha256,r.source_tip,r.checkpoint_tip,
    r.own_receipt_sha256,r.peer_receipt_sha256))
  or r.enrollment_pin!=pin or r.original_zip_pin!=original or r.frozen_sha256!=frozen):
  return False
 try:
  Ed25519PublicKey.from_public_bytes(custodian.public_key).verify(r.signature,canonical(r.payload()))
  return True
 except (InvalidSignature,TypeError,ValueError,AttributeError):return False
def source_state(raw,custodians,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:
  raise Quarantine("EXACT_SIGNED_534_SOURCE_REQUIRED_HOLD")
 try:n,tip,disputes,*_=replay534(raw,custodians,pin,original,frozen)
 except Exception as exc:raise Quarantine("INVALID_SIGNED_534_HISTORY_HOLD") from exc
 return sha256(raw).hexdigest(),n,tip,disputes
def prefix_at(raw,count):
 if type(count) is not int or count<1:raise Quarantine("INVALID_535_PREFIX_HOLD")
 rows=raw[:-1].split(b"\n")
 if len(rows)<count:raise Quarantine("535_PREFIX_EXCEEDS_HISTORY_HOLD")
 try:return json.loads(rows[count-1])["digest"]
 except (ValueError,TypeError,KeyError) as exc:raise Quarantine("535_INVALID_PREFIX_RECORD_HOLD") from exc
def receipt_state(raw):
 if not isinstance(raw,bytes) or not 0<len(raw)<=FRAME:
  raise Quarantine("EXACT_BOUNDED_535_RECEIPT_REQUIRED_HOLD")
 return sha256(raw).hexdigest(),len(raw)
def replay(raw,custodians,pin,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_535_LEDGER_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("535_CAPACITY_HOLD")
 tip=ZERO;disputes=0;high=0;anchor=ZERO;epochs={c.identity:0 for c in custodians};nonces=set()
 for i,line in enumerate(rows):
  try:
   if not line or len(line)>LINE:raise Quarantine("INVALID_535_ROW_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:raise Quarantine("535_INDEX_FORK_HOLD")
   if row["previous"]!=tip:raise Quarantine("535_PARENT_FORK_HOLD")
   if row["kind"] not in ("MIRROR","DISPUTE") or not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("entry")
    payload=item["payload"]
    if not isinstance(payload,dict) or set(payload)!=FIELDS or payload["protocol"]!="AETHER-535-RECIPROCAL-v1":raise ValueError("protocol")
    r=ReciprocalReceipt(**{k:v for k,v in payload.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not valid(r,custodians,pin,original,frozen):raise Quarantine("INVALID_HISTORICAL_535_SIGNATURE_HOLD")
    if r.parent!=tip:raise Quarantine("HISTORICAL_535_PARENT_FORK_HOLD")
    if r.nonce in nonces or r.epoch<=epochs[r.custodian]:raise Quarantine("CONSUMED_HISTORICAL_535_CHALLENGE_HOLD")
    nonces.add(r.nonce);epochs[r.custodian]=r.epoch;claims.append(r)
   if {r.custodian for r in claims}!={c.identity for c in custodians}:raise Quarantine("HISTORICAL_535_CUSTODIAN_ALIAS_HOLD")
   a,b=claims
   if (a.peer_receipt_sha256,a.peer_receipt_length)!=(b.own_receipt_sha256,b.own_receipt_length) or (b.peer_receipt_sha256,b.peer_receipt_length)!=(a.own_receipt_sha256,a.own_receipt_length):
    raise Quarantine("HISTORICAL_535_RECIPROCAL_FORK_HOLD")
   keys=("source_sha256","source_count","source_tip","source_disputes","checkpoint_count","checkpoint_tip")
   same=tuple(getattr(a,k) for k in keys)==tuple(getattr(b,k) for k in keys)
   if (row["kind"]=="MIRROR")!=same:raise Quarantine("MISCLASSIFIED_535_DISPUTE_HOLD")
   if same:
    if a.checkpoint_count<high or (high and a.checkpoint_count==high and a.checkpoint_tip!=anchor):
     raise Quarantine("HISTORICAL_535_HIGHWATER_ROLLBACK_HOLD")
    high=a.checkpoint_count;anchor=a.checkpoint_tip
   else:disputes+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("535_DIGEST_FORK_HOLD")
   tip=row["digest"]
  except Quarantine:raise
  except (TypeError,ValueError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_535_LEDGER_HOLD")
 return len(rows),tip,disputes,high,anchor,epochs,nonces
class ReciprocalLedger:
 def __init__(self,path,custodians,*,original_zip_pin,frozen_sha256):
  if (not isinstance(custodians,(list,tuple)) or len(custodians)!=2
   or not all(isinstance(c,Custodian) and c.enrollment_sha256==c.enrollment() for c in custodians)
   or len({c.identity for c in custodians})!=2 or len({c.public_key for c in custodians})!=2
   or len({c.domain_claim for c in custodians})!=2
   or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_zip_pin,frozen_sha256))):
   raise ValueError("invalid claimed custodian enrollment")
  self.path=Path(path);self.custodians=tuple(custodians)
  self.pin=digest(sorted(c.enrollment_sha256 for c in custodians))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*LINE:raise Quarantine("535_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<n:
   chunk=os.read(fd,min(65536,n-len(data)))
   if not chunk:raise Quarantine("INTERRUPTED_535_READ_HOLD")
   data.extend(chunk)
  return bytes(data)
 def _operate(self,claims=None,sources=None,own_receipts=None,peer_receipts=None,*,expected_tip=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,tip,disputes,high,anchor,epochs,nonces=replay(self._read(fd),self.custodians,self.pin,self.original,self.frozen)
   if expected_tip is not None and expected_tip!=tip:return verdict("STALE_535_EXPECTED_TIP_HOLD",n,tip,disputes,high)
   if claims is None:return verdict("RETAINED_535_DISPUTE_HOLD" if disputes else "LOCAL_535_REPLAY_HOLD",n,tip,disputes,high)
   if expected_tip is None:return verdict("535_EXPECTED_TIP_REQUIRED_HOLD",n,tip,disputes,high)
   if n>=CAP:return verdict("535_CAPACITY_HOLD",n,tip,disputes,high)
   if not isinstance(claims,(list,tuple)) or len(claims)!=2 or not all(
     valid(c,self.custodians,self.pin,self.original,self.frozen) for c in claims):
    return verdict("TWO_SIGNED_535_RECIPROCAL_RECEIPTS_REQUIRED_HOLD",n,tip,disputes,high)
   if {c.custodian for c in claims}!={c.identity for c in self.custodians}:
    return verdict("535_CUSTODIAN_ALIAS_HOLD",n,tip,disputes,high)
   if (len({c.origin_claim for c in claims})!=2 or len({c.nonce for c in claims})!=2
     or any(c.nonce in nonces or c.epoch<=epochs[c.custodian] for c in claims)):
    return verdict("REPLAYED_535_CHALLENGE_HOLD",n,tip,disputes,high)
   if any(c.parent!=tip for c in claims):return verdict("SIGNED_535_PARENT_FORK_HOLD",n,tip,disputes,high)
   if any(not isinstance(v,(list,tuple)) or len(v)!=2 for v in (sources,own_receipts,peer_receipts)):
    return verdict("TWO_EXACT_535_EVIDENCE_COPIES_REQUIRED_HOLD",n,tip,disputes,high)
   observed=[]
   for c,source,own,peer in zip(claims,sources,own_receipts,peer_receipts):
    try:
     s=source_state(source,self.custodians,self.pin,self.original,self.frozen)
     prefix=prefix_at(source,c.checkpoint_count)
     o=receipt_state(own);p=receipt_state(peer)
     if prefix!=c.checkpoint_tip:raise Quarantine("SIGNED_535_PREFIX_FORK_HOLD")
     if high and (s[1]<high or prefix_at(source,high)!=anchor):
      raise Quarantine("535_HISTORICAL_HIGHWATER_ROLLBACK_HOLD")
    except Quarantine as exc:return verdict(exc.code,n,tip,disputes,high)
    actual=(*s,c.checkpoint_count,prefix,*o,*p)
    expected=(c.source_sha256,c.source_count,c.source_tip,c.source_disputes,
      c.checkpoint_count,c.checkpoint_tip,c.own_receipt_sha256,c.own_receipt_length,
      c.peer_receipt_sha256,c.peer_receipt_length)
    if actual!=expected:return verdict("SIGNED_535_EVIDENCE_FORK_HOLD",n,tip,disputes,high)
    observed.append(actual)
   if (observed[0][8:10]!=observed[1][6:8] or observed[1][8:10]!=observed[0][6:8]):
    return verdict("535_RECIPROCAL_READBACK_FORK_HOLD",n,tip,disputes,high)
   same=observed[0][:6]==observed[1][:6]
   if same and claims[0].checkpoint_count<high:return verdict("535_CHECKPOINT_ROLLBACK_HOLD",n,tip,disputes,high)
   body={"index":n,"previous":tip,"kind":"MIRROR" if same else "DISPUTE",
    "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
      for c in sorted(claims,key=lambda c:c.custodian)]}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>LINE:return verdict("535_LINE_OVER_BUDGET_HOLD",n,tip,disputes,high)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return verdict("INTERRUPTED_535_WRITE_HOLD",n,tip,disputes,high)
   os.fsync(fd)
   return verdict("RETAINED_535_DISPUTE_HOLD" if not same else "LOCAL_RECIPROCAL_MIRROR_CUSTODY_UNPROVEN_HOLD",
     n+1,row["digest"],disputes+int(not same),claims[0].checkpoint_count if same else high)
  except Quarantine as exc:return verdict(exc.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return verdict("535_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_tip=None):return self._operate(expected_tip=expected_tip)
 def consume(self,claims,sources,own_receipts,peer_receipts,*,expected_tip):
  return self._operate(claims,sources,own_receipts,peer_receipts,expected_tip=expected_tip)
