# AETHER-411-RS — Actual AETHER-409 Artifact Intake and Triage

**Current disposition: HOLD / hosted execution not observed.** The connected GitHub commit-status and PR-associated run queries for AETHER-410 returned no entries. These checks do **not** cover all push or dispatch runs. No real AETHER-409 run identifier or artifact has been verified this turn.

## What changed

This phase adds `intake_and_triage.py`: an actual read-only GitHub Actions API acquisition path for the AETHER-409 output. The program discovers an exact AETHER-409 run through the workflow-run endpoint or accepts a positively identified run ID. It binds the GitHub run to source SHA `02900cf7121b47dd62005dc821be165f8bd0b51d`, the named workflow path, push/dispatch event, run attempt and completed status. It selects exactly one nonexpired artifact `aether409-live-acquisition-hold` tied to the run, downloads a bounded ZIP and requires its one JSON member to be `aether409-results/acquisition.json` or `acquisition.json`.

The parser rejects unsafe ZIP paths, large/unbounded archives, changed source commit, missing artifacts, forged authority and fixture-labeled claims. Authorization is stripped before following an archive host redirect. Valid receipts are passed to the already-frozen AETHER-410 triage classifier. The result carries the source run ID, SHA-256 of the exact report bytes, classified remediation domain and next action, but never a physical authorization.

The program does not infer an underlying cryptographic failure from a GitHub API error or from a missing Actions run. A successfully retrieved source report remains a GitHub-controlled observation, not independently witnessed history.

## Qualification and replay

```sh
python3 -m unittest discover -s aether/411 -p 'test_*.py' -v

# Try discovery; absence is explicit HOLD
GITHUB_TOKEN=<actions-read-token> python3 aether/411/intake_and_triage.py \
 --output aether411-output/intake.json

# Or verify a known AETHER-409 run:
GITHUB_TOKEN=<actions-read-token> python3 aether/411/intake_and_triage.py \
 --run-id 12345 --output aether411-output/intake.json
```

15 adversarial test methods are authored, covering missing run, exact commit/workflow, run completion, artifact expiry and run identity, simulated source isolation, malformed ZIP, source forgery and finality preservation. **These tests are authored but not execution-verified in this turn.** The workflow `.github/workflows/aether411-intake.yml` runs tests and the actual API intake with `contents:read` and `actions:read`, uploading a HOLD receipt even if acquisition cannot qualify. Actual GitHub Actions execution is not yet established.

All preceding phases AETHER-361–410 are unchanged. Every result remains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false` and `historical_finality_verified=false`.

## AETHER-412-RS — Next natural bound

Observe an actual AETHER-411 hosted receipt. If no run appears, diagnose the Actions API permissions, registration and workflow trigger event *with real API evidence*. If a qualifying receipt is obtained, act on its precise remediation domain. A reported cryptographic failure must still be reproduced against complete original job evidence before writing a narrow, append-only correction.
