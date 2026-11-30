"""AETHER-386: exact-byte public record acquisition and admission, no authority elevation.

Network acquisition is deliberately out of scope: ingest bytes from a separately
recorded retrieval, do not use a mutable endpoint to bootstrap its own trust key.
"""
import base64
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

HOLD = {"operational_authority": "HOLD", "physical_act_allowed": False,
        "physical_qualification_percent": 0, "independent_custody_verified": False,
        "trusted_timestamp_verified": False, "historical_finality_verified": False,
        "external_root_authenticated": False}
MAX_BYTES = 65536


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def exact(value, fields, reason):
    require(type(value) is dict and set(value) == set(fields), reason)


def h64(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def utc(value):
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value), "UTC_FORMAT")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ValueError("UTC_INVALID") from exc


def https_url(value):
    require(isinstance(value, str) and len(value) <= 2048, "SOURCE_URL")
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as exc:
        raise ValueError("SOURCE_URL") from exc
    require(parts.scheme == "https" and parts.hostname and port in (None, 443)
            and parts.username is None and parts.password is None
            and not parts.fragment and not parts.query and parts.path.startswith("/"), "SOURCE_URL")
    require(re.fullmatch(r"[a-z][a-z0-9.-]*\.[a-z]{2,}", parts.hostname)
            and ".." not in parts.hostname
            and not parts.hostname.endswith((".local", ".internal", ".localhost")), "SOURCE_HOST")


def decode(value, bound):
    require(isinstance(value, str) and len(value) <= 4 * ((bound + 2) // 3), "BYTE_BOUND")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("BASE64_INVALID") from exc
    require(len(raw) <= bound and base64.b64encode(raw).decode("ascii") == value, "BODY_NONCANONICAL")
    return raw


def verify(plan, frozen_plan_sha, captures, separately_held_record_sha):
    exact(plan, {"schema", "checkpoint_sha256", "event_utc_claim", "source_urls", "max_bytes"}, "PLAN_SCHEMA")
    require(plan["schema"] == "AETHER-386/acquisition-plan-v1"
            and h64(frozen_plan_sha) and sha(canonical(plan)) == frozen_plan_sha, "PLAN_PIN_CHANGED")
    require(h64(plan["checkpoint_sha256"]) and h64(separately_held_record_sha), "HASH_FORMAT")
    bound = plan["max_bytes"]
    require(type(bound) is int and 1 <= bound <= MAX_BYTES, "BYTE_LIMIT")
    event = utc(plan["event_utc_claim"])
    urls = plan["source_urls"]
    require(type(urls) is list and len(urls) == 2 and len(set(urls)) == 2, "SOURCE_COUNT")
    for url in urls:
        https_url(url)
    require(type(captures) is list and len(captures) == 2, "CAPTURE_COUNT")
    seen = set()
    for capture in captures:
        exact(capture, {"schema", "source_url", "raw_b64", "raw_sha256", "recorded_utc_claim",
                        "retrieved_utc_claim", "transport_claim", "record_identifier"}, "CAPTURE_SCHEMA")
        require(capture["schema"] == "AETHER-386/capture-v1", "CAPTURE_VERSION")
        url = capture["source_url"]
        require(url in urls and url not in seen, "SOURCE_CONFLICT")
        seen.add(url)
        require(capture["transport_claim"] in ("OFFLINE_EXPORT", "SYSTEM_CA_HTTPS_CLAIM"), "TRANSPORT_CLAIM")
        require(isinstance(capture["record_identifier"], str) and 8 <= len(capture["record_identifier"]) <= 128,
                "RECORD_IDENTIFIER")
        raw = decode(capture["raw_b64"], bound)
        require(sha(raw) == capture["raw_sha256"] == plan["checkpoint_sha256"] == separately_held_record_sha,
                "CAPTURE_DIGEST_CHANGED")
        recorded, retrieved = utc(capture["recorded_utc_claim"]), utc(capture["retrieved_utc_claim"])
        require(recorded < event and recorded <= retrieved, "CLAIMED_TIME_CONFLICT")
    return {**HOLD, "classification": "REPRODUCIBLE_PUBLIC_CLAIMS_HOLD",
            "matching_captured_byte_digests": 2, "signature_verified": False,
            "key_independently_trusted": False,
            "reasons": ["NO_AUTHENTICATED_OPERATOR_KEY", "HISTORICAL_TIMES_UNTRUSTED",
                        "OUTSIDE_PIN_CUSTODY_UNPROVEN", "SOURCE_LABELS_NOT_INDEPENDENT_WITNESSES"]}


def assess(*args):
    try:
        return verify(*args)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return {**HOLD, "classification": "QUARANTINE_HOLD", "reason": str(exc)[:120]}
