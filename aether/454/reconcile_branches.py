"""AETHER-454: append-only reconciliation of two historically distinct GitHub observations."""
import argparse, hashlib, json, os, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'446'),str(ROOT/'453')]
import reconcile as prior
import qualify as recovered

HOLD={**prior.HOLD,"distinct_custody_domains":1,
      "independent_original_444_custody":False}
EXPECTED_445="LIVE_444_ACQUISITION_UNAVAILABLE_HOLD"
EXPECTED_453="ORIGINAL_444_ARCHIVE_BYTES_VERIFIED_GITHUB_HOLD"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def assess(zip445,zip444):
    if type(zip445) is not bytes or type(zip444) is not bytes:
        return {**HOLD,"classification":"SOURCE_ARCHIVE_UNOBSERVED_HOLD"}
    try:
        member,archived=prior.unpack(zip445)
    except (ValueError,TypeError,KeyError,AttributeError,RuntimeError):
        return {**HOLD,"classification":"HISTORICAL_445_ARCHIVE_INVALID_HOLD"}
    if (digest(zip445)!=
            "f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8" or
        digest(member)!=
            "58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3"):
        return {**HOLD,"classification":"HISTORICAL_445_DIGEST_FORK_HOLD"}
    if (archived.get("classification")!=EXPECTED_445 or
            archived.get("error_type")!="AttributeError" or
            "source_444_run_id" in archived):
        return {**HOLD,"classification":"HISTORICAL_445_RECORD_FORK_HOLD"}
    new=recovered.qualify(zip444)
    if new.get("classification")!=EXPECTED_453:
        return {**HOLD,"classification":"LATER_453_SOURCE_UNQUALIFIED_HOLD",
                "later_classification":new.get("classification")}
    return {**HOLD,
            "classification":"PARALLEL_HISTORICAL_OBSERVATIONS_RECONCILED_GITHUB_HOLD",
            "historical_445_classification":EXPECTED_445,
            "historical_445_error_type":"AttributeError",
            "historical_445_original_444_id_present":False,
            "later_453_classification":EXPECTED_453,
            "later_453_run_id":46887899721,
            "source_444_run_id":recovered.RUN_ID,
            "original_445_zip_sha256":digest(zip445),
            "original_445_member_sha256":digest(member),
            "original_444_zip_sha256":new["original_444_zip_sha256"],
            "original_444_json_sha256":new["original_444_json_sha256"],
            "historical_445_amended":False,
            "custody_domain":"GitHub",
            "later_discovery_does_not_retroactively_change_445":True}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive-445",required=True,type=Path)
    p.add_argument("--archive-444",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    try:
        z445=a.archive_445.read_bytes()
        z444=a.archive_444.read_bytes()
        record=assess(z445,z444)
    except OSError:
        record={**HOLD,"classification":"SOURCE_ARCHIVE_UNOBSERVED_HOLD"}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.is_symlink() or a.out.exists():
        raise SystemExit("OUTPUT_EXISTS_OR_SYMLINK")
    raw=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode()
    with a.out.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if a.out.read_bytes()!=raw:
        raise SystemExit("OUTPUT_READBACK_FAILED")
    print(record["classification"])
    return 0 if record["classification"]=="PARALLEL_HISTORICAL_OBSERVATIONS_RECONCILED_GITHUB_HOLD" else 1

if __name__=="__main__": raise SystemExit(main())
