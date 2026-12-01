# AETHER-437-RS — Direct Original AETHER-434 Job Recheck

**Local tests:** 14/14 executed PASS after correcting a real forged-HOLD handling defect.
**Exact source identity:** both Python Git blobs match the locally tested bytes.
**Original hosted AETHER-434/435 run evidence:** not observed.
**Authority:** HOLD.

## Material advance

AETHER-436 can verify original AETHER-435 diagnostic ZIP bytes, but that ZIP contains a **claim** about the earlier AETHER-434 Actions job. AETHER-437 adds an independent *API re-query within GitHub's evidence domain* to compare that claimed original job/run/attempt and first failing step to records fetched directly from the original AETHER-434 run.

The read-only `original_recheck.py` comparator demands the diagnosis's original run ID, attempt, job ID, and immutable six-field HOLD state. It requires the original run's exact pinned commit `ce2d06a4af321e54cfacdb44cb5a1b2037d0108f`, workflow `.github/workflows/aether434-admission.yml`, completed job `prospective-source-admission`, and correct original attempt. For a claimed original failure it checks the original job's first nonpassing step number, name and conclusion. For a claimed original success, the original job's conclusion must actually be success.

A positive comparison produces only `ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD` with a SHA-256 of the fetched run and job metadata. `original_log_bytes_observed=false` remains explicit. This direct API reread is **not an independent historical witness**, because both the prior diagnostic and the new query derive from GitHub's own custody domain.

A nonpositive original diagnosis yields `ORIGINAL_CLAIM_NOT_POSITIVE_HOLD`; absence of the actual original API records yields `DIRECT_ORIGINAL_API_NOT_OBSERVED_HOLD`. Substituted run IDs, attempts, job IDs, source commits, workflow paths and failed-step identities are quarantined. Forged diagnosis authority is separately rejected.

## Actual local execution

```bash
python3 -m unittest discover -s aether/437 -p 'test_*.py' -v
```

The first local attempt exposed a **genuine failure**: a forged diagnosis HOLD field raised an uncaught exception. The new AETHER-437 source and test were corrected before publication, then 14/14 tests executed successfully with zero failures and errors. Earlier AETHER sources remain unchanged.

Exact verified Git blob hashes for the locally executed files:
- `aether/437/original_recheck.py`: `109ce383c8beaa5a5df1e5f8c5be436f3d934bc7`
- `aether/437/test_original_recheck.py`: `09e4f6cfcb75d2ad17197781029d367b9a5bf54f`

## Hosted workflow

`.github/workflows/aether437-direct-recheck.yml` executes the same 14 tests. It discovers the exact AETHER-435 run at its original pinned commit (or accepts a specific run ID), reads attempt-specific AETHER-435 jobs, verifies the bounded original diagnostic ZIP using **unchanged AETHER-436 code**, then fetches original AETHER-434 run and attempt-specific jobs by the IDs contained in the original diagnostic. The comparator records a bounded JSON-only HOLD receipt and excludes original ZIP/log bytes from the uploaded artifact.

**Hosted run execution remains unverified**. The available connected status and PR-associated workflow list returned no entries; PR-only workflow lookups cannot establish push-run absence.

## Governance and next phase

Frozen AETHER-361–436 files are untouched. Operational authority, physical action, independent custody, trusted time and historical finality remain HOLD or false.

**AETHER-438-RS:** If original AETHER-434 job metadata is actually corroborated and shows a first failure, retrieve and hash the exact original step/job log, then distinguish test failure from transport/permission failure. If no hosted run is available, prioritize obtaining its actual Actions run ID rather than inventing recovery evidence.
