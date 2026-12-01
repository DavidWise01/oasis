# AETHER-409-RS — End-to-End GitHub Evidence Acquisition and Three-Way Correlation

**Disposition: HOLD.** Connected GitHub legacy commit-status and PR-associated workflow-run lookups for AETHER-408 return empty lists. They cannot establish whether push/dispatch GitHub Actions actually ran. No AETHER-403 source run or job has been observed through these limited lookups, and no execution PASS is claimed.

## Functional advance: one actual acquisition sequence

Unlike AETHER-408's offline receipt comparator, `acquire_and_correlate.py` performs a **single live acquisition attempt** using the existing read-only GitHub REST code. It invokes:

1. `aether/406/registration_probe.py`: check AETHER-403 workflow registration and discover an exact matching source-commit run.
2. `aether/405/full_job_log.py`: request the exact discovered run ID and read its complete bounded job-log digest and latest job attempt.
3. `aether/407/recover_execution.py`: qualify run, commit, attempt, job and full-log digest consistency.
4. `aether/404/diagnostic_intake.py`: fetch the AETHER-403 `aether403-frozen-diagnostic-hold` artifact from that **same** run.
5. `aether/408/correlate_receipts.py`: correlate recovery, full-log and six-check diagnostic records, rejecting contradictions before assigning a reported success/failure classification.

The program does not invent run IDs or use fake records in production. Test-only injected providers are always classified `SIMULATED_THREE_WAY_CORRELATION_HOLD`; they cannot return `REAL_GITHUB_THREE_WAY_CORRELATION_HOLD`. A named source run without a qualifying artifact is not a success. Missing/disabled registration, unavailable API, missing log or missing diagnostic report remain distinct fail-closed HOLD states in the output trace.

A qualifying receipt is **still only GitHub-controlled execution evidence**. It cannot authenticate historical root custody, establish independent checkpoint publishing time, or authorize physical actions. Reports are exclusively created and fsynced with readback. Existing AETHER-361–408 phases remain untouched.

## Running

```sh
python3 -m unittest discover -s aether/409 -p 'test_*.py' -v

GITHUB_TOKEN=<actions-read-token> python3 aether/409/acquire_and_correlate.py \
  --output aether409-results/acquisition.json
```

21 adversarial test methods were authored for unobserved/disabled registration, exact run ID forwarding, API failures, incorrect log attempt, forged digest, missing diagnostic, inconsistent failures, simulated-vs-real isolation, create-only reports and immutable HOLD. **No actual local test execution or hosted Actions pass has been observed in this authoring session.**

The new `.github/workflows/aether409-acquire.yml` executes the fixture tests, then the real API acquisition against the registered AETHER-403 workflow with `actions:read`. It retains an output receipt using `if: always()` even when the evidence gate reports failure or unknown. If its source code or checkout step fails before the receipt is produced, the artifact may be missing; this is not a PASS.

## AETHER-410-RS — Next natural bound

Inspect AETHER-409's actual Actions run and artifact. If the end-to-end acquisition produced `REAL_GITHUB_THREE_WAY_CORRELATION_HOLD`, check original job logs for the first proven failure and reproduce it in a new append-only corrective implementation. If registration is inactive or the API request fails, classify and repair **that specific access defect**, not the cryptographic TUF or Rekor code. Keep `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.
