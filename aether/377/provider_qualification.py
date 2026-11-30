#!/usr/bin/env python3
"""AETHER-377-RS: offline qualification of claimed external providers.
No source-name, signed-hash or timestamp field can establish independent custody.
"""
import base64, hashlib, json, re
from datetime import datetime, timezone

HOLD = {
    "operational_authority": "HOLD", "physical_act_allowed": False,
    "physical_qualification_percent": 0, "independent_custody_verified": False,
    "trusted_timestamp_verified": False, "historical_finality_verified": False,
    "provider_identity_authenticated": False,
}
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()
def sha(value):
    return sha_bytes(canonical(value))
def need(condition, reason):
    if not condition: raise ValueError(reason)
def exact(value, keys, reason):
    need(isinstance(value, dict) and set(value) == set(keys), reason)
def h64(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None
def utc(value):
    need(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value) is not None, "UTC_FORMAT")
    try: return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as ex: raise ValueError("UTC_CALENDAR") from ex
def bytes_from_b64(value, limit):
    need(isinstance(value, str) and len(value) <= 4 * ((limit + 2) // 3), "CAPTURE_BOUND")
    try: raw = base64.b64decode(value, validate=True)
    except (ValueError, TypeError) as ex: raise ValueError("INVALID_BASE64") from ex
    need(len(raw) <= limit and base64.b64encode(raw).decode("ascii") == value, "NONCANONICAL_CAPTURE")
    return raw

def qualify(plan, fixed_anchor_sha256, challenge, records, externally_authenticated=None):
    """No callback or self-reported field may elevate the custody verdict."""
    exact(plan, {"schema", "anchor_id", "body_sha256", "challenge_sha256",
                 "max_bytes", "providers"}, "PLAN_SCHEMA")
    need(plan["schema"] == "AETHER-377/provider-plan-v1" and h64(fixed_anchor_sha256)
         and sha(plan) == fixed_anchor_sha256, "FIXED_ANCHOR_CHANGED")
    need(isinstance(plan["anchor_id"], str) and len(plan["anchor_id"]) >= 4, "ANCHOR_ID")
    need(h64(plan["body_sha256"]) and h64(plan["challenge_sha256"]), "PLAN_DIGEST")
    bound = plan["max_bytes"]
    need(type(bound) is int and 1 <= bound <= 65536, "SIZE_BOUND")
    providers = plan["providers"]
    need(isinstance(providers, list) and len(providers) == 3, "PROVIDER_COUNT")
    ids = set(); hosts = set()
    for item in providers:
        exact(item, {"id", "host", "operator_claim"}, "PROVIDER_SCHEMA")
        name, host = item["id"], item["host"]
        need(isinstance(name,str) and re.fullmatch(r"[a-z][a-z0-9-]{2,31}",name), "PROVIDER_ID")
        need(isinstance(host,str) and re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)+",host), "HOST_FORMAT")
        need(isinstance(item["operator_claim"],str) and len(item["operator_claim"])>=4,"OPERATOR_CLAIM")
        need(name not in ids and host not in hosts, "DUPLICATE_PROVIDER_OR_HOST")
        ids.add(name); hosts.add(host)
    exact(challenge, {"schema", "event_id", "event_utc_claim", "body_sha256"}, "CHALLENGE_SCHEMA")
    need(challenge["schema"] == "AETHER-377/challenge-v1" and sha(challenge) == plan["challenge_sha256"], "CHALLENGE_PIN_CHANGED")
    need(isinstance(challenge["event_id"],str) and len(challenge["event_id"])>=4
         and challenge["body_sha256"]==plan["body_sha256"],"CHALLENGE_BINDING")
    event_time = utc(challenge["event_utc_claim"])
    need(isinstance(records,list) and len(records)==3, "RECORD_COUNT")
    by_id = {x["id"]: x for x in providers}
    seen=set()
    for rec in records:
        exact(rec, {"schema", "provider_id", "host", "body_b64", "content_sha256",
                    "archived_utc_claim", "retrieved_utc_claim", "transport_claim",
                    "archive_receipt_sha256", "operator_claim"}, "RECORD_SCHEMA")
        need(rec["schema"]=="AETHER-377/provider-export-v1","RECORD_VERSION")
        name=rec["provider_id"]
        need(name in by_id and name not in seen, "RECORD_DUPLICATE_OR_UNKNOWN")
        seen.add(name)
        p=by_id[name]
        need(rec["host"]==p["host"] and rec["operator_claim"]==p["operator_claim"], "PROVIDER_BINDING")
        body=bytes_from_b64(rec["body_b64"],bound)
        need(sha_bytes(body)==rec["content_sha256"]==plan["body_sha256"], "CONTENT_FORK")
        need(h64(rec["archive_receipt_sha256"]), "RECEIPT_FORMAT")
        need(rec["transport_claim"] in ("TLS_CA_CLAIM", "OFFLINE_EXPORT"), "TRANSPORT_CLAIM")
        archived=utc(rec["archived_utc_claim"])
        retrieved=utc(rec["retrieved_utc_claim"])
        need(archived < event_time and archived <= retrieved, "TIME_ORDER_CONFLICT")
    # External authentication is intentionally not inferred from caller labels or bool flags.
    return {**HOLD, "synthetic_provider_agreement": True, "matching_export_claims": 3,
        "classification": "CLAIMED_PROVIDER_AGREEMENT_HOLD",
        "reasons": ["ANCHOR_CUSTODY_NOT_PROVEN", "PROVIDER_CONTROL_NOT_AUTHENTICATED",
                    "TRANSPORT_CLAIMS_UNATTESTED", "ARCHIVED_TIMES_NOT_TRUSTED"]}
def assess(*args):
    try:return qualify(*args)
    except (ValueError,TypeError,KeyError,AttributeError) as ex:
        return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(ex)[:120]}
