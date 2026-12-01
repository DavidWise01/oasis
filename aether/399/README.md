# AETHER-399-RS — Exact GitHub Actions Execution Reconciliation

**Disposition: HOLD.** This phase attempts to resolve whether the AETHER-398 workflow actually executed and which qualification steps succeeded. No hosted execution is asserted merely because files are on GitHub or because a commit has no legacy status checks.

## Why this exists

The connected GitHub workflow-run lookup for a commit is scoped to **PR-associated** workflow runs, while the AETHER-398 workflow was configured to run on pushes and manual dispatch. Consequently, prior empty results did not prove that the workflow had not run. The available app did not expose a list-workflow-runs endpoint, and a public GitHub Actions HTML fetch also failed in this environment.

The new `ci_evidence.py` performs an explicit GitHub REST API request to `GET /repos/DavidWise01/oasis/actions/workflows/aether398-unified-qualification.yml/runs?head_sha=28adaca19493d5dfa189dd8be4869228a106bce9&per_page=100`, selecting the newest matching AETHER-398 run and its exact attempt. It then requests `GET /repos/DavidWise01/oasis/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100` and checks that the actual job completed with conclusion success and the five required cryptographic qualification / artifact steps each completed successfully.

The expected workflow path, commit SHA, repository, events, job run identity, attempt, and step names are fixed in code. Absent runs are `NO_MATCHING_HOSTED_RUN_OBSERVED_HOLD`; unfinished runs are `HOSTED_RUN_INCOMPLETE_HOLD`; failed runs are `HOSTED_CI_FAILURE_HOLD`. Missing, paginated, malformed, unauthorized, or contradictory evidence is `CI_EVIDENCE_QUARANTINE_HOLD`, not PASS. Only a matching successful run with the five exact completed steps can be `HOSTED_AETHER398_STEPS_CONFIRMED_HOLD`.

The API result, if obtained, is an authenticated GitHub API observation in the execution context, **not independent historical custody, timestamp authority, or attestation by a non-GitHub witness**. The verifier does not download raw job logs or independently execute Sigstore signatures. It reports what the GitHub API says about a specific run.

## Execution and CI

```sh
python3 -m unittest discover -s aether/399 -p 'test_*.py' -v
GITHUB_TOKEN=<read-only-token> python3 aether/399/ci_evidence.py --output aether399-output/ci-398-report.json
```

The standalone tool uses HTTPS, a bounded JSON response and the GitHub REST API. The dedicated `.github/workflows/aether399-ci-evidence.yml` permits `actions:read`, runs 20 synthetic API regression tests, queries the exact AETHER-398 run using the workflow's `github.token`, writes the result as a create-only file and uploads it on **success or failure**. It fails the job if a successful hosted run cannot be verified; this does not mean the older run failed, only that the evidence gate was not met.

**20 test cases authored** covering observed successful steps, no runs, pending and failed runs, wrong commit, workflow path, event, omitted and failed steps, failed jobs, wrong run/attempt, duplicate steps, unresolved pagination, authorization and JSON errors, endpoint allowlisting, newest run selection and unchanged HOLD. The suite has not yet been execution-verified in this session.

## Preserve freezes and authority

AETHER-361–398 remain unchanged. Every result has `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `github_ci_execution_independently_attested=false`.

## AETHER-400-RS — Next natural bound

Read the actual AETHER-399 JSON artifact, inspect the exact AETHER-398 job logs for any failed step, and append a specific correction or confirmed-run evidence report. If the GitHub API cannot establish execution, preserve an unknown status instead of silently accepting a synthetic PASS. Independently held root history and trusted timestamps remain separate requirements.
