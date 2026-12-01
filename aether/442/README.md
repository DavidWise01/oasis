# AETHER-442-RS — AETHER-441 Archived Receipt / Cross-Run Custody Boundary

**Local execution:** 12/12 Python unittest cases PASS.
**Exact tested source parity:** 2/2 Git blob matches.
**Original hosted AETHER-441 run/artifact:** NOT OBSERVED.
**Authority:** HOLD.

## What changed

Frozen AETHER-441 implements a full read-only AETHER-440 run/job/log/receipt verifier, but neither the original hosted run nor the archived result has been observed here. AETHER-442 focuses on the **actual AETHER-441 archived result** and refuses to interpret one GitHub-owned report as an independent cross-run witness.

`cross_run.py` demands that the original run be completed and pinned to final AETHER-441 commit `63a2b2ded3486751bd21e2a974e065567efd546d` and workflow `.github/workflows/aether441-hosted-marker.yml`. It checks the exact attempt-specific `marker-acquisition` job and run-owned, unexpired `aether441-original-marked-job-hold` artifact. The ZIP must be at most 1 MiB and contain exactly one expected `hosted-marker.json` file with no ZIP symlinks, bounded to 64 KiB.

The inner result must retain all six HOLD values. It may be an explicit `LIVE_440_ACQUISITION_UNAVAILABLE_HOLD`, invalid original run input, or a claimed `HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD` with well-formed original run/job/artifact identities and SHA-256 fields. These are **claims carried in a GitHub artifact**, not a newly independent acquisition of the original AETHER-440 log and artifact. In the latter case the classification is `CLAIMED_440_CORRELATION_ARCHIVED_NOT_INDEPENDENTLY_RECHECKED_HOLD`; the fields `original_440_bytes_independently_rechecked=false` and `distinct_custody_domains=1` are explicit. Absent original source yields HOLD; contradictory metadata or ZIP contents are quarantined.

The local verifier's archive and inner-member hashes are recorded without uploading raw original bytes. No old AETHER-361–441 file was changed.

## Actual executed test evidence

```sh
python3 -m unittest discover -s aether/442 -p 'test_*.py' -v
```

**12/12 PASS** locally. Cases test valid unavailable-inner and claimed-correlated-inner receipts, missing original run and ZIP, substituted source commit or attempt, expired and misowned artifacts, extra ZIP members, forged HOLD, malformed original SHA-256, deterministic custody-domain classification and historical-finality HOLD.

Both GitHub blobs matched the exact local executed files:
- `aether/442/cross_run.py`: `dceb0366ada074b5689d4b0f4c8f3d64272e942c`
- `aether/442/test_cross_run.py`: `c937180ecfad4658681cdba89a155003cd25d144`

## Hosted workflow

The new `.github/workflows/aether442-cross-run.yml` executes the committed tests in GitHub and tries to find a unique original AETHER-441 run at its pinned commit (or accepts an explicitly supplied run ID). It reads attempt-specific jobs and run artifacts, checks complete bounded lists, downloads the original ZIP, and archives only a concise HOLD report. It does not perform cross-provider attestation, create a fake source witness, or grant physical or historical authority.

The available connected commit-status and PR-associated Actions run checks cannot establish push-triggered run availability. Hosted execution is **unverified**, not failed.

## Next natural bound — AETHER-443-RS

When genuine AETHER-442 and AETHER-441 runs are observed, independently reacquire the same original AETHER-440 ZIP and job-log bytes and compare their hashes to the archived 441 claim. This is an **independent API requery inside GitHub**, not independent custody. If genuine runs remain unavailable, prioritize registration, workflow-dispatch visibility and obtaining exact run IDs before further historical claims.
