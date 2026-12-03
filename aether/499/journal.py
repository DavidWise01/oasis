"""AETHER-499 — append-only prepare/commit receipt transaction qualification.

PREPARE is durable before COMMIT. Any orphaned PREPARE, interrupted line,
forked ancestry, or stale CAS head requires HOLD. No rewrite or auto-repair.
Advisory lock only; independently held finality remains unverified.
"""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import fcntl,json,os,re
HEX=re.compile(r"^[0-9a-f]{64}$")
ZERO="0"*64
CAPACITY=2048
MAX_LINE=8192
def canonical(v):
 return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def hold(code,events=0,commits=0,tip=ZERO):
 return dict(phase="AETHER-499",classification=code,events=events,commits=commits,
   tip=tip,independent_tip_readback=False,external_custody_verified=False,
   accepted_witnesses=0,recovery_authorized=False,historical_repair_authorized=False,
   authority="HOLD")
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Ticket:
    challenge_id:str
    original_zip_sha256:str
    frozen_head_sha256:str
    signed_receipt_sha256:str
    def payload(self):
     return dict(challenge_id=self.challenge_id,original_zip_sha256=self.original_zip_sha256,
      frozen_head_sha256=self.frozen_head_sha256,signed_receipt_sha256=self.signed_receipt_sha256)
def ticket_valid(t):
 return isinstance(t,Ticket) and isinstance(t.challenge_id,str) and len(t.challenge_id)>=16 and all(
  isinstance(v,str) and HEX.fullmatch(v) for v in
  (t.original_zip_sha256,t.frozen_head_sha256,t.signed_receipt_sha256))
def scan(data):
 if data and not data.endswith(b"\n"):raise Quarantine("INTERRUPTED_LINE_QUARANTINE_HOLD")
 rows=data[:-1].split(b"\n") if data else []
 if len(rows)>CAPACITY:raise Quarantine("CAPACITY_EXHAUSTED_HOLD")
 tip=ZERO;pending=None;commits=0;consumed=set()
 for index,line in enumerate(rows):
  if not line or len(line)>MAX_LINE:raise Quarantine("MALFORMED_RECORD_QUARANTINE_HOLD")
  try:
   r=json.loads(line)
   if canonical(r)!=line or set(r)!={"index","previous","kind","ticket","digest"}:
    raise ValueError("fields")
   if type(r["index"]) is not int or r["index"]!=index:
    raise Quarantine("HISTORICAL_INDEX_FORK_HOLD")
   if r["previous"]!=tip:raise Quarantine("HISTORICAL_HASH_FORK_HOLD")
   if r["kind"] not in ("PREPARE","COMMIT"):raise ValueError("kind")
   ticket=r["ticket"]
   if not isinstance(ticket,dict) or set(ticket)!={"challenge_id","original_zip_sha256","frozen_head_sha256","signed_receipt_sha256"}:
    raise ValueError("ticket")
   t=Ticket(**ticket)
   if not ticket_valid(t):raise ValueError("invalid ticket")
   body={k:r[k] for k in ("index","previous","kind","ticket")}
   if r["digest"]!=digest(body):raise Quarantine("RECORD_DIGEST_FORK_HOLD")
   if r["kind"]=="PREPARE":
    if pending is not None:raise Quarantine("NESTED_PREPARE_QUARANTINE_HOLD")
    if t.challenge_id in consumed:raise Quarantine("CONSUMED_CHALLENGE_REPLAY_HOLD")
    pending=t
   else:
    if pending is None or pending!=t:raise Quarantine("COMMIT_WITHOUT_PREPARE_HOLD")
    if t.challenge_id in consumed:raise Quarantine("CONSUMED_CHALLENGE_REPLAY_HOLD")
    consumed.add(t.challenge_id);pending=None;commits+=1
   tip=r["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("MALFORMED_RECORD_QUARANTINE_HOLD")
 return len(rows),commits,tip,pending,consumed

class Journal:
 def __init__(self,path):
  self.path=Path(path)
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAPACITY*MAX_LINE:raise Quarantine("CAPACITY_EXHAUSTED_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<size:
   block=os.read(fd,min(65536,size-len(data)))
   if not block:raise Quarantine("INTERRUPTED_READ_QUARANTINE_HOLD")
   data.extend(block)
  return bytes(data)
 def _open(self,exclusive):
  fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
  fcntl.flock(fd,fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
  return fd
 def observe(self,*,expected_tip=None,expected_commits=None):
  fd=None
  try:
   fd=self._open(False)
   events,commits,tip,pending,_=scan(self._read(fd))
   if expected_tip is not None and tip!=expected_tip:return hold("EXPECTED_FROZEN_TIP_FORK_HOLD",events,commits,tip)
   if expected_commits is not None and commits!=expected_commits:return hold("EXPECTED_COMMIT_COUNT_FORK_HOLD",events,commits,tip)
   if pending:return hold("ORPHANED_PREPARE_RECOVERY_QUARANTINE_HOLD",events,commits,tip)
   return hold("LOCAL_PREPARE_COMMIT_PARITY_CUSTODY_UNPROVEN_HOLD",events,commits,tip)
  except Quarantine as q:return hold(q.code)
  except (OSError,TypeError,ValueError):return hold("STORAGE_FAILURE_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def append_transaction(self,ticket,*,expected_tip,expected_commits,interrupt_after_prepare=False):
  if not ticket_valid(ticket):return hold("INVALID_SIGNED_RECEIPT_TICKET_HOLD")
  if not isinstance(expected_tip,str) or not HEX.fullmatch(expected_tip) or type(expected_commits) is not int or expected_commits<0:
   return hold("EXPECTED_TIP_REQUIRED_HOLD")
  fd=None
  try:
   fd=self._open(True)
   events,commits,tip,pending,consumed=scan(self._read(fd))
   if pending:return hold("ORPHANED_PREPARE_RECOVERY_QUARANTINE_HOLD",events,commits,tip)
   if tip!=expected_tip or commits!=expected_commits:return hold("STALE_TRANSACTION_SNAPSHOT_HOLD",events,commits,tip)
   if ticket.challenge_id in consumed:return hold("CONSUMED_CHALLENGE_REPLAY_HOLD",events,commits,tip)
   if events+2>CAPACITY:return hold("CAPACITY_EXHAUSTED_HOLD",events,commits,tip)
   for kind in ("PREPARE","COMMIT"):
    body=dict(index=events,previous=tip,kind=kind,ticket=ticket.payload())
    row=dict(body,digest=digest(body));line=canonical(row)+b"\n"
    if len(line)>MAX_LINE:return hold("MALFORMED_RECORD_QUARANTINE_HOLD",events,commits,tip)
    os.lseek(fd,0,os.SEEK_END)
    if os.write(fd,line)!=len(line):
     return hold("INTERRUPTED_WRITE_QUARANTINE_HOLD",events,commits,tip)
    os.fsync(fd);events+=1;tip=row["digest"]
    if kind=="PREPARE" and interrupt_after_prepare:
     return hold("ORPHANED_PREPARE_RECOVERY_QUARANTINE_HOLD",events,commits,tip)
   return hold("PREPARE_COMMIT_APPENDED_CUSTODY_UNPROVEN_HOLD",events,commits+1,tip)
  except Quarantine as q:return hold(q.code)
  except (OSError,TypeError,ValueError):return hold("STORAGE_FAILURE_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
