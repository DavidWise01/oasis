"""AETHER-481 — bounded signed HTTPS receipt acquisition with one-use nonce.

Opt-in live path combines AETHER-480 direct TLS and AETHER-479 signature checks.
Nonce is durably reserved BEFORE acquisition. A failed or interrupted attempt
is never silently retried. No remote keeper is enrolled or independently proven.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import os
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"479"))
sys.path.insert(0,str(HERE.parent/"480"))
from transport import EndpointPin, Challenge, qualify as signed_qualify
from https import Request, fetch as https_fetch, TransportRejected

@dataclass(frozen=True)
class Admission:
    pin: EndpointPin
    challenge: Challenge
    receipt_directory: Path
    enabled: bool=False

def hold(status, receipt=None, signed_status=None):
    return {
        "phase":"AETHER-481",
        "classification":status,
        "nonce_receipt_sha256":receipt,
        "signed_claim_classification":signed_status,
        "external_storage_independently_verified":False,
        "external_custodian_independently_verified":False,
        "original_archive_bytes_acquired":False,
        "accepted_witnesses":0,
        "authority":"HOLD",
        "recovery_authorized":False,
        "historical_repair_authorized":False,
    }

def consume_nonce(directory, custodian, artifact_id, nonce):
    if (not isinstance(directory,Path) or not directory.is_dir()
        or directory.is_symlink()):
        return None, "NONCE_STORE_UNAVAILABLE_HOLD"
    if (not isinstance(custodian,str) or not custodian or
        type(artifact_id) is not int or artifact_id<1 or
        not isinstance(nonce,str) or not 24<=len(nonce)<=128 or
        not nonce.isascii() or not all(ch.isalnum() or ch in "-_" for ch in nonce)):
        return None, "INVALID_NONCE_RESERVATION_HOLD"
    digest=sha256(("AETHER-481-v1\n"+custodian+"\n"+str(artifact_id)+"\n"+nonce).encode()).hexdigest()
    target=directory/(digest+".spent")
    flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL
    if hasattr(os,"O_NOFOLLOW"):
        flags|=os.O_NOFOLLOW
    try:
        fd=os.open(target,flags,0o600)
    except FileExistsError:
        return digest,"NONCE_ALREADY_CONSUMED_HOLD"
    except OSError:
        return None,"NONCE_STORE_UNAVAILABLE_HOLD"
    try:
        with os.fdopen(fd,"wb") as f:
            f.write((digest+"\n").encode("ascii"))
            f.flush()
            os.fsync(f.fileno())
        return digest,None
    except OSError:
        # Partially persisted reservations are quarantined, never removed.
        return digest,"NONCE_PERSISTENCE_UNCERTAIN_HOLD"

def acquire(admission, *, fetcher=None):
    if not isinstance(admission, Admission):
        return hold("INVALID_ADMISSION_HOLD")
    if not admission.enabled:
        return hold("NETWORK_DISABLED_HOLD")
    pin=admission.pin
    challenge=admission.challenge
    if not isinstance(pin,EndpointPin) or not isinstance(challenge,Challenge):
        return hold("INVALID_ADMISSION_HOLD")
    try:
        request=Request(pin.url,pin.domain,challenge.nonce,enabled=True)
        # Validate URL and nonce BEFORE consuming the one-use challenge.
        from https import validate
        validate(request)
    except (TransportRejected,TypeError,ValueError):
        return hold("INVALID_ENDPOINT_OR_NONCE_HOLD")
    receipt,err=consume_nonce(admission.receipt_directory,pin.custodian,
                              challenge.artifact_id,challenge.nonce)
    if err:
        return hold(err,receipt)
    try:
        # When not injected, actual fetch performs direct DNS + TLS validation.
        status,headers,body=(https_fetch(request) if fetcher is None else fetcher(request))
    except (TransportRejected,OSError,ValueError,TypeError):
        return hold("REMOTE_READBACK_FAILED_NONCE_SPENT_HOLD",receipt)
    def retained_response(url,nonce,ceiling):
        if url!=pin.url or nonce!=challenge.nonce or len(body)>ceiling:
            raise ValueError("challenge mismatch or oversize response")
        return (status,headers,body)
    try:
        signed=signed_qualify(pin,challenge,transport=retained_response)
    except (ValueError,TypeError,AttributeError):
        return hold("SIGNED_RESPONSE_ERROR_NONCE_SPENT_HOLD",receipt)
    verdict=signed["classification"]
    if verdict!="KEY_PINNED_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD":
        return hold("SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD",receipt,verdict)
    return hold("SIGNED_HTTPS_READBACK_CUSTODY_UNPROVEN_HOLD",receipt,verdict)
