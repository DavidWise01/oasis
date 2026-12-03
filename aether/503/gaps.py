"""AETHER-503 — monotonic signed-disclosure replay and evidence-gap register.

A local register cannot independently attest remote custody. It retains every
unresolved evidence gap and records source fork evidence without repair.
"""
from pathlib import Path
from hashlib import sha256
import fcntl, json, os, re, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"502"))
from disclosure import Pin, replay as replay502, canonical, hashobj, ZERO, Quarantine as DisclosureQuarantine

CAP=512
LINE_MAX=8192
GAPS=(
  "ORIGINAL_444_ZIP_NOT_ACQUIRED",
  "EXTERNAL_CUSTODIAN_IDENTITY_UNVERIFIED",
  "INDEPENDENT_HISTORICAL_ANCHOR_UNVERIFIED",
  "EXTERNAL_SIGNED_READBACK_UNVERIFIED",
  "OS_SOCKET_AND_TLS_EXTERNAL_EVIDENCE_UNVERIFIED",
)
HEX=re.compile(r"^[0-9a-f]{64}$")
def hold(code, count=0, head=ZERO, forks=0):
 return {"phase":"AETHER-503","classification":code,"records":count,
  "head":head,"fork_disclosures":forks,"unresolved_evidence_gaps":list(GAPS),
  "external_source_observed":False,"independent_finality_verified":False,
  "accepted_witnesses":0,"recovery_authorized":False,
  "historical_repair_authorized":False,"authority":"HOLD"}
class Bad(Exception):
 def __init__(self,code):super().__init__(code);self.code=code

def scan_history(raw):
 if raw and not raw.endswith(b"\n"):raise Bad("INTERRUPTED_GAP_RECORD_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Bad("EVIDENCE_GAP_CAPACITY_HOLD")
 head=ZERO;previous_source_count=0;previous_source_head=ZERO;forks=0
 for index,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Bad("INVALID_GAP_RECORD_HOLD")
  try:
   r=json.loads(line)
   if canonical(r)!=line or set(r)!={"index","previous","source_count",
      "source_head","source_bytes_sha256","source_forks","evidence_gaps","digest"}:
    raise ValueError("record shape")
   if type(r["index"]) is not int or r["index"]!=index:raise Bad("GAP_HISTORY_INDEX_FORK_HOLD")
   if r["previous"]!=head:raise Bad("GAP_HISTORY_PARENT_FORK_HOLD")
   if (type(r["source_count"]) is not int or r["source_count"]<=previous_source_count
     or not isinstance(r["source_head"],str) or not HEX.fullmatch(r["source_head"])
     or not isinstance(r["source_bytes_sha256"],str) or not HEX.fullmatch(r["source_bytes_sha256"])
     or type(r["source_forks"]) is not int or r["source_forks"]<forks
     or r["evidence_gaps"]!=list(GAPS)):
    raise Bad("EVIDENCE_GAP_OR_SOURCE_ROLLBACK_HOLD")
   body={k:r[k] for k in r if k!="digest"}
   if r["digest"]!=hashobj(body):raise Bad("GAP_RECORD_DIGEST_FORK_HOLD")
   head=r["digest"];previous_source_count=r["source_count"]
   previous_source_head=r["source_head"];forks=r["source_forks"]
  except Bad:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Bad("CORRUPTED_GAP_LEDGER_HOLD")
 return len(lines),head,previous_source_count,previous_source_head,forks

class GapRegister:
 def __init__(self,path,pins,*,artifact_id,original_sha256,frozen_sha256):
  if (not isinstance(pins,(list,tuple)) or len(pins)!=2 or
      not all(isinstance(p,Pin) and p.enrollment_sha256==p.enrollment()
         for p in pins) or
      len({p.custodian for p in pins})!=2 or len({p.domain for p in pins})!=2 or
      len({p.public_key for p in pins})!=2 or
      type(artifact_id) is not int or artifact_id<1 or
      not all(isinstance(v,str) and HEX.fullmatch(v) for v in (original_sha256,frozen_sha256))):
   raise ValueError("invalid pinned custody setup")
  self.path=Path(path);self.pins=tuple(pins)
  self.artifact=artifact_id;self.original=original_sha256;self.frozen=frozen_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE_MAX:raise Bad("EVIDENCE_GAP_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<size:
   chunk=os.read(fd,min(65536,size-len(buf)))
   if not chunk:raise Bad("GAP_READ_INTERRUPTED_HOLD")
   buf.extend(chunk)
  return bytes(buf)
 def _run(self,disclosures=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if disclosures is not None else fcntl.LOCK_SH)
   count,head,old_source_count,old_source_head,forks=scan_history(self._read(fd))
   if expected_head is not None and expected_head!=head:
    return hold("EXPECTED_GAP_ANCHOR_FORK_HOLD",count,head,forks)
   if disclosures is None:
    return hold("RETAINED_SIGNED_FORK_AND_GAPS_HOLD" if forks else "LOCAL_EVIDENCE_GAPS_RETAINED_HOLD",count,head,forks)
   if expected_head is None:return hold("EXPECTED_GAP_ANCHOR_REQUIRED_HOLD",count,head,forks)
   if not isinstance(disclosures,bytes):return hold("DISCLOSURE_BYTES_REQUIRED_HOLD",count,head,forks)
   try:
    n,tip,consumed,nonces,source_forks=replay502(disclosures,self.pins,self.artifact,self.original,self.frozen)
   except DisclosureQuarantine:
    return hold("INVALID_SIGNED_SOURCE_DISCLOSURE_HOLD",count,head,forks)
   if n<=old_source_count:return hold("CONSUMED_SOURCE_REPLAY_OR_ROLLBACK_HOLD",count,head,forks)
   # Each new snapshot MUST contain a prior source record with the retained
   # source head at the exact old_source_count index.
   source_lines=disclosures[:-1].split(b"\n") if disclosures else []
   if old_source_count and (
      len(source_lines)<old_source_count or
      json.loads(source_lines[old_source_count-1])["digest"]!=old_source_head):
    return hold("SIGNED_DISCLOSURE_ANCESTRY_FORK_HOLD",count,head,forks)
   if source_forks<forks:return hold("FORK_DISCLOSURE_ERASURE_HOLD",count,head,forks)
   if count>=CAP:return hold("EVIDENCE_GAP_CAPACITY_HOLD",count,head,forks)
   # Both source identities must appear within authenticated signed disclosure records.
   identities={json.loads(line)["claim"]["custodian"] for line in source_lines}
   if identities!={p.custodian for p in self.pins}:
    return hold("TWO_SIGNED_CUSTODIAN_DISCLOSURES_REQUIRED_HOLD",count,head,forks)
   body={"index":count,"previous":head,"source_count":n,"source_head":tip,
     "source_bytes_sha256":sha256(disclosures).hexdigest(),
     "source_forks":source_forks,"evidence_gaps":list(GAPS)}
   row={**body,"digest":hashobj(body)}
   line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return hold("INVALID_GAP_RECORD_HOLD",count,head,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_GAP_WRITE_HOLD",count,head,forks)
   os.fsync(fd)
   return hold("RETAINED_SIGNED_FORK_AND_GAPS_HOLD" if source_forks else "GAP_SNAPSHOT_RETAINED_CUSTODY_UNPROVEN_HOLD",count+1,row["digest"],source_forks)
  except Bad as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):
   return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def record(self,disclosures,*,expected_head):return self._run(disclosures,expected_head=expected_head)
