# AETHER-408-RS — Three-Way Run, Job-Log & Diagnostic Correlation

**Disposition: HOLD.** The available GitHub connected commit-status and PR-only run lookups for AETHER-407 returned empty entries. These are insufficient to establish whether a push-triggered GitHub Actions run occurred. No actual recovered AETHER-403 run, complete job log, or matched diagnostic artifact was available in this conversation. Absence remains **unobserved**, not CI failure.

## Evidence boundary introduced

`correlate_receipts.py` accepts three independently obtained **GitHub-controlled** JSON observations: an AETHER-407 registration-to-full-log recovery receipt, an AETHER-405 complete received log receipt, and an AETHER-404 diagnostic-intake report. All must have the immutable HOLD fields, the expected classifications and the exact original AETHER-403 source commit.

The validator binds the exact run ID, attempt and job ID across recovery and job-log records; verifies a canonical 64-hex-character SHA-256 equality and **complete received log** scope; checks the identical received log byte count and job conclusion; verifies the AETHER-404 diagnostic source run ID, source commit, first failing check and source diagnostic digest; and checks that a success or failure category is consistent with GitHub's job and diagnostic step conclusions. It classifies six specific investigation categories without claiming that any one of them has actually failed.

A fully consistent success is `THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD`. A fully consistent failure is `THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD`, with the original failure category retained for future inspection. Missing input is `MISSING_EVIDENCE_HOLD`, not PASS, and any contradiction is `THREE_WAY_EVIDENCE_QUARANTINE_HOLD`. This correlation does **not** re-fetch the raw GitHub log or provide an independent historical witness.

## Inputs and local operation

```sh
python3 -m unittest discover -s aether/408 -p 'test_*.py' -v

# No receipts supplied: explicit missing-evidence HOLD
python3 aether/408/correlate_receipts.py \
  --output aether408-results/correlation.json

# When actual independently acquired phase reports are available:
python3 aether/408/correlate_receipts.py \
  --recovery evidence/aether407-recovery.json \
  --full-log evidence/aether405-full-log.json \
  --diagnostic evidence/aether404-diagnostic.json \
  --output aether408-results/correlation.json
```

23 adversarial regression methods were authored covering the matching success path, each of six failure categories, missing records, SHA mismatch, run/job/attempt mismatch, source commitment and timestamp claims, unsafe input symlinks, exclusive report creation and unchanged HOLD. Regression tests are **authored but not execution-verified** in this phase.

The new `.github/workflows/aether408-correlate.yml` runs the fixture suite and writes an explicit missing-evidence HOLD report by default. It never injects artificial PASS fixtures into a hosted report. The workflow is a local consistency qualification, not an acquisition tool; actual reports must be supplied deliberately when available.

## Remaining limits and governance

The AETHER-404, 405 and 407 reports all originate within GitHub's control; comparing them does not establish independent custody, an authenticated historical root, or trusted time. All resulting records retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`. Prior phases AETHER-361–407 remain unchanged.

## AETHER-409-RS — Next natural bound

Acquire **actual** AETHER-403 and AETHER-407 run IDs through a verified Actions workflow registration/list request, then obtain the real AETHER-404 diagnostic, AETHER-405 complete-log and AETHER-407 recovery receipts. Cross-examine those using this gate. Only select a code change after a specific failure is tied to observed job logs and reproduced locally.
