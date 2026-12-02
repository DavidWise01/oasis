"""AETHER-470 — signed external-checkpoint verification, observation only.

Ed25519 signature verification establishes possession of a pinned signing key;
it does NOT independently establish a separate custodian, trustworthy timestamp,
retention, or finality. Authority and witness acceptance remain HOLD/zero.
"""
from dataclasses import dataclass
import hashlib
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HASH = re.compile(r"^[0-9a-f]{64}$")
KEY = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")

def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class TrustPin:
    """Pin must be held outside the checkpoint being verified."""
    key_id: str
    public_key: bytes
    custodian_id: str
    custody_domain: str

@dataclass(frozen=True)
class Checkpoint:
    artifact_id: int
    zip_sha256: str
    observed_at: str
    custodian_id: str
    custody_domain: str
    key_id: str
    signature: bytes

    def claims(self):
        return {
            "artifact_id": self.artifact_id,
            "custodian_id": self.custodian_id,
            "custody_domain": self.custody_domain,
            "key_id": self.key_id,
            "observed_at": self.observed_at,
            "protocol": "AETHER-470-v1",
            "zip_sha256": self.zip_sha256,
        }

def verify(*, checkpoint: Checkpoint, trust_pin: TrustPin | None,
           original_artifact_id: int, original_zip_sha256: str,
           source_custody_domain: str = "github.com") -> dict:
    status = "EXTERNAL_CHECKPOINT_UNVERIFIED_HOLD"
    if (not isinstance(original_artifact_id, int) or original_artifact_id <= 0
        or not isinstance(original_zip_sha256, str)
        or not HASH.fullmatch(original_zip_sha256)):
        raise ValueError("Invalid original commitment")

    if (not isinstance(checkpoint.artifact_id, int) or checkpoint.artifact_id <= 0
        or not isinstance(checkpoint.zip_sha256, str)
        or not HASH.fullmatch(checkpoint.zip_sha256)
        or not isinstance(checkpoint.observed_at, str)
        or not checkpoint.observed_at.endswith("Z")
        or not isinstance(checkpoint.signature, bytes)
        or not isinstance(checkpoint.key_id, str)
        or not KEY.fullmatch(checkpoint.key_id)
        or not isinstance(checkpoint.custody_domain, str)
        or not checkpoint.custody_domain.strip()
        or not isinstance(checkpoint.custodian_id, str)
        or not checkpoint.custodian_id.strip()):
        status = "INVALID_CHECKPOINT_HOLD"
    elif (checkpoint.artifact_id != original_artifact_id
          or checkpoint.zip_sha256 != original_zip_sha256):
        status = "ORIGINAL_PARITY_FORK_HOLD"
    elif checkpoint.custody_domain == source_custody_domain:
        status = "SAME_PROVIDER_DOMAIN_HOLD"
    elif (not isinstance(trust_pin, TrustPin) or checkpoint.key_id != trust_pin.key_id
          or checkpoint.custodian_id != trust_pin.custodian_id
          or checkpoint.custody_domain != trust_pin.custody_domain
          or len(trust_pin.public_key) != 32):
        status = "CUSTODIAN_PIN_MISMATCH_HOLD"
    else:
        try:
            Ed25519PublicKey.from_public_bytes(trust_pin.public_key).verify(
                checkpoint.signature, canonical(checkpoint.claims())
            )
            status = "SIGNATURE_VERIFIED_CUSTODY_UNPROVEN_HOLD"
        except (InvalidSignature, ValueError, TypeError):
            status = "SIGNATURE_INVALID_HOLD"

    return {
        "phase": "AETHER-470",
        "classification": status,
        "claim_digest_sha256": hashlib.sha256(canonical(checkpoint.claims())).hexdigest(),
        "original_artifact_id": original_artifact_id,
        "original_zip_sha256": original_zip_sha256,
        "timestamp_independently_verified": False,
        "independent_retention_verified": False,
        "separate_custody_verified": False,
        "accepted_witnesses": 0,
        "authority": "HOLD",
        "recovery_authorized": False,
        "original_reissued": False,
    }
