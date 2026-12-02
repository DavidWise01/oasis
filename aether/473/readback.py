"""AETHER-473: bounded dual-domain readback of original ZIP and signed head.

Offline testable verifier. Two declared domains do not establish independent
custody. A caller-supplied anchor does not establish independent retention.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from urllib.parse import urlsplit
import json
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")
MAX_ZIP_BYTES = 32 * 1024 * 1024

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Original:
    artifact_id: int
    sha256: str

@dataclass(frozen=True)
class TrustPin:
    custodian: str
    domain: str
    key_id: str
    public_key: bytes

@dataclass(frozen=True)
class Readback:
    custodian: str
    domain: str
    endpoint: str
    key_id: str
    artifact_id: int
    original_sha256: str
    receipt_head_sha256: str
    observed_at: str
    zip_bytes: bytes
    signature: bytes

    def payload(self):
        return {
            "protocol": "AETHER-473-v1",
            "custodian": self.custodian,
            "domain": self.domain,
            "endpoint": self.endpoint,
            "key_id": self.key_id,
            "artifact_id": self.artifact_id,
            "original_sha256": self.original_sha256,
            "receipt_head_sha256": self.receipt_head_sha256,
            "observed_at": self.observed_at,
        }

def verify(original: Original, first: Readback | None, second: Readback | None,
           first_pin: TrustPin | None, second_pin: TrustPin | None,
           pinned_head: str | None, *, source_domain="github.com"):
    out = {
        "phase": "AETHER-473",
        "classification": "MISSING_READBACK_HOLD",
        "accepted_witnesses": 0,
        "authority": "HOLD",
        "independently_anchored": False,
        "independent_custody_verified": False,
        "real_external_acquisition_performed": False,
        "trusted_timestamp_verified": False,
        "recovery_authorized": False,
        "historical_repair_authorized": False,
    }
    if (type(original.artifact_id) is not int or original.artifact_id <= 0
        or not isinstance(original.sha256, str) or not HEX.fullmatch(original.sha256)):
        raise ValueError("Invalid original commitment")
    if first is None or second is None:
        return out
    records = (first, second)
    pins = (first_pin, second_pin)
    if not all(isinstance(r, Readback) for r in records):
        out["classification"] = "MALFORMED_READBACK_HOLD"
        return out
    for r in records:
        if (type(r.artifact_id) is not int or r.artifact_id != original.artifact_id
            or not isinstance(r.original_sha256, str)
            or not compare_digest(r.original_sha256, original.sha256)):
            out["classification"] = "ORIGINAL_COMMITMENT_FORK_HOLD"
            return out
        if (not isinstance(r.zip_bytes, bytes) or len(r.zip_bytes) > MAX_ZIP_BYTES
            or not compare_digest(sha256(r.zip_bytes).hexdigest(), original.sha256)):
            out["classification"] = "ORIGINAL_BYTES_FORK_HOLD"
            return out
        if (not isinstance(r.receipt_head_sha256, str)
            or not HEX.fullmatch(r.receipt_head_sha256)):
            out["classification"] = "INVALID_RECEIPT_HEAD_HOLD"
            return out
        if (not all(isinstance(x, str) and bool(x.strip()) for x in
                    (r.custodian, r.domain, r.endpoint, r.key_id, r.observed_at))
            or not r.observed_at.endswith("Z") or not isinstance(r.signature, bytes)):
            out["classification"] = "INVALID_READBACK_METADATA_HOLD"
            return out
        parsed = urlsplit(r.endpoint)
        if (parsed.scheme != "https" or parsed.hostname != r.domain
            or parsed.username is not None or parsed.password is not None
            or parsed.fragment or not parsed.netloc):
            out["classification"] = "ENDPOINT_DOMAIN_MISMATCH_HOLD"
            return out
    if (first.domain == second.domain or first.custodian == second.custodian
        or first.domain == source_domain or second.domain == source_domain):
        out["classification"] = "CUSTODY_DOMAIN_NOT_SEPARATE_HOLD"
        return out
    if (not isinstance(pinned_head, str) or not HEX.fullmatch(pinned_head)
        or first.receipt_head_sha256 != pinned_head
        or second.receipt_head_sha256 != pinned_head):
        out["classification"] = "INDEPENDENT_HEAD_FORK_OR_ABSENT_HOLD"
        return out
    for r,p in zip(records,pins):
        if (not isinstance(p, TrustPin) or p.custodian != r.custodian
            or p.domain != r.domain or p.key_id != r.key_id
            or not isinstance(p.public_key, bytes) or len(p.public_key) != 32):
            out["classification"] = "UNPINNED_CUSTODIAN_HOLD"
            return out
        try:
            Ed25519PublicKey.from_public_bytes(p.public_key).verify(
                r.signature, canonical(r.payload()))
        except (InvalidSignature, ValueError, TypeError):
            out["classification"] = "READBACK_SIGNATURE_INVALID_HOLD"
            return out
    # This confirms only internal parity of caller-supplied evidence.
    out["classification"] = "DUAL_SIGNED_READBACK_CUSTODY_UNPROVEN_HOLD"
    return out
