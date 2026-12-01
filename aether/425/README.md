# AETHER-425-RS — Dual Assertion Capture and Exact Failing-Case Replay

**Locally executed regression suite: 18/18 PASS.**
**Exact locally tested Git blob identity: 2/2 MATCH.**
**Hosted AETHER-424 execution and original failed-job log: UNVERIFIED.**
**Authority: HOLD.**

## Concrete improvement

AETHER-424 could run frozen historical regressions but only retained the local output digest. This prevented a comparison between *which* original unittest case failed in a hosted GitHub Actions log and *which* case failed in the local replay.

AETHER-425 adds `assertion_match.py`, an independent source-pinned replay that captures at most 1 MiB of local test output for comparison while computing SHA-256 across the entire observed output. The subprocess is executed once without a shell and with a 90-second timeout, combining stdout/stderr into a temporary file so excessive output does not consume unbounded memory. Before execution it requires exactly two historical Python files and a single `test_*.py`, verifies their Git blob SHA-1 against the frozen AETHER-418 manifest, and forbids symlinked source files. All AETHER-361–424 files remain unchanged.

The hosted log must be real received bytes, not merely a claimed digest. The AETHER-423 receipt must be `COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD` with exact log SHA-256 and size, phase/run/attempt/job identifiers, and the failed step must be the historical regression execution step. The 8 MiB hosted log ceiling remains.

Both hosted and local output use anchored unittest `FAIL: test_name (class)` and `ERROR: test_name (class)` signatures. Python versions sometimes append `.test_name` to the class; AETHER-425 normalizes only that matching method suffix. A successful case-level reproduction requires a **nonzero local regression result** and a nonempty **exactly equal set of failure type, test method and owning class identifiers**. Missing cases, changed cases, local success or frozen-source mismatch stay HOLD.

If the exact case identities agree, output classification `SAME_UNITTEST_CASE_FAILURES_REPRODUCED_HOLD` may set `failure_reproduced=true` in the narrow sense of **test-case failure identity**, while **`algorithmic_cause_verified=false`** remains mandatory. Matching case names is not proof of identical assertion text, causal root, original physical provenance or trusted historical time.

## Actual test execution

```bash
python3 -m unittest discover -s aether/425 -p 'test_*.py' -v
```

**18 tests executed locally, 18 passed.** The tests include a genuine failed `unittest` subprocess with source-pinned files and matching hosted-looking fixture case identities. That is controlled local test evidence, **not** an observed real GitHub failure. Other cases verify changed source rejection, local PASS, missing source, log digest/size mismatch, unauthorized authority, unexpected failed step, duplicated or conflicting failed cases, exact case-name mismatch, absent anchored cases, and immutable HOLD.

Exact Git blob identities matched local bytes and GitHub:
- `aether/425/assertion_match.py`: `33c512ec2b9640cfdad5d71f5a52aa09a287c04e`.
- `aether/425/test_assertion_match.py`: `7b65bd25d3d2990748fffd25c2e04d22c373bd62`.

## Hosted execution

`.github/workflows/aether425-assertion-replay.yml` runs the 18 regressions, acquires actual AETHER-421 → 422 → 423 evidence, and when a failed job is qualified, re-fetches the exact original log and performs the pinned local replay. Only bounded JSON results and digests are uploaded; neither original log bytes nor local raw assertion output is published.

No AETHER-424 hosted status, exact run ID, or original job log was obtained in this authoring turn. GitHub status and PR-associated workflow-run lookups returned empty, which does not exclude push-triggered execution. **Do not infer a hosted PASS from a committed workflow.**

## Governance

`operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false` and `historical_finality_verified=false`.

## AETHER-426-RS — Next natural bound

**Exact Assertion-Diff and Environment-Delta Qualification.** After an actually observed failing case has been matched, compare sanitized assertion text, dependency versions, runner OS/Python version and environment changes. Do not conclude cryptographic root cause from matching unittest case identifiers. Until an actual hosted log is available, prioritize obtaining and verifying the live workflow run rather than inventing a failure.
