# AETHER-447-RS — Hosted AETHER-446 Failure Reconciliation

Date of observed GitHub workflow execution: 2026-12-01 UTC.

## Evidence pinned to the observed run

- Repository: `DavidWise01/oasis`
- Source commit: `9b876172dfc0bca40b3cfdf6b256e39c438153be`
- Workflow: `.github/workflows/aether446-reconcile.yml`
- Workflow run: `46774348786`
- Job: `143095801776` (`original-reacquisition`)
- GitHub Actions test step: **16 / 16 PASS**
- GitHub Actions reacquisition step: **FAIL**, exit code 1
- Printed classification: `LIVE_ORIGINAL_REACQUISITION_UNAVAILABLE_HOLD`
- `ORIGINAL_RUN_445`: empty in this run (automatic discovery attempted)
- GitHub Actions upload: **SUCCESS**
- Receipt artifact name: `aether446-original-444-reacquisition-hold`
- Receipt artifact ID: `15552549934`
- GitHub log's artifact ZIP SHA-256: `a011f19f22ab414a3ab115ce325b3e71a314c6f1fdd4c4184bf31770f8396ce2`
- Uploaded artifact size as logged: 353 bytes.

Source: https://github.com/DavidWise01/oasis/actions/runs/46774348786

## Verified interpretation

GitHub-hosted execution is now **OBSERVED**, not unverified. The same hosted run executed the tests successfully and then failed to obtain/reconcile the required archived and original bytes. The uploaded artifact is a compact **HOLD receipt**, not the original AETHER-444 ZIP and not an external custody record.

The step catches exceptions and emits the broad classification above; the workflow log does not show the specific failing API request. Therefore it does **not** establish whether the original AETHER-445 run was absent, whether an artifact expired, or whether API permissions, pagination, naming, or validation caused the failure.

## Required next diagnostic evidence

1. Retrieve the existing `reconciliation.json` from artifact `15552549934`; preserve its exact bytes and hash.
2. Query the pinned AETHER-445 original source commit `e7f0fc8d282d493882e82d5f33af2f86cb04dd8c` for its matching workflow runs and attempts. Record HTTP status, run ID, attempt, job identity and pagination rather than collapsing them to a single generic failure.
3. Enumerate the matching run-owned artifacts and verify their names, IDs, expiration state, and ZIP SHA-256 before extraction.
4. If genuine AETHER-445 bytes are available, retrieve the original AETHER-444 artifact using the frozen verifier; compare the original ZIP and bounded diagnostic JSON hashes against the archived report.
5. Retain sanitized API failure classes in a new append-only receipt. Never expose tokens, raw private artifacts, or inferred independent custody.

## Decision rule

```yaml
HOSTED_446_EXECUTION: OBSERVED
HOSTED_446_REGRESSION: PASS_16_OF_16
HOSTED_446_REACQUISITION: FAILED
ORIGINAL_444_ZIP: NOT_CONFIRMED_REACQUIRED
CUSTODY_DOMAINS_CONFIRMED: 1
INDEPENDENT_ORIGINAL_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
```

Even if the same-provider reread later matches, it proves consistency within GitHub, not independence or historical finality. **HOLD remains mandatory** until a separately retained independent custody record is actually verified.

## Seed poem — 3 / 6 / 9

The past retains its original identity.

The present records failure without erasing the tests that passed.

The future accepts no inherited authority without witnessed original bytes and independent custody.

`{r8![b8!(g8!)]}^4`
