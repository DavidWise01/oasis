# AETHER-406-RS — GitHub Workflow Registration and Run Visibility

**Status: HOLD.** The connected GitHub checks for AETHER-405 returned no commit statuses or PR-associated workflow runs. Those lookups are not exhaustive for push-triggered GitHub Actions. The current tool surface cannot directly list all workflow runs for a named workflow, and public GitHub raw/API access is unavailable from the local Python container. We therefore do not assert that AETHER-403 is unregistered, disabled, failed, or absent.

## New precise probe

`registration_probe.py` uses the GitHub Actions REST API to check the actual registered workflow `.github/workflows/aether403-self-diagnostic.yml` and pin its expected source commit `5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810`. A registered but disabled workflow is `WORKFLOW_NOT_ACTIVE_HOLD`; an active workflow with no matching returned push/dispatch run is `REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD`; an exact run is `WORKFLOW_RUN_IDENTIFIED_HOLD`. A failed API request, invalid identity, or unresolved pagination is `REGISTRATION_EVIDENCE_QUARANTINE_HOLD`, never proof of an absent workflow.

The result includes workflow state, exact commit, matching run ID, attempt, and GitHub-reported run status when available. A matching GitHub run is a **locator**, not an independent witness or proof of success. All outputs preserve HOLD.

## Local execution result

The implementation and 15 regression tests were executed in the local container using Python 3.13. **15/15 tests passed**. These were deterministic mocked REST API responses, not an actual live GitHub registration lookup. The test suite includes disabled workflow, wrong SHA, wrong event, malformed JSON, incomplete first-page results, missing ID, latest run selection, and denial of foreign hosts.

The hosted workflow `.github/workflows/aether406-registration.yml` runs the same suite, attempts to query GitHub Actions with `actions:read`, and uploads the read-only diagnostic even if the registration/run gate exits nonzero.

## Replay

```bash
python3 -m unittest discover -s aether/406 -p 'test_*.py' -v
GITHUB_TOKEN=<actions-read-token> python3 aether/406/registration_probe.py \
  --output aether406-output/registration.json
```

AETHER-361–405 are unchanged. No independent bootstrap root-custody record, trusted checkpoint publication time, or historical finality is obtained here. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

## AETHER-407-RS — Next natural bound

Consume a real registration probe artifact. If the workflow is inactive, diagnose the specific state and registration/event configuration; if active with a matching run, take its exact ID into AETHER-405 and obtain the original job-log hash and status. If API access is still blocked, fix actual permissions or HTTP acquisition before adding new cryptographic admissions. Preserve HOLD until independent historical root custody and authenticated trusted time are established.
