"""AETHER-472: provenance-claim and append-only receipt ancestry qualification.

Offline verifier only. Channel labels, TLS metadata, and timestamp attestation
are caller-supplied; none proves independent acquisition or storage custody.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")
ZERO = "0" * 64

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

def digest(value):
    return sha256(canonical(value)).hexdigest()

@dataclass(frozen=True)
class Pin:
    key_id: str
    public_key: bytes
    asserted_domain: str

@dataclass(frozen=True)
class Receipt:
    sequence: int
    previous_sha256: str
    artifact_id: int
    original_zip_sha256: str
    acquired_zip_sha256: str
    endpoint: str
    asserted_domain: str
    asserted_tls_peer_sha256: str
    timestamp: str
    key_id: str
    signature: bytes

    def payload(self):
        return {
            "protocol": "AETHER-472-v1",
            "sequence": self.sequence,
            "previous_sha256": self.previous_sha256,
            "artifact_id": self.artifact_id,
            "original_zip_sha256": self.original_zip_sha256,
            "acquired_zip_sha256": self.acquired_zip_sha256,
            "endpoint": self.endpoint,
            "asserted_domain": self.asserted_domain,
            "asserted_tls_peer_sha256": self.asserted_tls_peer_sha256,
            "timestamp": self.timestamp,
            "key_id": self.key_id,
        }

    def receipt_sha256(self):
        return digest({"payload": self.payload(), "signature_hex": self.signature.hex()})

def verify_chain(receipts, *, original_artifact_id, original_zip_sha256,
                 pin: Pin | None, externally_anchored_head=None,
                 source_domain="github.com", max_receipts=1024):
    result = {
        "phase": "AETHER-472",
        "classification": "UNVERIFIED_PROVENANCE_HOLD",
        "observed_receipts": 0,
        "computed_head_sha256": None,
        "external_head_anchored": False,
        "verified_live_external_acquisition": False,
        "independently_authenticated_channel": False,
        "trusted_time_verified": False,
        "independent_retention_verified": False,
        "independent_custody_verified": False,
        "accepted_witnesses": 0,
        "authority": "HOLD",
        "recovery_authorized": False,
        "historical_repair_authorized": False,
    }
    if (not isinstance(original_artifact_id, int) or isinstance(original_artifact_id, bool)
        or original_artifact_id <= 0 or not isinstance(original_zip_sha256, str)
        or not HEX.fullmatch(original_zip_sha256)):
        raise ValueError("Invalid original immutable commitment")
    if not isinstance(receipts, (tuple, list)) or len(receipts) > max_receipts:
        result["classification"] = "RECEIPT_CAPACITY_OR_TYPE_HOLD"
        return result
    if not receipts:
        result["classification"] = "NO_EXTERNAL_RECEIPTS_HOLD"
        return result
    seen = set()
    predecessor = ZERO
    for index, receipt in enumerate(receipts, 1):
        if not isinstance(receipt, Receipt):
            result["classification"] = "RECEIPT_MALFORMED_HOLD"
            return result
        if (type(receipt.sequence) is not int or receipt.sequence != index
            or receipt.previous_sha256 != predecessor
            or receipt.previous_sha256 in seen):
            result["classification"] = "RECEIPT_REPLAY_OR_ANCESTRY_FORK_HOLD"
            return result
        if (type(receipt.artifact_id) is not int or receipt.artifact_id != original_artifact_id
            or receipt.original_zip_sha256 != original_zip_sha256
            or receipt.acquired_zip_sha256 != original_zip_sha256):
            result["classification"] = "ORIGINAL_BYTE_PARITY_FORK_HOLD"
            return result
        if (not isinstance(receipt.endpoint, str) or not receipt.endpoint.startswith("https://")
            or not isinstance(receipt.asserted_domain, str) or not receipt.asserted_domain.strip()
            or not isinstance(receipt.asserted_tls_peer_sha256, str)
            or not HEX.fullmatch(receipt.asserted_tls_peer_sha256)
            or not isinstance(receipt.timestamp, str) or not receipt.timestamp.endswith("Z")
            or not isinstance(receipt.key_id, str) or not receipt.key_id.strip()
            or not isinstance(receipt.signature, bytes)):
            result["classification"] = "PROVENANCE_METADATA_INVALID_HOLD"
            return result
        if receipt.asserted_domain == source_domain:
            result["classification"] = "SAME_PROVIDER_CLAIM_HOLD"
            return result
        if (not isinstance(pin, Pin) or receipt.key_id != pin.key_id
            or receipt.asserted_domain != pin.asserted_domain
            or not isinstance(pin.public_key, bytes) or len(pin.public_key) != 32):
            result["classification"] = "UNPINNED_ACQUISITION_SIGNER_HOLD"
            return result
        try:
            Ed25519PublicKey.from_public_bytes(pin.public_key).verify(
                receipt.signature, canonical(receipt.payload())
            )
        except (InvalidSignature, ValueError, TypeError):
            result["classification"] = "ACQUISITION_SIGNATURE_INVALID_HOLD"
            return result
        seen.add(predecessor)
        predecessor = receipt.receipt_sha256()
        result["observed_receipts"] = index
        result["computed_head_sha256"] = predecessor
    if externally_anchored_head is not None:
        if (not isinstance(externally_anchored_head, str)
            or not HEX.fullmatch(externally_anchored_head)
            or externally_anchored_head != predecessor):
            result["classification"] = "EXTERNAL_HEAD_FORK_HOLD"
            return result
        # The supplied anchor hash is not evidence that an external custodian stored it.
        result["classification"] = "ASSERTED_HEAD_MATCH_CUSTODY_UNPROVEN_HOLD"
    else:
        result["classification"] = "SIGNED_RECEIPT_CHAIN_UNANCHORED_HOLD"
    return result
