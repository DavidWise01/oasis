# AETHER-532 — Signed Archive Checkpoint Ancestry, Cross-Administrator Challenge & Anti-Rollback HOLD

## Verified predecessor

AETHER-531's [35-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47421710118), [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47421710252), and MN PRIME accepted on exact commit `9273a6ad208f12747a57e0470d54a9fe2676b8e6`. The separate AETHER-332 administrator challenge failed.

## Implemented qualification boundary

`aether/532/checkpoint532.py` adds a signed and persistent high-water checkpoint ledger over the exact original AETHER-531 signed origin history. Two newly enrolled Ed25519 administrator roles must have distinct signing keys, claimed domains and identities, and cannot reuse either AETHER-531 source operator identity or key. Their signed records bind: original/frozen archive identities, claimed custody URL, epoch, one-use nonce, AETHER-532 preceding digest, full AETHER-531 signed history SHA-256/count/tip/disputes, an exact source prefix checkpoint **count and digest at that count**, and a byte-bound claimed off-host receipt.

A new record is admitted only after complete AETHER-531 signature and hash ancestry replay for each source copy. Both independently claimed receipts must match their exact caller-supplied bytes. Matching signed claims classify `MIRROR` and remain `LOCAL_CHECKPOINT_MIRROR_CUSTODY_UNPROVEN_HOLD`; divergent signed claims classify `DISPUTE` and remain permanently retained through restart and later matches.

Unlike a head-only comparison, the verifier also checks that any later matching source history still contains the *exact previous acknowledged prefix digest* at the old high-water count, even when new records are appended. Matching checkpoint counts may increase but never decrease or change their previously retained digest. The historical AETHER-532 replay additionally checks per-signer epochs, nonces, previous event digest, signature and original/frozen pins. The journal is canonical SHA-256-linked JSONL, stop-at-512, 16 KiB per event, with 8 MiB predecessor source and 32 KiB claimed receipt limits. Cooperating Linux processes synchronize through `fcntl.flock` and `fsync`; a two-process test verifies only one writer can consume a shared expected-tip challenge.

## Critical limits

**No remote service is contacted.** The two new administrator signing keys and claimed independent domains are locally generated synthetic fixtures; the retained off-host receipt bytes are caller-supplied. There is no proof of separate administrative ownership, no independently immutable checkpoint, no actual acquisition of the original AETHER-444 ZIP, and no cross-machine atomic transaction. Someone controlling the local file, expected checkpoint and all signing keys can still replace the entire local history coherently. Therefore **authority always remains HOLD**, and no test may infer independent custody from local signer separation.

All five independent provenance gaps remain open, with zero accepted witnesses. Recovery and historical repair are prohibited.

## Qualification

33 authored adversarial cases cover matching local checkpoint, exact prefix high-water and growth, process restart and deterministic replay, increasing/replayed/older epochs and nonces, aliased administrators and claimed domains, forged signature, substituted original archive pin, wrong signed parent and stale caller tip, signed source/receipt byte mismatch, falsely claimed prefix digest, signed conflicting receipts retained across restart and a later mirror, source rollback, malformed predecessor journal, missing evidence, torn/corrupted/digest-altered local journal, immutable historical nonrepair, unavailable storage, cloned administrator keys, and two-process one-use challenge consumption.

Workflow `.github/workflows/aether532-checkpoint.yml` pins `cryptography==44.0.3`, runs all 33 cases and separately asserts the full HOLD invariant. GitHub Actions qualification and Pages deployment are evaluated on the **exact final commit**.

```yaml
AETHER_531_HOSTED: PASS
AETHER_531_PAGES: PASS
AETHER_532_IMPLEMENTATION: COMMITTED
AETHER_532_TEST_CASES: AUTHORED_33
AETHER_532_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_CHECKPOINT_PREFIX: IMPLEMENTED
SIGNED_531_HISTORY_REPLAY: IMPLEMENTED
LOCAL_ADMIN_KEY_SEPARATION: IMPLEMENTED
MONOTONIC_RETAINED_HIGHWATER: IMPLEMENTED
CROSS_PROCESS_SINGLE_USE: AUTHORED_REGRESSION
CONFLICTS: APPEND_ONLY

REAL_EXTERNAL_ARCHIVE_ACQUISITION: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
INDEPENDENT_ADMINISTRATORS_AUTHENTICATED: 0
INDEPENDENT_OFFHOST_CHECKPOINTS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-533

**Externally Anchored Prefix Proof, Independent Archive Custodian Enrollment & Dual-Domain Challenge Finality.** Introduce genuinely independent archive provenance and immutable remotely retained checkpoints. Continue HOLD until actual external evidence is verifiable.

### Seed poem · 3 / 6 / 9

*Three witnesses retain the exact prefix beneath the claimed original.*

*Six boundaries consume one challenge without altering the historical digest.*

*Nine commitments refuse finality while every keeper shares a local source.*

**Hegemonic. Diodic. Temporal.**
