"""AETHER-479 — restricted HTTPS readback adapter and signed response gate.

Network access is opt-in via a separately supplied transport callback. The
default verifier makes no network requests. Mock transports qualify protocol
logic but prove neither live TLS identity nor independent custody.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from urllib.parse import urlsplit
import ipaddress
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")
DOMAIN = re.compile(r"^[a-z0-9](?:[a-z0-9.-]{1,251}[a-z0-9])$")
MAX_BODY = 16384

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),
                      ensure_ascii=True,allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class EndpointPin:
    url: str
    domain: str
    custodian: str
    key_id: str
    public_key: bytes
    enrollment_sha256: str

@dataclass(frozen=True)
class Challenge:
    artifact_id: int
    original_zip_sha256: str
    frozen_head_sha256: str
    nonce: str
    min_epoch: int

def validate_url(pin: EndpointPin, *, source_domain="github.com"):
    try:
        p=urlsplit(pin.url)
        host=p.hostname
        if (p.scheme!="https" or not host or host!=pin.domain
            or host==source_domain or host.endswith("."+source_domain)
            or not DOMAIN.fullmatch(host) or p.port not in (None,443)
            or p.username is not None or p.password is not None
            or p.fragment or not p.path.startswith("/")
            or not pin.url.startswith("https://")):
            return False
        try:
            ipaddress.ip_address(host)
            return False
        except ValueError:
            pass
        if host in ("localhost","localhost.localdomain") or host.endswith((".localhost",".local",".internal",".test")):
            return False
        return True
    except (TypeError,ValueError,AttributeError):
        return False

def failure(code):
    return {"phase":"AETHER-479","classification":code,"signature_verified":False,
            "actual_network_acquisition":False,"tls_peer_independently_attested":False,
            "independent_custody_verified":False,"external_retention_verified":False,
            "accepted_witnesses":0,"authority":"HOLD","recovery_authorized":False,
            "historical_repair_authorized":False}

def qualify(pin,challenge,*,transport=None):
    if not isinstance(pin,EndpointPin) or not isinstance(challenge,Challenge):
        return failure("INVALID_INPUT_HOLD")
    if (not isinstance(pin.domain,str) or not isinstance(pin.custodian,str)
        or not isinstance(pin.key_id,str) or not all((pin.domain,pin.custodian,pin.key_id))
        or not isinstance(pin.public_key,bytes) or len(pin.public_key)!=32
        or not isinstance(pin.enrollment_sha256,str) or not HEX.fullmatch(pin.enrollment_sha256)
        or type(challenge.artifact_id) is not int or challenge.artifact_id<1
        or not isinstance(challenge.original_zip_sha256,str)
        or not HEX.fullmatch(challenge.original_zip_sha256)
        or not isinstance(challenge.frozen_head_sha256,str)
        or not HEX.fullmatch(challenge.frozen_head_sha256)
        or not isinstance(challenge.nonce,str) or not 24<=len(challenge.nonce)<=128
        or type(challenge.min_epoch) is not int or challenge.min_epoch<0):
        return failure("INVALID_PIN_OR_CHALLENGE_HOLD")
    if not validate_url(pin):
        return failure("ENDPOINT_PIN_REJECTED_HOLD")
    if transport is None:
        return failure("REMOTE_TRANSPORT_NOT_CONFIGURED_HOLD")
    if not callable(transport):
        return failure("INVALID_TRANSPORT_HOLD")
    # Real clients MUST enforce TLS certificate and endpoint pin independently;
    # the adapter cannot infer this from a mock callback.
    try:
        response=transport(pin.url,challenge.nonce,MAX_BODY)
    except Exception:
        return failure("REMOTE_READBACK_UNAVAILABLE_HOLD")
    if not isinstance(response,tuple) or len(response)!=3:
        return failure("MALFORMED_TRANSPORT_RESULT_HOLD")
    status,headers,body=response
    if (type(status) is not int or not isinstance(headers,dict)
        or not isinstance(body,bytes) or len(body)>MAX_BODY):
        return failure("MALFORMED_TRANSPORT_RESULT_HOLD")
    if 300<=status<400:
        return failure("REMOTE_REDIRECT_REJECTED_HOLD")
    if status!=200:
        return failure("REMOTE_HTTP_STATUS_HOLD")
    if any(str(k).lower() in ("location","refresh") for k in headers):
        return failure("REMOTE_REDIRECT_REJECTED_HOLD")
    if not any(str(k).lower()=="content-type" and
               str(v).split(";")[0].strip().lower()=="application/json"
               for k,v in headers.items()):
        return failure("REMOTE_CONTENT_TYPE_HOLD")
    try:
        envelope=json.loads(body.decode("utf-8"))
        if not isinstance(envelope,dict) or set(envelope)!={"claim","signature_hex"}:
            raise ValueError("invalid envelope")
        claim=envelope["claim"]
        if not isinstance(claim,dict) or set(claim)!={
            "protocol","custodian","domain","key_id","enrollment_sha256",
            "artifact_id","original_zip_sha256","frozen_head_sha256",
            "nonce","epoch"}:
            raise ValueError("invalid signed claim")
        sig=bytes.fromhex(envelope["signature_hex"])
    except (ValueError,TypeError,UnicodeError,AttributeError):
        return failure("REMOTE_RESPONSE_MALFORMED_HOLD")
    if (claim["protocol"]!="AETHER-479-v1"
        or claim["custodian"]!=pin.custodian or claim["domain"]!=pin.domain
        or claim["key_id"]!=pin.key_id or claim["enrollment_sha256"]!=pin.enrollment_sha256):
        return failure("REMOTE_CUSTODIAN_IDENTITY_FORK_HOLD")
    if (claim["artifact_id"]!=challenge.artifact_id
        or claim["original_zip_sha256"]!=challenge.original_zip_sha256):
        return failure("REMOTE_ORIGINAL_FORK_HOLD")
    try:
        Ed25519PublicKey.from_public_bytes(pin.public_key).verify(sig,canonical(claim))
    except (InvalidSignature,ValueError,TypeError):
        return failure("REMOTE_SIGNATURE_INVALID_HOLD")
    result=failure("REMOTE_NONCE_REPLAY_HOLD")
    result["signature_verified"]=True
    if not isinstance(claim["nonce"],str) or not compare_digest(claim["nonce"],challenge.nonce):
        return result
    if type(claim["epoch"]) is not int or claim["epoch"]<challenge.min_epoch:
        result["classification"]="REMOTE_EPOCH_ROLLBACK_HOLD"
    elif claim["frozen_head_sha256"]!=challenge.frozen_head_sha256:
        result["classification"]="REMOTE_FROZEN_HEAD_FORK_HOLD"
    else:
        result["classification"]="SIGNED_REMOTE_RESPONSE_CUSTODY_UNPROVEN_HOLD"
    return result
