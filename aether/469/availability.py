"""AETHER-469: observation-only original artifact availability classification.

No network access, artifact creation, mutation, or historical repair occurs here.
An upstream adapter supplies evidence from the original provider and an optional
independent checkpoint. Missing evidence must never be inferred as success.
"""
from dataclasses import dataclass
from enum import Enum
import hashlib
import hmac
import re

SHA256 = re.compile(r"^[0-9a-f]{64}$")

class Verdict(str, Enum):
    AVAILABLE_HOLD = "ORIGINAL_AVAILABLE_HOLD"
    EXPIRED_HOLD = "SOURCE_EXPIRED_HOLD"
    DISAPPEARED_HOLD = "SOURCE_DISAPPEARED_HOLD"
    UNAVAILABLE_HOLD = "SOURCE_UNAVAILABLE_HOLD"
    MUTATED_HOLD = "SOURCE_ZIP_MUTATED_OR_FORKED_HOLD"
    SUBSTITUTED_HOLD = "HISTORICAL_SUBSTITUTION_REJECTED_HOLD"
    CHECKPOINT_HOLD = "EXTERNAL_CHECKPOINT_UNVERIFIED_HOLD"
    CHECKPOINT_MATCH_HOLD = "EXTERNAL_CHECKPOINT_MATCH_HOLD"

@dataclass(frozen=True)
class Original:
    artifact_id: int
    pinned_sha256: str

    def __post_init__(self):
        if self.artifact_id <= 0 or not SHA256.fullmatch(self.pinned_sha256):
            raise ValueError("Invalid immutable original artifact commitment")

@dataclass(frozen=True)
class Observation:
    # provider_status: ok, expired, deleted, missing, unavailable
    provider_status: str
    original_artifact_id: int | None = None
    raw_zip: bytes | None = None
    # A generated/reissued object cannot take the place of the original
    replacement_claimed: bool = False

@dataclass(frozen=True)
class Checkpoint:
    claimed_sha256: str
    custodian: str
    independently_verified: bool = False

def classify(original: Original, observed: Observation,
             checkpoint: Checkpoint | None = None) -> dict:
    if observed.provider_status not in {"ok", "expired", "deleted", "missing", "unavailable"}:
        raise ValueError("Unknown provider status: fail closed")
    if observed.replacement_claimed:
        verdict = Verdict.SUBSTITUTED_HOLD
    elif observed.provider_status == "expired":
        verdict = Verdict.EXPIRED_HOLD
    elif observed.provider_status in {"deleted", "missing"}:
        verdict = Verdict.DISAPPEARED_HOLD
    elif observed.provider_status == "unavailable":
        verdict = Verdict.UNAVAILABLE_HOLD
    elif observed.original_artifact_id != original.artifact_id:
        verdict = Verdict.SUBSTITUTED_HOLD
    elif observed.raw_zip is None:
        verdict = Verdict.UNAVAILABLE_HOLD
    elif not hmac.compare_digest(hashlib.sha256(observed.raw_zip).hexdigest(), original.pinned_sha256):
        verdict = Verdict.MUTATED_HOLD
    else:
        verdict = Verdict.AVAILABLE_HOLD

    checkpoint_status = "NOT_PRESENT"
    if checkpoint is not None:
        if (not SHA256.fullmatch(checkpoint.claimed_sha256)
            or not checkpoint.custodian.strip()
            or not checkpoint.independently_verified):
            checkpoint_status = Verdict.CHECKPOINT_HOLD.value
        elif not hmac.compare_digest(checkpoint.claimed_sha256, original.pinned_sha256):
            checkpoint_status = Verdict.CHECKPOINT_HOLD.value
        else:
            checkpoint_status = Verdict.CHECKPOINT_MATCH_HOLD.value

    return {
        "phase": "AETHER-469",
        "original_artifact_id": original.artifact_id,
        "pinned_sha256": original.pinned_sha256,
        "classification": verdict.value,
        "external_checkpoint": checkpoint_status,
        "accepted_witnesses": 0,
        "authority": "HOLD",
        "recovery_authorized": False,
        "original_reissued": False,
    }
