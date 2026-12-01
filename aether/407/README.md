# AETHER-407-RS — Registration-to-Complete-Log Execution Recovery

**Disposition: HOLD.** The available connected GitHub commit-status and PR-associated workflow queries for AETHER-406 returned empty results. This does not settle whether push-triggered Actions ran. No actual registered workflow/run/job was observed here and no hosted PASS is asserted.

## New admission boundary

`recover_execution.py` combines two independently implemented prior phases, **AETHER-406** (workflow registration and exact AETHER-403 run discovery) and **AETHER-405** (latest-attempt job identification and complete received log SHA-256). The call explicitly passes the run ID from registration to the full-log query; it rejects mismatch in run ID, attempt, original commit, digest size and full-byte scope.

The gate differentiates `WORKFLOW_INACTIVE_HOLD`, `REGISTERED_RUN_UNOBSERVED_HOLD`, `REGISTRATION_QUARANTINE_HOLD`, `RUN_OR_DIAGNOSTIC_INCOMPLETE_HOLD`, `RUN_LOG_QUARANTINE_HOLD` and `REGISTERED_RUN_AND_FULL_LOG_CROSSCHECKED_HOLD`. Even a successful hosted evidence match retains all HOLD flags.

The report is create-only, flushed, fsynced and verified by readback, without overwriting previous records. The underlying AETHER-405 log hash covers the entire received job log up to 8 MiB, not a published raw log or third-party custody record.

## Local test boundary

20 authored adversarial tests cover proper run ID forwarding, disabled and unobserved workflows, source commit substitution, workflow substitution, attempt mismatch, truncated hashes, oversized logs, incomplete jobs, provider failure and authority-preserving output. Test execution has not been independently observed in this session; GitHub source readback proves content availability, not regression or hosted CI success.

The `.github/workflows/aether407-recovery.yml` job runs these tests, makes the actual Actions API probes with read-only Actions permission, and retains a HOLD receipt even on failure.

## Next natural bound: AETHER-408-RS

Read the actual AETHER-407 recovery receipt and inspect the exact original job if present. If absent or API-quarantined, resolve workflow activation and authorization instead of adding more cryptographic assumptions. If the log is obtained, compare it with AETHER-404's diagnostic failure category and construct an append-only, locally reproduced fix.

AETHER-361–406 remain immutable. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false` and `historical_finality_verified=false`.
