"""AETHER-508 — TLS readback separation and claimed external-anchor qualification.

The real_tls_get function can acquire HTTPS bytes with OS TLS hostname checks.
Offline fixtures use a separate transport class and may NEVER be promoted to
independent custody. No automated network calls in hosted tests.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
import fcntl, json, os, re, socket, ssl, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"507"))
from challenge import scan as scan507, Witness, MAX_SOURCE, ZERO, GAPS

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
LINE_MAX=8192
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()
def result(code,records=0,tip=ZERO,conflicts=0,real_tls_count=0):
 return {"phase":"AETHER-508","classification":code,"records":records,
   "ledger_tip":tip,"conflicts":conflicts,
   "real_tls_observations_in_this_attempt":real_tls_count,
   "verified_independent_external_retention":False,
   "independent_administrators":0,"accepted_witnesses":0,
   "original_444_zip_observed":False,"unresolved_evidence_gaps":list(GAPS),
   "recovery_authorized":False,"historical_repair_authorized":False,
   "authority":"HOLD"}
class Quarantine(Exception):
 def __init__(self,code):super().__init__(code);self.code=code
@dataclass(frozen=True)
class Endpoint:
 witness_id:str
 hostname:str
 path:str
 expected_sha256:str
 def valid(self):
  return (isinstance(self.witness_id,str) and bool(self.witness_id)
   and isinstance(self.hostname,str) and re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,251}[a-z0-9]",self.hostname) is not None
   and isinstance(self.path,str) and self.path.startswith("/") and
   not any(c in self.path for c in ("\r","\n","#","?","\\"))
   and isinstance(self.expected_sha256,str) and HEX.fullmatch(self.expected_sha256) is not None)
@dataclass(frozen=True)
class Observation:
 witness_id:str
 hostname:str
 path:str
 payload:bytes
 transport:str
 tls_verified:bool
 status:int
 redirect:bool
 proxy:bool
 def evidence(self):
  return {"witness_id":self.witness_id,"hostname":self.hostname,"path":self.path,
   "sha256":sha256(self.payload).hexdigest(),"bytes":len(self.payload),
   "transport":self.transport,"tls_verified":self.tls_verified,
   "status":self.status,"redirect":self.redirect,"proxy":self.proxy}
def fixture(endpoint,payload,**changes):
 """Explicitly untrusted fixture; never labels observations real TLS."""
 r=Observation(endpoint.witness_id,endpoint.hostname,endpoint.path,payload,
     "INJECTED_FIXTURE",False,200,False,False)
 return Observation(**{**r.__dict__,**{k:v for k,v in changes.items() if k not in ("transport","tls_verified")}})

def real_tls_get(endpoint,*,timeout=5.0,max_bytes=MAX_SOURCE):
 """Opt-in real OS TLS; strict HTTPS/443, no redirects, no proxy or chunking.

    This is network observation only, not independent custody attestation.
    No HTTP credentials, DNS fallback, auto-redirect or response decompression.
 """
 if not isinstance(endpoint,Endpoint) or not endpoint.valid():
  raise Quarantine("INVALID_PINNED_ENDPOINT_HOLD")
 if not isinstance(timeout,(int,float)) or not 0<timeout<=15:
  raise Quarantine("INVALID_NETWORK_TIMEOUT_HOLD")
 if not isinstance(max_bytes,int) or not 0<max_bytes<=MAX_SOURCE:
  raise Quarantine("INVALID_NETWORK_BUDGET_HOLD")
 host=endpoint.hostname
 request=("GET "+endpoint.path+" HTTP/1.1\r\nHost: "+host+
       "\r\nAccept: application/octet-stream\r\nAccept-Encoding: identity"+
       "\r\nConnection: close\r\n\r\n").encode("ascii")
 try:
  context=ssl.create_default_context()
  context.check_hostname=True;context.verify_mode=ssl.CERT_REQUIRED
  with socket.create_connection((host,443),timeout=timeout) as raw:
   with context.wrap_socket(raw,server_hostname=host) as tls:
    tls.settimeout(timeout);tls.sendall(request)
    recv=bytearray()
    while b"\r\n\r\n" not in recv:
     block=tls.recv(4096)
     if not block:raise Quarantine("INCOMPLETE_TLS_HTTP_HEADERS_HOLD")
     recv.extend(block)
     if len(recv)>16384:raise Quarantine("OVERSIZE_HTTP_HEADERS_HOLD")
    headers,body=bytes(recv).split(b"\r\n\r\n",1)
    lines=headers.split(b"\r\n")
    if lines[0]!=b"HTTP/1.1 200 OK" and lines[0]!=b"HTTP/1.0 200 OK":
     raise Quarantine("TLS_HTTP_STATUS_OR_REDIRECT_HOLD")
    pairs=[]
    for line in lines[1:]:
     if b":" not in line:raise Quarantine("MALFORMED_HTTP_HEADER_HOLD")
     k,v=line.split(b":",1)
     pairs.append((k.lower().strip(),v.strip()))
    if any(k in (b"transfer-encoding",b"content-encoding",b"location") for k,v in pairs):
     raise Quarantine("UNSUPPORTED_HTTP_TRANSFER_OR_REDIRECT_HOLD")
    lengths=[v for k,v in pairs if k==b"content-length"]
    if len(lengths)!=1 or not lengths[0].isdigit():
     raise Quarantine("EXACT_CONTENT_LENGTH_REQUIRED_HOLD")
    expected_len=int(lengths[0])
    if expected_len<1 or expected_len>max_bytes:raise Quarantine("TLS_PAYLOAD_BUDGET_HOLD")
    if len(body)>expected_len:raise Quarantine("TLS_LENGTH_MISMATCH_HOLD")
    while len(body)<expected_len:
     chunk=tls.recv(min(65536,expected_len-len(body)))
     if not chunk:raise Quarantine("TRUNCATED_TLS_PAYLOAD_HOLD")
     body+=chunk
    if len(body)!=expected_len:raise Quarantine("TLS_LENGTH_MISMATCH_HOLD")
    if sha256(body).hexdigest()!=endpoint.expected_sha256:
     raise Quarantine("EXTERNAL_BYTE_SHA256_MISMATCH_HOLD")
    return Observation(endpoint.witness_id,host,endpoint.path,body,"OS_TLS_VERIFIED",True,200,False,False)
 except Quarantine:raise
 except (OSError,ssl.SSLError,UnicodeError,ValueError) as e:
  raise Quarantine("TLS_SOCKET_OR_CERTIFICATE_FAILURE_HOLD") from e

def check_source(data,witnesses,artifact,original,frozen):
 if not isinstance(data,bytes) or len(data)>MAX_SOURCE:raise Quarantine("WITNESS_LEDGER_BYTES_REQUIRED_HOLD")
 try:return scan507(data,witnesses,artifact,original,frozen)
 except Exception as e:raise Quarantine("INVALID_WITNESS_LEDGER_HISTORY_HOLD") from e

def scan_journal(data):
 if data and not data.endswith(b"\n"):raise Quarantine("INTERRUPTED_ACQUISITION_JOURNAL_HOLD")
 lines=data[:-1].split(b"\n") if data else []
 if len(lines)>CAP:raise Quarantine("ACQUISITION_CAPACITY_HOLD")
 head=ZERO;consumed=set();forks=0
 for i,line in enumerate(lines):
  if not line or len(line)>LINE_MAX:raise Quarantine("INVALID_ACQUISITION_RECORD_HOLD")
  try:
   row=json.loads(line)
   if canonical(row)!=line or set(row)!={"index","previous","nonce","kind","source_head","observations","digest"}:
    raise ValueError("fields")
   if type(row["index"]) is not int or row["index"]!=i:raise Quarantine("ACQUISITION_INDEX_FORK_HOLD")
   if row["previous"]!=head:raise Quarantine("ACQUISITION_PARENT_FORK_HOLD")
   if not isinstance(row["nonce"],str) or len(row["nonce"])<24 or row["nonce"] in consumed:
    raise Quarantine("CONSUMED_ACQUISITION_CHALLENGE_HOLD")
   if row["kind"] not in ("SIMULATED_PARITY","SIMULATED_FORK","TLS_OBSERVED_HOLD"):raise ValueError("kind")
   if not isinstance(row["observations"],list) or len(row["observations"])!=2:raise ValueError("observations")
   if not isinstance(row["source_head"],str) or HEX.fullmatch(row["source_head"]) is None:raise ValueError("source head")
   if row["digest"]!=digest({k:row[k] for k in ("index","previous","nonce","kind","source_head","observations")}):
    raise Quarantine("ACQUISITION_DIGEST_FORK_HOLD")
   if row["kind"]=="SIMULATED_FORK":forks+=1
   consumed.add(row["nonce"]);head=row["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_ACQUISITION_JOURNAL_HOLD")
 return len(lines),head,consumed,forks

class Admission:
 def __init__(self,path,witnesses,*,artifact_id,original_sha256,frozen_sha256):
  if (not isinstance(witnesses,(tuple,list)) or len(witnesses)!=2 or
     not all(isinstance(w,Witness) and w.enrollment_sha256==w.pin() for w in witnesses) or
     len({w.identity for w in witnesses})!=2 or len({w.public_key for w in witnesses})!=2 or
     type(artifact_id) is not int or artifact_id<1 or
     not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_sha256,frozen_sha256))):
   raise ValueError("immutable enrollment")
  self.path=Path(path);self.witnesses=tuple(witnesses)
  self.artifact=artifact_id;self.original=original_sha256;self.frozen=frozen_sha256
 def _file(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*LINE_MAX:raise Quarantine("ACQUISITION_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);buf=bytearray()
  while len(buf)<size:
   b=os.read(fd,min(65536,size-len(buf)))
   if not b:raise Quarantine("INTERRUPTED_ACQUISITION_READ_HOLD")
   buf.extend(b)
  return bytes(buf)
 def _operate(self,observations=None,endpoints=None,source=None,*,nonce=None,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if observations is not None else fcntl.LOCK_SH)
   n,head,consumed,forks=scan_journal(self._file(fd))
   if expected_head is not None and head!=expected_head:return result("EXPECTED_ACQUISITION_HEAD_FORK_HOLD",n,head,forks)
   if observations is None:return result("PRESERVED_ACQUISITION_FORK_HOLD" if forks else "LOCAL_ACQUISITION_REPLAY_HOLD",n,head,forks)
   if expected_head is None:return result("EXPECTED_ACQUISITION_ANCHOR_REQUIRED_HOLD",n,head,forks)
   if not isinstance(nonce,str) or len(nonce)<24 or nonce in consumed:return result("CONSUMED_ACQUISITION_CHALLENGE_HOLD",n,head,forks)
   if n>=CAP:return result("ACQUISITION_CAPACITY_HOLD",n,head,forks)
   if not isinstance(endpoints,(list,tuple)) or len(endpoints)!=2 or not all(isinstance(e,Endpoint) and e.valid() for e in endpoints):
    return result("TWO_PINNED_ENDPOINTS_REQUIRED_HOLD",n,head,forks)
   if (len({e.witness_id for e in endpoints})!=2 or len({e.hostname for e in endpoints})!=2
     or {e.witness_id for e in endpoints}!={w.identity for w in self.witnesses}):
    return result("ENDPOINT_MIRROR_OR_IDENTITY_ALIAS_HOLD",n,head,forks)
   if not isinstance(observations,(list,tuple)) or len(observations)!=2 or not all(isinstance(o,Observation) for o in observations):
    return result("TWO_TRANSPORT_OBSERVATIONS_REQUIRED_HOLD",n,head,forks)
   if not isinstance(source,bytes):return result("WITNESS_LEDGER_BYTES_REQUIRED_HOLD",n,head,forks)
   try:source_count,source_head,source_forks,*_=check_source(source,self.witnesses,self.artifact,self.original,self.frozen)
   except Quarantine as e:return result(e.code,n,head,forks)
   for e,o in zip(endpoints,observations):
    if (o.witness_id,o.hostname,o.path)!=(e.witness_id,e.hostname,e.path):
     return result("OBSERVATION_ENDPOINT_SUBSTITUTION_HOLD",n,head,forks)
    if not isinstance(o.payload,bytes) or not 0<len(o.payload)<=MAX_SOURCE:
     return result("INVALID_ACQUISITION_PAYLOAD_HOLD",n,head,forks)
    if sha256(o.payload).hexdigest()!=e.expected_sha256:
     return result("PINNED_EXTERNAL_DIGEST_FORK_HOLD",n,head,forks)
    if o.status!=200 or o.redirect or o.proxy:
     return result("UNTRUSTED_HTTP_REDIRECT_OR_PROXY_HOLD",n,head,forks)
   # An injected fixture cannot spoof the OS-TLS provenance class.
   if any(o.transport!="OS_TLS_VERIFIED" or o.tls_verified is not True for o in observations):
    kind="SIMULATED_PARITY" if observations[0].payload==observations[1].payload else "SIMULATED_FORK"
    real=0
   else:
    kind="TLS_OBSERVED_HOLD";real=2
   if observations[0].payload!=source or observations[1].payload!=source:
    kind="SIMULATED_FORK" if real==0 else "TLS_OBSERVED_HOLD"
   body={"index":n,"previous":head,"nonce":nonce,"kind":kind,
     "source_head":source_head,"observations":[o.evidence() for o in observations]}
   row={**body,"digest":digest(body)}
   line=canonical(row)+b"\n"
   if len(line)>LINE_MAX:return result("INVALID_ACQUISITION_RECORD_HOLD",n,head,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return result("INTERRUPTED_ACQUISITION_WRITE_HOLD",n,head,forks)
   os.fsync(fd)
   return result("PRESERVED_ACQUISITION_FORK_HOLD" if kind=="SIMULATED_FORK" else
     "REAL_TLS_OBSERVATION_CUSTODY_UNPROVEN_HOLD" if real else
     "SIMULATED_SOURCE_PARITY_CUSTODY_UNPROVEN_HOLD",n+1,row["digest"],forks+int(kind=="SIMULATED_FORK"),real)
  except Quarantine as e:return result(e.code)
  except (OSError,ValueError,TypeError,UnicodeError):
   return result("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def submit(self,observations,endpoints,source,*,nonce,expected_head):
  return self._operate(observations,endpoints,source,nonce=nonce,expected_head=expected_head)
