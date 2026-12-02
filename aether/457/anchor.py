"""AETHER-457: inspect external key/retention anchors, never self-certify custody."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

SOURCE_CLASS="EXTERNAL_RETENTION_AND_CHALLENGE_UNOBSERVED_HOLD"
SOURCE_COMMITMENT="e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"historical_finality_verified":False,
      "trusted_timestamp_verified":False,"distinct_custody_domains":1}

def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def digest(raw):return hashlib.sha256(raw).hexdigest()

def hex64(v):return type(v) is str and len(v)==64 and all(c in "0123456789abcdef" for c in v)

def fail(code,**details):
    return {**HOLD,"classification":code,**details}

def inspect(source,anchor=None,statement=None,challenge=None):
    if type(source) is not dict or source.get("classification")!=SOURCE_CLASS:
        return fail("AETHER456_RECEIPT_UNQUALIFIED_HOLD")
    if not all(type(source.get(k)) is type(v) and source[k]==v for k,v in HOLD.items()):
        return fail("AETHER456_GOVERNANCE_FORK_HOLD")
    if source.get("source_commitment")!=SOURCE_COMMITMENT:
        return fail("AETHER456_SOURCE_COMMITMENT_FORK_HOLD")
    if anchor is None or statement is None or challenge is None:
        return fail("INDEPENDENT_ANCHOR_UNOBSERVED_HOLD",source_commitment=SOURCE_COMMITMENT)
    if not all(type(x) is dict for x in (anchor,statement,challenge)):
        return fail("EXTERNAL_EVIDENCE_SCHEMA_INVALID_HOLD")
    try:
        url=anchor["anchor_url"]
        parts=urlsplit(url)
        if (parts.scheme!="https" or not parts.hostname or parts.username or parts.password
            or parts.fragment or parts.hostname=="github.com" or parts.hostname.endswith(".github.com")):
            return fail("KEY_ANCHOR_LOCATOR_UNQUALIFIED_HOLD")
        public=base64.b64decode(anchor["public_key_b64"],validate=True)
        signature=base64.b64decode(statement["signature_b64"],validate=True)
        if len(public)!=32 or len(signature)!=64:
            return fail("ED25519_KEY_OR_SIGNATURE_LENGTH_INVALID_HOLD")
        fingerprint=digest(public)
        if not hex64(anchor.get("public_key_sha256")) or anchor["public_key_sha256"]!=fingerprint:
            return fail("PUBLIC_KEY_FINGERPRINT_MISMATCH_HOLD")
        payload=statement["payload"]
        if type(payload) is not dict or set(payload)!={"source_commitment","key_id","nonce","retained_digest","retained_at"}:
            return fail("SIGNED_PAYLOAD_SCHEMA_FORK_HOLD")
        if not all(type(v) is str for v in payload.values()):
            return fail("SIGNED_PAYLOAD_TYPE_FORK_HOLD")
        if (payload["source_commitment"]!=SOURCE_COMMITMENT or
            payload["key_id"]!=anchor.get("key_id") or
            not hex64(payload["retained_digest"])):
            return fail("EXTERNAL_SOURCE_BINDING_FORK_HOLD")
        if (type(challenge.get("nonce")) is not str or len(challenge["nonce"])<32
            or challenge["nonce"]!=payload["nonce"]):
            return fail("CHALLENGE_BINDING_FORK_HOLD")
        if not payload["retained_at"].endswith("Z") or len(payload["retained_at"])<20:
            return fail("UNTRUSTED_TIMESTAMP_FORMAT_HOLD")
        Ed25519PublicKey.from_public_bytes(public).verify(signature,canonical(payload))
    except (KeyError,TypeError,ValueError,InvalidSignature):
        return fail("EXTERNAL_SIGNATURE_OR_SCHEMA_INVALID_HOLD")
    # A supplied HTTPS URL is not evidence of independently observed retrieval.
    # A supplied timestamp is not a trusted timestamp, and a verified key proves
    # only signing by that key, not legal ownership or retention.
    return fail("SIGNATURE_VALID_ANCHOR_CUSTODY_UNVERIFIED_HOLD",
                source_commitment=SOURCE_COMMITMENT,
                public_key_sha256=fingerprint,
                signature_verified=True,
                independent_anchor_retrieval_verified=False,
                independent_retention_verified=False,
                key_ownership_verified=False,
                challenge_freshness_verified=False)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    try:
        raw=args.source.read_bytes()
        if not 0<len(raw)<=65536:raise ValueError("RECEIPT_SIZE")
        record=inspect(json.loads(raw))
    except (OSError,TypeError,ValueError):
        record=fail("AETHER456_RECEIPT_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    data=canonical(record)+b"\n"
    with args.out.open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=data:raise SystemExit("OUTPUT_READBACK")
    print(record["classification"])
    return 0 if record["classification"]=="INDEPENDENT_ANCHOR_UNOBSERVED_HOLD" else 1

if __name__=="__main__":raise SystemExit(main())
