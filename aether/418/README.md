# AETHER-418-RS — Actual Historical Regression Execution Boundary

**Local harness qualification: 9/9 PASS, Python 3.13.5.**
**Historical suites in this local environment: 0/13 available, 0/13 qualified.**
**GitHub Actions hosted execution: UNVERIFIED.**
**Operational authority: HOLD.**

## Source-identical execution qualification

The new `historical_regression.py` pins the exact two Python source Git blob IDs for every frozen phase **AETHER-405 through AETHER-417**, 13 phases and 26 pinned files. Before running a historical test suite, the script verifies that precisely two Python files exist and both have the expected original Git blob SHA-1 identities. Any missing or substituted source is reported as `SOURCE_FILES_NOT_EXACTLY_TWO_HOLD` or `FROZEN_SOURCE_MISMATCH_HOLD` and is **not executed**. This avoids accidentally testing rewritten historical code as though it were frozen.

After byte identity checks pass, each phase runs with `python -m unittest discover -s aether/NNN -p 'test_*.py' -v`, in a separate process with a 90-second timeout. Output goes to a temporary file instead of unbounded process-memory capture. The report contains each phase's actual exit code, complete combined-output byte count and SHA-256, along with a 1 MiB output bound. Failure, timeout, missing source and mismatch retain HOLD. No prior AETHER file is modified.

## Executed local observations

The AETHER-418 harness's nine own adversarial tests **actually executed and passed locally** on Python 3.13.5. They verify pinned phase coverage, every pin's shape, the Git blob algorithm's empty-object known vector, missing files, tampered files, skip-before-run behavior, fail-closed summary and deterministic manifest.

A local invocation of `historical_regression.py` produced an actual report with **0/13 qualified** because the earlier frozen GitHub source files were not present in the local runtime. Attempting to clone the public repository from this local runtime failed at DNS resolution of github.com. It would be false to label the historical suites failed: they were **not run**, and the correct classification is source unavailable. This is a genuine negative qualification result, not a simulated PASS.

The two locally tested AETHER-418 files were committed and checked against GitHub blob readback:
- `historical_regression.py`: Git blob `a7300725139640ade8dd7d4c93697839bf1919b6`, MATCH.
- `test_historical_regression.py`: Git blob `9c0bd87602580a63ec9f267f7ff96a52aef9059c`, MATCH.

## GitHub Actions qualification

`.github/workflows/aether418-historical-regression.yml` runs the same nine AETHER-418 tests and then attempts **all 13 frozen regression suites** against a complete GitHub checkout. Every phase is checked for exact source identity before execution. The workflow uploads a per-phase JSON report using `if: always()`. A nonzero exit remains a failure, not automatically green. **No hosted run or test result was observed during this turn.**

Run locally on a checked-out source tree:

```bash
python3 -m unittest discover -s aether/418 -p 'test_*.py' -v
python3 aether/418/historical_regression.py \
  --root . --output aether418-results/historical-regression.json
```

## Historical authority

`operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false` and `historical_finality_verified=false`. Historical test success is regression evidence, **not** independent historical root custody. AETHER-361–417 remain frozen.

## AETHER-419-RS — Next natural bound

Retrieve the actual AETHER-418 run and per-phase JSON artifact, identify **which specific historical tests truly executed and passed or failed**, and reproduce any confirmed failing case locally. If the workflow is unregistered or inaccessible, diagnose that actual access issue instead. Do not claim retrospective 13/13 PASS from source readback or authored tests alone.
