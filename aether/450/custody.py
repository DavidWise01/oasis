"""AETHER-450: fail-closed independent custody preflight. No trust anchor is presumed."""
import argparse, hashlib, json
from pathlib import Path

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"historical_finality_verified":False,
      "distinct_custody_domains_verified":1}
MATCH="GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD"
KEYS=("original_445_zip_sha256","original_445_member_sha256",
      "original_444_zip_sha256","original_444_json_sha256")

def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def hexhash(v):
    return type(v) is str and len(v)==64 and all(x in "0123456789abcdef" for x in v)

def assess(previous,witness=None,challenge=None):
    if type(previous) is not dict:
        return {**HOLD,"classification":"AETHER449_RECEIPT_UNOBSERVED_HOLD"}
    if previous.get("classification")!=MATCH:
        p=previous.get("classification")
        return {**HOLD,"classification":"AETHER449_SOURCE_UNQUALIFIED_HOLD",
                "prior_classification":p if type(p) is str else "INVALID"}
    if not (all(previous.get(k)==v for k,v in HOLD.items() if k!="distinct_custody_domains_verified")
            and previous.get("distinct_custody_domains")==1
            and previous.get("independent_original_444_custody") is False):
        return {**HOLD,"classification":"SOURCE_GOVERNANCE_FORK_HOLD"}
    if not all(hexhash(previous.get(k)) for k in KEYS):
        return {**HOLD,"classification":"ORIGINAL_BYTES_DIGEST_INCOMPLETE_HOLD"}
    commitment=hashlib.sha256(canonical({k:previous[k] for k in KEYS})).hexdigest()
    if witness is None:
        classification="INDEPENDENT_WITNESS_UNOBSERVED_HOLD"
    elif type(witness) is not dict or witness.get("source_digest_commitment")!=commitment:
        classification="EXTERNAL_COMMITMENT_MISMATCH_HOLD"
    elif challenge is None:
        classification="FRESH_CHALLENGE_UNOBSERVED_HOLD"
    elif type(challenge) is not dict or not hexhash(challenge.get("nonce_sha256")):
        classification="CHALLENGE_FORMAT_INVALID_HOLD"
    else:
        classification="EXTERNAL_WITNESS_CRYPTOGRAPHIC_VALIDATION_REQUIRED_HOLD"
    return {**HOLD,"classification":classification,"source_digest_commitment":commitment}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--receipt-449",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    try:
        if args.receipt_449 is None:
            previous=None
        else:
            raw=args.receipt_449.read_bytes()
            if not 0<len(raw)<=65536:raise ValueError("INPUT_SIZE")
            previous=json.loads(raw)
        record=assess(previous)
    except (OSError,TypeError,ValueError):
        record={**HOLD,"classification":"AETHER449_RECEIPT_INVALID_HOLD"}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.is_symlink() or args.out.exists():raise SystemExit("OUTPUT_EXISTS_OR_SYMLINK")
    raw=canonical(record)+b"\n"
    with args.out.open("xb") as f:
        f.write(raw);f.flush()
        import os
        os.fsync(f.fileno())
    if args.out.read_bytes()!=raw:raise SystemExit("OUTPUT_READBACK")
    print(record["classification"])
    return 0 if record["classification"]=="AETHER449_SOURCE_UNQUALIFIED_HOLD" else 1

if __name__=="__main__":raise SystemExit(main())
