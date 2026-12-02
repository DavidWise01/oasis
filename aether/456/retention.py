"""AETHER-456 — independently anchored retention readiness; never infer custody."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

EXPECTED_SOURCE = "e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d"
EXPECTED_CLASS = "EXTERNAL_WITNESS_UNOBSERVED_HOLD"
HOLD = {"operational_authority":"HOLD",
        "physical_act_allowed":False,
        "independent_custody_verified":False,
        "historical_finality_verified":False,
        "trusted_timestamp_verified":False,
        "distinct_custody_domains":1}
FIELDS = {"source_commitment", "nonce", "retained_bytes_sha256", "retained_at",
          "witness_domain", "key_id", "scope"}

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def hvalid(x):
    return type(x) is str and len(x)==64 and all(c in "0123456789abcdef" for c in x)

def verdict(code,**extra):
    return {**HOLD,"classification":code,**extra}

def qualify(source,registry=None,evidence=None,challenge=None):
    if type(source) is not dict or source.get("classification") != EXPECTED_CLASS:
        return verdict("HOSTED_455_SOURCE_NOT_QUALIFIED_HOLD")
    if not all(type(source.get(k)) is type(v) and source[k] == v for k,v in HOLD.items()):
        return verdict("HOSTED_455_GOVERNANCE_FORK_HOLD")
    if source.get("source_commitment") != EXPECTED_SOURCE:
        return verdict("HOSTED_455_SOURCE_COMMITMENT_FORK_HOLD")
    if registry is None or evidence is None or challenge is None:
        return verdict("EXTERNAL_RETENTION_AND_CHALLENGE_UNOBSERVED_HOLD",
                       source_commitment=EXPECTED_SOURCE)
    if not all(type(x) is dict for x in (registry,evidence,challenge)):
        return verdict("EXTERNAL_EVIDENCE_FORMAT_INVALID_HOLD")
    payload=evidence.get("payload")
    if type(payload) is not dict or set(payload) != FIELDS:
        return verdict("RETENTION_PAYLOAD_SCHEMA_FORK_HOLD")
    if not all(type(v) is str for v in payload.values()):
        return verdict("RETENTION_FIELD_TYPE_INVALID_HOLD")
    if payload["source_commitment"]!=EXPECTED_SOURCE or not hvalid(payload["retained_bytes_sha256"]):
        return verdict("RETENTION_SOURCE_IDENTITY_FORK_HOLD")
    if payload["scope"]!="commitment-only":
        return verdict("RETENTION_SCOPE_UNSUPPORTED_HOLD")
    if payload["witness_domain"]=="github.com" or not payload["witness_domain"] or len(payload["witness_domain"])>100:
        return verdict("WITNESS_DOMAIN_UNQUALIFIED_HOLD")
    if (registry.get("key_id")!=payload["key_id"] or
        registry.get("domain")!=payload["witness_domain"] or
        not registry.get("anchor_url")):
        return verdict("PUBLIC_KEY_ANCHOR_UNQUALIFIED_HOLD")
    if (challenge.get("nonce")!=payload["nonce"] or len(payload["nonce"])<32 or
        challenge.get("issuer")!="external" or challenge.get("independently_recorded") is not True):
        return verdict("FRESH_CHALLENGE_NOT_QUALIFIED_HOLD")
    if not payload["retained_at"].endswith("Z") or len(payload["retained_at"])<20:
        return verdict("RETENTION_TIME_FORMAT_INVALID_HOLD")
    try:
        public=base64.b64decode(registry["public_key_b64"],validate=True)
        signature=base64.b64decode(evidence["signature_b64"],validate=True)
        if len(public)!=32 or len(signature)!=64:
            raise ValueError("ED25519_BOUND")
        Ed25519PublicKey.from_public_bytes(public).verify(signature,canonical(payload))
    except (ValueError,TypeError,KeyError,InvalidSignature):
        return verdict("RETENTION_SIGNATURE_INVALID_HOLD")
    return verdict("SIGNATURE_VERIFIED_EXTERNAL_ANCHOR_UNVERIFIED_HOLD",
                   source_commitment=EXPECTED_SOURCE,
                   signature_verified=True,
                   external_key_ownership_verified=False,
                   independent_retention_verified=False,
                   independent_timestamp_verified=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    try:
        raw=args.source.read_bytes()
        if not 0<len(raw)<=65536:raise ValueError("SOURCE_SIZE")
        record=qualify(json.loads(raw))
    except (OSError,TypeError,ValueError):
        record=verdict("HOSTED_455_SOURCE_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    raw=canonical(record)+b"\n"
    with args.out.open("xb") as output:
        output.write(raw);output.flush();os.fsync(output.fileno())
    if args.out.read_bytes()!=raw:raise SystemExit("OUTPUT_READBACK")
    print(record["classification"])
    return 0 if record["classification"]=="EXTERNAL_RETENTION_AND_CHALLENGE_UNOBSERVED_HOLD" else 1

if __name__=="__main__":raise SystemExit(main())
