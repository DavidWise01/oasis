# AETHER-405-RS — Complete Bounded Hosted Job Log Digest and AETHER-404 Reconciliation

**Disposition: HOLD.** The available connected GitHub commit-status and PR-associated workflow queries still do not identify an AETHER-403 push-run ID. This does not show that no run occurred. This phase does not invent a CI result or independently authenticated historical timestamp.

## New evidence boundary

`full_job_log.py` discovers the newest matching AETHER-403 push or workflow-dispatch run through GitHub's named workflow endpoint, or accepts a verified run ID. It pins the original AETHER-403 commit `5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810`, workflow path and run attempt, then reads the latest-attempt job list. It selects exactly one job whose steps contain `Execute six frozen checks and write bounded diagnostic`, requiring the selected step to be completed before fetching the job log.

Unlike the AETHER-403 excerpt digest, the new `log_sha256` covers the **entire received job-log byte sequence** as long as it is at most 8 MiB. An oversized or empty log is quarantined. The code records the received byte count and digest, not the log itself, because full job logs may contain sensitive information. This integrity hash does not attest an independently hosted log, authenticate publication time, or establish source continuity if GitHub replaces the downloaded bytes.

If an AETHER-404 intake report is supplied, the program verifies its source run and commit, cross-checks that the original AETHER-403 diagnostic step's conclusion is consistent with the report's success/failure category, and explicitly records the report's category. **It does not equate the report with direct re-execution of all six checks.** A matching GitHub result is `COMPLETE_LOG_AND_DIAGNOSTIC_STATUS_CROSSCHECKED_HOLD`, never permission for physical action.

A missing run is `RUN_NOT_OBSERVED_HOLD`. Incomplete runs remain incomplete; API errors, mismatched commits, duplicate jobs, malformed reports or logs beyond the size ceiling are quarantined. A GitHub Actions run with a genuine log is still a GitHub-controlled witness, not a custodian-independent historical record.

## Qualify

```sh
python3 -m unittest discover -s aether/405 -p 'test_*.py' -v

# Auto-discover matching push run through GitHub API:
GITHUB_TOKEN=<actions-read-token> python3 aether/405/full_job_log.py \
  --output aether405-results/job-log.json

# Or supply a verified source run ID:
GITHUB_TOKEN=<actions-read-token> python3 aether/405/full_job_log.py \
  --run-id 12345 --output aether405-results/job-log.json
```

20 authored adversarial tests cover run discovery, absent runs, truncated API lists, mismatched commit or workflow, job-attempt conflicts, duplicate matching jobs, incomplete steps, oversized log rejection, source-report consistency and immutable HOLD. No local or hosted PASS is asserted without observed test output.

The new workflow `.github/workflows/aether405-full-job-log.yml` runs this suite, fetches the original AETHER-403 job log when permitted, and attempts to upload a HOLD report even if the qualification gate fails. Older phases AETHER-361–404 remain unchanged.

## Remaining boundaries

`operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`. The report does not supply an independently held trusted Sigstore bootstrap root, authenticated historical checkpoint timestamp or third-party archival evidence.

## AETHER-406-RS — Next natural bound

Read a verified AETHER-405 full-log digest and corresponding AETHER-404 failure classification. If a real frozen check failed, use its actual error log and recreate that failure locally before committing an append-only correction. If hosted evidence remains inaccessible, separate workflow registration and authorization diagnostics from cryptographic validation, retaining RUN_NOT_OBSERVED_HOLD.
