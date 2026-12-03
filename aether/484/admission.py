"""AETHER-484 — external admission API boundary (injected, offline by default).

No independently provisioned remote API is configured. An injected callback
can simulate an atomic remote admission and a later authenticated readback,
but does not establish external custody. All classifications retain HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")
ZERO = "0" * 64

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Pin:
    custodian: str
    domain: str
    key_id: str
    public_key: bytes

@dataclass(frozen=True)
class Challenge:
    artifact_id: int
    original_sha256: str
    nonce_digest: str
    challenge_id: str
    minimum_sequence: int = 1

@dataclass(frozen=True)
class SignedReceipt:
    custodian: str
    domain: str
    key_id: str
    artifact_id: int
    original_sha256: str
    nonce_digest: str
    challenge_id: str
    decision: str
    sequence: int
    predecessor: str
    receipt_head: str
    signature: bytes

    def payload(self):
        return {
            "protocol": "AETHER-484-v1",
            "custodian": self.custodian, "domain": self.domain, "key_id": self.key_id,
            "artifact_id": self.artifact_id, "original_sha256": self.original_sha256,
            "nonce_digest": self.nonce_digest, "challenge_id": self.challenge_id,
            "decision": self.decision, "sequence": self.sequence,
            "predecessor": self.predecessor, "receipt_head": self.receipt_head,
        }

def expected_head(r):
    payload = r.payload().copy()
    payload.pop("receipt_head")
    return sha256(canonical(payload)).hexdigest()

def verdict(status):
    return {
        "phase": "AETHER-484", "classification": status,
        "simulated_api_exercised": False, "signed_readback_verified": False,
        "actual_remote_acquisition": False, "atomic_external_admission_verified": False,
        "independent_retention_verified": False, "independent_custody_verified": False,
        "accepted_witnesses": 0, "authority": "HOLD",
        "recovery_authorized": False, "historical_repair_authorized": False,
    }

def verify_receipt(receipt, pin, challenge):
    if not isinstance(receipt, SignedReceipt):
        return "RECEIPT_MISSING_OR_MALFORMED_HOLD"
    if not isinstance(pin, Pin) or not isinstance(challenge, Challenge):
        return "PIN_OR_CHALLENGE_MISSING_HOLD"
    if (not isinstance(pin.public_key, bytes) or len(pin.public_key) != 32 or
        not all(isinstance(x, str) and x for x in (pin.custodian,pin.domain,pin.key_id)) or
        pin.domain == "github.com"):
        return "UNTRUSTED_CUSTODIAN_PIN_HOLD"
    if (receipt.custodian, receipt.domain, receipt.key_id) != (pin.custodian,pin.domain,pin.key_id):
        return "SIGNED_CUSTODIAN_MISMATCH_HOLD"
    if (receipt.artifact_id != challenge.artifact_id or
        receipt.original_sha256 != challenge.original_sha256):
        return "ORIGINAL_COMMITMENT_FORK_HOLD"
    if (receipt.nonce_digest != challenge.nonce_digest or receipt.challenge_id != challenge.challenge_id):
        return "CHALLENGE_REPLAY_OR_SUBSTITUTION_HOLD"
    if (type(receipt.sequence) is not int or receipt.sequence < challenge.minimum_sequence or
        not isinstance(receipt.predecessor,str) or not HEX.fullmatch(receipt.predecessor) or
        receipt.decision not in ("ADMIT","DENY") or
        not isinstance(receipt.receipt_head,str) or not HEX.fullmatch(receipt.receipt_head) or
        not isinstance(receipt.signature,bytes)):
        return "RECEIPT_STRUCTURE_OR_ROLLBACK_HOLD"
    if receipt.receipt_head != expected_head(receipt):
        return "RECEIPT_HEAD_FORK_HOLD"
    try:
        Ed25519PublicKey.from_public_bytes(pin.public_key).verify(receipt.signature,canonical(receipt.payload()))
    except (InvalidSignature, ValueError, TypeError):
        return "INVALID_RECEIPT_SIGNATURE_HOLD"
    return None

def qualify(challenge, pin, *, admit=None, readback=None):
    out = verdict("EXTERNAL_API_UNCONFIGURED_HOLD")
    if not isinstance(challenge,Challenge) or not isinstance(pin,Pin):
        out["classification"]="PIN_OR_CHALLENGE_MISSING_HOLD"
        return out
    if (type(challenge.artifact_id) is not int or challenge.artifact_id < 1 or
        type(challenge.minimum_sequence) is not int or challenge.minimum_sequence < 1 or
        not isinstance(challenge.original_sha256,str) or not HEX.fullmatch(challenge.original_sha256) or
        not isinstance(challenge.nonce_digest,str) or not HEX.fullmatch(challenge.nonce_digest) or
        not isinstance(challenge.challenge_id,str) or len(challenge.challenge_id)<16):
        out["classification"]="INVALID_CHALLENGE_HOLD"
        return out
    if not callable(admit) or not callable(readback):
        return out
    try:
        initial=admit(challenge)
    except Exception:
        out["classification"]="ADMISSION_TRANSPORT_UNCERTAIN_HOLD"
        return out
    out["simulated_api_exercised"]=True
    problem=verify_receipt(initial,pin,challenge)
    if problem:
        out["classification"]=problem
        return out
    # Even a DENY decision must survive subsequent external readback.
    try:
        later=readback(challenge)
    except Exception:
        out["classification"]="EXTERNAL_READBACK_UNAVAILABLE_HOLD"
        return out
    problem=verify_receipt(later,pin,challenge)
    if problem:
        out["classification"]=problem
        return out
    if initial.payload()!=later.payload() or initial.signature!=later.signature:
        out["classification"]="ADMISSION_READBACK_EQUIVOCATION_HOLD"
        return out
    out["signed_readback_verified"]=True
    out["classification"]=(
        "SIGNED_DENIAL_RETAINED_CUSTODY_UNPROVEN_HOLD" if initial.decision=="DENY"
        else "SIGNED_ADMISSION_RETAINED_CUSTODY_UNPROVEN_HOLD"
    )
    return out
