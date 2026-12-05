# AETHER-537 — Witness Enrollment Custody, Claimed Off-Host Checkpoint & Durable Cross-Domain High-Water HOLD

## Verified predecessor

AETHER-536 [37-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47463045411) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47463045505) passed on exact commit `8581262d7af48cbd68f5673dad0205e95c82e42b`. MN PRIME passed. The separately failing AETHER-332 administrator challenge is not resolved here.

## AETHER-537 boundary

`aether/537/custody537.py` implements an offline, persistent signed custody-challenge ledger. Two frozen AETHER-536 witness keys sign separate claimed-domain statements binding a one-use nonce, increasing epoch, prior AETHER-537 hash, complete AETHER-536 historical signed journal digest/count/head/dispute count, original prefix checkpoint count and hash, full injected witness enrollment receipt SHA-256/length and asserted remote checkpoint SHA-256/length, witness enrollment-set pin, original AETHER-444 ZIP identity and frozen archive digest.

The protocol fully replays AETHER-536 signed source ancestry for each claim, checks exact bytes of each enrollment and checkpoint frame, and requires the original historical prefix digest at the same record count. Signed agreement is retained as a local `MIRROR`, but returns `LOCAL_WITNESS_CUSTODY_CLAIM_UNPROVEN_HOLD`. Distinct valid signed claims are retained as an irreversible `DISPUTE`, even after a restart and later apparent agreement. Previously retained high-water prefixes cannot be shortened or silently replaced by a new source.

The local canonical JSONL journal preserves both signatures and full claims, previous hash and SHA-256 digest. It is limited to 512 receipts at 16 KiB each. Signed source history is bounded to 8 MiB, and claimed enrollment and checkpoint frames are limited to 32 KiB. Cooperative local processes use `fcntl.flock` and `fsync`; a two-process contention test demands only one consumption of a signed challenge against the same expected head.

## Authority and evidence limitations

**No external network service is contacted.** The claimed remote checkpoint, witness enrollment evidence, and 536 source copies are local synthetic fixtures under one testing authority. Merely supplying URLs or holding two different signing keys is not proof of independently administered custody or actual off-host retention. The original 444 ZIP remains unobserved. The local ledger cannot defend against coordinated rollback of all local copies or create cross-machine finality. All five historical provenance gaps remain unresolved, accepted independent witnesses remain zero, and no recovery or historical repair is authorized. Every result is `authority: HOLD`. Hosted CI success qualifies only the local code's test coverage.

## Adversarial qualification

36 authored regression cases cover empty history, signed matching local claims, process restart, high-water retention, new/replayed/reversed epochs and nonces, signer/domain aliasing, forged Ed25519 signatures, altered original archive and witness enrollment pins, parent forks and stale expected head, substituted source SHA-256 and count, substituted original prefix, enrollment and remote checkpoint frame SHA-256, competing signed frames and dispute survival after restart and later parity, source expansion and rollback, invalid signed predecessor history, missing evidence copies, truncated/corrupted/digest-mutated journal, nonrepair of history, unavailable storage, deterministic replay and a two-process single-use challenge.

Workflow `.github/workflows/aether537-custody.yml` runs all 36 cases with pinned `cryptography==44.0.3` and asserts HOLD separately. The final commit's CI and Pages workflows must be observed independently before marking them PASS.

```yaml
AETHER_536_HOSTED: PASS
AETHER_536_PAGES: PASS
AETHER_537_SOURCE: COMMITTED
AETHER_537_ADVERSARIAL_CASES: AUTHORED_36
AETHER_537_HOSTED: UNVERIFIED_AT_AUTHORING

WITNESS_CUSTODY_ENROLLMENT_CLAIMS: SIGNED_OFFLINE
EXACT_536_HISTORICAL_REPLAY: IMPLEMENTED
ORIGINAL_HIGHWATER_PREFIX_BINDING: IMPLEMENTED
LOCAL_ONE_USE_NONCE_AND_EPOCH: IMPLEMENTED
RETAINED_DISPUTE_HISTORY: APPEND_ONLY

INDEPENDENT_EXTERNAL_WITNESS_ENROLLMENTS: 0
ACTUAL_OFFHOST_CHECKPOINT_ACQUISITIONS: 0
ORIGINAL_AETHER_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
HISTORICAL_REPAIR_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-538

**Independent Witness Receipt Origin, Cross-Session Checkpoint Continuity & External Archive Readback Challenge.** Require independently observed off-host bytes and historical commitments before admitting authority. Locally signed evidence stays HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses hold the checkpoint beyond its original declaration.*

*Six boundaries consume each challenge without altering ancestral evidence.*

*Nine commitments refuse finality until custody survives independent observation.*

**Hegemonic. Diodic. Temporal.**
