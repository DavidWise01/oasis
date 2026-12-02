"""AETHER-459 — non-authoritative challenge transcript and retention preflight."""
import argparse, base64, hashlib, json, os
from pathlib import Path
from datetime import datetime, timezone
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

SOURCE_COMMITMENT="e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d"
EXPECTED="EXTERNAL_CUSTODIAN_NOT_REGISTERED_HOLD"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"trusted_timestamp_verified":False,
      "historical_finality_verified":False,"distinct_custody_domains":1}

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def hex64(v):
    return type(v) is str and len(v)==64 and all(c in "0123456789abcdef" for c in v)

def result(name,**fields):
    return {**HOLD,"classification":name,**fields}

def qualify(previous,registration=None,challenge=None,response=None,retention=None):
    if type(previous) is not dict or previous.get("classification")!=EXPECTED:
        return result("AETHER458_SOURCE_UNQUALIFIED_HOLD")
    if any(type(previous.get(k)) is not type(v) or previous[k]!=v for k,v in HOLD.items()):
        return result("AETHER458_GOVERNANCE_FORK_HOLD")
    if previous.get("source_commitment")!=SOURCE_COMMITMENT:
        return result("AETHER458_SOURCE_COMMITMENT_FORK_HOLD")
    if registration is None:
        return result("EXTERNAL_CUSTODIAN_STILL_UNREGISTERED_HOLD",source_commitment=SOURCE_COMMITMENT)
    if type(registration) is not dict or not hex64(registration.get("key_fingerprint")):
        return result("EXTERNAL_KEY_REGISTRATION_INVALID_HOLD")
    if challenge is None:
        return result("FRESH_CHALLENGE_NOT_ISSUED_HOLD")
    if type(challenge) is not dict or set(challenge)!={"nonce","source_commitment","issued_at","expires_at","issuer"}:
        return result("CHALLENGE_SCHEMA_INVALID_HOLD")
    if not hex64(challenge["nonce"]) or challenge["source_commitment"]!=SOURCE_COMMITMENT:
        return result("CHALLENGE_SOURCE_FORK_HOLD")
    try:
        issued=datetime.fromisoformat(challenge["issued_at"].replace("Z","+00:00"))
        expires=datetime.fromisoformat(challenge["expires_at"].replace("Z","+00:00"))
        if issued.tzinfo is None or expires.tzinfo is None or not (issued < expires and
             0 < (expires-issued).total_seconds() <= 600):
            raise ValueError("CHALLENGE_WINDOW")
    except (ValueError,TypeError,KeyError,AttributeError):
        return result("CHALLENGE_TIME_WINDOW_INVALID_HOLD")
    # A statement of issuance proves neither external delivery nor use of fresh entropy.
    if response is None:
        return result("CHALLENGE_RESPONSE_UNOBSERVED_HOLD",nonce_sha256=hashlib.sha256(challenge["nonce"].encode()).hexdigest())
    if type(response) is not dict or set(response)!={"payload","signature_b64"}:
        return result("CHALLENGE_RESPONSE_SCHEMA_INVALID_HOLD")
    payload=response["payload"]
    if type(payload) is not dict or payload!=challenge:
        return result("CHALLENGE_RESPONSE_BINDING_FORK_HOLD")
    try:
        pub=base64.b64decode(registration["public_key_b64"],validate=True)
        signature=base64.b64decode(response["signature_b64"],validate=True)
        if len(pub)!=32 or len(signature)!=64 or hashlib.sha256(pub).hexdigest()!=registration["key_fingerprint"]:
            raise ValueError("ED25519_BOUND")
        Ed25519PublicKey.from_public_bytes(pub).verify(signature,canonical(payload))
    except (ValueError,TypeError,KeyError,InvalidSignature):
        return result("CHALLENGE_RESPONSE_SIGNATURE_INVALID_HOLD")
    if retention is None:
        return result("CHALLENGE_SIGNATURE_VALID_RETENTION_UNOBSERVED_HOLD",signature_verified=True)
    # A supplied retention payload, even with another signature, does not establish
    # independent operator control, external history or challenge freshness.
    return result("RETENTION_PROOF_REQUIRES_INDEPENDENT_VALIDATION_HOLD",
                  signature_verified=True,external_retention_verified=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    try:
        raw=args.source.read_bytes()
        if not 0<len(raw)<=65536:raise ValueError("SOURCE_SIZE")
        record=qualify(json.loads(raw))
    except (OSError,ValueError,TypeError):
        record=result("AETHER458_RECEIPT_UNOBSERVED_HOLD")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    raw=canonical(record)+b"\n"
    with args.out.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=raw:raise SystemExit("OUTPUT_READBACK")
    print(record["classification"])
    return 0 if record["classification"]=="EXTERNAL_CUSTODIAN_STILL_UNREGISTERED_HOLD" else 1

if __name__=="__main__":raise SystemExit(main())
