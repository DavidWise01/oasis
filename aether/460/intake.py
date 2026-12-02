"""AETHER-460: strict offline intake for independently sourced custody evidence.

The code validates shape and consistency. It never promotes a reported independent
custodian, external signature, or timestamp to established custody.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

SOURCE_CLASS="EXTERNAL_CUSTODIAN_STILL_UNREGISTERED_HOLD"
COMMITMENT="e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d"
PIN459_ZIP="6d0d29e68e470a6eca9f886713873e524cf01ea1e226165719df6340590d4b52"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"trusted_timestamp_verified":False,
      "historical_finality_verified":False,"distinct_custody_domains":1}
REQUIRED={"custodian_id","external_anchor_url","anchor_document_sha256",
          "public_key_sha256","ed25519_public_key_b64",
          "source_commitment","challenge_nonce","response_signature_b64",
          "retention_receipt_sha256"}

def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def sha(b):return hashlib.sha256(b).hexdigest()

def hex64(v):return type(v) is str and len(v)==64 and all(c in "0123456789abcdef" for c in v)

def outcome(classification,**extra):
    return {**HOLD,"classification":classification,**extra}

def validate(previous,submission=None,anchor_bytes=None,retention_bytes=None):
    if type(previous) is not dict or previous.get("classification")!=SOURCE_CLASS:
        return outcome("AETHER459_RECEIPT_NOT_QUALIFIED_HOLD")
    if any(type(previous.get(k)) is not type(v) or previous.get(k)!=v for k,v in HOLD.items()):
        return outcome("AETHER459_GOVERNANCE_FORK_HOLD")
    if previous.get("source_commitment")!=COMMITMENT:
        return outcome("AETHER459_COMMITMENT_FORK_HOLD")
    if submission is None:
        return outcome("EXTERNAL_CUSTODIAN_EVIDENCE_NOT_SUBMITTED_HOLD",
                       source_commitment=COMMITMENT)
    if type(submission) is not dict or set(submission)!=REQUIRED:
        return outcome("EXTERNAL_SUBMISSION_SCHEMA_FORK_HOLD")
    if not all(type(v) is str for v in submission.values()):
        return outcome("EXTERNAL_SUBMISSION_TYPE_FORK_HOLD")
    if not (submission["custodian_id"] and len(submission["custodian_id"])<=128):
        return outcome("CUSTODIAN_ID_INVALID_HOLD")
    if submission["source_commitment"]!=COMMITMENT:
        return outcome("EXTERNAL_SOURCE_COMMITMENT_FORK_HOLD")
    for k in ("anchor_document_sha256","public_key_sha256",
              "challenge_nonce","retention_receipt_sha256"):
        if not hex64(submission[k]):
            return outcome("EXTERNAL_DIGEST_OR_NONCE_INVALID_HOLD")
    u=urlsplit(submission["external_anchor_url"])
    if (u.scheme!="https" or not u.hostname or u.username or u.password or u.fragment
        or u.hostname=="github.com" or u.hostname.endswith(".github.com")):
        return outcome("ANCHOR_URL_UNQUALIFIED_HOLD")
    if anchor_bytes is None or retention_bytes is None:
        return outcome("EXTERNAL_ANCHOR_OR_RETENTION_UNOBSERVED_HOLD")
    if not all(type(b) is bytes and 0<len(b)<=65536 for b in (anchor_bytes,retention_bytes)):
        return outcome("EXTERNAL_BYTES_BOUND_INVALID_HOLD")
    if (sha(anchor_bytes)!=submission["anchor_document_sha256"] or
        sha(retention_bytes)!=submission["retention_receipt_sha256"]):
        return outcome("EXTERNAL_BYTES_HASH_FORK_HOLD")
    try:
        key=base64.b64decode(submission["ed25519_public_key_b64"],validate=True)
        signature=base64.b64decode(submission["response_signature_b64"],validate=True)
        if len(key)!=32 or len(signature)!=64 or sha(key)!=submission["public_key_sha256"]:
            raise ValueError("KEY_OR_SIGNATURE_FORK")
        anchor=json.loads(anchor_bytes)
        retention=json.loads(retention_bytes)
        if (type(anchor) is not dict or
            anchor.get("custodian_id")!=submission["custodian_id"] or
            anchor.get("public_key_sha256")!=sha(key)):
            return outcome("EXTERNAL_ANCHOR_IDENTITY_FORK_HOLD")
        if (type(retention) is not dict or
            retention.get("custodian_id")!=submission["custodian_id"] or
            retention.get("source_commitment")!=COMMITMENT):
            return outcome("RETENTION_IDENTITY_FORK_HOLD")
        challenge_payload={"source_commitment":COMMITMENT,
                           "challenge_nonce":submission["challenge_nonce"],
                           "retention_receipt_sha256":sha(retention_bytes)}
        Ed25519PublicKey.from_public_bytes(key).verify(signature,encoded(challenge_payload))
    except (ValueError,TypeError,KeyError,InvalidSignature,UnicodeDecodeError):
        return outcome("EXTERNAL_SIGNATURE_OR_CONTENT_INVALID_HOLD")
    return outcome("EXTERNAL_MATERIAL_SELF_CONSISTENT_INDEPENDENCE_UNVERIFIED_HOLD",
                   source_commitment=COMMITMENT,
                   external_key_sha256=sha(key),
                   anchor_document_sha256=sha(anchor_bytes),
                   retention_receipt_sha256=sha(retention_bytes),
                   signature_verified=True,
                   external_endpoint_retrieval_verified=False,
                   independent_operator_control_verified=False,
                   independent_retention_verified=False,
                   trusted_challenge_freshness_verified=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--prior",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--submission",type=Path)
    p.add_argument("--anchor",type=Path)
    p.add_argument("--retention",type=Path)
    args=p.parse_args()
    try:
        prior_bytes=args.prior.read_bytes()
        if not 0<len(prior_bytes)<=65536:raise ValueError("PRIOR_BOUND")
        prior=json.loads(prior_bytes)
        submission=None if args.submission is None else json.loads(args.submission.read_bytes())
        anchor=None if args.anchor is None else args.anchor.read_bytes()
        retention=None if args.retention is None else args.retention.read_bytes()
        result=validate(prior,submission,anchor,retention)
    except (OSError,ValueError,TypeError,KeyError):
        result=outcome("CUSTODY_EVIDENCE_INPUT_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    payload=encoded(result)+b"\n"
    with args.out.open("xb") as f:
        f.write(payload);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=payload:raise SystemExit("READBACK_FAILURE")
    print(result["classification"])
    return 0 if result["classification"]=="EXTERNAL_CUSTODIAN_EVIDENCE_NOT_SUBMITTED_HOLD" else 1

if __name__=="__main__":raise SystemExit(main())
