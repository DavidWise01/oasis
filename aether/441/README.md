# AETHER-441-RS — Hosted Marker Log / Original Run / Artifact Reconciliation

**Actual local test execution:** 18/18 tests PASS in GitHub-style directory layout.
**Exact tested-source parity:** 2/2 Git blob SHA-1 matches.
**Actual original AETHER-440 Actions run and ZIP/log:** NOT OBSERVED.
**Operational authority:** HOLD.

## Advance

Frozen AETHER-440 emits prospective, run-bound BEGIN/END markers around a source-pinned AETHER-434 test replay. AETHER-441 now requires the **same actual AETHER-440 run** to supply all of the following original evidence, rather than accepting a fabricated marker in isolation:

1. A completed Actions run pinned to `28e82cf944367ae3fe99209612f9eb107377b521` and `.github/workflows/aether440-instrumented.yml`;
2. its exact **attempt-specific** completed `instrumented-replay` job;
3. an unexpired, run-owned `aether440-prospective-marked-step-hold` artifact;
4. the original artifact ZIP bytes, containing exactly one `step.json` or `aether440-output/step.json` with a size bound;
5. the actual original named job's full log bytes, bounded to 8 MiB.

It checks original run ID, attempt, source commit, job identity and artifact ownership; unpacks the bounded ZIP with a 64 KiB JSON limit; validates the receipt context; and delegates marker, isolated output SHA-256/byte count, and exit-code parity to the unchanged frozen AETHER-440 verifier. The outer `hosted_marker.py` hashes the original received job log, the original archive, the receipt member, and isolated replay bytes.

The maximum result classification is `HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD`. It means original records and bytes agree **within GitHub's evidence domain**. It does *not* independently attest that the artifact was created in that exact attempt, or promote historical AETHER-434 step isolation, trusted time, physical action, or custody. Every result retains all sovereign HOLD fields and explicitly records `historical_434_step_isolation_verified=false`, `independent_log_custody_verified=false`, `artifact_attempt_independently_verified=false`.

Absence of source run/job/artifact/log yields distinct HOLD classifications; substituted commits, attempts, artifact owners, ZIP members or marker bytes are quarantined. The live acquisition path uses read-only GitHub REST APIs; GitHub redirects are HTTPS-only and credential headers are stripped. The API job and artifact lists must be exhaustive within one page (at most 100), otherwise acquisition is quarantined rather than silently incomplete.

## Executed local tests

```sh
python3 -m unittest discover -s aether/441 -p 'test_*.py' -v
```

The initial local run used a flat `/mnt/data/aether441` layout and therefore failed to import the adjacent frozen 440 source. The local fixture was moved to mirror the real repo (`aether/440` alongside `aether/441`) **without modifying production code**, and the full suite then executed successfully: **18/18 PASS**. Tests exercise a full local ZIP and marked log fixture, recorded SHA-256, missing run/job/artifact/log, wrong pinned commit and run attempt, wrong artifact ownership, ZIP member injection, log tampering, expired artifacts, forged authority, cancelled jobs, timestamp-prefixed log lines, artifact bounds and permanent historical/independent HOLD.

GitHub content readback matched the **exact locally executed bytes**:
- `aether/441/hosted_marker.py`: `dbaa5922807fabe4f61da97313fada089a7de5c3`
- `aether/441/test_hosted_marker.py`: `f880aeb33f1f9ddebfd1f42a923524cbfefa23fd`

## Hosted workflow

`.github/workflows/aether441-hosted-marker.yml` runs the exact committed suite in a GitHub-style directory structure. It then discovers the original AETHER-440 run pinned to its exact commit, or accepts a supplied original run ID. It downloads the original run-bound artifact ZIP and job log with read-only Actions permission, emits a bounded SHA-only receipt, and uploads that result even if the original source cannot be found.

**No actual hosted AETHER-440 run was confirmed during preparation.** The PR-associated run lookup is incomplete for push-triggered workflows; the direct public Actions page and API were inaccessible. Source publication, local test success, and an empty PR-run list are not evidence of hosted execution.

## Next — AETHER-442-RS

Obtain a genuine AETHER-441 hosted run and source evidence. If the AETHER-440 marker log is actually observed, independently compare the result with the exact original run/job/receipt identity and any relevant output failures, retaining HOLD. If no original run ID can be acquired, diagnose workflow registration and API visibility before proposing new historical authority.
