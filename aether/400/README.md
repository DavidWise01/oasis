# AETHER-400-RS — Hosted Run Discovery, Job-Log Reconciliation & Failure-Specific Evidence

**Disposition: HOLD. Actual AETHER-398 hosted execution remains UNOBSERVED in this chat.**

## Observed access limit

The GitHub connector can retrieve jobs, steps and logs for a known run ID, but the available commit-based run lookup is scoped to pull-request-associated runs. The available public GitHub Actions REST and HTML endpoints were inaccessible from the current execution environment. The absence of PR-associated results and failed web queries do not show that push-triggered AETHER-398 failed or did not execute. No real AETHER-398 run ID, job log, or GitHub Actions artifact was verified in this phase.

## New qualification program

`job_reconciliation.py` explicitly queries the named AETHER-398 workflow's Actions run-list endpoint, with its exact known commit SHA, and selects a matching push/dispatch run. It rejects truncated run-list pages rather than guessing whether the latest run is on a later page. The operator can alternatively supply a known run ID via the CLI or manual dispatch input.

The tool then fetches the exact run and its latest-attempt job list. A successful result requires the exact AETHER-398 commit, workflow path (with optional `@ref` suffix), run attempt and five completed successful qualification steps. Failed or cancelled steps are identified by job ID, name, step number and conclusion. When available, the corresponding job log is read within a 512 KiB limit and summarized with its SHA-256 and a **redacted, bounded** first-error excerpt. No full log is persisted to the committed repository. Sensitive-looking lines are redacted as a defense in depth; this heuristic cannot guarantee removal of every secret, so the result should still be handled as operational evidence rather than public-proof material.

Incomplete runs are `HOSTED_RUN_INCOMPLETE_HOLD`. Explicitly failed runs with inspectable evidence become `HOSTED_RUN_FAILURE_EVIDENCE_HOLD`. Missing run identity, inaccessible logs, malformed API response, unresolved pagination, or contradictory execution claims yield `RUN_ID_UNKNOWN_HOLD` or `RUN_EVIDENCE_QUARANTINE_HOLD`, never a fabricated PASS. A fully successful exact job is `HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD`.

The tool records the claim that GitHub returned those results; **the independent historical root and temporal-custody gates remain HOLD regardless of job success**.

## Local and hosted qualification

```bash
python3 -m unittest discover -s aether/400 -p 'test_*.py' -v
GITHUB_TOKEN=<read-only-actions-token> python3 aether/400/job_reconciliation.py \
  --output aether400-output/job-report.json

# Or when the AETHER-398 run ID is independently known:
GITHUB_TOKEN=<read-only-actions-token> python3 aether/400/job_reconciliation.py \
  --run-id 12345 --output aether400-output/job-report.json
```

24 authored adversarial test methods exercise successful step checking, no run ID, wrong commit and workflow, failed or pending run, failed/cancelled steps, log redaction, unavailable log, wrong attempt, partial job page, disallowed endpoint, run discovery, missing runs and unresolved run pagination. The current phase source readback is separate from test execution; no local or hosted test PASS is claimed without observed output.

The dedicated `.github/workflows/aether400-job-reconciliation.yml` provides `actions:read` and `contents:read`, runs the deterministic fixture suite, auto-discovers the target run or accepts an explicit dispatch input, and uploads the JSON report with `if: always()`, even if the evidence gate exits unsuccessfully. It does not mutate AETHER-398 or rerun its jobs.

## Governance and next bound

Existing AETHER-361–399 content stays frozen. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

**AETHER-401-RS — Next natural bound:** acquire the actual AETHER-400 run artifact and pinpoint the first real AETHER-398 failure, if present; append only a failure-specific correction and rerun qualification. If the new evidence still lacks a matching run, preserve UNKNOWN and investigate Actions workflow event/permissions separately. Maintain the distinction between GitHub job status and independent cryptographic-historical custody.
