# AETHER-430-RS — Hosted Job Recovery from Actual Registration Evidence

**Executed locally:** 14/14 tests PASS (Python unittest).  
**Exact source parity:** 2/2 Python files matched local Git blobs after GitHub readback.  
**Live hosted execution:** UNVERIFIED.  
**Authority:** HOLD.

## What changed

AETHER-429 separated registered workflows from observed Actions runs. AETHER-430 consumes that exact registration schema and, only for an actual observed source run, reconciles the named original job and its matching artifact metadata. It distinguishes missing source runs, missing job listings, missing jobs, incomplete jobs, unavailable artifact listings, missing artifacts, expired artifacts, duplicate evidence, and mismatched run/attempt ownership.

The source phase targets are AETHER-427's `runtime-fingerprint` job with `aether427-prospective-runtime-hold` and AETHER-428's `reconcile-runtime` job with `aether428-runtime-job-reconciliation-hold`.

**A matching job and artifact metadata entry is not evidence that the ZIP's underlying bytes were acquired.** Every output expressly sets `hosted_artifact_bytes_verified=false` and retains `HOLD`. Actual artifact-byte validation remains delegated to the frozen source-specific verifiers, including AETHER-428, after real observations are available. This phase does not rerun or modify earlier frozen qualification files.

## Actual executed local regression evidence

```sh
python3 -m unittest discover -s aether/430 -p 'test_*.py' -v
```

14 tests passed. They cover matching job/artifact metadata without a claim of byte verification; missing registration or original job; incomplete job; missing, expired or contradictory artifact; duplicate job; wrong job run ID; false registration summary; altered physical authority; and preservation of unobserved-run classification.

GitHub source readback matched the locally executed Git blob SHA-1 values:
- `aether/430/hosted_recovery.py`: `82b1270ec5c810be0eb136cb6c47e6338b57477e`
- `aether/430/test_hosted_recovery.py`: `47c8b3c18534be12f33d83457f8fb225558e4dfb`

## Hosted workflow

`.github/workflows/aether430-hosted-recovery.yml` runs the 14 tests. It then calls the existing AETHER-429 probe within a GitHub-hosted context, requests the source run's jobs and artifacts only when an exact run is observed, and records both registration and reconciliation JSON. It uses read-only `actions: read`, rejects incomplete result pages, and uploads available outputs even on failure. The workflow source is committed, but **the workflow's actual registration, run conclusion and artifact existence have not been observed here**.

Direct public Actions pages/API were inaccessible from the present environment. The connected GitHub commit-status and PR-associated run checks were empty. Neither observation establishes that a push workflow did not execute.

## Governance and next phase

Historical AETHER-361–429 source remains immutable. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

**AETHER-431-RS:** Acquire the actual AETHER-430 artifact and, where original source jobs were observed, fetch and SHA-256 the real AETHER-427/428 ZIP bytes. Compare the original run, attempt and exact job/artifact identities with original payload identity. If Actions remains inaccessible, keep registration/hosted execution explicitly unverified instead of assuming a successful test or a cryptographic defect.
