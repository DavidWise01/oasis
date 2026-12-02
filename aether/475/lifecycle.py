"""AETHER-475: immutable witness lifecycle, signed revocation, historical conflicts.

Qualification-only deterministic event replay. Event order is ledger order, not
trusted wall-clock time. This does not establish external retention or authority.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX = re.compile(r"^[0-9a-f]{64}$")
ZERO = "0" * 64

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Enrollment:
    witness: str
    domain: str
    epoch: int
    key_id: str
    public_key: bytes
    previous_enrollment: str

    def payload(self):
        return {"type": "enroll", "witness": self.witness, "domain": self.domain,
                "epoch": self.epoch, "key_id": self.key_id,
                "public_key": self.public_key.hex(), "previous_enrollment": self.previous_enrollment}

    def commitment(self):
        return sha256(canonical(self.payload())).hexdigest()

@dataclass(frozen=True)
class Claim:
    witness: str
    epoch: int
    key_id: str
    artifact_id: int
    original_sha256: str
    head_sha256: str
    signature: bytes

    def payload(self):
        return {"type": "claim", "witness": self.witness, "epoch": self.epoch,
                "key_id": self.key_id, "artifact_id": self.artifact_id,
                "original_sha256": self.original_sha256, "head_sha256": self.head_sha256}

@dataclass(frozen=True)
class Revocation:
    witness: str
    epoch: int
    key_id: str
    reason: str
    signature: bytes

    def payload(self):
        return {"type": "revoke", "witness": self.witness, "epoch": self.epoch,
                "key_id": self.key_id, "reason": self.reason}

def event_hash(event):
    return sha256(canonical({"protocol": "AETHER-475-v1", "payload": event.payload(),
                             "signature": getattr(event, "signature", b"").hex()})).hexdigest()

def qualify(events, *, original_artifact_id, original_sha256,
            source_domain="github.com", ceiling=1024):
    out = {"phase": "AETHER-475", "classification": "NO_EVENTS_HOLD",
           "events_verified": 0, "ledger_head_sha256": ZERO,
           "historical_conflicts": [], "retired_keys": [],
           "accepted_witnesses": 0, "authority": "HOLD",
           "external_custody_verified": False, "recovery_authorized": False,
           "historical_repair_authorized": False}
    if (type(original_artifact_id) is not int or original_artifact_id <= 0
        or not isinstance(original_sha256, str) or not HEX.fullmatch(original_sha256)):
        raise ValueError("Invalid original")
    if not isinstance(events, (tuple, list)) or len(events) > ceiling:
        out["classification"] = "INVALID_LEDGER_CAPACITY_HOLD"
        return out
    if not events:
        return out
    latest = {}
    enrollment_keys = {}
    revoked = set()
    observed_heads = {}
    chain = ZERO
    def fail(code):
        out["classification"] = code
        return out
    for event in events:
        if isinstance(event, Enrollment):
            if (not all(isinstance(s,str) and bool(s.strip()) for s in
                        (event.witness,event.domain,event.key_id))
                or type(event.epoch) is not int or event.epoch < 1
                or not isinstance(event.public_key, bytes) or len(event.public_key) != 32
                or not isinstance(event.previous_enrollment,str)
                or not HEX.fullmatch(event.previous_enrollment)):
                return fail("INVALID_ENROLLMENT_HOLD")
            if event.domain == source_domain:
                return fail("SAME_PROVIDER_HOLD")
            old = latest.get(event.witness)
            if old is None:
                if event.epoch != 1 or event.previous_enrollment != ZERO:
                    return fail("ENROLLMENT_ANCESTRY_FORK_HOLD")
            else:
                if (event.epoch != old.epoch+1 or
                    event.previous_enrollment != old.commitment() or event.domain != old.domain or
                    (event.witness,old.epoch) not in revoked):
                    return fail("UNAUTHORIZED_SUCCESSION_HOLD")
            latest[event.witness] = event
            enrollment_keys[(event.witness,event.epoch)] = event
        elif isinstance(event, (Claim,Revocation)):
            if (type(event.epoch) is not int or not isinstance(event.signature, bytes)):
                return fail("INVALID_SIGNED_EVENT_HOLD")
            entry=enrollment_keys.get((event.witness,event.epoch))
            if entry is None or event.key_id != entry.key_id:
                return fail("UNKNOWN_SIGNING_EPOCH_HOLD")
            if (event.witness,event.epoch) in revoked:
                return fail("REVOKED_KEY_REUSE_HOLD")
            if isinstance(event,Claim):
                if (type(event.artifact_id) is not int or event.artifact_id != original_artifact_id
                    or event.original_sha256 != original_sha256 or
                    not isinstance(event.head_sha256,str) or not HEX.fullmatch(event.head_sha256)):
                    return fail("ORIGINAL_OR_HEAD_FORK_HOLD")
            else:
                if not isinstance(event.reason,str) or not event.reason.strip():
                    return fail("INVALID_REVOCATION_REASON_HOLD")
            try:
                Ed25519PublicKey.from_public_bytes(entry.public_key).verify(
                    event.signature,canonical({"protocol":"AETHER-475-v1","payload":event.payload()}))
            except (InvalidSignature,ValueError,TypeError):
                return fail("INVALID_EVENT_SIGNATURE_HOLD")
            if isinstance(event,Revocation):
                revoked.add((event.witness,event.epoch))
                out["retired_keys"].append({"witness":event.witness,"epoch":event.epoch})
            else:
                oldheads=observed_heads.setdefault(event.witness,set())
                if oldheads and event.head_sha256 not in oldheads:
                    out["historical_conflicts"].append({
                        "witness":event.witness,"earlier_heads":sorted(oldheads),
                        "competing_head":event.head_sha256})
                oldheads.add(event.head_sha256)
        else:
            return fail("INVALID_EVENT_TYPE_HOLD")
        chain = sha256(bytes.fromhex(chain)+bytes.fromhex(event_hash(event))).hexdigest()
        out["events_verified"] += 1
        out["ledger_head_sha256"] = chain
    if out["historical_conflicts"]:
        return fail("HISTORICAL_EQUIVOCATION_PRESERVED_HOLD")
    if len(set.union(*observed_heads.values())) > 1 if observed_heads else False:
        return fail("CROSS_WITNESS_HEAD_CONFLICT_HOLD")
    return fail("SIGNED_HISTORY_CUSTODY_UNPROVEN_HOLD")
