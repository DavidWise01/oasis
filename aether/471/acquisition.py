"""AETHER-471: read-only independently acquired original-byte evidence gate.

This is a deterministic verifier, not an external custodian acquisition client.
Caller-supplied origin claims cannot independently prove custodial separation.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Original:
    artifact_id: int
    zip_sha256: str

@dataclass(frozen=True)
class ExternalRecord:
    # Asserted external API origin; never trust this string as independent proof.
    custodian_id: str
    custody_domain: str
    record_id: str
    timestamp: str
    original_artifact_id: int
    original_zip_sha256: str
    retained_zip_sha256: str
    key_id: str
    signature: bytes

    def claims(self):
        return {
            "protocol": "AETHER-471-v1",
            "custodian_id": self.custodian_id,
            "custody_domain": self.custody_domain,
            "record_id": self.record_id,
            "timestamp": self.timestamp,
            "original_artifact_id": self.original_artifact_id,
            "original_zip_sha256": self.original_zip_sha256,
            "retained_zip_sha256": self.retained_zip_sha256,
            "key_id": self.key_id,
        }

@dataclass(frozen=True)
class TrustAnchor:
    # Provisioned separately; never populated from untrusted acquired record.
    custodian_id: str
    custody_domain: str
    key_id: str
    ed25519_public_key: bytes

def verify(original: Original, record: ExternalRecord | None,
           retained_zip: bytes | None, trust: TrustAnchor | None,
           *, source_domain="github.com"):
    state = "EXTERNAL_SOURCE_UNAVAILABLE_HOLD"
    if not isinstance(original.artifact_id, int) or original.artifact_id <= 0 or not isinstance(original.zip_sha256, str) or not HEX.fullmatch(original.zip_sha256):
        raise ValueError("Invalid pinned original")
    if record is None or retained_zip is None:
        state = "EXTERNAL_SOURCE_UNAVAILABLE_HOLD"
    elif not isinstance(record, ExternalRecord) or not isinstance(retained_zip, bytes):
        state = "EXTERNAL_RECORD_INVALID_HOLD"
    elif (not isinstance(record.original_zip_sha256, str) or not HEX.fullmatch(record.original_zip_sha256)
          or not isinstance(record.retained_zip_sha256, str) or not HEX.fullmatch(record.retained_zip_sha256)
          or not isinstance(record.original_artifact_id, int)
          or not all(isinstance(x, str) and bool(x.strip()) for x in (record.custodian_id, record.custody_domain, record.record_id, record.timestamp, record.key_id))
          or not record.timestamp.endswith("Z") or not isinstance(record.signature, bytes)):
        state = "EXTERNAL_RECORD_INVALID_HOLD"
    elif (record.original_artifact_id != original.artifact_id
          or not compare_digest(record.original_zip_sha256, original.zip_sha256)):
        state = "EXTERNAL_ORIGINAL_FORK_HOLD"
    elif (not compare_digest(sha256(retained_zip).hexdigest(), original.zip_sha256)
          or not compare_digest(record.retained_zip_sha256, original.zip_sha256)):
        state = "EXTERNAL_RETAINED_BYTES_FORK_HOLD"
    elif record.custody_domain == source_domain:
        state = "SAME_PROVIDER_CUSTODY_HOLD"
    elif (not isinstance(trust, TrustAnchor) or trust.custodian_id != record.custodian_id
          or trust.custody_domain != record.custody_domain
          or trust.key_id != record.key_id or not isinstance(trust.ed25519_public_key, bytes)
          or len(trust.ed25519_public_key) != 32):
        state = "UNPINNED_EXTERNAL_CUSTODIAN_HOLD"
    else:
        try:
            Ed25519PublicKey.from_public_bytes(trust.ed25519_public_key).verify(record.signature, canonical(record.claims()))
            state = "SIGNED_EXTERNAL_BYTES_PARITY_CUSTODY_UNPROVEN_HOLD"
        except (InvalidSignature, ValueError, TypeError):
            state = "EXTERNAL_SIGNATURE_INVALID_HOLD"

    return {
        "phase": "AETHER-471",
        "classification": state,
        "original_artifact_id": original.artifact_id,
        "original_zip_sha256": original.zip_sha256,
        "real_acquisition_performed": False,
        "source_authentication_independently_verified": False,
        "independent_retention_verified": False,
        "trusted_timestamp_verified": False,
        "independent_custody_verified": False,
        "accepted_witnesses": 0,
        "authority": "HOLD",
        "recovery_authorized": False,
        "original_reissued": False,
    }
