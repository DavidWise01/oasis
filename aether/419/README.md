# AETHER-419-RS — Executed Historical Report Audit & Frozen Phase-417 Replay

**Local results: 14/14 AETHER-419 tests PASS; one frozen historical suite actually executed and passed (AETHER-417), 12/13 historical suites unavailable locally.**
**GitHub Actions execution: not yet observed.**
**Operational authority: HOLD.**

## Substantive progress

AETHER-418 introduced an immutable 26-blob manifest for 13 historical phases (AETHER-405 through AETHER-417) but reported 0/13 locally because the prior source files were missing. AETHER-419 recovered **both original AETHER-417 Python files** already present in the local working container and confirmed each against AETHER-418's frozen Git blob pins. These were placed in a temporary checkout-shaped source tree and executed **through AETHER-418's actual `check_phase` runner**, not a new simulated test mechanism.

Observed phase-417 result:
- `classification=FROZEN_REGRESSION_PASS_HOLD`
- `exit_code=0`
- `combined_output_bytes=1941`
- `combined_output_sha256=329c1425ccdb2403f8a52f4fd72e4fd17cc04e22a8eaef0da1f1fd35607996fb`
- `output_over_limit=false`

A complete AETHER-418 `run_all` call against that partial source tree returned **1/13 qualified**, with **12/13 `SOURCE_FILES_NOT_EXACTLY_TWO_HOLD`**, meaning unavailable source, **not failing tests**.

## Independent report audit

`audit_historical.py` validates a supplied AETHER-418 report's fixed schema, all authority HOLD fields, exact phase sequence and count, and per-phase classification. A reported PASS must carry exit code zero, positive bounded output size, an SHA-256 digest of the combined output and a consistent output-bound flag. The audit recalculates `qualified_count` and `all_passed` from the actual 13 records, rejecting forged summary totals, duplicate phase IDs, missing phases, missing digests and success/failure contradictions.

When `--replay-root` is supplied, AETHER-419 re-executes the pinned AETHER-417 source with the original AETHER-418 runner and demands exact parity for classification, exit code, stdout/stderr output length and SHA-256, and output limit status.

An initial local audit found a **relative path** replay mismatch when a checkout-relative directory was forwarded to `subprocess.run` as the unittest discovery path while also used as the subprocess working directory. AETHER-419 corrects this in the new phase by resolving the replay root to an absolute path; AETHER-418 remains frozen. After this correction, `HISTORICAL_REPORT_AUDITED_HOLD` was observed with **1 reported pass** and `phase417_replay.exact_output_match=true`.

## Local qualification

Python 3.13.5: **14/14 AETHER-419 unit tests executed and passed**. Among those tests, the real phase-417 replay test copies the byte-pinned source files to a fresh temporary checkout, executes the original AETHER-418 runner, and verifies deterministic identical output and exit status. Its other tests reject forged output digests, altered authority, false success totals, duplicate phases, missing records, incorrect exit codes, and missing replay source.

Both files' original Git blob IDs were computed locally and checked by exact GitHub readback:
- `aether/419/audit_historical.py`: `0af082654f3fbc7052c7e602ebe318fedf5f15cb`
- `aether/419/test_audit_historical.py`: `e441a5eb32f3a27f90235d4e776aa7b837bd0342`

## Hosted execution workflow

`.github/workflows/aether419-historical-audit.yml` runs AETHER-419's 14 tests, then executes all 13 pinned historical suites through frozen AETHER-418, then audits the resulting report and replays phase 417. Both reports are uploaded using `if: always()`. No source check, local PASS, or workflow definition should be misreported as an observed hosted Actions PASS. A historical failure must remain observable in the job conclusion and audit JSON.

## Replay

```bash
python3 -m unittest discover -s aether/419 -p 'test_*.py' -v
python3 aether/418/historical_regression.py \
  --root . --output aether419-results/historical.json
python3 aether/419/audit_historical.py \
  --report aether419-results/historical.json \
  --replay-root . --out aether419-results/audit.json
```

All prior AETHER-361–418 files are unchanged. Physical activity is not authorized; `operational_authority=HOLD`, `physical_qualification_percent=0`, independent historical key custody, trusted time and finality remain unverified.

## AETHER-420-RS — Next bound

Retrieve the **actual AETHER-419 GitHub workflow run and archived report**, identify which of the thirteen historical suites executed successfully, and reproduce any confirmed failure. Do not label the historical program 13/13 PASS until each byte-pinned suite has actually executed and its results have been observed.
