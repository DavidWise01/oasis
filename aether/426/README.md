# AETHER-426-RS — Assertion Details and Environment Delta

**Locally executed qualification: 21/21 PASS on Python 3.13.5.**
**Locally tested Git source parity: 2/2 exact blob SHA-1 matches.**
**Hosted AETHER-425 / AETHER-426 execution: UNVERIFIED.**
**Independent historical authority: HOLD.**

## Concrete new capability

AETHER-425 introduced a source-pinned local replay that matches failing unittest *case identities*. AETHER-426 introduces **bounded assertion-message and environment comparison**. It executes each source-pinned local historical phase once in a subprocess with an immutable two-blob gate, a 90-second timeout, bounded output capture (1 MiB), and a complete SHA-256 over the captured output. No prior phase is rewritten.

The comparator independently checks the exact bytes of a supplied original hosted log against the prior AETHER-423 receipt's full-log SHA-256 and length. It extracts a sorted set of anchored `FAIL/ERROR: test_method (Class)` identities and literal, bounded `AssertionError: message` lines from both the hosted log and the local replay. Both case identifiers and **assertion detail sets** must match. It also compares narrowly allowlisted fields `python`, `os` and `architecture` for a source-hosted runtime report and the current local runtime.

The strongest **fixture-qualified** label, `ASSERTION_AND_ENVIRONMENT_MATCHED_HOLD`, means only that source-pinned local output and supplied hosted evidence have equal identified cases, assertion detail strings, and three specified runtime fields. It does **not** claim equal complete stack traces, hidden dependencies, causal cryptographic root, independent historical custody, trusted time or physical authority.

Distinct outputs include `ASSERTIONS_MATCH_ENVIRONMENT_DIFFERS_HOLD`, `ASSERTION_DETAILS_DIVERGED_HOLD`, `CASE_IDENTITIES_DIVERGED_HOLD`, `LOCAL_TESTS_PASSED_NO_FAILURE_HOLD`, `SOURCE_OR_EXECUTION_NOT_QUALIFIED_HOLD` and `AETHER426_QUARANTINE_HOLD`.

## Actually executed qualification

```sh
python3 -m unittest discover -s aether/426 -p 'test_*.py' -v
```

**21/21 tests executed and passed locally.** Tests include a genuine failed `unittest` subprocess, tampered source rejection, matching fixture case/assertion text, changed assertion details, changed case names, environment differences separately for Python/OS/architecture, rejected extra environment fields, an overlong assertion detail, false authority escalation and a forged hosted log digest. All actual executions are local fixture qualification, not a hosted GitHub Actions result.

Pinned exact source Git blobs:
- `aether/426/assertion_environment.py`: `7981d4c40b5040d80055155d7e86c4c5b1d322fc`.
- `aether/426/test_assertion_environment.py`: `7d690fafdf6d7b3f755b5d0d0b4d47662d3754e0`.

## Hosted workflow and limitation

`.github/workflows/aether426-assertion-environment.yml` executes the 21 tests and attempts the actual AETHER-421 → 422 → 423 source evidence chain with `actions:read`. The chain's existing receipt can identify a job and log, but **does not authenticate the original failed job's Python version, OS and architecture**. The workflow explicitly emits `HOSTED_ENVIRONMENT_NOT_ATTESTED_HOLD` when a log is available but original environment evidence is not. It does not silently substitute its own runner environment, and the hosted qualification step remains nonzero until authentic original runtime evidence can be acquired. Raw job logs and local stdout are not uploaded.

The available GitHub legacy commit-status and PR-associated run checks for AETHER-425 returned empty responses. Those checks are not exhaustive for push workflows; they cannot establish an actual hosted PASS or FAIL.

## Governance and next bound

AETHER-361–425 remain unchanged. Every outcome retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

**AETHER-427-RS — Source-Run Runtime Fingerprint & Trusted Environment Evidence.** Add source-job-side emission of a bounded, authenticated runtime fingerprint *for future jobs* and show its exact job/run/attempt relationship; do not backfill fabricated environment fields into historical jobs. Until a real GitHub run is observed, prioritize workflow registration and actual job acquisition over appending hypothetical crypto fixes.
