# AETHER-417-RS — Actually Executed Original Claim Consistency

**Disposition: 17/17 LOCAL PASS; GitHub hosted execution UNKNOWN; historical authority HOLD.**

## Concrete qualification

AETHER-417 introduces `qualify_original_claim.py`, which checks actual original AETHER-409 JSON bytes against the results reported by AETHER-415 and AETHER-416. This is an independent, offline semantics check, not another missing-run detector. A matching SHA-256 proves only byte equality: the recovered source classification and the downstream triage conclusion must also agree.

The verifier demands identical original JSON SHA-256, original byte count, run ID, artifact ID, source classification, and downstream triage classification across AETHER-415 and AETHER-416. AETHER-409 acquisition failures must correspond to noncryptographic remediation. A reported successful three-way hosted correlation must not claim a first failed check or need a failure patch. A reported failed correlation must identify one of six named checks and require log replay before remediation. Any unknown, contradictory, or escalated report is quarantined; all outcomes retain immutable HOLD.

## Executed test result — local container

Executed with **Python 3.13.5**, twice, using:

```sh
cd aether/417
python -m unittest discover -p 'test_*.py' -v
```

**17 tests ran, 17 passed, 0 failures, 0 errors.** These are controlled regression fixtures and do **not** establish that original hosted GitHub Actions ran. The local container cannot resolve github.com for a git clone, so previous phase suites were not downloaded and rerun as part of this execution.

Local source SHA-256 values:
- `qualify_original_claim.py`: `b63bc375605144f48183fba5d2990c43c60c93dc51e44c4764c3e249661a115b`
- `test_qualify_original_claim.py`: `55767d119095a71e3ec31eba5bade040086624cc48e7ca227a728ef158731c95`

The `.github/workflows/aether417-executed-claims.yml` workflow repeats the tests under GitHub Actions and uploads a source-fingerprint report with `if: always()`. **Workflow execution is not yet observed**, and report creation does not itself prove its previous test step passed. Hosted execution must be established from actual Actions run and job steps.

## Governance

Prior AETHER-361–416 phases are unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

## AETHER-418-RS — Next natural bound

Reconcile the exact GitHub blob readback of the AETHER-417 Python source and tests against the locally executed SHA-256 values; run historical AETHER-405–416 test suites on a host with authenticated source acquisition. Then read an actual GitHub Actions job conclusion before advancing any hosted CI claims. Any source mismatch or suite regression must be reported as HOLD, not silently repaired in a frozen phase.
