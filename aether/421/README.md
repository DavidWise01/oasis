# AETHER-421-RS — Actual 13-Job GitHub Matrix Artifact Correlation

**Local regression execution: 18/18 PASS on controlled GitHub API fixtures.**
**GitHub source identity: 2/2 matching local Git blobs.**
**Live AETHER-420 hosted execution: UNVERIFIED; no run ID observed in available connected searches.**
**Authority: HOLD.**

## Purpose

AETHER-420 defined a fail-fast-disabled 13-job GitHub Actions matrix. AETHER-421 turns the individual job/artifact records into a strict, per-phase receipt reconciliation, using a *real* GitHub Actions run ID when available. The existing GitHub connector exposes only commit statuses and PR-associated workflow runs for this context; those returned empty, which cannot exclude push-triggered runs. Direct public GitHub Actions URLs were not accessible from the model's browsing environment either.

## Implemented evidence chain

`matrix_evidence.py` discovers an AETHER-420 run at exact commit `d34e75e9dc9fa6099790694b3c9f86591d1d96c9`, or takes a known run ID. It requires the corresponding workflow path `.github/workflows/aether420-matrix.yml`, a valid attempt, and the completed source run. It acquires the full, nontruncated first-page jobs and artifact listings and binds the **13 distinct matrix jobs** to the **13 distinct phase artifacts** by exact phase number.

Each artifact ZIP is bounded at 1 MiB, must contain exactly one safe `phase-NNN.json` member, and is hashed in full. The exact report bytes are separately hashed; the JSON is checked for AETHER-420's schema, phase number, inherited HOLD flags and internal qualification/result consistency. A PASS must have an exit code of zero, SHA-256-shaped output digest, positive bounded output length, and a successful corresponding GitHub job conclusion. Contradictions produce a phase-specific quarantine rather than erasing outcomes for other phases.

The report retains thirteen independent outcomes: `HOSTED_PHASE_PASS_CORRELATED_HOLD`, `HOSTED_PHASE_NONPASS_CORRELATED_HOLD`, `JOB_NOT_OBSERVED_HOLD`, `JOB_INCOMPLETE_HOLD`, `ARTIFACT_NOT_OBSERVED_HOLD`, `ARTIFACT_EXPIRED_HOLD` or `PHASE_EVIDENCE_QUARANTINE_HOLD`. `all_correlated_pass` is true only when **every one of thirteen** has matched evidence.

## Actual local qualification

```bash
python3 -m unittest discover -s aether/421 -p 'test_*.py' -v
```

Executed 18 tests with 0 errors and failures in the local Python environment. The tests include matching thirteen-job fixtures, missing/expired artifacts, missing/incomplete jobs, mismatched job conclusions, receipt tampering, wrong source commit, incomplete pagination, duplicates, malicious ZIP members and immutable HOLD.

The exact locally executed source files match GitHub returned Git blob identities:
- `matrix_evidence.py`: `8e2fd58fdd524714227c02854861e30e0e3002e8`
- `test_matrix_evidence.py`: `99191710917bdec588a026df0d55c9545b3c77fd`

The `.github/workflows/aether421-matrix-evidence.yml` workflow repeats those tests, then attempts real GitHub Actions acquisition with read-only `actions:read`. It always attempts to upload the HOLD receipt. The actual hosted workflow execution is **not verified**.

## Limitations and governance

GitHub-hosted run, job and artifact records are a single custody domain. Artifacts can be missing, expired or modified; a matching job/artifact pair does not establish independent cryptographic historical provenance or trusted timestamp. Missing run evidence is `MATRIX_RUN_NOT_OBSERVED_HOLD`, never an invented PASS. AETHER-361–420 are unchanged; `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

## AETHER-422-RS — Next natural bound

Consume an **actual** AETHER-421 hosted receipt and investigate the exact first failing or unavailable phase using its original job logs, including workflow registration or permissions if the run remains unavailable. Validate all historical source SHA pins against the original commit before any source repair. No historical 13/13 PASS claim without an observed matching job and artifact for each phase.
