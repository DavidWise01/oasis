"""AETHER-455: cryptographic witness admission, never self-certified custody."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HOLD = {"operational_authority": "HOLD", "physical_act_allowed": False,
        "independent_custody_verified": False, "trusted_timestamp_verified": False,
        "historical_finality_verified": False, "distinct_custody_domains": 1}
EXPECTED = "PARALLEL_HISTORICAL_OBSERVATIONS_RECONCILED_GITHUB_HOLD"
SOURCE_FIELDS = ("original_445_zip_sha256", "original_445_member_sha256",
                 "original_444_zip_sha256", "original_444_json_sha256")
SCHEMA_FIELDS = ("domain", "key_id", "nonce", "source_commitment", "statement")
STATEMENT = "I attest to these source digests; independent retention is separately unverified."

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def hash_valid(v):
    return type(v) is str and len(v) == 64 and all(c in "0123456789abcdef" for c in v)

def result(classification, **extra):
    return {**HOLD, "classification": classification, **extra}

def qualify(source, witness=None, registry=None, challenge=None):
    if type(source) is not dict or source.get("classification") != EXPECTED:
        return result("RECONCILIATION_SOURCE_NOT_QUALIFIED_HOLD")
    if not all(source.get(k) == v for k, v in HOLD.items()):
        return result("RECONCILIATION_GOVERNANCE_FORK_HOLD")
    if not all(hash_valid(source.get(k)) for k in SOURCE_FIELDS):
        return result("SOURCE_DIGESTS_INVALID_HOLD")
    if source.get("historical_445_amended") is not False or source.get("historical_445_original_444_id_present") is not False:
        return result("HISTORICAL_PROVENANCE_FORK_HOLD")
    commitment = sha(canonical({k: source[k] for k in SOURCE_FIELDS}))
    if witness is None:
        return result("EXTERNAL_WITNESS_UNOBSERVED_HOLD", source_commitment=commitment)
    if type(witness) is not dict or type(registry) is not dict or type(challenge) is not dict:
        return result("WITNESS_TRUST_MATERIAL_UNOBSERVED_HOLD", source_commitment=commitment)
    payload = witness.get("payload")
    signature = witness.get("signature_b64")
    if type(payload) is not dict or set(payload) != set(SCHEMA_FIELDS) or any(type(v) is not str for v in payload.values()):
        return result("WITNESS_PAYLOAD_INVALID_HOLD", source_commitment=commitment)
    if payload["source_commitment"] != commitment or payload["statement"] != STATEMENT:
        return result("WITNESS_SOURCE_COMMITMENT_FORK_HOLD", source_commitment=commitment)
    if payload["domain"] == "github.com" or not payload["domain"] or len(payload["domain"]) > 100:
        return result("WITNESS_DOMAIN_UNQUALIFIED_HOLD", source_commitment=commitment)
    if registry.get("key_id") != payload["key_id"] or registry.get("domain") != payload["domain"]:
        return result("WITNESS_KEY_NOT_ANCHORED_HOLD", source_commitment=commitment)
    if challenge.get("nonce") != payload["nonce"] or type(payload["nonce"]) is not str or len(payload["nonce"]) < 32:
        return result("WITNESS_CHALLENGE_MISMATCH_HOLD", source_commitment=commitment)
    if challenge.get("issuer") != "external" or challenge.get("independently_recorded") is not True:
        return result("WITNESS_CHALLENGE_NOT_EXTERNALLY_ATTESTED_HOLD", source_commitment=commitment)
    try:
        pub = base64.b64decode(registry["ed25519_public_key_b64"], validate=True)
        sig = base64.b64decode(signature, validate=True)
        if len(pub) != 32 or len(sig) != 64:
            raise ValueError("KEY_LENGTH")
        Ed25519PublicKey.from_public_bytes(pub).verify(sig, canonical(payload))
    except (ValueError, TypeError, KeyError, InvalidSignature):
        return result("WITNESS_SIGNATURE_INVALID_HOLD", source_commitment=commitment)
    return result("WITNESS_SIGNATURE_VALID_RETENTION_UNVERIFIED_HOLD",
                  source_commitment=commitment, witness_key_id=payload["key_id"],
                  external_signature_verified=True,
                  external_storage_retention_verified=False,
                  external_key_ownership_verified=False)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        raw = args.source.read_bytes()
        if len(raw) > 65536:
            raise ValueError("SOURCE_BOUND")
        source = json.loads(raw)
        receipt = qualify(source)
    except (OSError, TypeError, ValueError):
        receipt = result("RECONCILIATION_SOURCE_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.is_symlink() or args.out.exists():
        raise SystemExit("OUTPUT_EXISTS_OR_SYMLINK")
    args.out.write_bytes(canonical(receipt) + b"\n")
    if json.loads(args.out.read_text()) != receipt:
        raise SystemExit("READBACK_FAILED")
    print(receipt["classification"])
    return 0 if receipt["classification"] == "EXTERNAL_WITNESS_UNOBSERVED_HOLD" else 1

if __name__ == "__main__":
    raise SystemExit(main())
