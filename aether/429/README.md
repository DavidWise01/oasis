# AETHER-429-RS — Actual Actions Registration and Hosted Run Admission

**16/16 AETHER-429 Python tests executed and passed locally.**
**Committed Python source blob identity: 2/2 MATCH.**
**Actual hosted AETHER-427/428 run observation: UNVERIFIED.**
**Authority: HOLD.**

## Why this changes the investigation

AETHER-427 and AETHER-428 published prospective job runtime fingerprints and artifact correlation but left hosted Actions execution unobserved. Legacy GitHub commit-status records and the connector's PR-associated run list returned empty; those are **not exhaustive tests** of push-triggered Actions runs. Direct local access to the public Actions API and workflow pages failed, as did DNS-based access from the local container.

AETHER-429 now tests the **actual Actions registration boundary first**. `workflow_registration.py` calls `/actions/workflows/aether427-runtime.yml` and `/actions/workflows/aether428-runtime-reconcile.yml`; the registered workflow's exact ID, path and state must match. It queries the returned workflow ID for runs, accepting only results for the original exact source commits:

- AETHER-427: `32c095cbede3daa6da5f7592a6497f1fba48f764`
- AETHER-428: `9687310bd398127463648b8f5d1cab1aa6f5aced`

An exact run must also have positive run ID and attempt, matching workflow ID and path, and an admissible event. The output separates `WORKFLOW_REGISTERED_NO_RUN_OBSERVED_HOLD` from `EXACT_COMMIT_RUN_OBSERVED_HOLD`. A disabled workflow is still registered but cannot be treated as active. HTTP 403/404 are reported as `REGISTRATION_HTTP_UNKNOWN_HOLD` rather than proof that no workflow exists. Unreachable APIs and incomplete run pages remain HOLD.

The probe is intentionally conservative: a first page reporting more than 100 runs fails as `RUN_PAGE_NOT_EXHAUSTIVE` rather than silently claiming absence. Multiple matching run records are quarantined for disambiguation. The probe does not dispatch new runs, modify workflow settings, or grant historical authority.

## Local execution and source identity

```bash
python3 -m unittest discover -s aether/429 -p 'test_*.py' -v
```

**16 tests executed and passed**. Cases cover exact run admission including an actual failure conclusion in a controlled fixture, a different commit, disabled workflows, mismatched registration IDs/paths, 403/404 access ambiguity, DNS failure, incomplete pagination, duplicated exact runs, unknown states, forbidden phase and immutable HOLD.

GitHub returned exact blob IDs matching the locally executed file bytes:
- `aether/429/workflow_registration.py`: `c436304085973f95a191882701f1b2a2c24ae118`
- `aether/429/test_workflow_registration.py`: `36749b3a0389a9d4c918cd1a8a15c2bf987638be`

The new `.github/workflows/aether429-registration.yml` repeats the regression tests inside GitHub Actions and makes the actual registration API calls with `actions:read`. The observation JSON is archived `if: always()`, including when no exact hosted run is found. Source publication is not proof the workflow executed.

## Governance

AETHER-361–428 files remain unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## AETHER-430-RS — Next evidentiary boundary

Read an **actual AETHER-429 registration receipt** and, where a run ID is confirmed, query its job and artifact evidence. If the workflow is registered but no exact source-commit run exists, investigate push path filters and workflow registration, not fictitious cryptographic failure. If GitHub API visibility remains unavailable, document the access blocker without further claims of hosted qualification.
