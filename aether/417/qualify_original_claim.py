#!/usr/bin/env python3
"""AETHER-417: execute offline consistency checks on original report bytes.
A matching SHA alone never authorizes a downstream classification.
"""
import argparse, hashlib, json
from pathlib import Path

HOLD = dict(operational_authority="HOLD", physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
NONCRYPTO = {"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
             "AETHER409_LOG_NOT_QUALIFIED_HOLD",
             "AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD",
             "AETHER409_ACQUISITION_QUARANTINE_HOLD"}
SUCCESS = "THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD"
FAILURE = "THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD"

def check(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def admitted(record, label):
    check(type(record) is dict and record.get("operational_authority") == "HOLD"
          and all(record.get(key) is False for key in (
              "physical_act_allowed", "independent_custody_verified",
              "trusted_timestamp_verified", "historical_finality_verified")),
          label + "_HOLD_FORK")

def verify(original_bytes, phase415, phase416):
    admitted(phase415, "PHASE415")
    admitted(phase416, "PHASE416")
    check(phase415.get("classification") == "UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD",
          "PHASE415_NOT_QUALIFIED")
    check(phase416.get("classification") == "ORIGINAL_AETHER409_BYTES_RECONCILED_HOLD",
          "PHASE416_NOT_QUALIFIED")
    check(type(original_bytes) is bytes and 0 < len(original_bytes) <= 65536,
          "ORIGINAL_BYTES_BOUND")
    raw_hash = sha(original_bytes)
    check(phase415.get("underlying_aether409_report_sha256") == raw_hash
          and phase416.get("original_report_sha256") == raw_hash,
          "ORIGINAL_BYTES_HASH_FORK")
    check(phase416.get("original_report_size") == len(original_bytes),
          "ORIGINAL_BYTE_COUNT_FORK")
    run = phase415.get("underlying_aether409_run_id")
    artifact = phase415.get("underlying_aether409_artifact_id")
    check(type(run) is int and run > 0 and run == phase416.get("original_run_id"),
          "ORIGINAL_RUN_FORK")
    check(type(artifact) is int and artifact > 0
          and artifact == phase416.get("original_artifact_id"), "ORIGINAL_ARTIFACT_FORK")
    try:
        original = json.loads(original_bytes)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("ORIGINAL_JSON_INVALID") from exc
    admitted(original, "ORIGINAL")
    category = original.get("classification")
    check(phase416.get("original_report_classification") == category,
          "ORIGINAL_CLASSIFICATION_FORK")
    claim = phase415.get("triage_classification")
    check(claim == phase416.get("reported_triage_classification"),
          "TRIAGE_CLAIM_FORK")
    if category in NONCRYPTO:
        check(claim == "NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD",
              "NONCRYPTO_TRIAGE_FORK")
    else:
        check(category == "REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
              "UNKNOWN_ORIGINAL_CLASSIFICATION")
        correlation = original.get("original_correlation")
        if correlation is None:
            correlation = (original.get("trace") or {}).get("correlation", {}).get("classification")
        check(correlation in (SUCCESS, FAILURE), "CORRELATION_UNQUALIFIED")
        expected = ("HOSTED_SUCCESS_REPORTED_NO_PATCH_HOLD" if correlation == SUCCESS
                    else "CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD")
        check(claim == expected, "CORRELATION_TRIAGE_FORK")
        if correlation == SUCCESS:
            check(original.get("first_nonpassing_check") is None,
                  "SUCCESS_WITH_FAILURE_FORK")
        else:
            check(original.get("first_nonpassing_check") in {
                "tuf_published_chain", "rekor_signed_checkpoint", "tuf_adversarial_suite",
                "rekor_adversarial_suite", "unified_adversarial_suite", "unified_real_evidence"},
                "FAILED_CHECK_NOT_PINNED")
    return {**HOLD, "classification": "ORIGINAL_CLAIM_CONSISTENCY_TESTED_HOLD",
            "original_run_id": run, "original_artifact_id": artifact,
            "original_json_sha256": raw_hash, "original_classification": category,
            "triage_classification": claim,
            "limitations": ["OFFLINE_CONSISTENCY_ONLY", "NO_GITHUB_RUN_EXECUTION_PROVEN"]}

def assess(original_bytes, phase415, phase416):
    try:
        return verify(original_bytes, phase415, phase416)
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        return {**HOLD, "classification": "ORIGINAL_CLAIM_QUARANTINE_HOLD",
                "reason": str(exc)[:160]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-json", type=Path, required=True)
    parser.add_argument("--aether415", type=Path, required=True)
    parser.add_argument("--aether416", type=Path, required=True)
    args = parser.parse_args()
    result = assess(args.original_json.read_bytes(), json.loads(args.aether415.read_bytes()),
                    json.loads(args.aether416.read_bytes()))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["classification"] == "ORIGINAL_CLAIM_CONSISTENCY_TESTED_HOLD" else 1

if __name__ == "__main__":
    raise SystemExit(main())
