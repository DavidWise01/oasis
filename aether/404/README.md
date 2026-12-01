# AETHER-404-RS — Frozen Diagnostic Artifact Intake and First-Failure Classification

**Governance: HOLD.** No AETHER-403 hosted run ID or artifact was established through the available GitHub connector in this session. The PR-associated run and legacy commit-status queries for AETHER-398 and AETHER-403 were empty; neither result excludes push-triggered or dispatched runs. We do not claim CI PASS or identify a real source-code failure from that absence.

## Concrete correction and evidence scope

AETHER-403's diagnostic subprocess hashes only its **truncated first 16,384 output bytes**. That SHA-256 does not attest full job logs. AETHER-404's reader treats this as `TRUNCATED_STDOUT_STDERR_NOT_FULL_HOSTED_LOG` and never mistakes it for independent complete logs.

New `diagnostic_intake.py` consumes a separately identified AETHER-403 GitHub Actions run. It checks the exact workflow name and original AETHER-403 commit `5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810`, the event, completed status, one nonexpired artifact named `aether403-frozen-diagnostic-hold`, and an exclusively bounded JSON ZIP payload. The artifact download handler strips Authorization before following the GitHub storage redirect.

The validator checks the original runner's claimed run ID and source commit, all six named diagnostic entries in their committed order, exact PASS classification vs process exit code and timeout status, SHA-256 format for the **truncated** subprocess output, and the reported earliest failure. A failed check is classified into a TUF-chain, Rekor-signature, TUF-regression, Rekor-regression, integration-regression, or unified-data **investigation** category. No source-code patch is selected without original job logs, and even six successful diagnostic results remain reported (not independently witnessed) HOLD.

Without a usable source run ID, the result is `RUN_NOT_OBSERVED_HOLD`, with no web request or inferred run failure. Inconsistent or inaccessible artifacts are quarantined.

## Qualification

```sh
python3 -m unittest discover -s aether/404 -p 'test_*.py' -v

# Unknown run: always explicit HOLD
python3 aether/404/diagnostic_intake.py --out aether404-output/diagnostic-intake.json

# Known verified AETHER-403 GitHub run:
GITHUB_TOKEN=<actions-read-token> python3 aether/404/diagnostic_intake.py \
  --source-run-id 12345 --out aether404-output/diagnostic-intake.json
```

The regression suite is authored for GitHub provenance substitution, report forging, malformed ZIP, missing/expired artifact, wrong run ID, changed check order, fake PASS, first-failure mismatch, output timeouts and no-run UNKNOWN. **No local or hosted PASS is claimed until a real execution log is obtained.**

The GitHub Actions workflow `.github/workflows/aether404-diagnostic-intake.yml` tests the fixture suite, optionally fetches a known AETHER-403 artifact, and uploads the result with `if: always()`. No prior AETHER phases are rewritten.

## Verification limits

The captured artifact, its runner identity and the GitHub API are all GitHub-controlled records. Even matching them cannot establish independent root custody, verified historical publication time or third-party custodial finality. All outputs retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## AETHER-405-RS — Next natural bound

Acquire the AETHER-403 hosted diagnostic via a verifiable run ID, compare its identified failure with complete source job logs (including a SHA-256 of the complete raw log), and apply only a failure-specific, append-only correction. If no run is observed, investigate workflow dispatch/registration rather than creating yet another self-certified PASS.
