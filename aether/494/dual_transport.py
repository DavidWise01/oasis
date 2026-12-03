"""AETHER-494: opt-in bounded HTTPS ZIP acquisitions and dual-source parity.

The default acquisition path is disabled. This module verifies URL shape,
exact ZIP bytes, SHA-256, and Ed25519 receipts, but cannot establish independent
custody from caller-supplied endpoints and enrollment keys.
"""
from dataclasses import dataclass
from hashlib import sha256
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler
import ipaddress, io, json, re, ssl, zipfile
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")
MAX_BYTES = 2*1024*1024
CHUNK = 65536

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Source:
    custodian: str
    hostname: str
    url: str
    key_id: str
    public_key: bytes
    enrollment_sha256: str
    def enrollment_digest(self):
        return sha256(canonical({"protocol":"AETHER-494-ENROLL-v1",
            "custodian":self.custodian,"hostname":self.hostname,
            "url":self.url,"key_id":self.key_id,
            "public_key":self.public_key.hex()})).hexdigest()

@dataclass(frozen=True)
class Receipt:
    custodian: str
    hostname: str
    key_id: str
    artifact_id: int
    original_zip_sha256: str
    frozen_head_sha256: str
    byte_length: int
    challenge_nonce: str
    signature: bytes
    def payload(self):
        return {"protocol":"AETHER-494-RECEIPT-v1",
            "custodian":self.custodian,"hostname":self.hostname,
            "key_id":self.key_id,"artifact_id":self.artifact_id,
            "original_zip_sha256":self.original_zip_sha256,
            "frozen_head_sha256":self.frozen_head_sha256,
            "byte_length":self.byte_length,"challenge_nonce":self.challenge_nonce}

def verdict(code, count=0):
    return {"phase":"AETHER-494","classification":code,
        "synthetic_sources_verified":count,"actual_network_readbacks":0,
        "independently_controlled_endpoints_verified":False,
        "independently_retained_original_zip_verified":False,
        "accepted_witnesses":0,"authority":"HOLD",
        "recovery_authorized":False,"historical_repair_authorized":False}

def valid_source(s):
    if not isinstance(s,Source):return False
    if (not all(isinstance(x,str) and x for x in
        (s.custodian,s.hostname,s.url,s.key_id)) or
        not isinstance(s.public_key,bytes) or len(s.public_key)!=32):
        return False
    try:
        u=urlsplit(s.url)
        ipaddress.ip_address(s.hostname)
        return False
    except ValueError:
        pass
    if (u.scheme!="https" or u.hostname!=s.hostname or
        u.port not in (None,443) or u.username or u.password or
        u.fragment or not u.path.startswith("/") or s.hostname in ("localhost","localhost.localdomain") or s.hostname.endswith(".local")
        or not re.fullmatch(r"[a-z0-9.-]+",s.hostname)
        or ".." in s.hostname or s.hostname.startswith("-")):
        return False
    return s.enrollment_sha256==s.enrollment_digest()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise ValueError("redirect prohibited")

def network_fetch(source, *, enabled=False):
    """Opt-in HTTPS read only; no redirects, timeout, or credentials.

    Intended for real, independently vetted hostnames only after an explicit
    enrollment process; all outcomes still HOLD.
    """
    if not enabled:raise RuntimeError("NETWORK_DISABLED")
    if not valid_source(source):raise ValueError("unapproved source")
    ctx=ssl.create_default_context()
    opener=build_opener(HTTPSHandler(context=ctx), NoRedirect())
    response=opener.open(Request(source.url,headers={"Accept":"application/zip"},
                                method="GET"),timeout=8)
    with response:
        if getattr(response,"status",None)!=200:raise ValueError("HTTP status")
        body=bytearray()
        while True:
            part=response.read(CHUNK)
            if not part:break
            body.extend(part)
            if len(body)>MAX_BYTES:raise ValueError("oversized ZIP")
        return bytes(body)

def valid_zip(data):
    if not isinstance(data,bytes) or not data or len(data)>MAX_BYTES:return False
    try:
        with zipfile.ZipFile(io.BytesIO(data),"r") as z:
            entries=z.infolist()
            if not entries or len(entries)>256 or any(
                e.file_size>MAX_BYTES or e.flag_bits&1 for e in entries):
                return False
            return z.testzip() is None
    except (zipfile.BadZipFile,RuntimeError,ValueError,OSError,
            OverflowError,NotImplementedError):
        return False

def qualify(sources,nonces,fetch,receipt_fetch,*,artifact_id,
            original_zip_sha256,frozen_head_sha256):
    if (type(artifact_id) is not int or artifact_id<1 or
        not all(isinstance(x,str) and HEX.fullmatch(x) for x in
        (original_zip_sha256,frozen_head_sha256))):
        raise ValueError("invalid immutable target")
    if not isinstance(sources,(list,tuple)) or len(sources)!=2:
        return verdict("DUAL_SOURCES_REQUIRED_HOLD")
    if not all(valid_source(s) for s in sources):
        return verdict("SOURCE_PIN_OR_HTTPS_INVALID_HOLD")
    if (sources[0].hostname==sources[1].hostname or
        sources[0].custodian==sources[1].custodian or
        sources[0].public_key==sources[1].public_key):
        return verdict("CLONED_SOURCE_IDENTITY_HOLD")
    if (not isinstance(nonces,dict) or
        set(nonces)!={s.custodian for s in sources} or
        not all(isinstance(v,str) and len(v)>=24 for v in nonces.values()) or
        len(set(nonces.values()))!=2):
        return verdict("FRESH_SOURCE_CHALLENGES_REQUIRED_HOLD")
    if not callable(fetch) or not callable(receipt_fetch):
        return verdict("NETWORK_OR_RECEIPT_TRANSPORT_UNCONFIGURED_HOLD")
    verified=0;first=None
    for source in sources:
        try:
            data=fetch(source)
        except Exception:
            return verdict("ZIP_TRANSPORT_UNAVAILABLE_HOLD",verified)
        if not valid_zip(data):return verdict("ZIP_INVALID_OR_INTERRUPTED_HOLD",verified)
        observed=sha256(data).hexdigest()
        if observed!=original_zip_sha256:return verdict("ORIGINAL_ZIP_SHA256_FORK_HOLD",verified)
        if first is not None and data!=first:
            return verdict("DUAL_TRANSPORT_BYTES_FORK_HOLD",verified)
        first=data
        try:
            receipt=receipt_fetch(source,nonces[source.custodian])
        except Exception:
            return verdict("SIGNED_RECEIPT_UNAVAILABLE_HOLD",verified)
        if not isinstance(receipt,Receipt):
            return verdict("INVALID_SIGNED_RECEIPT_HOLD",verified)
        if (receipt.custodian,receipt.hostname,receipt.key_id)!=(
            source.custodian,source.hostname,source.key_id):
            return verdict("RECEIPT_IDENTITY_FORK_HOLD",verified)
        if (receipt.artifact_id!=artifact_id or
            receipt.original_zip_sha256!=original_zip_sha256 or
            receipt.frozen_head_sha256!=frozen_head_sha256 or
            type(receipt.byte_length) is not int or receipt.byte_length!=len(data)):
            return verdict("RECEIPT_ORIGINAL_ANCESTRY_FORK_HOLD",verified)
        if receipt.challenge_nonce!=nonces[source.custodian]:
            return verdict("STALE_SOURCE_RECEIPT_HOLD",verified)
        try:
            Ed25519PublicKey.from_public_bytes(source.public_key).verify(
                receipt.signature,canonical(receipt.payload()))
        except (InvalidSignature,ValueError,TypeError,AttributeError):
            return verdict("INVALID_SIGNED_RECEIPT_HOLD",verified)
        verified+=1
    return verdict("DUAL_HTTPS_SOURCE_PARITY_CUSTODY_UNPROVEN_HOLD",verified)
