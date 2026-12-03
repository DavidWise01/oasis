# AETHER-506 — Cross-Run Signed Inventory, Historical Prefix Replay & Anti-Rollback HOLD

## Verified predecessor

AETHER-505 [27-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47155590800) and [GitHub Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47155591218) passed on exact final commit `f9f93a4add056268ce3584dba3ade69289977c91`. The separate AETHER-332 administrator-challenge workflow remained failed.

## Hosted regression reconciliation (preserved)

The first hosted qualification on commit `0ffa56cf` failed **one of 24** tests: `test_08_signed_claim_byte_hash_fork` accessed result key `forks` although the verifier explicitly returns `source_forks`. The other 23 tests passed. This was a test assertion bug, not a recovered independent witness. The test was corrected in commit `8aa323281f6de90162e0218757f542c74e1203d6`; the original [failed hosted run 47158486106](https://github.com/DavidWise01/oasis/actions/runs/47158486106) remains part of the historical evidence. The corrected hosted result must be checked separately; no result is upgraded by rewriting its history.

## Implementation

`inventory.py` implements an append-only, canonical JSONL historical inventory over the prior AETHER-505 signed readback journal. Two separately declared **synthetic** Ed25519 checkpoint attestors sign the source journal's exact SHA-256 head, record count, retained signed fork count, complete source byte SHA-256, frozen original archive commitments, artifact ID, distinct epoch and fresh nonce. The verifier validates both pins, signatures, source replay, immutable original archive ancestry, and the exact byte representation of the supplied source history.

Each recorded inventory snapshot contains both signatures, SHA-256 provenance of the old source prefix, a monotonically increasing inventory record index, the previous inventory event SHA-256, and an event digest. A later snapshot must increase the source population, contain the previously retained signed source tip at the exact historical index, and must not erase previously witnessed signed forks. Concurrent cooperating writers are serialized with advisory `flock`, and each complete event is appended then `fsync`ed. An incomplete record, signature substitution, replayed challenge, competing checkpoint attestation, source ancestry fork or stale external claimed tip is refused and preserved as classification HOLD. The `FORK` record remains visible on later historical replay and is not silently repaired into normal continuity.

The local inventory cap is 512 signed events, each at most 16,384 bytes. Input source readback history is bounded to 8 MiB. All evidence is local and cryptographic; independently retained archived bytes are not created by these operations.

## Distinguish evidence from authority

A matching pair of Ed25519 signatures from keys created by one Python test process proves only **synthetic historical parity**. The expected inventory tip remains caller-supplied and is not independently anchored. Source addresses/domains are claims, not demonstrated separate administration. Without an independently retained previous tip, a holder who replaces both the local archive and its local inventory can erase or rewrite historical evidence. No original AETHER-444 ZIP was retrieved, no external custodian was authenticated, no actual network readback was performed, and recovery/finality authority must remain HOLD.

The original history, including failures from prior phases, is not repaired or reclassified.

## Adversarial qualification

24 authored tests exercise empty ledger, first two-signed checkpoint, process-style reopen, new source readback and challenge succession, repeated source snapshot rejection, consumed signing epoch, reused nonce, signed byte hash and historical tip forks, fork retention across restart and subsequent matching readback, forged checkpoint signature, changed original ZIP commitment, duplicate custodian, corrupted/truncated source history, invalid enrollment pin, stale inventory tip, missing expected tip, interrupted local append, corruption, mutated digest, no repair after corruption, unavailable storage, and deterministic replay.

Hosted workflow `.github/workflows/aether506-inventory.yml` executes only offline fixture tests. PASS requires a completed successful GitHub Actions run on the final exact commit, not merely committed source or Pages publication.

```yaml
AETHER_505_HOSTED: PASS
AETHER_505_PAGES: PASS
AETHER_506_SOURCE: COMMITTED
AETHER_506_ADVERSARIAL_TESTS: AUTHORED_24
AETHER_506_HOSTED: UNVERIFIED_AT_AUTHORING

CROSS_RUN_SIGNED_INVENTORY: IMPLEMENTED
SOURCE_PREFIX_AND_ANCESTRY_REPLAY: IMPLEMENTED
SYNTHETIC_ANTI_ROLLBACK_CHALLENGE: IMPLEMENTED
EXTERNAL_INDEPENDENT_HISTORICAL_ANCHOR: UNVERIFIED
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-507

**Persistent Checkpoint Custody Inventory, Independent Witness Receipt Acquisition & Historical Fork Succession.** Challenge the exact historical signed inventory bytes against an independently retained external checkpoint. Keep explicit separation of claimed remote keeper and proven independently controlled custody. Refuse recovery on mirrored caller-owned copies, blank external evidence, or substituted trusted enrollments.

### Seed poem · 3 / 6 / 9

*The past retains the historical prefix and the fork beside every signed tip.*

*The present demands the exact archived bytes behind each claimed checkpoint.*

*The future inherits no independent finality from a copy whose keeper is the origin.*

**Hegemonic. Diodic. Temporal.**
