# AETHER-424-RS — Source-Pinned Original Failure Replay

**Disposition:** 16/16 locally executed AETHER-424 regression tests **PASS**. Both original AETHER-424 Python files have exact Git blob parity between locally tested bytes and GitHub readback. **Actual AETHER-423 hosted failed-job log remains UNOBSERVED.** All historical and physical authority stays HOLD.

## Verification boundary and new code

`replay_failure.py` accepts an AETHER-423 `COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD` receipt **and the actual received bytes of that GitHub job log**. It refuses to use the receipt's SHA-256 by itself: the supplied log length and complete SHA-256 must match the pinned original report, and all HOLD fields, phase 405–417, run ID and job ID must be valid.

When original log bytes are available, it invokes **AETHER-418's frozen source-pinning runner** to execute the exact historical phase from a checked-out tree. That runner checks both known Git blob identities prior to subprocess execution, and records the actual local exit code, output size and SHA-256. Missing or altered historical files are **not replayable**, not failing tests. A source-identical local PASS is reported as `LOCAL_FAILURE_NOT_REPRODUCED_HOLD`. A source-identical local nonzero exit yields `LOCAL_NONZERO_OBSERVED_SIGNATURE_UNVERIFIED_HOLD`: neither case falsely claims the same hosted assertion was independently reproduced.

**Crucial limitation:** The frozen AETHER-418 runner returns only the SHA-256 of its full combined output, not the original output bytes. AETHER-424 can extract anchored `FAIL: test_name (class)` / `ERROR: test_name (class)` identifiers from the hosted log, but it cannot compare them to local assertion lines without capturing the corresponding source-pinned local output. Thus **`failure_reproduced=false` is mandatory in every AETHER-424 result**. The next phase must close that observation gap before claiming assertion equivalence.

The verifier refuses incomplete/out-of-bound (8 MiB) logs, forged or mismatched digests, unauthorized authority promotion, incorrect phase identity and unqualified log receipts. No raw log is included in the published JSON receipt.

## Locally executed qualification

In a local Python runtime the exact committed files were tested with:

```sh
python3 -m unittest discover -s aether/424 -p 'test_*.py' -v
```

**16 tests executed, 16 passed, 0 failures, 0 errors.** The tests exercise source mismatch, unavailable log bytes, mismatched complete log SHA-256 and byte count, invalid job/phase identity, forged authority, local PASS vs failure, local timeout, and the absence of unjustified equivalence claims.

Verified Git blob pins:
- `replay_failure.py`: `5b82a9e37590ad04133557c6a2131535b8a8b1a4`
- `test_replay_failure.py`: `67d89ecb4aaf17480ce8835ab09b73010e3cc0f4`

The hosted workflow `.github/workflows/aether424-failure-replay.yml` runs the suite, acquires AETHER-421 → 422 → 423 evidence under `actions:read`, and only re-fetches the exact original raw log for a qualified AETHER-423 receipt. It retains the intermediate JSON and replay receipts while **excluding raw logs** from the artifact to avoid leaking sensitive material. Hosted CI execution has **not been observed**.

## Governance

Frozen phases AETHER-361–423 are unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## Next bound — AETHER-425-RS

**Dual Original-Assertion Capture & Local/Hosted Case-Identity Replay.** Extend, in a new append-only phase, the source-pinned execution with bounded raw local output capture, compare anchored original unittest case/class signatures against the fully hashed hosted log, then require identical failing-case identifiers before reporting a reproduced regression. Preserve source file pins and explicit uncertainty about environmental causes. Real CI and independent historical custody remain distinct.
