# AETHER-427-RS — Prospective Source-Job Runtime Fingerprint

**Local qualification:** 18/18 Python unit tests executed and passed on Python 3.13.5. Both Python files match their locally executed Git blob SHA-1 identities on GitHub. **Hosted GitHub Actions run: unobserved.** Authority remains **HOLD**.

## Advancement

The historical AETHER-405–426 evidence chain lacks an authenticated original job runtime fingerprint. Retrospectively replacing that absent evidence with the current host's Python/OS/CPU would be unjustified. AETHER-427 instead begins collecting **prospective**, job-origin runtime receipts *from future runs* of `.github/workflows/aether427-runtime.yml`.

`runtime_fingerprint.py` requires the actual GitHub Actions context variables `GITHUB_ACTIONS=true`, exact `GITHUB_REPOSITORY=DavidWise01/oasis`, 40-character lowercase `GITHUB_SHA`, positive `GITHUB_RUN_ID`, positive `GITHUB_RUN_ATTEMPT`, an allowlisted `GITHUB_JOB` key, an exact repository workflow ref, and event `push` or `workflow_dispatch`. Runtime measurements come from the **same executing Python process**, limited to `platform.python_version()`, `platform.system()`, and `platform.machine()`. Other environment variables and secrets are never serialized.

The receipt is canonical JSON plus SHA-256 over the exact canonical payload, and retains all historical and physical HOLD flags. It is written create-only with flushed/fsynced bytes and locally read back. Its verifier revalidates the digest, schema, HOLD flags and optionally an external exact run ID, attempt, job key, and commit. A GitHub job key is a **name**, not the numeric Actions job ID; future source-job metadata acquisition must reconcile the two through the GitHub Actions API. This is a **self-report by the GitHub-hosted job**, not third-party attestation, not a trusted timestamp, and not evidence of earlier source-job environments.

## Actual local execution

```sh
python3 -m unittest discover -s aether/427 -p 'test_*.py' -v
```

**18/18 PASS, zero failures or errors.** Tests cover a controlled valid GitHub-style context and rejected repository substitution, bad commit/run/attempt/job identifiers, wrong workflow ref, inadmissible event, extraneous/invalid runtime fields, modified signed payload, expected run mismatch, authority escalation and historical-backfill exclusion. Local fixture passes **do not mean** a live GitHub Actions job was observed.

Verified source Git blobs:
- `aether/427/runtime_fingerprint.py`: `c4a1fa79863e09bbb478fc8fea313a4ed3761dbd`
- `aether/427/test_runtime_fingerprint.py`: `4831f92219a5f4021949b63fa6d2d5347aa8c0f1`

The workflow collects the fingerprint **inside** the `runtime-fingerprint` job, executes 18 regressions, verifies the runtime receipt against current runner context, and retains the receipt as `aether427-prospective-runtime-hold` using `if: always()`. The workflow is source-authored and committed; **run registration, job execution and uploaded artifact are not yet independently observed**.

## Boundaries

All AETHER-361–426 files are frozen and unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`. The canonical SHA-256 is a local integrity check; an attacker who can modify both the payload and digest remains outside its threat model.

## AETHER-428-RS — Next natural bound

**Exact Source-Job/API Identity Reconciliation & Hosted Artifact Receipt Qualification.** Find an actual AETHER-427 workflow run, download the bounded runtime artifact, and correlate its self-reported run ID, attempt, commit, workflow ref and job key with the GitHub REST job metadata and immutable fetched artifact bytes. Preserve HOLD if the job or artifact cannot be observed or the trust is limited to GitHub's own custody.
