"""AETHER-490 — frozen three-witness revocation ancestry and recovery refusal.

Read-only reconciliation of synthetic/caller-held anchors. A frozen snapshot
does NOT prove independent custody. No recovery, replacement, or historical
repair is ever authorized, even for a cryptographically consistent history.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"489"))
from succession import Enroll,Revoke,Ballot,qualify as qualify_489

HEX=re.compile(r"^[0-9a-f]{64}$")
ADMISSIBLE={"THREE_WITNESS_SUCCESSION_CUSTODY_UNPROVEN_HOLD",
            "HISTORICAL_EQUIVOCATION_PRESERVED_HOLD",
            "THREE_WITNESS_HEAD_FORK_HOLD",
            "ASYMMETRIC_WITNESS_SUCCESSION_HOLD"}
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(x):
    return sha256(canonical(x)).hexdigest()
def serialize(event):
    if not isinstance(event,(Enroll,Revoke,Ballot)):
        raise ValueError("invalid event")
    item={"payload":event.payload()}
    if isinstance(event,(Revoke,Ballot)):
        item["signature_hex"]=event.signature.hex()
    return item
def evidence(events):
    records=[serialize(e) for e in events]
    retire=[r for r in records if r["payload"]["type"]=="revoke"]
    ballots=[r for r in records if r["payload"]["type"]=="ballot"]
    return {"prefix_sha256":digest(records),
            "revocation_sha256":digest(retire),
            "ballot_sha256":digest(ballots)}
@dataclass(frozen=True)
class Frozen:
    count:int
    prefix_sha256:str
    revocation_sha256:str
    ballot_sha256:str
    declared_holder:str

def freeze(events,*,artifact_id,original_sha256,holder="fixture-holder"):
    if not isinstance(events,(tuple,list)) or not events:
        raise ValueError("empty freeze")
    checked=qualify_489(events,artifact_id=artifact_id,original_sha256=original_sha256)
    if checked["classification"] not in ADMISSIBLE:
        raise ValueError("invalid history")
    return Frozen(len(events),**evidence(events),declared_holder=holder)

def hold(code,checked=0,conflicts=0):
    return {"phase":"AETHER-490","classification":code,
            "frozen_events_checked":checked,"historical_conflicts_retained":conflicts,
            "independent_anchor_readback":False,
            "independent_custodian_verified":False,
            "recovery_authorized":False,"historical_repair_authorized":False,
            "accepted_witnesses":0,"authority":"HOLD"}

def verify(events,frozen,*,artifact_id,original_sha256,recovery_requested=False,
           claimed_external_head=None,maximum=1024):
    if not isinstance(frozen,Frozen):
        return hold("FROZEN_REVOCATION_ANCHOR_MISSING_HOLD")
    if (type(frozen.count) is not int or frozen.count<1 or
        not isinstance(frozen.declared_holder,str) or not frozen.declared_holder.strip() or
        not all(isinstance(x,str) and HEX.fullmatch(x) for x in (
            frozen.prefix_sha256,frozen.revocation_sha256,frozen.ballot_sha256))):
        return hold("MALFORMED_FROZEN_REVOCATION_ANCHOR_HOLD")
    if not isinstance(events,(list,tuple)) or len(events)>maximum:
        return hold("EVENT_CAPACITY_OR_TYPE_HOLD")
    if len(events)<frozen.count:
        return hold("FROZEN_HISTORY_TRUNCATION_HOLD")
    try:
        prefix=evidence(events[:frozen.count])
    except (ValueError,TypeError,AttributeError):
        return hold("INVALID_FROZEN_PREFIX_HOLD")
    if any(getattr(frozen,k)!=prefix[k] for k in (
        "prefix_sha256","revocation_sha256","ballot_sha256")):
        return hold("FROZEN_REVOCATION_OR_BALLOT_FORK_HOLD")
    before=qualify_489(events[:frozen.count],artifact_id=artifact_id,
                       original_sha256=original_sha256)
    if before["classification"] not in ADMISSIBLE:
        return hold("FROZEN_PREFIX_SIGNATURE_INVALID_HOLD")
    checked=qualify_489(events,artifact_id=artifact_id,original_sha256=original_sha256)
    if checked["classification"] not in ADMISSIBLE:
        return hold("POST_FREEZE_REVOCATION_OR_SUCCESSION_FORK_HOLD",frozen.count)
    conflicts=len(checked["historical_conflicts"])
    if claimed_external_head is not None:
        if not isinstance(claimed_external_head,str) or not HEX.fullmatch(claimed_external_head) or claimed_external_head!=frozen.prefix_sha256:
            return hold("CALLER_ASSERTED_EXTERNAL_ANCHOR_FORK_HOLD",frozen.count,conflicts)
    if conflicts:
        return hold("PRESERVED_HISTORICAL_EQUIVOCATION_HOLD",frozen.count,conflicts)
    if recovery_requested:
        return hold("UNAUTHORIZED_INDEPENDENT_RECOVERY_HOLD",frozen.count)
    if checked["classification"]!="THREE_WITNESS_SUCCESSION_CUSTODY_UNPROVEN_HOLD":
        return hold("POST_FREEZE_THREE_WITNESS_FORK_HOLD",frozen.count)
    return hold("FROZEN_REVOCATION_PARITY_CUSTODY_UNPROVEN_HOLD",frozen.count)
