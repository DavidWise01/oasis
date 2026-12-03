"""AETHER-496: opt-in socket-bound TLS archive acquisition. HOLD forever without external custody."""
import socket,ssl,ipaddress,io,zipfile,json,re
from dataclasses import dataclass
from hashlib import sha256
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
HEX=re.compile(r"^[0-9a-f]{64}$")
MAX_ZIP=2097152
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def public_ip(v):
 try:
  ip=ipaddress.ip_address(v)
  return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_unspecified)
 except (TypeError,ValueError):return False
@dataclass(frozen=True)
class Endpoint:
 custodian:str
 host:str
 path:str
 key_id:str
 public_key:bytes
 enrollment_hash:str
 def digest(self):return sha256(canonical(dict(protocol="AETHER-496-ENROLL-v1",custodian=self.custodian,host=self.host,path=self.path,key_id=self.key_id,public_key=self.public_key.hex()))).hexdigest()
@dataclass(frozen=True)
class Transfer:
 peer_ip:str
 zip_bytes:bytes
 tls_verified:bool
 http_status:int
 redirect_count:int
 proxy_used:bool
 nonce:str
 original_sha256:str
 frozen_sha256:str
 signature:bytes
 def payload(self,endpoint,artifact):
  return dict(protocol="AETHER-496-TRANSFER-v1",custodian=endpoint.custodian,host=endpoint.host,path=endpoint.path,key_id=endpoint.key_id,artifact=artifact,peer_ip=self.peer_ip,nonce=self.nonce,original_sha256=self.original_sha256,frozen_sha256=self.frozen_sha256,length=len(self.zip_bytes))
def ip_literal(v):
 try:
  ipaddress.ip_address(v)
  return True
 except (ValueError,TypeError):
  return False
def endpoint_valid(e):
 if not isinstance(e,Endpoint):return False
 if not all(isinstance(x,str) and x for x in (e.custodian,e.host,e.path,e.key_id)):return False
 if not isinstance(e.public_key,bytes) or len(e.public_key)!=32:return False
 if not re.fullmatch(r"[a-z0-9.-]+",e.host) or ".." in e.host or ip_literal(e.host) or e.host in ("localhost","localhost.localdomain") or e.host.endswith((".local",".internal")):return False
 if not e.path.startswith("/") or len(e.path)>1024 or any(x in e.path for x in ("\r","\n","?","#")):return False
 return e.enrollment_hash==e.digest()
def resolve_public(host):
 result={item[4][0] for item in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM) if item[0] in (socket.AF_INET,socket.AF_INET6)}
 if not 1<=len(result)<=16 or not all(public_ip(x) for x in result):raise ValueError("unsafe DNS")
 return result
def pinned_https_get(endpoint,approved_ip,*,enabled=False,timeout=8):
 """Actual stdlib socket peer inspection and SNI hostname verification.

 No proxy, redirects or library DNS re-resolution. HTTP/1.1 content-length
 only; fails closed on chunked encoding and oversize.
 """
 if not enabled:raise RuntimeError("NETWORK_DISABLED")
 if not endpoint_valid(endpoint) or not public_ip(approved_ip):raise ValueError("invalid endpoint")
 ctx=ssl.create_default_context()
 with socket.create_connection((approved_ip,443),timeout=timeout) as raw:
  raw.settimeout(timeout)
  if raw.getpeername()[0]!=approved_ip:raise ValueError("peer mismatch")
  with ctx.wrap_socket(raw,server_hostname=endpoint.host) as tls:
   if tls.getpeername()[0]!=approved_ip:raise ValueError("TLS peer mismatch")
   request=("GET "+endpoint.path+" HTTP/1.1\r\nHost: "+endpoint.host+"\r\nAccept: application/zip\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n").encode("ascii")
   tls.sendall(request)
   with tls.makefile("rb") as f:
    status=f.readline(16385)
    if len(status)>16384 or not status.startswith(b"HTTP/1.1 200 "):raise ValueError("non-200 or redirect")
    headers={};size=len(status)
    while True:
     line=f.readline(16385);size+=len(line)
     if not line or size>16384:raise ValueError("headers")
     if line==b"\r\n":break
     if b":" not in line:raise ValueError("header")
     k,v=line.split(b":",1);key=k.strip().lower()
     if key in headers:raise ValueError("duplicate header")
     headers[key]=v.strip().lower()
    if b"transfer-encoding" in headers or headers.get(b"content-encoding",b"identity")!=b"identity":raise ValueError("encoded body")
    rawlen=headers.get(b"content-length",b"")
    if not rawlen.isdigit():raise ValueError("missing length")
    length=int(rawlen)
    if not 1<=length<=MAX_ZIP:raise ValueError("oversize")
    data=f.read(length)
    if len(data)!=length or f.read(1):raise ValueError("length mismatch")
    return data
def valid_zip(data):
 if not isinstance(data,bytes) or not 0<len(data)<=MAX_ZIP:return False
 try:
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   entries=z.infolist()
   return bool(entries) and len(entries)<=256 and all(i.file_size<=MAX_ZIP and not i.flag_bits&1 for i in entries) and z.testzip() is None
 except (zipfile.BadZipFile,ValueError,RuntimeError,NotImplementedError,OSError,OverflowError):return False
def result(code,count=0):
 return dict(phase="AETHER-496",classification=code,fixture_transfers_checked=count,live_socket_connections=0,live_tls_peer_identity_verified=False,independent_custody_verified=False,original_444_bytes_acquired=False,accepted_witnesses=0,recovery_authorized=False,historical_repair_authorized=False,authority="HOLD")
def qualify(endpoints,nonces,resolver,transport,*,artifact_id,original_sha256,frozen_sha256):
 if type(artifact_id) is not int or artifact_id<1 or not all(isinstance(x,str) and HEX.fullmatch(x) for x in (original_sha256,frozen_sha256)):raise ValueError("original")
 if not isinstance(endpoints,(list,tuple)) or len(endpoints)!=2:return result("TWO_ENDPOINTS_REQUIRED_HOLD")
 if not all(endpoint_valid(e) for e in endpoints):return result("ENDPOINT_PIN_INVALID_HOLD")
 if any(getattr(endpoints[0],x)==getattr(endpoints[1],x) for x in ("custodian","host","key_id","public_key")):return result("CLONED_ENDPOINT_HOLD")
 if not isinstance(nonces,dict) or set(nonces)!={e.custodian for e in endpoints} or not all(isinstance(v,str) and len(v)>=24 for v in nonces.values()) or len(set(nonces.values()))!=2:return result("CHALLENGE_REPLAY_HOLD")
 if not callable(resolver) or not callable(transport):return result("TRANSPORT_NOT_CONFIGURED_HOLD")
 count=0
 for e in endpoints:
  try:ips=resolver(e.host)
  except Exception:return result("DNS_UNAVAILABLE_HOLD",count)
  if not isinstance(ips,(list,tuple,set)) or not 1<=len(ips)<=16 or not all(public_ip(x) for x in ips):return result("DNS_NON_PUBLIC_HOLD",count)
  chosen=sorted(ips)[0]
  try:t=transport(e,chosen,nonces[e.custodian])
  except Exception:return result("SOCKET_OR_TLS_UNAVAILABLE_HOLD",count)
  if not isinstance(t,Transfer):return result("TRANSFER_INVALID_HOLD",count)
  if t.peer_ip!=chosen:return result("ACTUAL_PEER_CLAIM_MISMATCH_HOLD",count)
  if t.tls_verified is not True or t.proxy_used is not False or t.redirect_count!=0 or t.http_status!=200:return result("TLS_PROXY_OR_REDIRECT_REFUSAL_HOLD",count)
  if not valid_zip(t.zip_bytes):return result("INVALID_ZIP_BYTES_HOLD",count)
  if sha256(t.zip_bytes).hexdigest()!=original_sha256:return result("ORIGINAL_BYTES_FORK_HOLD",count)
  if t.nonce!=nonces[e.custodian]:return result("CHALLENGE_NONCE_REPLAY_HOLD",count)
  if t.original_sha256!=original_sha256 or t.frozen_sha256!=frozen_sha256:return result("SIGNED_ORIGINAL_ANCESTRY_FORK_HOLD",count)
  try:Ed25519PublicKey.from_public_bytes(e.public_key).verify(t.signature,canonical(t.payload(e,artifact_id)))
  except (InvalidSignature,ValueError,TypeError,AttributeError):return result("SIGNATURE_INVALID_HOLD",count)
  count+=1
 return result("TWO_SOCKET_CLAIMS_CUSTODY_UNPROVEN_HOLD",count)
