"""AETHER-540: bounded TLS acquisition plus signed 539 ancestry reconciliation.

Real HTTPS acquisition can establish authenticated transport, NOT independent
historical publication, archival administration or the original AETHER-444 ZIP.
Every possible authority decision is HOLD.
"""
import fcntl, hashlib, http.client, json, os, re, ssl, sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"539"))
from publication539 import replay as replay539, Publisher, GAPS, ZERO, canonical, digest, Quarantine

CAP=512
ROW_MAX=8192
SOURCE_MAX=CAP*16384
PAYLOAD_MAX=32768
HEX=re.compile(r"^[a-f0-9]{64}$")
COMMIT_RE=re.compile(r"^[a-f0-9]{40}$")
HOST="raw.githubusercontent.com"

def hold(reason,n=0,head=ZERO,disputes=0,high=0,observed=0):
 return {"phase":"AETHER-540","classification":reason,"records":n,"head":head,
  "retained_disputes":disputes,"retained_highwater":high,
  "tls_readbacks_observed":observed,
  "historical_external_publications_verified":0,
  "independently_administered_enrollments":0,
  "externally_anchored_finality":False,
  "original_444_zip_observed":False,"accepted_witnesses":0,
  "unresolved_evidence_gaps":list(GAPS),"recovery_authorized":False,
  "historical_repair_authorized":False,"authority":"HOLD"}

@dataclass(frozen=True)
class Observation:
 url:str
 body_sha256:str
 body_length:int
 leaf_der_sha256:str
 tls_version:str
 http_status:int
 # This describes authenticated TLS transport only, not trusted historic custody.
 transport_verified:bool

def immutable_url(owner,repo,commit,path):
 if not all(isinstance(x,str) for x in (owner,repo,commit,path)):
  raise Quarantine("INVALID_540_URL_PARTS_HOLD")
 if (not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",owner) or
     not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",repo) or
     not COMMIT_RE.fullmatch(commit) or
     not path or len(path)>1024 or
     any(part in ("", ".", "..") for part in path.split("/")) or
     not re.fullmatch(r"[A-Za-z0-9_.\-/]{1,1024}",path)):
  raise Quarantine("UNPINNED_OR_UNSAFE_540_SOURCE_HOLD")
 return f"https://{HOST}/{owner}/{repo}/{commit}/{path}"

def _path(url):
 if not isinstance(url,str) or len(url)>2048:
  raise Quarantine("INVALID_540_HTTPS_URL_HOLD")
 try:parts=urlsplit(url)
 except ValueError as e:raise Quarantine("INVALID_540_HTTPS_URL_HOLD") from e
 if (parts.scheme!="https" or parts.hostname!=HOST or
     parts.port not in (None,443) or parts.username is not None or
     parts.password is not None or parts.query or parts.fragment or
     parts.netloc not in (HOST,HOST+":443")):
  raise Quarantine("UNTRUSTED_540_TRANSPORT_ORIGIN_HOLD")
 path=parts.path.lstrip("/")
 segments=path.split("/",3)
 if (len(segments)!=4 or not COMMIT_RE.fullmatch(segments[2]) or
    any(s in ("",".","..") for s in segments[3].split("/")) or
    not re.fullmatch(r"[A-Za-z0-9_.\-/]{1,1024}",segments[3])):
  raise Quarantine("UNPINNED_540_COMMIT_OR_PATH_HOLD")
 return "/"+path

def acquire(url,expected_sha256,*,timeout=10,max_bytes=PAYLOAD_MAX):
 """Read exact commit-pinned GitHub source with system CA, SNI and no redirects.

 Network and failures are classified, not transmuted into historical authority.
 """
 try:
  path=_path(url)
  if not isinstance(expected_sha256,str) or not HEX.fullmatch(expected_sha256):
   raise Quarantine("MISSING_PREDECLARED_540_DIGEST_HOLD")
  if not isinstance(max_bytes,int) or not 0<max_bytes<=PAYLOAD_MAX:
   raise Quarantine("UNBOUNDED_540_READBACK_HOLD")
  if not isinstance(timeout,(int,float)) or not 0<timeout<=30:
   raise Quarantine("UNBOUNDED_540_TIMEOUT_HOLD")
  context=ssl.create_default_context()
  context.verify_mode=ssl.CERT_REQUIRED
  context.check_hostname=True
  context.minimum_version=ssl.TLSVersion.TLSv1_2
  conn=http.client.HTTPSConnection(HOST,443,timeout=timeout,context=context)
  try:
   conn.connect()
   if conn.sock is None:raise Quarantine("540_TLS_SOCKET_MISSING_HOLD")
   leaf=conn.sock.getpeercert(binary_form=True)
   version=conn.sock.version()
   if not isinstance(leaf,bytes) or not leaf or version not in ("TLSv1.2","TLSv1.3"):
    raise Quarantine("540_TLS_EVIDENCE_MISSING_HOLD")
   conn.request("GET",path,headers={"Accept-Encoding":"identity","User-Agent":"AETHER-540-source-readback/1","Connection":"close"})
   response=conn.getresponse()
   if response.status!=200:
    raise Quarantine("540_HTTP_NON_200_OR_REDIRECT_HOLD")
   if response.getheader("Content-Encoding","identity").lower() not in ("identity",""):
    raise Quarantine("540_ENCODED_RESPONSE_HOLD")
   raw=response.read(max_bytes+1)
   if len(raw)>max_bytes or not raw:raise Quarantine("540_BODY_SIZE_HOLD")
   if response.getheader("Content-Length") is not None:
    try:
     if int(response.getheader("Content-Length"))!=len(raw):
      raise Quarantine("540_BODY_LENGTH_FORK_HOLD")
    except ValueError as e:raise Quarantine("540_INVALID_CONTENT_LENGTH_HOLD") from e
   observed=hashlib.sha256(raw).hexdigest()
   if observed!=expected_sha256:raise Quarantine("540_PINNED_SOURCE_HASH_MISMATCH_HOLD")
   return Observation(url,observed,len(raw),hashlib.sha256(leaf).hexdigest(),version,200,True),raw
  finally:conn.close()
 except Quarantine:raise
 except (OSError,ssl.SSLError,http.client.HTTPException,UnicodeError,ValueError) as e:
  raise Quarantine("540_TLS_OR_NETWORK_UNOBSERVED_HOLD") from e

def source_state(raw,publishers,pin,original,frozen):
 if not isinstance(raw,bytes) or not 0<len(raw)<=SOURCE_MAX:
  raise Quarantine("EXACT_539_SIGNED_SOURCE_REQUIRED_HOLD")
 try:n,head,disputes,*_=replay539(raw,publishers,pin,original,frozen)
 except Exception as e:raise Quarantine("INVALID_SIGNED_539_ANCESTRY_HOLD") from e
 return hashlib.sha256(raw).hexdigest(),n,head,disputes

def checkpoint_at(raw,n):
 if type(n) is not int or n<1:raise Quarantine("INVALID_540_CHECKPOINT_COUNT_HOLD")
 lines=raw[:-1].split(b"\n")
 if n>len(lines):raise Quarantine("540_CHECKPOINT_OUT_OF_RANGE_HOLD")
 try:return json.loads(lines[n-1])["digest"]
 except (ValueError,TypeError,KeyError) as e:raise Quarantine("INVALID_540_CHECKPOINT_ROW_HOLD") from e

def replay(raw):
 if raw and not raw.endswith(b"\n"):raise Quarantine("TRUNCATED_540_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("540_CAPACITY_HOLD")
 head=ZERO;high=0;anchor=ZERO;disputes=0;used=set()
 for index,line in enumerate(lines):
  try:
   if not line or len(line)>ROW_MAX:raise Quarantine("540_INVALID_JOURNAL_ROW_HOLD")
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","nonce","source","checkpoint_count","checkpoint_digest","observations","kind","digest"}:
    raise ValueError("shape")
   if type(row["index"]) is not int or row["index"]!=index:raise Quarantine("540_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("540_PARENT_FORK_HOLD")
   nonce=row["nonce"]
   if not isinstance(nonce,str) or len(nonce)<24 or nonce in used:
    raise Quarantine("REPLAYED_HISTORICAL_540_NONCE_HOLD")
   used.add(nonce)
   src=row["source"]
   if not isinstance(src,dict) or set(src)!={"sha256","count","head","disputes"}:raise ValueError("source")
   if not isinstance(row["observations"],list) or len(row["observations"])!=2:raise ValueError("observations")
   obs=row["observations"]
   for item in obs:
    if not isinstance(item,dict) or set(item)!={"url","body_sha256","body_length","leaf_der_sha256","tls_version","http_status","transport_verified"}:
     raise ValueError("observation")
    _path(item["url"])
    if (not all(isinstance(item[k],str) and HEX.fullmatch(item[k]) for k in ("body_sha256","leaf_der_sha256"))
        or type(item["body_length"]) is not int or not 0<item["body_length"]<=PAYLOAD_MAX
        or item["tls_version"] not in ("TLSv1.2","TLSv1.3")
        or item["http_status"]!=200 or item["transport_verified"] is not True):
     raise ValueError("bad observation")
   if obs[0]["url"]==obs[1]["url"]:raise Quarantine("540_DUPLICATE_ACQUISITION_URL_HOLD")
   same=obs[0]["body_sha256"]==obs[1]["body_sha256"]
   if row["kind"]!=("MIRROR" if same else "DISPUTE"):
    raise Quarantine("MISCLASSIFIED_540_DISPUTE_HOLD")
   c=row["checkpoint_count"];cp=row["checkpoint_digest"]
   if type(c) is not int or not 0<c<=CAP or not isinstance(cp,str) or not HEX.fullmatch(cp):
    raise ValueError("checkpoint")
   if c<high or (c==high and high and cp!=anchor):
    raise Quarantine("HISTORICAL_540_CHECKPOINT_ROLLBACK_HOLD")
   high=c;anchor=cp;disputes+=int(not same)
   body={k:row[k] for k in ("index","previous","nonce","source","checkpoint_count","checkpoint_digest","observations","kind")}
   if row["digest"]!=digest(body):raise Quarantine("540_DIGEST_FORK_HOLD")
   head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError):
   raise Quarantine("CORRUPTED_540_JOURNAL_HOLD")
 return len(lines),head,disputes,high,anchor,used

class AcquisitionLedger:
 def __init__(self,path,publishers,*,original_zip_pin,frozen_sha256):
  if (not isinstance(publishers,(list,tuple)) or len(publishers)!=2 or
      not all(isinstance(p,Publisher) and p.enrollment_sha256==p.enrollment() for p in publishers) or
      len({p.identity for p in publishers})!=2 or len({p.public_key for p in publishers})!=2 or
      not all(isinstance(s,str) and HEX.fullmatch(s) for s in (original_zip_pin,frozen_sha256))):
   raise ValueError("bad enrollment")
  self.path=Path(path);self.publishers=tuple(publishers)
  self.pin=digest(sorted(p.enrollment_sha256 for p in publishers))
  self.original=original_zip_pin;self.frozen=frozen_sha256
 def _read(self,fd):
  n=os.fstat(fd).st_size
  if n>CAP*ROW_MAX:raise Quarantine("540_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<n:
   part=os.read(fd,min(65536,n-len(buf)))
   if not part:raise Quarantine("INTERRUPTED_540_READ_HOLD")
   buf.extend(part)
  return bytes(buf)
 def _run(self,source=None,observations=None,nonce=None,count=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if source is not None else fcntl.LOCK_SH)
   n,head,disputes,high,anchor,used=replay(self._read(fd))
   if expected_head is not None and expected_head!=head:
    return hold("STALE_540_HEAD_HOLD",n,head,disputes,high)
   if source is None:return hold("RETAINED_540_DISPUTE_HOLD" if disputes else "LOCAL_540_REPLAY_HOLD",n,head,disputes,high)
   if expected_head is None:return hold("540_EXPECTED_HEAD_REQUIRED_HOLD",n,head,disputes,high)
   if n>=CAP:return hold("540_CAPACITY_HOLD",n,head,disputes,high)
   if not isinstance(nonce,str) or len(nonce)<24 or nonce in used:return hold("REPLAYED_540_NONCE_HOLD",n,head,disputes,high)
   s=source_state(source,self.publishers,self.pin,self.original,self.frozen)
   if type(count) is not int or not 0<count<=s[1]:return hold("INVALID_540_CHECKPOINT_COUNT_HOLD",n,head,disputes,high)
   cp=checkpoint_at(source,count)
   if high and (s[1]<high or checkpoint_at(source,high)!=anchor):
    return hold("540_HISTORICAL_SOURCE_ROLLBACK_HOLD",n,head,disputes,high)
   if not isinstance(observations,(list,tuple)) or len(observations)!=2 or not all(isinstance(o,Observation) for o in observations):
    return hold("TWO_540_AUTHENTICATED_READBACKS_REQUIRED_HOLD",n,head,disputes,high)
   o=list(observations)
   if o[0].url==o[1].url:return hold("540_DUPLICATE_ACQUISITION_URL_HOLD",n,head,disputes,high)
   for item in o:
    try:_path(item.url)
    except Quarantine as e:return hold(e.code,n,head,disputes,high)
    if (not item.transport_verified or item.http_status!=200
       or item.tls_version not in ("TLSv1.2","TLSv1.3")
       or not all(isinstance(v,str) and HEX.fullmatch(v) for v in (item.body_sha256,item.leaf_der_sha256))
       or type(item.body_length) is not int or not 0<item.body_length<=PAYLOAD_MAX):
     return hold("540_UNAUTHENTICATED_TRANSPORT_CLAIM_HOLD",n,head,disputes,high)
   same=o[0].body_sha256==o[1].body_sha256
   body={"index":n,"previous":head,"nonce":nonce,
    "source":{"sha256":s[0],"count":s[1],"head":s[2],"disputes":s[3]},
    "checkpoint_count":count,"checkpoint_digest":cp,
    "observations":[x.__dict__ for x in o],"kind":"MIRROR" if same else "DISPUTE"}
   row={**body,"digest":digest(body)};line=canonical(row)+b"\n"
   if len(line)>ROW_MAX:return hold("540_ROW_OVER_BUDGET_HOLD",n,head,disputes,high)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_540_WRITE_HOLD",n,head,disputes,high)
   os.fsync(fd)
   return hold("RETAINED_540_DISPUTE_HOLD" if not same else "TLS_SOURCE_READBACK_NOT_CUSTODY_HOLD",
    n+1,row["digest"],disputes+int(not same),count,2)
  except Quarantine as e:return hold(e.code)
  except (OSError,TypeError,ValueError,KeyError,UnicodeError):return hold("540_STORAGE_OR_INPUT_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._run(expected_head=expected_head)
 def consume(self,source,observations,nonce,count,*,expected_head):
  return self._run(source,observations,nonce,count,expected_head=expected_head)
