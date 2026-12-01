# AETHER-444-RS — Original AETHER-443 Registration and First Blocker

**Actually executed locally:** 16/16 Python tests PASS.
**Exact source parity:** 2/2 original Git blob SHA-1 matches.
**Original AETHER-443 hosted Actions run:** UNVERIFIED.
**Authority:** HOLD.

## Finding

The original AETHER-443 commit is `f88478d8f89f9315877a2bf92cbc8e9d4807d8c0`; workflow `.github/workflows/aether443-reacquire.yml`. The available GitHub connector can fetch commit statuses and PR-associated workflow runs, but the latter does not enumerate all push-triggered runs. Attempts to fetch the public GitHub Actions workflow page and Actions API run endpoint in this session also failed. These failures do not prove that the workflow is absent or that any GitHub-hosted job failed.

AETHER-444 does not add another unobserved historical replay layer. Instead it supplies a direct, read-only **registration/run/job/artifact first-blocker diagnostic**, explicitly distinguishing unknown HTTP 403 and 404 responses, network transport failure, a disabled workflow, missing or duplicate original runs, incomplete list pagination, source commit or workflow identity fork, incomplete job, failed first step, inaccessible artifact lists, and expired or missing original artifact metadata.

The strongest observed metadata result is `EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD`. A genuine nonpassing original job with a qualified first failed step yields `ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD`, and explicitly records that log bytes were not acquired. Any unavailable source remains HOLD, not an invented regression failure.

## Qualification

Run `python3 -m unittest discover -s aether/444 -p 'test_*.py' -v`. This exact local suite passed **16/16** with no failures. Tests cover real fixture registration and metadata agreement; HTTP 403/404; transport failure; disabled workflow; no original run; partial listing; ambiguous duplicate run; incomplete job; observed nonpassing step; absent failed-step metadata; unavailable or expired original artifact; original workflow/run/attempt forks; and historical HOLD.

Exact tested-source Git blobs:
- `aether/444/blocker.py`: `a63426c90728545375e1f70d9e40507cf5811cf2`
- `aether/444/test_blocker.py`: `0f7d919622b005ad5b1712d6afa6b800d0b85d45`

## Hosted action

The workflow `.github/workflows/aether444-blocker.yml` executes the same 16 committed regression tests, queries the exact AETHER-443 workflow registration and pinned run ID, then the original attempt-specific job and run-scoped artifact listing. It writes a concise HOLD status receipt and uploads it even when source acquisition fails. It does not claim original ZIP bytes, original log bytes, real-world independent custody, trusted timestamps or historical finality.

**Hosted execution of AETHER-444 is not yet verified.** A committed workflow YAML file alone is not a qualified Actions run.

No AETHER-361–443 files were modified. All original governance values remain HOLD: operational authority, physical action forbidden, independent custody, trusted timestamp and historical finality all unpromoted.

## Next — AETHER-445-RS

**Actual AETHER-444 Workflow Run Receipt & Metadata/Artifact Acquisition.** Prioritize a real run ID and first actual CI blocker, if one exists. When registration and the run are observable, reacquire the original AETHER-443 artifact ZIP and first failed-step job log with exact run/attempt identity. Do not infer execution from local fixtures.
