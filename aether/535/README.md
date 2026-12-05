# AETHER-535 — Reciprocal Custodian Readback, Source Prefix High-Water & One-Use Finality HOLD

## Verified predecessor

AETHER-534 [36-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47452698793) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47452698931) passed on exact final commit `1e48e54d030f02e9ca0ca3ec5cd08934084323d6`. The original test-fixture failure remains preserved in AETHER-534's report. The separate AETHER-332 administrator challenge remained failed.

## Implementation

`aether/535/reciprocal535.py` adds Ed25519-signed dual-source high-water challenge receipts over original AETHER-534 custody history. Each of two pre-enrolled custodian keys signs its own source domain claim, one-use nonce, increasing epoch, previous 535 head, entire signed AETHER-534 source SHA-256/count/tip/dispute count, exact prefix count and original event digest at that count, its **own** retained receipt SHA-256/length, and its **peer** receipt SHA-256/length. Frozen original AETHER-444 ZIP pin and custodian enrollment commitment are preserved.

The verifier replays the *complete signed AETHER-534 ancestry* for each source. It compares the full bytes of both claimed receipts, and additionally enforces reciprocal cross-binding: custodian A's signed peer hash must equal custodian B's signed own receipt hash and vice versa. A mismatch is refused, not labeled independent evidence. Matching predecessor histories are recorded as `MIRROR` but return `LOCAL_RECIPROCAL_MIRROR_CUSTODY_UNPROVEN_HOLD`. Valid but divergent signed predecessor histories become permanent `DISPUTE` records, preserved through restarts and later agreement.

A matching high-water checkpoint must never move backward. Any later source must preserve the original event digest exactly at its previously recognized prefix count. Canonical JSONL stores index, prior hash, both complete signed claims and an event digest; replay checks signatures, parent continuity, nonce and epoch consumption, reciprocal binding and dispute classification. Bounded source is 8 MiB, each receipt up to 32 KiB, and the journal stops at 512 records of 16 KiB or less. Cooperating Linux processes use `fcntl.flock` and `fsync`; an adversarial two-process race validates single-use local challenge consumption against a shared expected head.

## Trust boundary

This implementation **does not contact a remote server, fetch the original AETHER-444 ZIP, or independently verify any custodian's administration, retention or historical checkpoint**. A local test process creates all signing keys, source copies and claimed retained receipt bytes. Reciprocal SHA-256 and separate URL labels prove internal consistency of the supplied data, not an off-host origin. The system does not implement atomic distributed consensus, external anti-rollback witnessing, or protection against coordinated rollback of all local copies. Every outcome retains `authority: HOLD`, five unresolved provenance gaps, zero accepted independent witnesses, and no recovery or historical repair.

## 37 adversarial regressions

The suite checks empty and matching local reciprocal claims, distinct local receipt payloads, durable restart, monotone high-water, increasing/replayed/lower epochs and consumed nonces, aliases, forged signatures, original/enrollment pins, signed parent and caller-held tips, source/hash/count/prefix and own/peer receipt digest substitution, **non-reciprocal peer bytes**, conflicting signed predecessor source histories and dispute retention after restart and later matching sources, prefix growth and rollback, invalid 534 ancestry, missing input, torn/corrupt/digest-mutated local journal, no historical repair, storage failure, deterministic replay, and competing processes consuming the same signed challenge.

Workflow `.github/workflows/aether535-reciprocal.yml` pins `cryptography==44.0.3`, executes all 37 cases and explicitly asserts every custody-HOLD invariant. Exact final-commit hosted qualification and Pages deployment must be inspected independently.

```yaml
AETHER_534_HOSTED: PASS
AETHER_534_PAGES: PASS
AETHER_535_SOURCE: COMMITTED
AETHER_535_TEST_CASES: AUTHORED_37
AETHER_535_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_534_SOURCE_REPLAY: IMPLEMENTED
RECIPROCAL_PEER_RECEIPT_HASH: IMPLEMENTED
PREFIX_HIGHWATER_ANCHOR: IMPLEMENTED
ONE_USE_CHALLENGE: IMPLEMENTED_LOCAL
PERMANENT_DISPUTES: APPEND_ONLY

REAL_EXTERNAL_READBACKS: 0
INDEPENDENT_CUSTODIANS: 0
ORIGINAL_AETHER_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
HISTORICAL_REPAIR_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-536

**Independent Dual-Source Receipt Provenance, External Witness Checkpoint Readback & Durable Anti-Rollback Quarantine.** Genuine outside observations and independently administered immutable archives must be verified before any custody authority is admitted. Locally fabricated signed mirror copies continue to HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses preserve each receipt beyond its originating keeper.*

*Six boundaries compare every mirrored source against the inherited prefix.*

*Nine commitments refuse finality while the original history remains unobserved.*

**Hegemonic. Diodic. Temporal.**
