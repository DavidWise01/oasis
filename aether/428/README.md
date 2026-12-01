# AETHER-428-RS — Prospective Runtime Artifact and Exact GitHub Job Reconciliation

**Disposition:** 16/16 locally executed Python tests PASS; 2/2 source Git blobs locally matched. No actual AETHER-427 hosted run, job, or artifact was obtained from the available checks. Historical and physical authority: HOLD.

## Concrete qualification

AETHER-427 collected a prospective runtime self-report for future GitHub Actions runs. AETHER-428 binds that exact source-job report to GitHub REST metadata: original workflow `.github/workflows/aether427-runtime.yml`, source commit `32c095cbede3daa6da5f7592a6497f1fba48f764`, run ID, attempt, completed successful `runtime-fingerprint` job, and the single `aether427-prospective-runtime-hold` artifact belonging to the same run.

`runtime_reconcile.py` admits only a 1 MiB-bounded artifact ZIP containing exactly one permitted `runtime.json` member (64 KiB uncompressed ceiling). It rejects ZIP extra entries or symlink members, invalid JSON, altered canonical payload SHA-256, forged HOLD fields, wrong source commit, job, run, attempt, event or workflow, and malformed runtime values. It separately SHA-256 fingerprints the ZIP bytes and uncompressed runtime receipt. The valid outcome is `HOSTED_RUNTIME_JOB_ARTIFACT_CORRELATED_HOLD`, not independent provenance, trusted historical time, or physical authorization.

A missing source run, missing job list, or missing artifact bytes retains a distinct `SOURCE_RUN_NOT_OBSERVED_HOLD`, `JOBS_NOT_OBSERVED_HOLD`, or `ARTIFACT_BYTES_NOT_OBSERVED_HOLD` status. Contradictory supplied evidence is quarantined. The current local suite tests these paths using generated ZIP fixtures, **not actual historical hosted artifacts**.

## Actual local qualification

Run:

```sh
cd aether/428
python3 -m unittest discover -v
```

**16 tests actually executed and passed.** Tests include exact run/job/artifact correlation, missing evidence, substituted commit/run/attempt, expired or duplicated artifact, duplicate job, forged authority, invalid Python runtime, unsafe extra ZIP member and unchanged historical custody HOLD.

Locally tested files and GitHub blob identities:
- `aether/428/runtime_reconcile.py`: `2a370430948daca60b453179bd879a90cb661761`
- `aether/428/test_runtime_reconcile.py`: `cc7736340b15626a2421a6e6697964c58e4a3074`

The workflow `.github/workflows/aether428-runtime-reconcile.yml` runs the tests, attempts real GitHub Actions run discovery at the pinned source commit (or accepts a specific run ID), uses read-only `actions:read`, retrieves the original job and artifact metadata, fetches the exact ZIP under byte limits, and writes one bounded result. It uploads the result even on missing evidence. This workflow's **source publication is not proof it executed**.

## Verification caveats

GitHub is one evidence custody domain: metadata and self-report are not cryptographic independent attestation. The workflow currently matches the original job's name and run metadata, but will need stronger binding if multiple same-name rerun jobs or partial pagination ever appear. Historical AETHER-405–426 runtime fields remain unknown. The available connector only returned empty commit statuses and PR-associated run checks; the public Actions API could not be reached from the present local environment. Neither result proves the source workflow did not run.

All AETHER-361–427 files are unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## Next natural bound — AETHER-429-RS

**Original Actions Registration & Hosted Job-Observation Recovery.** Prioritize obtaining an actual AETHER-427 or 428 run ID and job conclusion and auditing GitHub workflow registration, permissions and the exact source commit. Avoid additional hypothetical failure/crypto diagnosis until a real hosted run is accessible.
