# AETHER-433-RS — Prospective Exact Upstream Link Contract

**9/9 regression tests executed locally, PASS. Exact committed Git blob identity matched both tested files (2/2). Hosted CI execution: unverified. Authority: HOLD.**

AETHER-432 found that the original AETHER-428 report does not bind itself to an independently observed 427 ZIP/member digest. AETHER-433 defines a **prospective contract**, not an edited or retroactively attributed historical report.

`prospective_link.py` requires an actual AETHER-431 source `SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD` receipt for phase 427 and a separately produced downstream declaration with schema `AETHER-433/prospective-upstream-link-v1`. That declaration must pin the exact source run ID, attempt, job ID, artifact ID, original ZIP SHA-256, original uncompressed member SHA-256, and `creation_mode=prospective_after_source_acquisition`.

The checker rejects fake or missing original source evidence, changed upstream hashes or attempts, noninteger IDs, retroactive backfill, and sovereign authority promotion. A matching prospective declaration produces only `PROSPECTIVE_LINK_FIELDS_CONSISTENT_HOLD`; it retains `independent_link_custody_verified=false` and historical finality HOLD. This release **defines and tests** the contract; it does not claim that a real 427 artifact was acquired or that an actual future downstream job wrote such a declaration.

**Local execution:**
```
python3 -m unittest discover -s aether/433 -p 'test_*.py' -v
```
9 tests passed in the local container. Exact source Git blobs:
- `aether/433/prospective_link.py`: `20a0f58d91e05cea9cc962083e8951f8ca97029b`
- `aether/433/test_prospective_link.py`: `b4062091e0992f7cc36a737f7f2fdeb8a835db23`

Frozen AETHER-361–432 phases remain unchanged. GitHub Actions run, independent custody and trusted time remain unverified. **AETHER-434-RS** should acquire a real hosted run before creating a prospective downstream witness, rather than just adding more simulated result layers.
