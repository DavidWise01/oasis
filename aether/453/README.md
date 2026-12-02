# AETHER-453-RS — Original AETHER-444 Separate Provenance Branch

## Grounded historical source evidence

AETHER-452 GitHub-hosted qualification passed: [run 46792791719](https://github.com/DavidWise01/oasis/actions/runs/46792791719).

Direct discovery through GitHub Actions at exact source commit `ef2d92477f4d311b58d0c754538ac65e685d0ae4` found exactly the original workflow `.github/workflows/aether444-blocker.yml` run `46768015592`, attempt 1, completed success. Its `first-blocker` job ID was `143073804122` and its original artifact ID was `15551485592`, name `aether444-original-hosted-blocker-hold`.

The artifact ZIP was downloaded and opened. It contained exactly one `blocker.json` member:
- Original ZIP SHA-256: `3652aae91be1f96b320385fbe21df931f870e975fdef44b51ae033709892a505`
- JSON member SHA-256: `96d32ba2606ebc16fe0ce8732e2ab78a5177e48d466b52bc090a0746f7a73701`
- JSON classification: `ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD`.
- The JSON reports previous AETHER-443 run `46762052762`, job `143052947954`, and failing fourth step `Acquire 442, 441 and original 440 evidence from GitHub`.

This newly recovered original source is an **independent-in-time read within GitHub**, not an independent *custody domain*. It does not retroactively add a 444 source ID to the immutable AETHER-445 diagnostic, which historically recorded `LIVE_444_ACQUISITION_UNAVAILABLE_HOLD`.

## New AETHER-453 verifier

`qualify.py` pins the 444 source ZIP/member digests, validates bounded ZIP contents and governance, and emits `ORIGINAL_444_ARCHIVE_BYTES_VERIFIED_GITHUB_HOLD` only on exact match. Six deterministic tests are authored. A hosted GitHub Actions job acquires the same original artifact by immutable ID and archives a compact JSON receipt, not the original ZIP.

All authority stays HOLD regardless of source match.

## Next — AETHER-454

Reconcile the separate 453 original-444 observation against the unchanged 445 historical failure as parallel append-only evidence branches. If a later independently retained witness is available, require its separately anchored commitment; never infer another custody domain from two GitHub reads.

```yaml
AETHER_453_SOURCE_RUN: 46768015592
ORIGINAL_444_ARTIFACT_ID: 15551485592
ORIGINAL_ZIP_HASH: PINNED
ORIGINAL_JSON_HASH: PINNED
AETHER_445_HISTORICAL_SOURCE_ID: ABSENT_UNCHANGED
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past preserves the evidence it could witness.

The present discovers a separate branch without changing history.

The future joins exact ancestry only where original bytes agree.
