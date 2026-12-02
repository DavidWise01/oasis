# AETHER-469 — Original Artifact Availability, Expiration & External Checkpoint Boundary

## Predecessor evidence

AETHER-468 hosted qualification [run 46962006755](https://github.com/DavidWise01/oasis/actions/runs/46962006755) completed with conclusion **success** on exact commit `0d4d448cdc013bdd59274254a5eaed052b7f5318`. It re-observed the AETHER-465, 466, and 467 original archive ZIPs and verified cross-run parity within one GitHub provider custody domain.

## New qualification surface

`availability.py` classifies an observation of a pinned original artifact, without fetching, writing, generating, reissuing, repairing, or otherwise changing historical bytes. The caller must explicitly provide immutable original artifact ID and SHA-256, observed provider status, original ID and ZIP bytes if available, and optional external checkpoint claims.

| Observation | Result |
| --- | --- |
| Exact original ZIP with correct identity/hash | `ORIGINAL_AVAILABLE_HOLD` |
| Provider explicitly reports expiration | `SOURCE_EXPIRED_HOLD` |
| Original deleted/missing | `SOURCE_DISAPPEARED_HOLD` |
| Provider transiently unavailable or original bytes absent | `SOURCE_UNAVAILABLE_HOLD` |
| Retrieved original ZIP digest differs | `SOURCE_ZIP_MUTATED_OR_FORKED_HOLD` |
| Replacement/reissued object or artifact ID substitution | `HISTORICAL_SUBSTITUTION_REJECTED_HOLD` |
| Unsupported, unverified, mismatched external checkpoint | `EXTERNAL_CHECKPOINT_UNVERIFIED_HOLD` |

A matching checkpoint supplied by the caller may be classified `EXTERNAL_CHECKPOINT_MATCH_HOLD` only when its declared independent-verification flag is true; this is **not** proof of independent custody. The classifier cannot verify the flag's provenance, retention independence, timestamps, signatures, or external custodian authentication. In all cases `authority=HOLD`, `accepted_witnesses=0`, `recovery_authorized=false`, and `original_reissued=false`.

## Authored regression

Fifteen deterministic adversarial test cases cover original availability, explicit expiration, missing/deleted sources, provider unavailability, unavailable bytes, ZIP mutation, substituted ID, replacement attempts, invalid statuses and commitments, unverified or mismatched checkpoints, a claimed matching checkpoint without authority elevation, and expiration despite checkpoint presence. Workflow `.github/workflows/aether469-availability.yml` exercises the native Python suite. **Hosted status must be checked separately.**

## Important boundary

The exercise uses synthetic fixture bytes for the fifteen tests. It does not establish that the *real* archived GitHub artifact has actually expired. A failed download must not be labeled expired without provider metadata that explicitly establishes expiration. A fresh archive of equivalent JSON is still not the original archive. A successful source parity check is not independent historical finality.

```yaml
AETHER_468_HOSTED: PASS
AETHER_469_TESTS: AUTHORED_15
AETHER_469_SOURCE_EXPIRATION: CLASSIFIER_AUTHORED
REAL_ORIGINAL_EXPIRATION: NOT_ASSERTED
EXTERNAL_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-470

Signed external checkpoint acquisition and independent custodian authentication. Require a demonstrably different custody domain, independently retained byte fingerprint and timestamp evidence, signature-chain verification, and exact pinned-original parity. If unavailable, retain HOLD and the single-provider classification.

### Seed poem · 3 / 6 / 9

*The past retains its original bytes.*

*The present distinguishes disappearance from corruption.*

*The future cannot claim historical continuity from substituted evidence.*

**Hegemonic. Diodic. Temporal.**
