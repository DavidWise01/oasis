"""AETHER-474: offline witness enrollment and signed history equivocation gate.

Out-of-band enrollments are INPUTS, not established independent custody.
This module never elevates authority, admits witnesses, repairs original evidence,
or treats caller-provided history as externally retained.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Enrollment:
    witness_id: str
    custody_domain: str
    key_id: str
    public_key: bytes
    epoch: int
    prior_enrollment_sha256: str

    def commitment(self):
        return sha256(canonical({
            "protocol": "AETHER-474-ENROLL-v1",
            "witness_id": self.witness_id,
            "custody_domain": self.custody_domain,
            "key_id": self.key_id,
            "public_key_hex": self.public_key.hex(),
            "epoch": self.epoch,
            "prior_enrollment_sha256": self.prior_enrollment_sha256,
        })).hexdigest()

@dataclass(frozen=True)
class Claim:
    witness_id: str
    custody_domain: str
    key_id: str
    epoch: int
    original_artifact_id: int
    original_zip_sha256: str
    receipt_head_sha256: str
    signature: bytes

    def payload(self):
        return {
            "protocol": "AETHER-474-CLAIM-v1",
            "witness_id": self.witness_id,
            "custody_domain": self.custody_domain,
            "key_id": self.key_id,
            "epoch": self.epoch,
            "original_artifact_id": self.original_artifact_id,
            "original_zip_sha256": self.original_zip_sha256,
            "receipt_head_sha256": self.receipt_head_sha256,
        }

def verify(enrollments, claims, *, original_artifact_id, original_zip_sha256,
           source_domain="github.com", max_records=1024):
    result = {
        "phase": "AETHER-474",
        "classification": "MISSING_WITNESS_EVIDENCE_HOLD",
        "verified_claims": 0,
        "claimed_witnesses": 0,
        "equivocation_detected": False,
        "out_of_band_enrollment_verified": False,
        "external_retention_verified": False,
        "independent_custody_verified": False,
        "accepted_witnesses": 0,
        "authority": "HOLD",
        "recovery_authorized": False,
        "historical_repair_authorized": False,
    }
    if (type(original_artifact_id) is not int or original_artifact_id <= 0
        or not isinstance(original_zip_sha256, str) or not HEX.fullmatch(original_zip_sha256)):
        raise ValueError("invalid immutable original")
    if (not isinstance(enrollments, (tuple, list)) or not isinstance(claims, (tuple, list))
        or len(enrollments) + len(claims) > max_records):
        result["classification"] = "CAPACITY_OR_TYPE_HOLD"
        return result
    if not enrollments or not claims:
        return result

    keys = {}
    latest = {}
    for enrollment in enrollments:
        if (not isinstance(enrollment, Enrollment)
            or not all(isinstance(x, str) and bool(x.strip()) for x in
                       (enrollment.witness_id, enrollment.custody_domain, enrollment.key_id))
            or not isinstance(enrollment.public_key, bytes) or len(enrollment.public_key) != 32
            or type(enrollment.epoch) is not int or enrollment.epoch < 1
            or not isinstance(enrollment.prior_enrollment_sha256, str)
            or not HEX.fullmatch(enrollment.prior_enrollment_sha256)):
            result["classification"] = "INVALID_ENROLLMENT_HOLD"
            return result
        if enrollment.custody_domain == source_domain:
            result["classification"] = "SAME_PROVIDER_ENROLLMENT_HOLD"
            return result
        identity = enrollment.witness_id
        prev = latest.get(identity)
        if prev is None:
            if enrollment.epoch != 1 or enrollment.prior_enrollment_sha256 != "0"*64:
                result["classification"] = "ENROLLMENT_ANCESTRY_FORK_HOLD"
                return result
        elif (enrollment.epoch != prev.epoch + 1
              or enrollment.prior_enrollment_sha256 != prev.commitment()
              or enrollment.custody_domain != prev.custody_domain):
            result["classification"] = "ENROLLMENT_ANCESTRY_FORK_HOLD"
            return result
        key = (identity, enrollment.epoch)
        if key in keys:
            result["classification"] = "ENROLLMENT_REPLAY_HOLD"
            return result
        keys[key] = enrollment
        latest[identity] = enrollment

    history = {}
    for claim in claims:
        if (not isinstance(claim, Claim) or type(claim.epoch) is not int
            or not isinstance(claim.receipt_head_sha256, str)
            or not HEX.fullmatch(claim.receipt_head_sha256)
            or not isinstance(claim.signature, bytes)):
            result["classification"] = "INVALID_CLAIM_HOLD"
            return result
        entry = keys.get((claim.witness_id, claim.epoch))
        if (entry is None or entry.key_id != claim.key_id
            or entry.custody_domain != claim.custody_domain):
            result["classification"] = "UNENROLLED_SIGNER_HOLD"
            return result
        if (claim.original_artifact_id != original_artifact_id
            or claim.original_zip_sha256 != original_zip_sha256):
            result["classification"] = "ORIGINAL_HISTORY_FORK_HOLD"
            return result
        try:
            Ed25519PublicKey.from_public_bytes(entry.public_key).verify(
                claim.signature, canonical(claim.payload()))
        except (InvalidSignature, ValueError, TypeError):
            result["classification"] = "INVALID_WITNESS_SIGNATURE_HOLD"
            return result
        prior = history.get(claim.witness_id)
        if prior is not None and prior != claim.receipt_head_sha256:
            result["classification"] = "CROSS_EPOCH_EQUIVOCATION_HOLD"
            result["equivocation_detected"] = True
            return result
        history[claim.witness_id] = claim.receipt_head_sha256
        result["verified_claims"] += 1
    if len(set(history.values())) > 1:
        result["classification"] = "CROSS_CUSTODIAN_CONFLICT_HOLD"
        result["equivocation_detected"] = True
        return result
    result["claimed_witnesses"] = len(history)
    result["classification"] = "SIGNED_WITNESS_AGREEMENT_CUSTODY_UNPROVEN_HOLD"
    return result
