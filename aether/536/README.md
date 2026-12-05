# AETHER-536 — Separate Witness Enrollment, Reciprocal Checkpoint Readback & Durable Anti-Rollback HOLD

## Verified predecessor

AETHER-535's [37-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47456669720), [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47456669668) and MN PRIME passed on exact final commit `a9be9860f91e8132846c590651e18126ce0130ad`. The separately failed AETHER-332 administrator challenge is not overridden.

## Implementation

`aether/536/witness536.py` adds two signed observer/witness roles that cannot reuse either AETHER-535 custodian key or identity. Each claimed witness has its own Ed25519 enrollment, identity and domain claim. A witness signature binds one-use nonce, increasing epoch, preceding AETHER-536 ledger head, complete AETHER-535 signed history SHA-256/count/tip/disputes, exact checkpoint count and digest at that original signed-history index, its own checkpoint readback SHA-256/length, the other witness's receipt SHA-256/length, frozen witness enrollment commitment, original AETHER-444 ZIP identity and frozen historical archive commitment.

The verifier replays every original signed AETHER-535 historical event, signature, prior digest, consumed challenge and dispute before considering a new claim. Each supplied own/peer readback byte buffer is checked exactly against the signed commitment. A witness must match the other witness's own signed receipt through its peer binding in **both directions**. Nonmatching reciprocal claims fail closed. Valid but competing claimed source histories become immutable `DISPUTE` records; later matching claims do not erase them. A subsequent source must preserve the old retained checkpoint's exact digest at its historical index, preventing locally observed high-water rollback or fork.

The journal is canonical SHA-256-linked JSONL, bounded to 512 entries with 16 KiB per row. Predecessor source is capped at 8 MiB; each claimed readback at 32 KiB. Cooperating Linux processes use `fcntl.flock` and `fsync`; a two-process race test ensures only one process consumes a signed challenge against a shared expected head.

## Evidence and authority boundary

**No remote checkpoint is fetched and no external witness identity is authenticated in this implementation.** All witness/custodian signing keys, claimed URLs, source histories and receipt bytes are generated or injected by the local test fixture. Distinct signer keys and reciprocal byte checks are not proof of separate administration. A coherent attacker capable of replacing all local history and reference copies remains outside this anti-rollback boundary. No cross-machine atomic finality, independent original AETHER-444 ZIP acquisition, recovery or historical repair is conferred.

Every outcome remains `authority: HOLD`, with five unresolved provenance gaps and zero accepted independent witnesses. Hosted CI PASS means only that this offline protocol's tested behavior passed.

## Qualification coverage

37 authored adversarial cases cover empty/matching journal, persistent high-water and restart, monotone/replayed/reversed epochs, reused nonce, witness/URL aliasing, forged signatures, substituted original and enrollment pins, signed parent and caller-held tip fork, false source SHA/count, false checkpoint digest, false own/peer readback digest, nonreciprocal peer bytes, competing signed predecessor histories with permanent disputes across restart and subsequent agreement, prefix growth and old-source rollback, corrupted predecessor, incomplete input, truncated/corrupt/digest-tampered journal, historical nonrepair, unavailable storage, cloned witness keys, deterministic readback and cross-process one-use challenge race.

Workflow `.github/workflows/aether536-witness.yml` pins `cryptography==44.0.3`, runs all 37 tests and separately asserts all custody-HOLD invariants. Hosted qualification and Pages deployment must be inspected on the exact final commit.

```yaml
AETHER_535_HOSTED: PASS
AETHER_535_PAGES: PASS

AETHER_536_IMPLEMENTATION: COMMITTED
AETHER_536_CASES: AUTHORED_37
AETHER_536_HOSTED: UNVERIFIED_AT_AUTHORING

WITNESS_KEY_SEPARATION: QUALIFIED_OFFLINE
SIGNED_535_SOURCE_REPLAY: IMPLEMENTED
RECIPROCAL_PEER_READBACKS: IMPLEMENTED
EXACT_PREFIX_HIGHWATER: IMPLEMENTED
ONE_USE_LOCAL_CHALLENGES: IMPLEMENTED
PERMANENT_DISPUTES: APPEND_ONLY

INDEPENDENT_WITNESSES_AUTHENTICATED: 0
OFFHOST_CHECKPOINTS_ACQUIRED: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
HISTORICAL_REPAIR_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-537

**Independent Witness Enrollment Custody, Off-Host Checkpoint Challenge & Cross-Domain High-Water Readback.** Require separately authenticated administrative custody, actual remote archive and checkpoint acquisition, and durable anti-rollback evidence retained outside the local issuer. Caller-owned signer keys and locally mirrored readbacks must continue HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses retain the checkpoint beyond its declaring keeper.*

*Six boundaries reject every reused challenge against the inherited source.*

*Nine commitments refuse finality until history survives independent examination.*

**Hegemonic. Diodic. Temporal.**
