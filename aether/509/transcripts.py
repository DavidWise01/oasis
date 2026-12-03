"""AETHER-509 — signed TLS capture transcripts and provenance-gated local custody HOLD.

The transport function is opt-in, uses OS TLS checks, and records the DER
certificate SHA-256, but TLS does NOT prove independent administration.
All tests are offline synthetic fixtures. Never grant custody or recovery.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl,json,os,re,socket,ssl,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"508"))
from tls_boundary import Endpoint,scan_journal,GAPS,ZERO

HEX=re.compile(r"^[0-9a-f]{64}$")
CAP=512
MAX_LINE=16384
MAX_BYTES=2*1024*1024
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):return sha256(canonical(x)).hexdigest()
def hold(code,records=0,tip=ZERO,forks=0):
 return {"phase":"AETHER-509","classification":code,
  "records":records,"head":tip,"historical_forks":forks,
  "live_tls_network_acquisitions_in_tests":0,
  "operator_independence_verified":False,
  "historical_external_retention_verified":False,
  "original_444_zip_observed":False,
  "unresolved_evidence_gaps":list(GAPS),
  "accepted_witnesses":0,"authority":"HOLD",
  "recovery_authorized":False,"historical_repair_authorized":False}
class Quarantine(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
@dataclass(frozen=True)
class Operator:
 identity:str
 claimed_administrator:str
 key_id:str
 public_key:bytes
 enrollment_sha256:str
 def enrollment(self):
  return digest({"protocol":"AETHER-509-ENROLL-v1","identity":self.identity,
   "claimed_administrator":self.claimed_administrator,"key_id":self.key_id,
   "public_key":self.public_key.hex()})
@dataclass(frozen=True)
class Capture:
 identity:str
 hostname:str
 path:str
 certificate_sha256:str
 content_sha256:str
 length:int
 provenance:str
 http_status:int
 redirect:bool
 proxy:bool
 def payload(self):
  return {"identity":self.identity,"hostname":self.hostname,"path":self.path,
   "certificate_sha256":self.certificate_sha256,
   "content_sha256":self.content_sha256,"length":self.length,
   "provenance":self.provenance,"http_status":self.http_status,
   "redirect":self.redirect,"proxy":self.proxy}
@dataclass(frozen=True)
class SignedClaim:
 identity:str
 key_id:str
 epoch:str
 nonce:str
 original_zip_sha256:str
 frozen_head_sha256:str
 acquisition_tip:str
 acquisition_records:int
 transcript_sha256:str
 signature:bytes
 def payload(self):
  return {"protocol":"AETHER-509-SIGNED-TRANSCRIPT-v1",
    "identity":self.identity,"key_id":self.key_id,"epoch":self.epoch,
    "nonce":self.nonce,"original_zip_sha256":self.original_zip_sha256,
    "frozen_head_sha256":self.frozen_head_sha256,
    "acquisition_tip":self.acquisition_tip,
    "acquisition_records":self.acquisition_records,
    "transcript_sha256":self.transcript_sha256}

def validate_operators(operators):
 return (isinstance(operators,(tuple,list)) and len(operators)==2
  and all(isinstance(o,Operator) and
    all(isinstance(x,str) and bool(x.strip()) for x in
     (o.identity,o.claimed_administrator,o.key_id)) and
    isinstance(o.public_key,bytes) and len(o.public_key)==32 and
    o.enrollment_sha256==o.enrollment() for o in operators)
  and all(getattr(operators[0],f)!=getattr(operators[1],f) for f in
   ("identity","key_id","public_key")))

def verify_signed(c,operators,original,frozen):
 if not isinstance(c,SignedClaim):return False
 op=next((x for x in operators if x.identity==c.identity),None)
 if op is None or op.key_id!=c.key_id:return False
 if (not isinstance(c.epoch,str) or len(c.epoch)<8 or
  not isinstance(c.nonce,str) or len(c.nonce)<24 or
  c.original_zip_sha256!=original or c.frozen_head_sha256!=frozen or
  not isinstance(c.acquisition_tip,str) or HEX.fullmatch(c.acquisition_tip) is None or
  type(c.acquisition_records) is not int or c.acquisition_records<0 or
  not isinstance(c.transcript_sha256,str) or HEX.fullmatch(c.transcript_sha256) is None):
  return False
 try:
  from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
  from cryptography.exceptions import InvalidSignature
  Ed25519PublicKey.from_public_bytes(op.public_key).verify(c.signature,canonical(c.payload()))
  return True
 except (InvalidSignature,ValueError,TypeError,AttributeError):
  return False

def synthetic_capture(endpoint,body,cert_der=b"synthetic certificate"):
 """A declared fixture; never returns an OS TLS provenance marker."""
 return Capture(endpoint.witness_id,endpoint.hostname,endpoint.path,
    sha256(cert_der).hexdigest(),sha256(body).hexdigest(),len(body),
    "INJECTED_FIXTURE",200,False,False)

def tls_capture(endpoint,*,expected_cert_sha256,timeout=5,max_bytes=MAX_BYTES):
 """Opt-in direct HTTPS capture with OS trust verification and exact byte pin.

 The peer cert fingerprint is a transport property, NOT independent custody.
 No network execution occurs during tests. Strict HTTP/1.x, no redirects.
 """
 if not isinstance(endpoint,Endpoint) or not endpoint.valid():
  raise Quarantine("INVALID_TLS_ENDPOINT_HOLD")
 if not isinstance(expected_cert_sha256,str) or HEX.fullmatch(expected_cert_sha256) is None:
  raise Quarantine("PINNED_CERTIFICATE_DIGEST_REQUIRED_HOLD")
 if not isinstance(timeout,(int,float)) or not 0<timeout<=15:
  raise Quarantine("INVALID_TIMEOUT_HOLD")
 if type(max_bytes) is not int or not 0<max_bytes<=MAX_BYTES:
  raise Quarantine("INVALID_PAYLOAD_LIMIT_HOLD")
 host=endpoint.hostname
 req=("GET "+endpoint.path+" HTTP/1.1\r\nHost: "+host+"\r\n"
       "Accept: application/octet-stream\r\nAccept-Encoding: identity\r\n"
       "Connection: close\r\n\r\n").encode("ascii")
 try:
  ctx=ssl.create_default_context()
  ctx.check_hostname=True;ctx.verify_mode=ssl.CERT_REQUIRED
  with socket.create_connection((host,443),timeout=timeout) as sock:
   with ctx.wrap_socket(sock,server_hostname=host) as tls:
    tls.settimeout(timeout)
    cert=tls.getpeercert(binary_form=True)
    if not cert or sha256(cert).hexdigest()!=expected_cert_sha256:
     raise Quarantine("TLS_PEER_CERTIFICATE_PIN_FORK_HOLD")
    tls.sendall(req);recv=bytearray()
    while b"\r\n\r\n" not in recv:
     block=tls.recv(4096)
     if not block:raise Quarantine("TRUNCATED_TLS_HEADERS_HOLD")
     recv.extend(block)
     if len(recv)>16384:raise Quarantine("TLS_HEADERS_OVER_BUDGET_HOLD")
    header,body=bytes(recv).split(b"\r\n\r\n",1)
    rows=header.split(b"\r\n")
    if rows[0] not in (b"HTTP/1.1 200 OK",b"HTTP/1.0 200 OK"):
     raise Quarantine("UNEXPECTED_TLS_HTTP_STATUS_HOLD")
    headers=[]
    for row in rows[1:]:
     if b":" not in row:raise Quarantine("MALFORMED_TLS_HTTP_HEADERS_HOLD")
     k,v=row.split(b":",1);headers.append((k.lower().strip(),v.strip()))
    if any(k in (b"location",b"transfer-encoding",b"content-encoding") for k,v in headers):
     raise Quarantine("REDIRECT_OR_TRANSFER_ENCODING_HOLD")
    lengths=[v for k,v in headers if k==b"content-length"]
    if len(lengths)!=1 or not lengths[0].isdigit():
     raise Quarantine("EXACT_TLS_CONTENT_LENGTH_REQUIRED_HOLD")
    needed=int(lengths[0])
    if not 0<needed<=max_bytes or len(body)>needed:
     raise Quarantine("TLS_LENGTH_OR_BUDGET_HOLD")
    while len(body)<needed:
     b=tls.recv(min(65536,needed-len(body)))
     if not b:raise Quarantine("TRUNCATED_TLS_BODY_HOLD")
     body+=b
    if sha256(body).hexdigest()!=endpoint.expected_sha256:
     raise Quarantine("TLS_CONTENT_HASH_FORK_HOLD")
    return Capture(endpoint.witness_id,host,endpoint.path,sha256(cert).hexdigest(),
       sha256(body).hexdigest(),len(body),"OS_TLS_OBSERVED",200,False,False),body
 except Quarantine:raise
 except (OSError,ValueError,TypeError,ssl.SSLError) as e:
  raise Quarantine("TLS_SOCKET_OR_CERTIFICATE_FAILURE_HOLD") from e

def scan(raw,operators,original,frozen):
 if raw and not raw.endswith(b"\n"):raise Quarantine("INTERRUPTED_TRANSCRIPT_JOURNAL_HOLD")
 lines=raw[:-1].split(b"\n") if raw else []
 if len(lines)>CAP:raise Quarantine("TRANSCRIPT_CAPACITY_HOLD")
 head=ZERO;epochs=set();nonces=set();forks=0
 for i,line in enumerate(lines):
  if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_TRANSCRIPT_RECORD_HOLD")
  try:
   r=json.loads(line)
   if canonical(r)!=line or set(r)!={"index","previous","kind","captures","claims","digest"}:raise ValueError("fields")
   if type(r["index"]) is not int or r["index"]!=i:raise Quarantine("TRANSCRIPT_INDEX_FORK_HOLD")
   if r["previous"]!=head:raise Quarantine("TRANSCRIPT_PARENT_FORK_HOLD")
   if r["kind"] not in ("FIXTURE_PARITY","TLS_OBSERVATION","FORK"):raise ValueError("kind")
   if not isinstance(r["claims"],list) or len(r["claims"])!=2 or not isinstance(r["captures"],list) or len(r["captures"])!=2:
    raise ValueError("array")
   claims=[]
   for item in r["claims"]:
    if not isinstance(item,dict) or set(item)!={"payload","signature_hex"}:raise ValueError("claim")
    p=item["payload"]
    if not isinstance(p,dict) or set(p)!={"protocol","identity","key_id","epoch","nonce","original_zip_sha256","frozen_head_sha256","acquisition_tip","acquisition_records","transcript_sha256"} or p["protocol"]!="AETHER-509-SIGNED-TRANSCRIPT-v1":
     raise ValueError("payload")
    c=SignedClaim(**{k:v for k,v in p.items() if k!="protocol"},signature=bytes.fromhex(item["signature_hex"]))
    if not verify_signed(c,operators,original,frozen):raise Quarantine("HISTORICAL_SIGNATURE_INVALID_HOLD")
    if (c.identity,c.epoch) in epochs or c.nonce in nonces:raise Quarantine("CONSUMED_SIGNED_TRANSCRIPT_HOLD")
    epochs.add((c.identity,c.epoch));nonces.add(c.nonce);claims.append(c)
   if {c.identity for c in claims}!={o.identity for o in operators}:
    raise Quarantine("MISSING_HISTORICAL_OPERATOR_HOLD")
   for c,cap in zip(claims,r["captures"]):
    if not isinstance(cap,dict) or set(cap)!={"identity","hostname","path","certificate_sha256","content_sha256","length","provenance","http_status","redirect","proxy"}:
     raise ValueError("capture")
    if c.identity!=cap["identity"] or c.transcript_sha256!=digest(cap):
     raise Quarantine("SIGNED_TRANSCRIPT_DIGEST_FORK_HOLD")
   sigs={(c.acquisition_tip,c.acquisition_records) for c in claims}
   if len(sigs)!=1:raise Quarantine("HISTORICAL_ACQUISITION_FORK_HOLD")
   values={(cap["hostname"],cap["content_sha256"],cap["length"]) for cap in r["captures"]}
   if r["kind"]=="FIXTURE_PARITY" and len(values)!=2:
    # distinct hostnames are required even for matching fixture copies
    raise Quarantine("HISTORICAL_ENDPOINT_ALIAS_HOLD")
   if r["kind"]=="FORK":forks+=1
   body={k:r[k] for k in ("index","previous","kind","captures","claims")}
   if r["digest"]!=digest(body):raise Quarantine("TRANSCRIPT_DIGEST_FORK_HOLD")
   head=r["digest"]
  except Quarantine:raise
  except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
   raise Quarantine("CORRUPTED_TRANSCRIPT_JOURNAL_HOLD")
 return len(lines),head,epochs,nonces,forks

class TranscriptLedger:
 def __init__(self,path,operators,*,original_zip_sha256,frozen_head_sha256):
  if not validate_operators(operators) or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_zip_sha256,frozen_head_sha256)):
   raise ValueError("invalid fixed enrollment")
  self.path=Path(path);self.operators=tuple(operators);self.original=original_zip_sha256;self.frozen=frozen_head_sha256
 def _read(self,fd):
  size=os.fstat(fd).st_size
  if size>CAP*MAX_LINE:raise Quarantine("TRANSCRIPT_CAPACITY_HOLD")
  os.lseek(fd,0,os.SEEK_SET);data=bytearray()
  while len(data)<size:
   b=os.read(fd,min(65536,size-len(data)))
   if not b:raise Quarantine("INTERRUPTED_TRANSCRIPT_READ_HOLD")
   data.extend(b)
  return bytes(data)
 def _operate(self,claims=None,captures=None,endpoints=None,source_bytes=None,*,expected_head=None):
  fd=None
  try:
   fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
   fcntl.flock(fd,fcntl.LOCK_EX if claims is not None else fcntl.LOCK_SH)
   n,head,epochs,nonces,forks=scan(self._read(fd),self.operators,self.original,self.frozen)
   if expected_head is not None and expected_head!=head:return hold("EXPECTED_TRANSCRIPT_HEAD_FORK_HOLD",n,head,forks)
   if claims is None:return hold("RETAINED_TRANSCRIPT_FORK_HOLD" if forks else "LOCAL_TRANSCRIPT_REPLAY_HOLD",n,head,forks)
   if expected_head is None:return hold("EXPECTED_TRANSCRIPT_ANCHOR_REQUIRED_HOLD",n,head,forks)
   if n>=CAP:return hold("TRANSCRIPT_CAPACITY_HOLD",n,head,forks)
   if not isinstance(source_bytes,bytes):return hold("EXACT_ACQUISITION_SOURCE_REQUIRED_HOLD",n,head,forks)
   try:source_n,source_head,*_=scan_journal(source_bytes)
   except Exception:return hold("INVALID_ACQUISITION_HISTORY_HOLD",n,head,forks)
   if not isinstance(endpoints,(tuple,list)) or len(endpoints)!=2 or not all(isinstance(e,Endpoint) and e.valid() for e in endpoints):
    return hold("TWO_PINNED_ENDPOINTS_REQUIRED_HOLD",n,head,forks)
   if (len({e.hostname for e in endpoints})!=2 or
    {e.witness_id for e in endpoints}!={o.identity for o in self.operators}):
    return hold("ENDPOINT_OR_OPERATOR_ALIAS_HOLD",n,head,forks)
   if not isinstance(claims,(tuple,list)) or len(claims)!=2 or not all(verify_signed(c,self.operators,self.original,self.frozen) for c in claims):
    return hold("TWO_VALID_SIGNED_TRANSCRIPTS_REQUIRED_HOLD",n,head,forks)
   if {c.identity for c in claims}!={o.identity for o in self.operators}:
    return hold("TWO_OPERATOR_IDENTITIES_REQUIRED_HOLD",n,head,forks)
   if any((c.identity,c.epoch) in epochs or c.nonce in nonces for c in claims) or claims[0].nonce==claims[1].nonce:
    return hold("CONSUMED_SIGNED_TRANSCRIPT_HOLD",n,head,forks)
   if not isinstance(captures,(list,tuple)) or len(captures)!=2 or not all(isinstance(cap,Capture) for cap in captures):
    return hold("TWO_CAPTURE_TRANSCRIPTS_REQUIRED_HOLD",n,head,forks)
   for c,cap,e in zip(claims,captures,endpoints):
    if (c.identity,cap.identity,e.witness_id)!=(e.witness_id,e.witness_id,e.witness_id):
     return hold("OPERATOR_SOURCE_SUBSTITUTION_HOLD",n,head,forks)
    if (cap.hostname,cap.path)!=(e.hostname,e.path):
     return hold("ENDPOINT_HOST_OR_PATH_FORK_HOLD",n,head,forks)
    if (not isinstance(cap.certificate_sha256,str) or HEX.fullmatch(cap.certificate_sha256) is None
     or cap.content_sha256!=e.expected_sha256
     or type(cap.length) is not int or not 0<cap.length<=MAX_BYTES
     or cap.http_status!=200 or cap.redirect or cap.proxy):
     return hold("UNTRUSTED_TLS_TRANSCRIPT_METADATA_HOLD",n,head,forks)
    if c.transcript_sha256!=digest(cap.payload()):
     return hold("SIGNED_TRANSCRIPT_DIGEST_FORK_HOLD",n,head,forks)
    if (c.acquisition_tip,c.acquisition_records)!=(source_head,source_n):
     return hold("ORIGINAL_ACQUISITION_ANCESTRY_FORK_HOLD",n,head,forks)
   if self.operators[0].claimed_administrator==self.operators[1].claimed_administrator:
    return hold("COMMON_OPERATOR_CONTROL_CLAIM_HOLD",n,head,forks)
   if len({c.certificate_sha256 for c in captures})==1 and captures[0].content_sha256==captures[1].content_sha256:
    parity=True
   else:parity=False
   # The certificate fingerprint is recorded but cannot establish custody.
   kind=("FORK" if not parity else
       "TLS_OBSERVATION" if all(c.provenance=="OS_TLS_OBSERVED" for c in captures)
       else "FIXTURE_PARITY")
   record={"index":n,"previous":head,"kind":kind,
     "captures":[c.payload() for c in captures],
     "claims":[{"payload":c.payload(),"signature_hex":c.signature.hex()} for c in claims]}
   record["digest"]=digest(record);line=canonical(record)+b"\n"
   if len(line)>MAX_LINE:return hold("TRANSCRIPT_RECORD_OVER_BUDGET_HOLD",n,head,forks)
   os.lseek(fd,0,os.SEEK_END)
   if os.write(fd,line)!=len(line):return hold("INTERRUPTED_TRANSCRIPT_WRITE_HOLD",n,head,forks)
   os.fsync(fd)
   return hold("RETAINED_TRANSCRIPT_FORK_HOLD" if kind=="FORK" else
    "TLS_TRANSCRIPT_PARITY_CUSTODY_UNPROVEN_HOLD" if kind=="TLS_OBSERVATION" else
    "SYNTHETIC_TRANSCRIPT_PARITY_CUSTODY_UNPROVEN_HOLD",n+1,record["digest"],forks+int(kind=="FORK"))
  except Quarantine as e:return hold(e.code)
  except (OSError,ValueError,TypeError,UnicodeError):return hold("STORAGE_OR_INPUT_QUARANTINE_HOLD")
  finally:
   if fd is not None:os.close(fd)
 def inspect(self,*,expected_head=None):return self._operate(expected_head=expected_head)
 def append(self,claims,captures,endpoints,source_bytes,*,expected_head):
  return self._operate(claims,captures,endpoints,source_bytes,expected_head=expected_head)
