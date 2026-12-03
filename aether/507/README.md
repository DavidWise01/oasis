# AETHER-507 — Signed Witness Inventory-Byte Challenge & Historical Fork Succession

## Verified predecessor

AETHER-506's original hosted qualification [47158486106](https://github.com/DavidWise01/oasis/actions/runs/47158486106) failed one of 24 tests because a test referenced `forks` instead of its returned `source_forks` key. This historical failure remains visible. Following test-only correction `8aa32328` and the report reconciliation, final commit `43900066c39aaa8d12e8689fbe61ac9025548ace` passed [24-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47158710156) and [GitHub Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47158710305). The separate AETHER-332 administrator challenge failed.

## Implementation

`aether/507/challenge.py` records **two signed custody-inventory byte claims** in a local append-only log. A separately named Ed25519 witness must sign its identity, domain, pinned key ID, fresh epoch and nonce, original AETHER-444 artifact ID, supplied original ZIP hash, frozen historical head, the exact SHA-256 and byte length of its AETHER-506 inventory copy, inventory tip, inventory record count and retained source fork count. Witness identities have distinct pinned public keys/domains/key IDs; cloned enrollment is refused.

Before admitting any claim, each input inventory copy is scanned using the actual AETHER-506 `scan_inventory` verifier. Claims are compared to independently reconstructed local input byte hashes, byte lengths, historic tip, record count and source fork count. Both signed claims must match their own bytes. If the resulting two valid inventories differ, the result becomes a durable **`FORK`** record, never an implicitly accepted continuity claim. If they agree, the result is only `SYNTHETIC_WITNESS_PARITY_CUSTODY_UNPROVEN_HOLD`.

The bounded JSONL record stores the complete signed claims, SHA-256 parent, canonical event index and event SHA-256. Replay verifies every signature and rejects missing custodians, duplicate nonce/epoch, malformed canonical bytes, altered parent/index/digest, an invalidly classified fork and historical inventory rollback. A `FORK` persists across process restart and remains visible after later matching claims. Cooperative writers are serialized using advisory `flock`; each complete record is appended and `fsync`ed. The cap is 512 records; each line at most 16 KiB and each supplied inventory at most 8 MiB.

## Critical provenance boundary

**All acquisition bytes and witness keys are injected by the local caller in these tests.** Two signatures do not establish two independently operated custodians. There is no live external endpoint, authenticated TLS transport, independently retained anchor, real externally fetched AETHER-444 original ZIP, or independent proof of source possession in this phase. An owner can replace all local history and expected checkpoints; an independently held historical anchor remains essential for robust rollback detection.

AETHER-507 never grants positive historical recovery or archive authority. Matching source signatures mean only verified synthetic parity. The five earlier evidence gaps remain unresolved. No historic branch is silently repaired or removed.

## 27 adversarial qualification cases

Empty log; matching signed witness pair; restart with held local tip; duplicate epoch; reused nonce with fresh epoch; successor epoch; repeated signer identity; invalid enrollment and cloned signing key; forged witness signature; original archive substitution; byte hash, byte length, tip and count substitution; missing or corrupted inventory copies; untrusted appended bytes; stale expected journal head; truncated/malformed local history; altered historical event digest; no repair after corruption; unavailable storage; deterministic replay; two valid but competing inventory copies; and fork retention after restart and later matching evidence.

Hosted workflow `.github/workflows/aether507-challenge.yml`. A completed successful workflow on the exact final commit is required for hosted PASS. The separate Pages workflow status must be checked independently.

```yaml
AETHER_506_HOSTED: PASS
AETHER_506_PAGES: PASS
AETHER_507_SOURCE: COMMITTED
AETHER_507_ADVERSARIAL_CASES: AUTHORED_27
AETHER_507_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_INVENTORY_BYTE_CHALLENGE: IMPLEMENTED_OFFLINE
PERSISTENT_FORK_SUCCESSION: IMPLEMENTED
REPLAYED_NONCE_AND_EPOCH: REJECTED
REAL_EXTERNAL_ACQUISITIONS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-508

**Pinned External Witness Discovery, Real TLS Readback Separation & Independent Historical Anchor Challenge.** Separate actual operating-system verified network observations from synthetic source callbacks, preserve independently signed inventory receipt custody, and quarantine network failures without silently accepting a mirrored source as a witness. Do not elevate authority until independent external retention is actually observed.

### Seed poem · 3 / 6 / 9

*The past preserves every signed copy and the fork that separates its keepers.*

*The present tests the bytes behind each claim, not the title of its custodian.*

*The future grants no finality to a witness manufactured inside the origin.*

**Hegemonic. Diodic. Temporal.**
