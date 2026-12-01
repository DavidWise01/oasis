# AETHER-423-RS — Bounded Original Failed-Job Log Acquisition

**Disposition: HOLD.** AETHER-423's **16 local Python tests passed**, the two committed source blobs exactly match the local tested versions, but **no actual hosted AETHER-422 run or failure log was observed** through the available connected status / PR-associated run checks.

## Concrete qualification

AETHER-422 reports the first unresolved phase 405–417 from an AETHER-421 matrix record and, only for a genuinely identified failed job, records the exact failed step. AETHER-423 now requires that receipt to be `FIRST_UNRESOLVED_JOB_TRIAGED_HOLD` with diagnosis `OBSERVED_FAILING_STEP_REQUIRES_LOG_REPLAY`, a positive phase/run/attempt/job identity and a named failed step. It then performs **two** read-only GitHub API requests: `/actions/jobs/{id}` for original source job metadata and `/actions/jobs/{id}/logs` for the received job log bytes.

The verifier enforces exact job ID, source run ID, attempt, matrix phase job name, completed failure/cancelled/timed-out job conclusion and first failed step's number, name and conclusion. A mismatched run or attempt, successful job, missing step, unbounded log, malformed metadata, or altered HOLD authority is quarantined. The complete received job log is capped at **8 MiB** and SHA-256 fingerprinted with its byte count. GitHub's redirected log host is fetched without forwarding the original Authorization header.

A qualified result is `COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD` and explicitly includes `failure_reproduced=false`. Byte acquisition does not establish which algorithm failed or that the failure can be reproduced. Unknown source or inaccessible log is separately reported as `SOURCE_JOB_NOT_OBSERVED_HOLD` or `AETHER423_LOG_QUARANTINE_HOLD`.

## Executed local tests

Python 3.13.5: **16/16 regression tests actually executed and passed** using controlled GitHub API and byte fixtures. Coverage includes exact log SHA-256, missing original run, failed-step mismatch, run/attempt substitution, job-phase mismatch, absent failed step, successful job masquerading as failure, empty/overbound logs, malformed metadata, forged authority, forbidden foreign URLs and unpromoted trusted time.

```bash
python3 -m unittest discover -s aether/423 -p 'test_*.py' -v
```

Both Python files matched local Git blob SHA-1 and GitHub source readback:
- `job_log.py`: `dd8a4a38b38871a7547893516838e51ff3f43e21`
- `test_job_log.py`: `45908d9d5d64c1c70950d1181bbde3584822e8dd`

The `.github/workflows/aether423-job-log.yml` workflow performs the 16 regressions, real AETHER-421 matrix intake, AETHER-422 first unresolved-phase triage, and only then attempts this failed-job log acquisition. It preserves the intermediate HOLD outputs on failure. **Actual hosted execution remains unverified**.

## Constitutional boundary

Previous phases AETHER-361–422 are untouched. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## Next natural bound — AETHER-424-RS

Acquire a real AETHER-423 log receipt, independently reproduce the exact failing **historical regression command** with source-pinned files and capture its actual output, exit status, and first failing assertion. Do not propose a cryptographic patch on the strength of a log message alone. If GitHub Actions remains unobservable, focus on workflow-registration or API-access evidence rather than manufacturing a failing historical test.
