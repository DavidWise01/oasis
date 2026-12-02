"""AETHER-476: frozen prefix reconciliation against caller-supplied head evidence.

Offline, read-only qualification. The frozen snapshot is a historical challenge
INPUT. Matching it does not prove independent external retention or finality.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "475"))
from lifecycle import qualify as qualify_lifecycle

HEX = re.compile(r"^[0-9a-f]{64}$")
ACCEPTED_EVIDENCE_STATES = {
    "SIGNED_HISTORY_CUSTODY_UNPROVEN_HOLD",
    "HISTORICAL_EQUIVOCATION_PRESERVED_HOLD",
    "CROSS_WITNESS_HEAD_CONFLICT_HOLD",
}

@dataclass(frozen=True)
class FrozenHead:
    """Externally held only by assertion, never authenticated by this verifier."""
    event_count: int
    event_head_sha256: str
    retired_keys_sha256: str
    conflicts_sha256: str
    claimed_custodian: str
    claimed_domain: str

def freeze(events, *, original_artifact_id, original_sha256,
           claimed_custodian="fixture-custodian",
           claimed_domain="fixture.example"):
    if not events:
        raise ValueError("Cannot freeze empty history")
    report = qualify_lifecycle(events, original_artifact_id=original_artifact_id,
                               original_sha256=original_sha256)
    if report["classification"] not in ACCEPTED_EVIDENCE_STATES:
        raise ValueError("Cannot freeze invalid event history")
    return FrozenHead(
        event_count=len(events),
        event_head_sha256=report["ledger_head_sha256"],
        retired_keys_sha256=_digest(report["retired_keys"]),
        conflicts_sha256=_digest(report["historical_conflicts"]),
        claimed_custodian=claimed_custodian,
        claimed_domain=claimed_domain)

def _digest(rows):
    import json
    return hashlib.sha256(json.dumps(rows,sort_keys=True,
            separators=(",",":"),ensure_ascii=True).encode("ascii")).hexdigest()

def verify(events, frozen: FrozenHead | None, *,
           original_artifact_id, original_sha256, maximum=1024):
    output = {
        "phase": "AETHER-476",
        "classification": "FROZEN_HEAD_MISSING_HOLD",
        "prefix_events_verified": 0,
        "total_events_verified": 0,
        "retained_prior_conflicts": [],
        "external_anchor_independently_verified": False,
        "external_readback_performed": False,
        "independent_custody_verified": False,
        "accepted_witnesses": 0,
        "authority": "HOLD",
        "historical_repair_authorized": False,
        "recovery_authorized": False,
    }
    if frozen is None:
        return output
    if (not isinstance(frozen, FrozenHead)
        or type(frozen.event_count) is not int or frozen.event_count < 1
        or not all(isinstance(h,str) and bool(HEX.fullmatch(h)) for h in
                (frozen.event_head_sha256,frozen.retired_keys_sha256,
                 frozen.conflicts_sha256))
        or not isinstance(frozen.claimed_custodian,str) or not frozen.claimed_custodian.strip()
        or not isinstance(frozen.claimed_domain,str) or not frozen.claimed_domain.strip()):
        output["classification"] = "MALFORMED_FROZEN_HEAD_HOLD"
        return output
    if not isinstance(events,(list,tuple)) or len(events)>maximum:
        output["classification"] = "EVENT_CAPACITY_OR_TYPE_HOLD"
        return output
    if len(events)<frozen.event_count:
        output["classification"] = "HISTORICAL_TRUNCATION_HOLD"
        return output
    prefix=qualify_lifecycle(events[:frozen.event_count],
        original_artifact_id=original_artifact_id,original_sha256=original_sha256)
    if prefix["classification"] not in ACCEPTED_EVIDENCE_STATES:
        output["classification"] = "FROZEN_PREFIX_INVALID_HOLD"
        return output
    if (prefix["ledger_head_sha256"] != frozen.event_head_sha256
        or _digest(prefix["retired_keys"]) != frozen.retired_keys_sha256
        or _digest(prefix["historical_conflicts"]) != frozen.conflicts_sha256):
        output["classification"] = "FROZEN_ANCESTRY_OR_OMISSION_FORK_HOLD"
        return output
    output["prefix_events_verified"]=frozen.event_count
    output["retained_prior_conflicts"]=prefix["historical_conflicts"]
    complete=qualify_lifecycle(events,original_artifact_id=original_artifact_id,
                               original_sha256=original_sha256)
    if complete["classification"] not in ACCEPTED_EVIDENCE_STATES:
        output["classification"] = "POST_FREEZE_REVOCATION_OR_EVENT_FORK_HOLD"
        return output
    output["total_events_verified"]=len(events)
    output["classification"]="FROZEN_PREFIX_RECONCILED_EXTERNAL_CUSTODY_UNPROVEN_HOLD"
    return output
