# AETHER-462-RS — Immutable Source Manifest & Empty Witness Registry

## Verified predecessor

AETHER-461 [hosted workflow 46912156919](https://github.com/DavidWise01/oasis/actions/runs/46912156919) concluded success. Hosted regression, original-archive retrieval, the four SHA-256 comparisons and HOLD receipt retention passed.

The exact archived `reproduction.json` from [artifact 15622941047](https://github.com/DavidWise01/oasis/actions/runs/46912156919/artifacts/15622941047) was inspected. Its classification is `FOUR_HISTORICAL_DIGESTS_REPRODUCED_GITHUB_HOLD`, retaining `historical_445_amended=false` and `independent_external_custodian_observed=false`. The original receipt ZIP digest is `ac27e374e507eadf28694f72c663b3c3eafdabadd3ca5add28e411560c12e70c`.

## Manifest contents

The deterministic source manifest binds these original artifacts to four historical hashes:

| Source | Original artifact | ZIP SHA-256 | Inner JSON SHA-256 |
| --- | --- | --- | --- |
| 444 | `15551485592` | `3652aae91be1f96b320385fbe21df931f870e975fdef44b51ae033709892a505` | `96d32ba2606ebc16fe0ce8732e2ab78a5177e48d466b52bc090a0746f7a73701` |
| 445 | `15549768830` | `f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8` | `58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3` |

The registry starts at `entries=[]`, `accepted_witness_count=0`, `next_sequence=1`. Its canonical SHA-256 is bound to the canonical SHA-256 of the immutable source manifest. An unanchored witness proposal is explicitly rejected rather than silently appended. Any mutation of the source manifest, witness registry or historical 445 provenance invalidates the canonical hashes.

This is an **append-only design boundary**, not a transactional external ledger. No independent witness has been admitted. All evidence and canonical hashes remain within the GitHub custody domain.

## Qualification

AETHER-462 includes 12 deterministic test cases for integrity, determinism, tamper rejection, governance, absence of witness and historical immutability. The hosted workflow rereads the original AETHER-461 receipt by pinned ZIP SHA-256, writes a compact manifest/registry receipt, verifies its readback and retains it as a GitHub artifact. Code publication itself does not establish hosted execution success.

## Next natural bound — AETHER-463

Build a bounded witness proposal quarantine that records proposed external evidence separately while preserving the empty accepted registry. Require pinned independently verified anchor provenance, cryptographic source binding, fresh non-replayed challenge, and separate custody for any future admission.

```yaml
SOURCE_DIGESTS: FOUR_HISTORICAL_PINNED
HISTORICAL_445_AMENDED: FALSE
WITNESS_REGISTRY_ACCEPTED: 0
INDEPENDENT_CUSTODY_DOMAINS: 1
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past preserves four original source digests.

The present binds their ancestry to an empty witness register.

The future may append another witness without rewriting the constant.
