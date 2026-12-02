"""AETHER-477: persisted checkpoint readback and split-history challenge.

Local filesystem receipt is a testable persistence boundary, NOT independent
external custody. Never overwrite a pinned first observation; no repair.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import os
import re

HEX = re.compile(r"^[0-9a-f]{64}$")

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Head:
    artifact_id: int
    original_sha256: str
    event_count: int
    event_head_sha256: str
    retirement_sha256: str
    conflicts_sha256: str

    def payload(self):
        return {
            "protocol": "AETHER-477-v1",
            "artifact_id": self.artifact_id,
            "original_sha256": self.original_sha256,
            "event_count": self.event_count,
            "event_head_sha256": self.event_head_sha256,
            "retirement_sha256": self.retirement_sha256,
            "conflicts_sha256": self.conflicts_sha256,
        }

    def digest(self):
        return sha256(canonical(self.payload())).hexdigest()

def valid(head):
    return (isinstance(head, Head) and type(head.artifact_id) is int and head.artifact_id > 0
        and type(head.event_count) is int and head.event_count > 0
        and all(isinstance(v,str) and HEX.fullmatch(v) for v in (
            head.original_sha256, head.event_head_sha256,
            head.retirement_sha256, head.conflicts_sha256)))

def outcome(classification, saved=None):
    return {
        "phase": "AETHER-477", "classification": classification,
        "saved_head_sha256": saved,
        "external_readback_verified": False,
        "independently_anchored": False,
        "cross_session_independent_custody": False,
        "accepted_witnesses": 0,
        "authority": "HOLD", "recovery_authorized": False,
        "historical_repair_authorized": False,
    }

def save_once(path, head):
    """Exclusive initial creation only. Any subsequent write is refused."""
    if not valid(head):
        return outcome("INVALID_HEAD_HOLD")
    path=Path(path)
    contents=canonical({"head":head.payload(),"commitment_sha256":head.digest()})+b"\n"
    try:
        flags=os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os,"O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd=os.open(path,flags,0o600)
    except FileExistsError:
        return outcome("FROZEN_HEAD_ALREADY_EXISTS_HOLD")
    except OSError:
        return outcome("PERSISTENCE_UNAVAILABLE_HOLD")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(contents)
            f.flush()
            os.fsync(f.fileno())
        return outcome("LOCAL_FROZEN_HEAD_CREATED_CUSTODY_UNPROVEN_HOLD",head.digest())
    except OSError:
        # A partial file remains quarantined: never overwrite or repair.
        return outcome("PARTIAL_WRITE_QUARANTINE_HOLD")

def readback(path, expected: Head, *, independently_retained_digest=None):
    if not valid(expected):
        return outcome("INVALID_HEAD_HOLD")
    try:
        data=Path(path).read_bytes()
    except OSError:
        return outcome("FROZEN_HEAD_UNAVAILABLE_HOLD")
    if len(data)>4096:
        return outcome("RECEIPT_SIZE_INVALID_HOLD")
    try:
        saved=json.loads(data)
        if not isinstance(saved,dict) or set(saved)!={"head","commitment_sha256"}:
            raise ValueError("bad envelope")
        contents=saved["head"]
        if not isinstance(contents,dict) or set(contents)!=set(expected.payload()):
            raise ValueError("bad head")
        if contents.get("protocol")!="AETHER-477-v1":
            raise ValueError("wrong protocol")
        digest=sha256(canonical(contents)).hexdigest()
        if not isinstance(saved["commitment_sha256"],str) or saved["commitment_sha256"]!=digest:
            return outcome("LOCAL_RECEIPT_MUTATED_HOLD")
        if digest!=expected.digest():
            return outcome("FROZEN_HEAD_SUBSTITUTION_OR_SPLIT_HISTORY_HOLD",digest)
        if independently_retained_digest is not None:
            if (not isinstance(independently_retained_digest,str)
                or not HEX.fullmatch(independently_retained_digest)
                or independently_retained_digest!=digest):
                return outcome("EXTERNAL_HEAD_FORK_HOLD",digest)
        return outcome("PERSISTED_HEAD_PARITY_CUSTODY_UNPROVEN_HOLD",digest)
    except (ValueError,TypeError,UnicodeError,KeyError,AttributeError):
        return outcome("MALFORMED_PERSISTED_RECEIPT_HOLD")

def challenge_branches(frozen: Head, left: Head, right: Head):
    if not all(valid(h) for h in (frozen,left,right)):
        return outcome("INVALID_HEAD_HOLD")
    if (frozen.artifact_id!=left.artifact_id or frozen.artifact_id!=right.artifact_id
        or frozen.original_sha256!=left.original_sha256
        or frozen.original_sha256!=right.original_sha256):
        return outcome("ORIGINAL_HISTORY_SUBSTITUTION_HOLD")
    if left.event_count==frozen.event_count and left.digest()!=frozen.digest():
        return outcome("FROZEN_PREFIX_FORK_HOLD")
    if right.event_count==frozen.event_count and right.digest()!=frozen.digest():
        return outcome("FROZEN_PREFIX_FORK_HOLD")
    if left.event_count<frozen.event_count or right.event_count<frozen.event_count:
        return outcome("ROLLBACK_BEFORE_FROZEN_HEAD_HOLD")
    if left.event_count==right.event_count and left.digest()!=right.digest():
        return outcome("SPLIT_HISTORY_CONFLICT_HOLD")
    # Equal heads have matching commitments; successors still need full ancestry.
    return outcome("HEAD_COMPARISON_ONLY_ANCESTRY_UNVERIFIED_HOLD")
