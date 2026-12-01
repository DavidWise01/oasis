# AETHER-402-RS — Original GitHub Run Cross-Examination of AETHER-400 Artifact

**Status: HOLD.** No actual AETHER-398 run ID, AETHER-400 artifact, or AETHER-401 hosted outcome was verifiably retrieved in this chat. The available connected commit-status and PR-associated-run lookups were empty, which does not settle whether push-triggered runs occurred. No corrective diagnosis or CI PASS is claimed without an actual run.

## Concrete advance

`cross_examine.py` implements a second inspection path independent of the original AETHER-400 report's *claims*. With `--source-run-id`, it uses AETHER-401 to retrieve the **actual AETHER-400 artifact**, check the source workflow and commit, validate the ZIP and original reported target commit, and then separately queries GitHub's exact AETHER-398 original run and latest-attempt job records. This avoids treating a standalone submitted report JSON as proof of a run.

The original run must have commit `28adaca19493d5dfa189dd8be4869228a106bce9` and workflow `.github/workflows/aether398-unified-qualification.yml` (with optional `@ref` suffix). The job list must be complete on the queried first page and its job IDs, attempt and run binding must match. One and only one qualification job must include the five required steps. For an AETHER-400 **success** claim, that original run, job and every named step must have completed successfully. For a **failure** claim, the original run must be non-successful and the particular reported failure step must also have a failing/cancelled/timed-out conclusion in the current original job record. Contradictions are quarantined.

Successful cross-consistency is classified `HOSTED_SUCCESS_CROSSCHECKED_HOLD`, not historical finality or independent verification. A matching failure is `HOSTED_FAILURE_CROSSCHECKED_HOLD` and identifies the first unsuccessful required qualification step, without asserting a specific source-code fix until the actual log context is available. No accessible source run or artifact yields `RUN_NOT_OBSERVED_HOLD` or quarantine.

## Testing and GitHub Actions

```sh
python3 -m unittest discover -s aether/402 -p 'test_*.py' -v

# Default: no run ID, no network, unknown outcome
python3 aether/402/cross_examine.py --output aether402-output/crosscheck.json

# Once the AETHER-400 run ID is verifiably available:
GITHUB_TOKEN=<actions-read-token> python3 aether/402/cross_examine.py \
  --source-run-id 12345 --output aether402-output/crosscheck.json
```

25 adversarial methods are authored for honest missing-run classification, original run/commit/path/attempt mismatches, duplicate/missing required steps, conflicting artifact success/failure narratives, changed target digest/commit, malformed API data, unavailable artifacts, and authority preservation. These tests use injected API objects and reports rather than falsely asserting a live GitHub execution. Test execution is **unverified** in this authoring session.

The `.github/workflows/aether402-cross-examine.yml` workflow runs the regression suite and may be manually dispatched with a known source run ID; it uploads an evidence report even when the host qualification gate fails. Source readback is not hosted workflow execution.

## Trust boundary and governance

A GitHub Actions artifact and the job API both originate within GitHub control. Matching them checks consistency, not **independent witness custody**. No trusted historical publication time or authenticated independently held Sigstore v10 root has been established. The evidence does not authorize physical action.

All AETHER-361–401 phases remain immutable. Every result includes `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `independently_authenticated_bootstrap=false`.

## AETHER-403-RS — Next natural bound

Use the newly cross-checked real failure step and exact job log to implement a **specific verified corrective patch** without rewriting frozen phases. If the original run cannot be found, the next phase should investigate workflow dispatch and event configuration rather than fabricating run results. Historical evidence still needs an independent custodian and authenticated timestamp authority.
