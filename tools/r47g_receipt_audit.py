#!/usr/bin/env python3
"""Read-only R47G receipt inventory. Not the original recovery harness."""
import argparse
import hashlib
import json
from pathlib import Path

FIELDS = ("history_exit", "history_recovery", "state_exit", "state_recovery",
          "commit_exit", "commit_recovery", "replay_rejected", "integrity",
          "reopen_retention")

def audit(directory: Path):
    report = {"tool": "receipt-audit-only", "trial_range": [0, 11],
              "receipts": [], "missing": [], "invalid": [],
              "qualification_executed": False}
    for trial in range(12):
        path = directory / f"r47g_r22r3-trial-{trial:02d}.json"
        if not path.is_file():
            report["missing"].append(path.name)
            continue
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        try:
            obj = json.loads(raw)
            counts = obj["counts"]
            assert obj["generation"] == "R47G-R22R3"
            assert obj["trial"] == trial
            assert obj["trials"] == 1
            assert obj["passed"] == 9
            assert all(type(counts.get(k)) is int and counts[k] == 1 for k in FIELDS)
            assert set(counts) == set(FIELDS)
        except (ValueError, KeyError, TypeError, AssertionError) as exc:
            report["invalid"].append({"file": path.name, "error": type(exc).__name__})
        report["receipts"].append({"file": path.name, "sha256": digest})
    report["structural_pass"] = len(report["receipts"]) == 12 and not report["invalid"]
    report["provenance_authenticated"] = False
    report["historical_digest_match"] = False
    report["authority"] = "HOLD"
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt_directory", type=Path)
    args = parser.parse_args()
    result = audit(args.receipt_directory)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["structural_pass"] else 1)
