# AETHER-413-RS — Exact Hosted HTTP Boundary Artifact Acquisition

**Disposition: HOLD.** The available GitHub legacy commit-status and PR-associated workflow-run checks for AETHER-412 returned no entries. They are not exhaustive for push-triggered Actions runs. No hosted AETHER-412 run ID or boundary artifact was observed through these connected lookups, so no specific API status, failure or CI success is claimed.

## New evidence boundary

`aether/413/http_artifact_triage.py` discovers an exact AETHER-412 run or accepts a known run ID. The source run must match commit `ff329e1140d0ed5c954a8a35429e4ac2dcb1a803`, workflow `.github/workflows/aether412-actions-boundary.yml`, push or workflow-dispatch event, and a valid attempt with completed status. It requires exactly one unexpired `aether412-actions-boundary-hold` artifact associated with that run and rejects incomplete API pages.

The artifact must be a bounded ZIP containing only `aether412-output/boundary.json` (or `boundary.json`). Archive redirects remove API Authorization. The report must preserve every HOLD flag, and its classification is examined against its HTTP status, failure stage, or precise AETHER-411 upstream workflow and commit identity. A matched AETHER-411 run must supply a positive run ID and attempt.

Distinct remediation domains are emitted:
- HTTP 401/403 -> **ACCESS**, inspect authorization and `actions:read`.
- HTTP 404 -> **REGISTRATION**, inspect exact workflow path/visibility.
- HTTP 429/5xx -> **TRANSPORT**, bounded retries.
- Explicit inactive registration -> **REGISTRATION**, inspect disabled reason.
- Active workflow with no matching returned run -> **DISCOVERY**, inspect path filters and dispatch.
- Matching upstream run -> **RUN_ACQUISITION**, fetch the exact AETHER-411 artifact.
- Invalid or partial evidence -> **SCHEMA** or fail-closed quarantine.

No run found produces `SOURCE_RUN_NOT_OBSERVED_HOLD`; inaccessible or contradictory evidence produces `HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD`. A qualifying report is `HOSTED_HTTP_BOUNDARY_TRIAGED_HOLD`, not a live cryptographic PASS or independently trusted historical evidence.

## Qualification

```sh
python3 -m unittest discover -s aether/413 -p 'test_*.py' -v

# Run on a host allowed to access GitHub Actions:
GITHUB_TOKEN=<actions-read-token> python3 aether/413/http_artifact_triage.py \
  --output aether413-output/triage.json

# If the exact AETHER-412 run ID is known:
GITHUB_TOKEN=<actions-read-token> python3 aether/413/http_artifact_triage.py \
  --run-id 12345 --output aether413-output/triage.json
```

Twenty adversarial test methods were authored for exact run/commit and event identity, incomplete runs, missing/expired/misbound artifacts, malicious ZIP members, dishonest HTTP categories, substituted upstream runs, unavailable API and immutable HOLD. **These tests are authored, not locally or hosted-execution verified in this phase.**

`.github/workflows/aether413-http-artifact.yml` executes the regression suite and live API lookup under read-only `actions:read`, retaining the HOLD report even if acquisition cannot qualify. Failure before a report is written can leave no artifact; this is not a PASS.

## Governance and next bound

Prior AETHER-361–412 phases remain unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

**AETHER-414-RS — Actual source-run evidence and outcome-specific repair.** Acquire a verified AETHER-413 receipt. If it identifies AETHER-411 execution, retrieve the exact upstream artifact and assess its first blocker. If it identifies an access, registration or transport issue, repair only that domain. No cryptographic patch without an observed original job failure and local reproduction. GitHub API and job logs are still one custody domain, not independent historical finality.
