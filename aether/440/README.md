# AETHER-440-RS — Prospective Instrumented Replay and Bounded Marker Evidence

**Actual local regression:** 18/18 tests PASS on Python 3.13.5.
**Exact tested-source Git blob parity:** 2/2 MATCH.
**Original AETHER-434 source:** frozen, not modified.
**GitHub-hosted run and marked job log:** not observed.
**Authority:** HOLD.

## Advance

AETHER-439 correctly refused to isolate a historical AETHER-434 step from its complete Actions job log without unique instrumentation. AETHER-440 introduces this instrumentation only to a **new, prospective workflow**. Its `instrumented_step.py` verifies both frozen AETHER-434 Python Git blob SHA-1s, executes the original `unittest discover` command as a bounded subprocess, and issues a BEGIN marker before emitting the captured test output and an END marker containing the exact byte count, SHA-256, and actual subprocess exit code.

Markers are scoped to the actual job-origin `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT`, `GITHUB_SHA`, and `GITHUB_JOB=instrumented-replay`. Invalid GitHub Actions context or a substituted source blob aborts emission. Source output must be nonempty, at most 1 MiB, and end at a line boundary; subprocess timeout is 90 seconds. The receipt includes original source phase, context, output hash/length/exit code and all sovereign HOLD fields.

The verifier `isolate` accepts the original bounded full-job log (maximum 8 MiB) with exactly one unique matching BEGIN and END marker. It strips only narrow timestamp prefixes when present, preserves intervening bytes, compares the exact isolated output bytes to the run-origin JSON receipt, and refuses duplicate markers, wrong attempts, forged source identities, altered output, mismatch in exit code, or authority escalation.

**A fixture-positive result `PROSPECTIVE_MARKED_STEP_BYTES_CORRELATED_HOLD` proves only that presented bytes agree within one GitHub evidence domain.** It does not prove independent custody or independently isolate the historical AETHER-434 job output. Both `independent_log_custody_verified` and `historical_434_step_isolation_verified` remain false.

## Actual local test execution

```bash
python3 -m unittest discover -s aether/440 -p 'test_*.py' -v
```

18/18 tests passed against the locally executed exact source. Coverage: marker byte recovery, SHA and length, realistic Actions timestamp prefixes, missing/duplicate/wrong-attempt markers, changed log bytes and exit codes, invalid GitHub context and repository, bad commit, forged authority, absent receipt, missing and tampered frozen source, oversized job logs, and preservation of historical HOLD.

Verified exact Git blob hashes:
- `aether/440/instrumented_step.py`: `e7139c829ddc60e77e723225ca9a83d423e22dd0`
- `aether/440/test_instrumented_step.py`: `e733823fd8fa5d9a3c5c087db83a485fa869b49c`

## Hosted workflow

`.github/workflows/aether440-instrumented.yml` executes the exact 18 committed tests and then runs the new instrumented frozen replay. The BEGIN and END markers are emitted to the hosted step log. `actions/upload-artifact@v4` retains the bounded step receipt `aether440-prospective-marked-step-hold` even if the source replay fails. No original source or preexisting historical workflow was rewritten.

**Publishing this workflow does not prove it has run.** GitHub Actions registration, real run ID, job conclusion, hosted marker log and artifact receipt have not been independently observed in this turn.

## Next natural bound — AETHER-441-RS

**Actual Prospective Marked-Log Acquisition & Receipt/Job Identity Reconciliation.** Obtain a real AETHER-440 run ID, its attempt-specific job log, and original `aether440-prospective-marked-step-hold` ZIP. Match the JSON receipt to run/attempt/commit/job, then use the frozen 440 parser to validate marker-delimited bytes. Without those genuine hosted bytes, retain HOLD rather than treating local fixtures as observed Actions execution.
