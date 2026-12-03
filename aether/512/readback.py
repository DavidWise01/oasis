"""AETHER-512 — frozen receipt readback and nonresurrectable revocation inheritance.

Two externally *named* keeper claims are validated against exact AETHER-511
journal bytes, with full signature replay. Test fixtures are caller-provided,
NOT independently acquired or administered. No path grants custody authority.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"511"))
from revocation import scan as scan511,Operator,Anchor,GAPS,ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
MAX_LINE=16384
MAX_SOURCE=CAP*MAX_LINE
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def hold(reason,count=0,head=ZERO,forks=0,revoked=0):
 return {"phase":"AETHER-512","classification":reason,"retained_records":count,
 "retained_head":head,"retained_forks":forks,"inherited_revocations":revoked,
 "independently_acquired_readbacks":0,"external_custody_verified":False,
 "original_444_zip_observed":False,"accepted_witnesses":0,
 "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
 "historical_repair_authorized":False,"authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Keeper:
 identity:str
 domain:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):return digest({"protocol":"AETHER-512-KEEPER-v1",
   "identity":self.identity,"domain":self.domain,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Claim:
 identity:str
 epoch:str
 nonce:str
 source_sha256:str
 source_length:int
 source_count:int
 source_head:str
 revocation_fingerprint:str
 revocation_identities:tuple
 original_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-512-FROZEN-READBACK-v1","identity":self.identity,
    "epoch":self.epoch,"nonce":self.nonce,
    "source_sha256":self.source_sha256,"source_length":self.source_length,
    "source_count":self.source_count,"source_head":self.source_head,
    "revocation_fingerprint":self.revocation_fingerprint,
    "revocation_identities":list(self.revocation_identities),
    "original_sha256":self.original_sha256,"frozen_sha256":self.frozen_sha256}
def revocation_digest(ids):return digest({"protocol":"AETHER-512-REVOCATION-SET-v1","revoked":sorted(ids)})
def valid_keepers(keepers,operators,anchor):
 return (isinstance(keepers,(list,tuple)) and len(keepers)==2 and
   all(isinstance(k,Keeper) and isinstance(k.identity,str) and k.identity and
       isinstance(k.domain,str) and k.domain and isinstance(k.public_key,bytes)
       and len(k.public_key)==32 and k.enrollment_sha256==k.enrollment() for k in keepers)
   and len({k.identity for k in keepers})==2
   and len({k.domain for k in keepers})==2
   and len({k.public_key for k in keepers})==2
   and not ({k.identity for k in keepers} & {o.identity for o in operators})
   and all(k.public_key not in [o.public_key for o in operators]+[anchor.public_key] for k in keepers))
def valid_claim(c,keepers,original,frozen):
 if not isinstance(c,Claim):return False
 k=next((k for k in keepers if k.identity==c.identity),None)
 if k is None:return False
 if (not isinstance(c.epoch,str) or len(c.epoch)<8 or
   not isinstance(c.nonce,str) or len(c.nonce)<24 or
   c.original_sha256!=original or c.frozen_sha256!=frozen or
   not all(isinstance(v,str) and HEX.fullmatch(v) for v in
       (c.source_sha256,c.source_head,c.revocation_fingerprint)) or
   type(c.source_count) is not int or not 0<c.source_count<=CAP or
   type(c.source_length) is not int or not 0<c.source_length<=MAX_SOURCE or
   not isinstance(c.revocation_identities,tuple) or
   not all(isinstance(v,str) and v for v in c.revocation_identities) or
   list(c.revocation_identities)!=sorted(set(c.revocation_identities)) or
   c.revocation_fingerprint!=revocation_digest(c.revocation_identities)):return False
 try:
  Ed25519PublicKey.from_public_bytes(k.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):return False
def source_state(raw,operators,anchor,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_SOURCE:raise Quarantine("EXACT_SIGNED_SOURCE_BYTES_REQUIRED_HOLD")
 try:
  count,head,revoked,epochs,nonces,forks,*_=scan511(raw,operators,anchor,original,frozen)
 except Exception as e:raise Quarantine("CORRUPTED_SIGNED_SOURCE_HISTORY_HOLD") from e
 return (sha256(raw).hexdigest(),len(raw),count,head,tuple(sorted(revoked)),revocation_digest(revoked),forks)
def replay(raw,keepers,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("INTERRUPTED_READBACK_LEDGER_HOLD")
 rows=raw[:-1].split(b"\n") if raw else []
 if len(rows)>CAP:raise Quarantine("READBACK_CAPACITY_HOLD")
 head=ZERO;forks=0;epochs=set();nonces=set();revoked=set();old_count=0;old_head=ZERO
 for i,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_READBACK_LINE_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","kind","claims","digest"}:raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=i:raise Quarantine("READBACK_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("READBACK_PARENT_FORK_HOLD")
   if row["kind"] not in ("MATCH","FORK"):raise ValueError("kind")
   if not isinstance(row["claims"],list) or len(row["claims"])!=2:raise ValueError("claims")
   claims=[]
   for item in row["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("signed item")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!={"protocol","identity","epoch","nonce","source_sha256","source_length","source_count","source_head","revocation_fingerprint","revocation_identities","original_sha256","frozen_sha256"} or p["protocol"]!="AETHER-512-FROZEN-READBACK-v1":
     raise ValueError("claim fields")
    c=Claim(**{k:(tuple(v) if k=="revocation_identities" else v) for k,v in p.items() if k!="protocol"},
      signature=bytes.fromhex(item["signature_hex"]))
    if not valid_claim(c,keepers,original,frozen):
     raise Quarantine("INVALID_HISTORICAL_KEEPER_SIGNATURE_HOLD")
    if (c.identity,c.epoch) in epochs or c.nonce in nonces:
     raise Quarantine("CONSUMED_READBACK_CHALLENGE_HOLD")
    epochs.add((c.identity,c.epoch));nonces.add(c.nonce);claims.append(c)
   if {c.identity for c in claims}!={k.identity for k in keepers}:
    raise Quarantine("MISSING_OR_ALIASED_KEEPER_HOLD")
   observed={(c.source_sha256,c.source_length,c.source_count,c.source_head,
     c.revocation_fingerprint,c.revocation_identities) for c in claims}
   if (row["kind"]=="MATCH")!=(len(observed)==1):
    raise Quarantine("MISCLASSIFIED_SIGNED_READBACK_FORK_HOLD")
   if row["kind"]=="MATCH":
    c=claims[0]
    if c.source_count<old_count or not revoked.issubset(set(c.revocation_identities)):
     raise Quarantine("REVOKED_CUSTODY_RESURRECTION_OR_ROLLBACK_HOLD")
    if c.source_count==old_count and old_count and c.source_head!=old_head:
     raise Quarantine("HISTORICAL_SOURCE_TIP_FORK_HOLD")
    old_count=c.source_count;old_head=c.source_head;revoked=set(c.revocation_identities)
   else:forks+=1
   body={k:row[k] for k in ("index","previous","kind","claims")}
   if row["digest"]!=digest(body):raise Quarantine("READBACK_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_READBACK_LEDGER_HOLD")
 return len(rows),head,forks,epochs,nonces,revoked,old_count,old_head

class CustodyReadback:
 def __init__(self,path,keepers,operators,anchor,*,original_sha256,frozen_sha256):
  if (not isinstance(operators,(tuple,list)) or len(operators)!=2 or
     not all(isinstance(o,Operator) and o.enrollment_sha256==o.enrollment() for o in operators) or
     not isinstance(anchor,Anchor) or anchor.enrollment_sha256!=anchor.pin() or
     not valid_keepers(keepers,operators,anchor) or
     not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_sha256,frozen_sha256))):
   raise ValueError("untrusted immutable enrollment")
  self.path=Path(path);self.keepers=tuple(keepers);self.operators=tuple(operators)
  self.anchor=anchor;self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*MAX_LINE:raise Quarantine("READBACK_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<size:
   part=os.read(fd,min(65536,size-len(buf)))
   if not part:raise Quarantine("INTERRUPTED_READBACK_READ_HOLD")
   buf.extend(part)
  return bytes(buf)
 def _run(self,claims=None,copies=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,forks,epochs,nonces,revoked,old_count,old_tip=replay(
     self._read(fd),self.keepers,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:
    return hold("EXPECTED_READBACK_HEAD_FORK_HOLD",n,head,forks,len(revoked))
   if claims is None:
    return hold("PRESERVED_SIGNED_READBACK_FORK_HOLD" if forks else "LOCAL_READBACK_REPLAY_HOLD",n,head,forks,len(revoked))
   if expected_head is None:return hold("EXPECTED_READBACK_HEAD_REQUIRED_HOLD",n,head,forks,len(revoked))
   if n>=CAP:return hold("READBACK_CAPACITY_HOLD",n,head,forks,len(revoked))
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(
    valid_claim(c,self.keepers,self.original,self.frozen) for c in claims):
    return hold("TWO_VALID_SIGNED_KEEPER_RECEIPTS_REQUIRED_HOLD",n,head,forks,len(revoked))
   if {c.identity for c in claims}!={k.identity for k in self.keepers}:
    return hold("TWO_SEPARATE_KEEPER_IDENTITIES_REQUIRED_HOLD",n,head,forks,len(revoked))
   if claims[0].nonce==claims[1].nonce or any(
    (c.identity,c.epoch) in epochs or c.nonce in nonces for c in claims):
    return hold("CONSUMED_READBACK_CHALLENGE_HOLD",n,head,forks,len(revoked))
   if not isinstance(copies,(tuple,list)) or len(copies)!=2:
    return hold("TWO_EXACT_SOURCE_READBACKS_REQUIRED_HOLD",n,head,forks,len(revoked))
   states=[]
   for c,data in zip(claims,copies):
    try:state=source_state(data,self.operators,self.anchor,self.original,self.frozen)
    except Quarantine as e:return hold(e.code,n,head,forks,len(revoked))
    actual=(state[0],state[1],state[2],state[3],state[5],state[4])
    claim_tuple=(c.source_sha256,c.source_length,c.source_count,c.source_head,
      c.revocation_fingerprint,c.revocation_identities)
    if actual!=claim_tuple:
     return hold("SIGNED_SOURCE_BYTE_OR_REVOCATION_FORK_HOLD",n,head,forks,len(revoked))
    states.append(state)
   match=states[0][:6]==states[1][:6]
   if match and (states[0][2]<old_count or not revoked.issubset(set(states[0][4]))):
    return hold("SOURCE_ROLLBACK_OR_REVOKED_IDENTITY_RESURRECTION_HOLD",n,head,forks,len(revoked))
   if match and old_count:
    for data in copies:
     lines=data[:-1].split(b"\n")
     if len(lines)<old_count or json.loads(lines[old_count-1])["digest"]!=old_tip:
      return hold("HISTORICAL_SIGNED_SOURCE_PREFIX_FORK_HOLD",n,head,forks,len(revoked))
   kind="MATCH" if match else "FORK"
   body={"index":n,"previous":head,"kind":kind,
     "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()}
       for c in sorted(claims,key=lambda c:c.identity)]}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>MAX_LINE:return hold("INVALID_READBACK_LINE_HOLD",n,head,forks,len(revoked))
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_READBACK_WRITE_HOLD",n,head,forks,len(revoked))
   os.fsync(fd)
   return hold("PRESERVED_SIGNED_READBACK_FORK_HOLD" if kind=="FORK" else
     "SYNTHETIC_KEEPER_PARITY_CUSTODY_UNPROVEN_HOLD",
     n+1,row["digest"],forks+int(kind=="FORK"),len(states[0][4]) if match else len(revoked))
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def record(self,claims,copies,*,expected_head):
  return self._run(claims,copies,expected_head=expected_head)
