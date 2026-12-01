# AETHER-438-RS — Original AETHER-434 Failed-Job Log Acquisition

**Actually executed locally:** 18/18 Python unittest cases passed.
**Locally executed Python source Git blob parity:** 2/2 exact matches.
**Original GitHub-hosted log:** NOT OBSERVED.
**Historical, physical and operational authority:** HOLD.

## Advance

The frozen AETHER-437 phase can requery original AETHER-434 job metadata and compare its exact failed-step identity with an earlier AETHER-435 diagnostic. AETHER-438 adds acquisition of the original job's **entire bounded log**, using read-only GitHub Actions job logs, bound to the original run ID, attempt, job ID, source commit, workflow and job name. The job-log endpoint returns full-job output, not isolated bytes for an individual step; this distinction is recorded explicitly.

The original run must have SHA `ce2d06a4af321e54cfacdb44cb5a1b2037d0108f`, workflow `.github/workflows/aether434-admission.yml`, and job `prospective-source-admission`. The input must be an AETHER-437 `ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD` receipt with original run ID, attempt, job ID and failed-job conclusion. AETHER-438 independently rereads the original run and attempt-specific job and fetches its full log (maximum 8 MiB); it does not accept an uncorroborated earlier diagnostic.

The first nonpassing step's **GitHub metadata**, not a keyword in the job log, determines one of three conservative domains:

- `ORIGINAL_TEST_STEP_LOG_BYTES_OBSERVED_HOLD`: first failed step is exactly `Execute 13 source-identical local regression tests`, conclusion failure. **Does not prove which assertion failed or why.**
- `ORIGINAL_ACQUISITION_STEP_LOG_BYTES_OBSERVED_HOLD`: first nonpassing step is exactly `Acquire exact AETHER-427 source run and propose future link`. This is not a regression-test failure.
- `ORIGINAL_OTHER_STEP_LOG_BYTES_OBSERVED_HOLD`: setup, cancellation, other steps or interruptions.

The report contains only SHA-256 and byte length of the whole acquired log and the verified step identity; no raw logs or potentially sensitive excerpts are uploaded. Fields `step_isolated_log_bytes_observed=false`, `algorithmic_failure_cause_verified=false`, `independent_log_custody_verified=false` preserve the evidentiary boundary.

## Executed local qualification

```bash
python3 -m unittest discover -s aether/438 -p 'test_*.py' -v
```

**18 tests executed, 18 PASS, zero failures.** Fixtures test the full log hash, true first failed test step, acquisition step, setup step, cancelled step, missing original receipt/run/log, swapped source commit, altered attempt, wrong job, nonfailure corroboration, absence of nonpassing step, forged authority, empty and oversized logs, deterministic byte hash and independent-custody HOLD.

Exact Git blob IDs matching the locally executed byte strings:
- `aether/438/original_log.py`: `45c252f25c0bbe7b3d16f9edd90cae0d40c5bc23`
- `aether/438/test_original_log.py`: `40dfc42337e75247cf816eda08513f4ebdd3a130`

## Hosted workflow

`.github/workflows/aether438-original-log.yml` runs the exact committed regression tests, attempts original AETHER-437 run discovery (or accepts a specified run ID), retrieves the source-run-bound AETHER-437 JSON artifact, then re-queries the original AETHER-434 job and its bounded whole-job log. It uploads only the compact source classification JSON. An unavailable original log remains HOLD and does not become a simulated failure.

GitHub source publication alone does not establish hosted execution. The available connected commit-status and PR-associated run checks did not yield a genuine AETHER-434 or AETHER-437 run. No actual original job log was obtained in this turn.

## Constitutional limit and next phase

All earlier AETHER-361–437 files remain unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

**AETHER-439-RS:** When the actual original AETHER-434 log is acquired, attempt bounded semantic step-output isolation and strict locally reproducible test-failure comparison without publishing raw log lines. If the original run remains inaccessible, prioritize obtaining real Actions run IDs and workflow registration rather than inventing algorithmic failure evidence.
