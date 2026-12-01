# AETHER-403-RS — Fresh Diagnostic Execution of Frozen TUF/Rekor Checks

**Disposition: HOLD.** Neither the AETHER-398 nor AETHER-402 run ID or hosted job evidence has been confirmed through the available GitHub connector's PR-only workflow-run lookup. Public GitHub Actions run endpoints were inaccessible from the current external retrieval environment. Absence of a verified run is unknown, not evidence of CI failure.

## Concrete defect repaired outside the immutable freeze

AETHER-398 uploads its unified report under `if: success()`. A failed cryptographic qualification step can therefore prevent the report from being created and leave no uploaded diagnostic. AETHER-403 adds a *new* workflow with `if: always()` artifact upload and a new six-check runner so that failures produce their own bounded, inspectable report, without modifying AETHER-398.

`diagnose_frozen_checks.py` executes the following prior programs, in order, under an explicit timeout:
1. AETHER-397 published Sigstore TUF root-chain verifier.
2. AETHER-396 real Rekor checkpoint verifier.
3. AETHER-397 adversarial suite.
4. AETHER-396 adversarial suite.
5. AETHER-398 orchestration suite.
6. AETHER-398 unified real-evidence verifier.

Each check gets a process exit code, timeout flag, bounded and redacted stdout/stderr excerpt, and SHA-256 of the captured truncated output. All six are attempted even if an earlier step fails. The report records the first nonpassing check and a source-run claim from `GITHUB_RUN_ID` and `GITHUB_SHA`. The report is created exclusively (`xb`) and read back before exit. This is an **AETHER-403 execution report**, never mislabeled as an AETHER-398 historical run or an independent witness.

The uploader is configured to operate on both success and failure. If dependency installation or the diagnostic runner itself fails before writing, there may be no report; the workflow's `if-no-files-found: warn` is a visibility limitation, not a PASS.

## Qualification

```sh
python3 -m unittest discover -s aether/403 -p 'test_*.py' -v
python3 aether/403/diagnose_frozen_checks.py --output aether403-results/diagnostic.json
```

22 tests are authored for all-pass HOLD, each of six possible first failures, runner exception/timeouts, malformed results, command allowlist, secret-line redaction, identity claims, deterministic source result, exclusive report creation, symlink/authority rejection and never-promoted governance.

The local full captured-data suite has not been executed in this session, and GitHub's hosted execution has not been observed. Source readback and authored tests must not be described as CI PASS.

## Trust limitation

A valid cryptographic signature or a successful GitHub Actions job does not independently establish the Sigstore bootstrap root's historical provenance or a trusted checkpoint timestamp. The frozen v10 bootstrap was obtained as a current-public GitHub observation. Every output maintains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`. All AETHER-361–402 phases remain unchanged.

## AETHER-404-RS — Next natural bound

Inspect the actual AETHER-403 runner's uploaded diagnostic and, if a frozen check failed, reconcile its exact failing command, stderr digest and source. Append a specific corrective implementation and rerun the qualification. If no diagnostic is visible, inspect GitHub workflow registration and permissions rather than asserting a nonexistent result. Continue separate efforts to acquire externally witnessed, historically authenticated root and timestamp evidence.
