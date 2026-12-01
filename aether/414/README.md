# AETHER-414-RS — Independent Upstream Run and Artifact Metadata Qualification

**Disposition: HOLD; actual hosted execution unverified.** The available GitHub connector returned empty commit statuses and PR-associated runs for AETHER-413. These are not exhaustive of push-triggered GitHub Actions. No actual AETHER-413 boundary report was obtained in this conversation; the next action must be based on real returned records.

## New concrete boundary

AETHER-414 no longer accepts an upstream run ID solely on the strength of the AETHER-413 narrative. The new `aether/414/upstream_run_admission.py` checks that a previously acquired AETHER-413 receipt has invariant HOLD flags, the exact source commit `ff329e1140d0ed5c954a8a35429e4ac2dcb1a803`, and a valid AETHER-413 source run ID. It only proceeds to an AETHER-411 run lookup if the reported remediation domain is `RUN_ACQUISITION` and the declared classification is `MATCHING_HOSTED_RUN_DISCOVERED_HOLD`.

The verifier **re-queries GitHub's Actions REST API** for the exact alleged AETHER-411 run ID and checks run identity, original commit `59d21e599ea033ac88ed0d55e48e05e1ba581a30`, workflow `.github/workflows/aether411-intake.yml`, event, attempt and completion. A second API request requires a complete artifact listing and exactly one positively bound `aether411-evidence-triage-hold` artifact with a nonexpired status. An identified artifact is a **locator, not a verified archive**; it does not establish that the code executed successfully.

The result is one of `UPSTREAM_NOT_ATTESTED_HOLD`, `NON_RUN_REMEDIATION_HOLD`, `UPSTREAM_RUN_INCOMPLETE_HOLD`, `UPSTREAM_ARTIFACT_NOT_OBSERVED_HOLD`, `UPSTREAM_ARTIFACT_EXPIRED_HOLD`, `UPSTREAM_CUSTODY_QUARANTINE_HOLD` or `UPSTREAM_RUN_AND_ARTIFACT_LOCATED_HOLD`. Failed API access cannot be promoted into absence, or an upstream cryptographic failure.

## Adversarial qualification

20 new adversarial test methods cover a forged source report, upstream ID substitution, wrong commit/workflow/attempt, an incomplete run, missing/duplicate/expired/foreign artifacts, nonexhaustive pages, blocked API, symlinks and retained HOLD. These tests are **authored but not execution-verified** in this authoring session.

The new `.github/workflows/aether414-upstream-admission.yml` workflow will run these tests, acquire an actual AETHER-413 boundary report in-process, and conditionally re-query the specified AETHER-411 run. It uploads both receipts with `if: always()`. Missing evidence defaults to HOLD, never an invented run.

```sh
python3 -m unittest discover -s aether/414 -p 'test_*.py' -v
GITHUB_TOKEN=<actions-read-token> python3 aether/414/upstream_run_admission.py \
  --boundary /path/to/real-aether413-boundary.json \
  --out aether414-output/upstream.json
```

## Verification and governance

All phases AETHER-361–413 remain unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false` and `historical_finality_verified=false`. GitHub registration, run records and artifact metadata are in one custody domain and cannot establish independent historical authentication.

## AETHER-415-RS — Next natural bound

If AETHER-414 actually locates an upstream artifact, fetch its exact ZIP bytes and validate its report contents against the AETHER-411 original run and AETHER-413's discovered identity. If no upstream run can be observed, diagnose the original Actions registry, credential scope and workflow events. A real cryptographic correction still requires a reproduced failure in the original job logs.
