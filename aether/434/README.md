# AETHER-434-RS — Original ZIP-Gated Prospective Witness Proposal

**Local test execution:** 13/13 PASS, Python 3.13.5.  
**Locally executed and committed source identity:** 2/2 Git blob matches.  
**Live AETHER-427 source run and ZIP:** NOT OBSERVED.  
**Authority:** HOLD.

## Actual advance

The frozen AETHER-433 contract checks a declared upstream link, but it does not fetch original hosted evidence or manufacture a declaration by itself. AETHER-434 adds the smallest useful missing admission boundary. It delegates real source acquisition to the **unchanged AETHER-431 `artifact_bytes.live('427', run_id)`** and demands its `SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD` result, correct phase, positive run/attempt/job/artifact identifiers, validated ZIP/member SHA-256, and all original HOLD invariants before admitting a new downstream proposal.

A qualified proposal explicitly declares `declared_by=AETHER-434-after-acquisition`, `declared_by_historical_428_job=false`, `independent_link_custody_verified=false`. It can populate the forward-looking AETHER-433 field contract but **cannot be labeled a statement originally produced by AETHER-428**. A new proposal also is not independent custody of the source artifact.

Absence of original ZIP bytes results in `ORIGINAL_427_ZIP_NOT_OBSERVED_HOLD`; a forged source receipt results in `SOURCE_LINK_QUARANTINE_HOLD`. Both remain HOLD.

## Executed local regression

```sh
python3 -m unittest discover -s aether/434 -p 'test_*.py' -v
```

**13 tests executed locally and passed.** They cover missing original evidence, false ZIP-byte claims, false authority, substituted artifact/run IDs and hashes, wrong source phase, deterministic source receipt hashing, and refusal to invent an historical downstream witness.

The precise Python file bytes executed locally were compared to GitHub blob readback after commit:
- `aether/434/prospective_admission.py`: `f8a1e8f4ff08d2a4118899988a80a29854a82887`
- `aether/434/test_prospective_admission.py`: `d2ccb05dc2d87198aff7630a264dd0461defa065`

The GitHub Actions workflow repeats these 13 tests, attempts to discover exactly one source AETHER-427 run by its pinned original commit (or takes an explicitly supplied run ID), fetches and verifies the actual original ZIP using AETHER-431, and retains a source/result JSON pair even if the original source is unavailable. No original live source run was confirmed when this report was written. **Source publication is not hosted execution evidence.**

## Constitutional limit and next bound

AETHER-361–433 remains immutable. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false` and `historical_finality_verified=false`.

**AETHER-435-RS:** Prioritize obtaining a real AETHER-434 Actions run and original AETHER-427 source ZIP. If still absent, inspect registration and the exact CI failure step rather than asserting a source witness was issued. A prospective declaration must not be retroactively attributed to a historical job.
