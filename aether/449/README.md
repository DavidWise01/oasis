# AETHER-449-RS — Original Artifact Byte Reacquisition

## Prior hosted evidence

AETHER-448 hosted GitHub Actions run [46776539960](https://github.com/DavidWise01/oasis/actions/runs/46776539960) completed successfully with **8/8 regression tests** and reported `ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD`. Retained discovery artifact: `15555406451` (artifact ZIP digest `fb64eb42684a396f2ad687a0ce3eba2297b2cf0e77a0ca4521912ab6a72a9c3f`).

## New evidence gate

`acquire.py` uses the exact pinned AETHER-445 run, job and artifact discovered through AETHER-448. It fetches the run-owned original AETHER-445 ZIP, validates the bounded `diagnostic.json` member, checks identities and source pin, then requests a fresh AETHER-444 original artifact through the frozen AETHER-445 verifier. The frozen AETHER-446 verifier compares the original ZIP and member hashes and original identity.

No raw original archive is uploaded: the Actions artifact contains only a compact bounded JSON receipt. A ZIP identity or hash mismatch, inaccessible API, missing artifact, source fork or incomplete pagination fails closed.

A successful result is **only** `GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD`, still one GitHub custody domain. It cannot upgrade physical authorization or establish independent historical custody.

## Qualification status

Code and workflow committed. Hosted test and acquisition results must be taken from actual GitHub Actions runs, not inferred from a commit.

```yaml
AUTHORITY: HOLD
ORIGINAL_445_BYTES: PENDING_HOSTED_449
ORIGINAL_444_REREAD: PENDING_HOSTED_449
INDEPENDENT_CUSTODY: UNVERIFIED
{r8![b8!(g8!)]}^4
```

## Next — AETHER-450

Inspect the precise AETHER-449 hosted receipt. If original bytes match, pursue externally retained independent custody through a separate trust domain; otherwise preserve the exact acquisition blocker.
