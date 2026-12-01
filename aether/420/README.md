# AETHER-420-RS — Isolated 13-Phase Historical Regression Matrix

**Qualification status: 11/11 local AETHER-420 tests PASS; frozen AETHER-417 replay PASS; prior 12 historical phases not available in the partial local checkout.**
**Hosted matrix: committed, not execution-verified. Authority: HOLD.**

## Why this phase exists

AETHER-418 and AETHER-419 run all thirteen historical suites in one GitHub Actions job. A single failure can leave downstream steps blocked or obscure which independent phases have been replayed. AETHER-420 introduces a **13-job matrix**, with `strategy.fail-fast: false`. Each matrix job runs precisely one source-pinned historical phase and creates its own result artifact even if another phase fails. The matrix covers AETHER-405 through AETHER-417. The existing AETHER-418 frozen source manifest and original phase runner remain unchanged.

The small `isolated_phase.py` imports AETHER-418's pinned `check_phase`, refuses phases outside 405–417, and writes an exclusive, fsynced, readback-verified JSON receipt with the original Git blob pins, actual exit code and output hash when a suite executes, and HOLD governance. An unavailable or modified historical source cannot be marked PASS; the result class is kept in the phase-specific report.

## Actual local execution

The AETHER-420 tests were executed with Python 3.13.5. **11/11 tests PASSED**. They cover manifest boundaries, invalid phase types, unknown result rejection, missing prior files, per-phase isolation, immutable HOLD and create-only output. One test invokes the actual frozen AETHER-418 runner on the byte-pinned AETHER-417 source files.

A standalone AETHER-420 run for phase 417 returned:
- `classification=FROZEN_REGRESSION_PASS_HOLD`
- `exit_code=0`
- `combined_output_bytes=1941`
- `combined_output_sha256=329c1425ccdb2403f8a52f4fd72e4fd17cc04e22a8eaef0da1f1fd35607996fb`

The same local checkout returned `SOURCE_FILES_NOT_EXACTLY_TWO_HOLD` for phase 405: the source is absent locally, **not a test failure**. These local observations are not evidence of GitHub Actions running.

```bash
python3 -m unittest discover -s aether/420 -p 'test_*.py' -v
python3 aether/420/isolated_phase.py --root . --phase 417 \
  --output aether420-receipts/phase-417.json
```

Hosted tests use `AETHER420_CHECKOUT=${{ github.workspace }}` to make the isolated frozen phase-417 test address the full checked-out repository. Each matrix job gets a separate receipt; the workflow's run/job status, rather than its source, determines CI qualification.

## Boundaries and next action

Every receipt retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`. All AETHER-361–419 files are unchanged.

**AETHER-421-RS:** Obtain an actual AETHER-420 Actions run ID, collect all 13 phase artifacts and correlate them to each original job conclusion, explicitly distinguishing missing jobs, missing artifacts, source mismatches and real failing tests. Do not assert hosted 13/13 PASS without the returned run and each phase's independent result.
