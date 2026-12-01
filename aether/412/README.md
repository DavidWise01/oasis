# AETHER-412-RS — Actual GitHub Actions Registration and HTTP Boundary Qualification

**Disposition: HOLD.** The GitHub connector's available legacy status and PR-associated-run queries for AETHER-411 returned no entries. These are insufficient to establish that a push-triggered Actions run did not occur, and no AETHER-411 hosted receipt was obtained during this turn.

## Exact boundary

`actions_boundary.py` makes two read-only calls to GitHub Actions: first the registered workflow `.github/workflows/aether411-intake.yml`, then the workflow's run listing filtered to exact AETHER-411 source commit `59d21e599ea033ac88ed0d55e48e05e1ba581a30`. It verifies the workflow's ID, path, state and the returned run identity, original commit, event and attempt. It requires the single returned API page to be exhaustive; larger or truncated pages are quarantined.

Crucially, it records the failed *stage* and HTTP status instead of assuming an absence:
- 401/403: `API_PERMISSION_OR_POLICY_BLOCK_HOLD`.
- 404: `WORKFLOW_NOT_VISIBLE_OR_NOT_REGISTERED_HOLD` (not proof of deletion).
- 429/5xx: `GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD`.
- Explicit registered but inactive state: `WORKFLOW_REGISTERED_INACTIVE_HOLD`.
- Active workflow with zero matching returned runs: `ACTIVE_WORKFLOW_NO_MATCHING_RUN_RETURNED_HOLD`.
- Exact matching GitHub run: `MATCHING_HOSTED_RUN_DISCOVERED_HOLD`, which is a locator, not a success claim.
- Bad identity, malformed API JSON or incomplete pages: `MALFORMED_REGISTRATION_EVIDENCE_HOLD`.

Unlike earlier generic UNKNOWN responses, this makes it possible to distinguish permissions and API transport issues from workflow event configuration. The result is written exclusively, fsynced and read back. No unknown classification authorizes physical activity.

## Adversarial qualification

18 regression methods have been authored for every HTTP category, stage-specific 403s, state changes, malformed JSON, incomplete lists, exact run and attempt binding, and no historical authority promotion. **The tests are not claimed to have executed successfully in this turn.** The `.github/workflows/aether412-actions-boundary.yml` job runs the suite and actual API probe with `actions:read`, then uploads the resulting HOLD classification even when the API is unavailable. The presence of the source file or workflow definition is not evidence of the hosted job's execution.

```sh
python3 -m unittest discover -s aether/412 -p 'test_*.py' -v
GITHUB_TOKEN=<actions-read-token> python3 aether/412/actions_boundary.py \
 --output aether412-output/boundary.json
```

All previous phases AETHER-361–411 remain unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false` and `historical_finality_verified=false`.

## AETHER-413-RS — Next natural bound

Consume the actual AETHER-412 output from a verified workflow run. If API permissions block access, fix authorized `actions:read` or token/policy configuration; if the workflow is registered but has no matching run, inspect exact push path filters and workflow dispatch. If a source run is discovered, pass its ID into AETHER-411's artifact intake and classify its actual first blocking condition. Do not introduce a cryptographic patch without an independently reproducible failed check.
