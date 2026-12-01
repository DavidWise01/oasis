# AETHER-401-RS — AETHER-400 Artifact Intake, Failure-Classification Boundary

**Disposition: HOLD. No verified hosted run ID or AETHER-400 JSON artifact was acquired in this phase.** GitHub's commit status and PR-associated run queries for AETHER-398 and AETHER-400 both returned empty lists. The public Actions run-list endpoint was inaccessible to the available web retrieval. These signals are not exhaustive for push and manual dispatch runs. Do not infer PASS, failure, or that no run exists.

## New bounded evidence path

`artifact_intake.py` consumes a **known** AETHER-400 run ID and interrogates GitHub's Actions API for the exact run and its artifact list. It binds the run to `d6e3dea9cab689804c11532ec3158fb9f625ca70`, `.github/workflows/aether400-job-reconciliation.yml`, a push or workflow-dispatch event and completed status. It requires exactly one nonexpired artifact named `aether400-job-reconciliation-hold` and requires the artifact to belong to that run.

It downloads the artifact archive, bounds its compressed size and extracted JSON size, rejects additional members and unsafe filenames, parses `job-report.json`, and checks HOLD invariants. A reported AETHER-398 success must contain five successful required steps, a target run ID and exact AETHER-398 commit SHA. A reported failure must identify a failed job/step and exact target commit. A report that merely claims success is classified `HOSTED_SUCCESS_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD`; failures are `HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD`. Unknown, incomplete and failed acquisition attempts never elevate authority.

**Important:** A GitHub artifact is not itself proof that AETHER-398 cryptography really executed; it is a bounded *report* of what an AETHER-400 workflow observed. Independent verification of the target run's jobs and log bytes remains necessary for a stronger execution claim. The tool also does not establish trusted time or outside historical custody.

## Execute

```bash
python3 -m unittest discover -s aether/401 -p 'test_*.py' -v

# No ID: explicit unknown, no network fetch
python3 aether/401/artifact_intake.py --output aether401-output/intake.json

# When a verified source run ID is available:
GITHUB_TOKEN=<read-only-actions-token> python3 aether/401/artifact_intake.py \
  --source-run-id 12345 --output aether401-output/intake.json
```

18 adversarial regression methods are authored for missing runs, exact source commit/workflow, incomplete runs, absent/duplicate/expired/substituted artifacts, malformed ZIPs, path traversal, false PASS, changed target commit, missing failure details, and missing successful step counts. **Regression execution has not been verified in this session.**

The `.github/workflows/aether401-artifact-intake.yml` job exercises those fixtures and can accept a manually provided AETHER-400 run ID. Without one, it produces `SOURCE_RUN_NOT_OBSERVED_HOLD`; artifact upload still executes on the failed evidence gate, preserving the unknown result.

## Frozen boundaries

All AETHER-361–400 phases remain unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `external_root_authenticated=false`.

## AETHER-402-RS — Next natural bound

Reconcile the actual AETHER-400 artifact **and** independently query the AETHER-398 run's latest job and step details; compare their run IDs, attempts, completions and failure lines, then append only a failure-specific corrective phase. Absent run identifiers remain UNKNOWN/HOLD. Independent timestamp and root-custody qualification are orthogonal.
