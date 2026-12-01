# AETHER-431-RS — Source Run-Bound Original ZIP Byte Qualification

**Local working-copy regression suite:** 16/16 PASS, Python 3.13.5.  
**GitHub committed source:** present; four-file readback to follow.  
**Executed-byte parity:** NOT YET VERIFIED (local tested code differs in serialization from the separately uploaded GitHub source).  
**Actual AETHER-427/428 hosted ZIP evidence:** NOT OBSERVED.  
**Authority:** HOLD.

## Actual advance

AETHER-430 reconciled workflow registration and job/artifact metadata but deliberately did not claim to possess ZIP bytes. AETHER-431 implements the next missing boundary: verification of the **actual ZIP bytes** for the prospective AETHER-427 runtime job and the AETHER-428 reconciliation job.

The new `artifact_bytes.py` requires exact original source commit, run ID and attempt, workflow path, completed successful job and run ownership of the named artifact. Each ZIP is capped at 1 MiB, must have exactly one allowed file, with its uncompressed content capped at 64 KiB. The verifier hashes the entire ZIP and separately hashes the exact uncompressed JSON. Source 427 requires canonical JSON SHA-256 parity, immutably HOLD governance, and the job-origin run, attempt, commit and workflow ref. Source 428's artifact report preserves its actual inner classification, including `SOURCE_RUN_NOT_OBSERVED_HOLD` when the upstream run remains inaccessible. Successfully observing the 428 artifact's bytes does **not** prove the 427 original source was available or passed.

The admitted result is `SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD`, and still states `independent_artifact_custody_verified=false`. Missing run, job, artifact or bytes has a separate HOLD classification. Invalid ZIP members, contradictory identifiers, forged HOLD or source report claims go to `ARTIFACT_BYTES_QUARANTINE_HOLD`.

## Local test execution

A locally created version of the verifier and tests executed in Python 3.13.5:

```sh
cd aether431
python -m unittest discover -v
```

**16 tests passed**. These cover valid bounded 427 and 428 ZIP fixtures, wrong run/attempt/commit, incorrect artifact ownership, expiry, extra ZIP entries, overlarge ZIP, substituted source payload, forged authority, unavailable upstream evidence, and nonpromotion of a source 428 HOLD classification.

**Important qualification boundary:** the Python source committed through the GitHub connector was separately serialized, rather than uploaded directly from the local files. The GitHub source blob IDs are verifiable, but exact match to *locally executed bytes* has not been established. The committed GitHub workflow runs `python3 -m unittest discover -s aether/431 -p 'test_*.py' -v` to close that boundary if an actual run is observed.

The workflow `.github/workflows/aether431-artifact-bytes.yml` attempts exact source-run discovery for AETHER-427/428 or accepts explicit run IDs. It uses read-only `actions:read`, checks the original job and artifact records, downloads the original ZIP bytes, verifies their contents, and uploads only bounded result JSON. **No live source run or artifact has been acquired in this turn**.

## Governance

AETHER-361–430 files remain untouched. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

## Next natural bound — AETHER-432-RS

First read actual hosted AETHER-431 test and artifact outcomes. Where two original ZIP observations exist, cross-check AETHER-428's inner report against separately acquired 427 ZIP and run/job records. Where GitHub remains inaccessible, prioritize concrete Actions registration and run retrieval, rather than another unexecuted source-only wrapper.
