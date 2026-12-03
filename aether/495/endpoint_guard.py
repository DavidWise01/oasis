"""AETHER-495 — public-IP DNS allowlisting and peer-binding qualification.

Offline by default. Resolver and transport are injected; returned peer addresses
are claims, NOT OS-verified TLS socket addresses. Never label an injected
transport as DNS-rebinding resistant or independent custody.
"""
from dataclasses import dataclass
from hashlib import sha256
from ipaddress import ip_address
from urllib.parse import urlsplit
import io, json, re, zipfile
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX=re.compile(r"^[0-9a-f]{64}$")
MAX_BYTES=2*1024*1024
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Endpoint:
    custodian:str
    hostname:str
    url:str
    key_id:str
    public_key:bytes
    enrollment_sha256:str
    def enrollment(self):
        return sha256(canonical({"protocol":"AETHER-495-ENROLL-v1",
          "custodian":self.custodian,"hostname":self.hostname,"url":self.url,
          "key_id":self.key_id,"public_key":self.public_key.hex()})).hexdigest()

@dataclass(frozen=True)
class Transfer:
    peer_ip:str
    zip_bytes:bytes
    receipt_signature:bytes
    original_zip_sha256:str
    frozen_head_sha256:str
    challenge_nonce:str
    def message(self,endpoint,artifact_id):
        return {"protocol":"AETHER-495-TRANSFER-v1","custodian":endpoint.custodian,
           "hostname":endpoint.hostname,"key_id":endpoint.key_id,"artifact_id":artifact_id,
           "peer_ip":self.peer_ip,"original_zip_sha256":self.original_zip_sha256,
           "frozen_head_sha256":self.frozen_head_sha256,"length":len(self.zip_bytes),
           "challenge_nonce":self.challenge_nonce}

def public_ip(value):
    try:
        if not isinstance(value,str):return False
        a=ip_address(value)
        return a.is_global and not a.is_multicast and not a.is_reserved and not a.is_unspecified
    except ValueError:return False

def valid_endpoint(p):
    if not isinstance(p,Endpoint):return False
    if not all(isinstance(v,str) and v for v in (p.custodian,p.hostname,p.url,p.key_id)):
        return False
    if not isinstance(p.public_key,bytes) or len(p.public_key)!=32:return False
    try:
        uri=urlsplit(p.url)
        port=uri.port
    except ValueError:return False
    if (uri.scheme!="https" or uri.hostname!=p.hostname or port not in (None,443)
        or uri.username or uri.password or uri.fragment or not uri.path.startswith("/")
        or len(p.hostname)>253 or not re.fullmatch(r"[a-z0-9.-]+",p.hostname)
        or p.hostname in ("localhost","localhost.localdomain")
        or p.hostname.endswith(".local") or p.hostname.endswith(".internal")
        or ".." in p.hostname or p.hostname.startswith("-")
        or p.hostname.endswith("-") or public_ip(p.hostname)):
        return False
    return p.enrollment_sha256==p.enrollment()

def parse_addresses(addresses):
    if not isinstance(addresses,(list,tuple)) or not 1<=len(addresses)<=16:
        raise ValueError("missing or excessive DNS")
    if not all(public_ip(v) for v in addresses):
        raise ValueError("non-global DNS")
    if len(set(addresses))!=len(addresses):raise ValueError("duplicate DNS")
    return set(addresses)

def valid_zip(data):
    if not isinstance(data,bytes) or not data or len(data)>MAX_BYTES:return False
    try:
        with zipfile.ZipFile(io.BytesIO(data),"r") as z:
            entries=z.infolist()
            if not entries or len(entries)>256:return False
            if any(e.file_size>MAX_BYTES or e.flag_bits&1 for e in entries):return False
            return z.testzip() is None
    except (zipfile.BadZipFile,RuntimeError,ValueError,OSError,
            OverflowError,NotImplementedError):return False

def result(code,verified=0):
    return {"phase":"AETHER-495","classification":code,
        "synthetic_transfers_checked":verified,"real_network_acquisitions":0,
        "socket_peer_independently_verified":False,
        "dns_rebinding_resistance_proven":False,
        "independent_key_custody_verified":False,
        "external_archive_custody_verified":False,
        "accepted_witnesses":0,"recovery_authorized":False,
        "historical_repair_authorized":False,"authority":"HOLD"}

def qualify(endpoints,nonces,resolver,transport,*,artifact_id,
            original_zip_sha256,frozen_head_sha256):
    if (type(artifact_id) is not int or artifact_id<1
        or not all(isinstance(v,str) and HEX.fullmatch(v) for v in
                   (original_zip_sha256,frozen_head_sha256))):
        raise ValueError("invalid immutable target")
    if (not isinstance(endpoints,(list,tuple)) or len(endpoints)!=2):
        return result("TWO_ARCHIVE_ENDPOINTS_REQUIRED_HOLD")
    if not all(valid_endpoint(p) for p in endpoints):
        return result("INVALID_ENDPOINT_ALLOWLIST_HOLD")
    if any(getattr(endpoints[0],f)==getattr(endpoints[1],f)
           for f in ("custodian","hostname","key_id","public_key")):
        return result("CLONED_ARCHIVE_ENDPOINT_HOLD")
    if (not isinstance(nonces,dict) or set(nonces)!={p.custodian for p in endpoints}
        or not all(isinstance(n,str) and len(n)>=24 for n in nonces.values())
        or len(set(nonces.values()))!=2):
        return result("SOURCE_CHALLENGE_REPLAY_HOLD")
    if not callable(resolver) or not callable(transport):
        return result("RESOLVER_OR_TRANSPORT_UNCONFIGURED_HOLD")
    count=0;used_ips=set()
    for p in endpoints:
        try:before=parse_addresses(resolver(p.hostname,"before"))
        except Exception:return result("UNSAFE_OR_UNAVAILABLE_DNS_HOLD",count)
        try:response=transport(p,before,nonces[p.custodian],MAX_BYTES)
        except Exception:return result("ZIP_TRANSPORT_UNAVAILABLE_HOLD",count)
        if not isinstance(response,Transfer):return result("INVALID_TRANSFER_RECEIPT_HOLD",count)
        if not public_ip(response.peer_ip) or response.peer_ip not in before:
            return result("UNPINNED_CONNECTION_PEER_HOLD",count)
        if response.peer_ip in used_ips:
            return result("SHARED_CONNECTION_PEER_HOLD",count)
        try:after=parse_addresses(resolver(p.hostname,"after"))
        except Exception:return result("UNSAFE_OR_UNAVAILABLE_DNS_HOLD",count)
        if before!=after:return result("DNS_REBINDING_OR_DRIFT_HOLD",count)
        if not valid_zip(response.zip_bytes):
            return result("INVALID_OR_INTERRUPTED_ZIP_HOLD",count)
        if sha256(response.zip_bytes).hexdigest()!=original_zip_sha256:
            return result("ORIGINAL_ZIP_BYTES_FORK_HOLD",count)
        if response.original_zip_sha256!=original_zip_sha256 or response.frozen_head_sha256!=frozen_head_sha256:
            return result("SIGNED_ARCHIVE_ANCESTRY_FORK_HOLD",count)
        if response.challenge_nonce!=nonces[p.custodian]:
            return result("STALE_SOURCE_NONCE_HOLD",count)
        try:
            Ed25519PublicKey.from_public_bytes(p.public_key).verify(
                response.receipt_signature,canonical(response.message(p,artifact_id)))
        except (InvalidSignature,ValueError,TypeError,AttributeError):
            return result("INVALID_TRANSFER_SIGNATURE_HOLD",count)
        used_ips.add(response.peer_ip);count+=1
    return result("TWO_PINNED_TRANSFERS_CUSTODY_UNPROVEN_HOLD",count)
