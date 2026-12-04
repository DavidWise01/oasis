# AETHER-531 — Archive-Origin Attestation Claims, Transparent Bootstrap & Cross-Domain High-Water

## Predecessor

AETHER-530 [32-case CI qualification](https://github.com/DavidWise01/oasis/actions/runs/47403911319) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47403911236) passed on exact commit `b8637ea9925531142d1e716793b164042deff178`. The AETHER-332 administrator-challenge workflow remains independently failed.

## New boundary

`aether/531/origin531.py` provides a canonical append-only SHA-256 journal for two operator-signed claimed original-archive attestations. Each record binds the original enrolled Ed25519 operator, claimed custody domain, one-use nonce and monotonic epoch, prior AETHER-531 journal tip, *complete* AETHER-530 signed-source byte digest/count/tip/dispute count, candidate archive SHA-256/length, claimed trust-bootstrap proof SHA-256/length, claimed external high-water SHA-256/length, and frozen/original archive commitments.

The new verifier replays the exact AETHER-530 signature/nonce/hash ancestry for both supplied source histories. Each claimed origin, archive, bootstrap and high-water frame is checked against the exact bytes supplied to the verifier. Matching signed statements classify `MIRROR`, but return `LOCAL_ORIGIN_MIRROR_CUSTODY_UNPROVEN_HOLD`. Different yet authenticated local claims retain an append-only `DISPUTE` across restart and subsequent matching claims. Alias domains and identities, signature substitution, consumed nonce or epoch, stale expected head, corrupted source or journal and tampered ancestry fail closed.

Journal rows contain index, prior digest, classification, two complete signed claims and an event SHA-256. The journal stops at 512 events with 16-KiB entry limit; full AETHER-530 source is bounded to 8 MiB, candidate archive to 2 MiB and proof or high-water frames to 32 KiB each. Cooperating Linux processes serialize via `fcntl.flock` and `fsync`. A two-process adversarial regression requires only one successful challenge consumption against a shared expected tip.

## Trust boundary

**There is no external network retrieval, independent original ZIP acquisition, separately provisioned trust root, or off-host checkpoint in this phase.** The domain and origin statements, Ed25519 signing keys, archive bytes, trust-bootstrap evidence and high-water bytes are controlled by test fixtures. This qualification protects local historical consistency; it does not prove separate administration, network provenance, remotely atomic finality, or protection against coherent rollback of all local copies.

All outputs retain `authority: HOLD`, five unresolved provenance gaps, zero accepted independent witnesses, and no recovery or historical repair.

## Adversarial qualification

35 authored cases cover initial and repeated signed local mirrors, restart, monotonic and consumed nonces/epochs, operator/domain aliasing, forged signatures, altered enrollment/original pins and parent tips, stale caller heads, altered source/archive/bootstrap/high-water hashes, conflicts across independent claimed archive and checkpoint bytes retained after restart and later agreement, malformed predecessor history, incomplete evidence, truncated/corrupted/hash-mutated historical journal, no repair, storage errors, deterministic restart and cross-process single-use challenge consumption.

Workflow `.github/workflows/aether531-origin.yml` runs all 35 regression cases with pinned `cryptography==44.0.3` and a separate hard assertion of HOLD. Hosted qualification and Pages deployment must be confirmed for the exact final commit.

```yaml
AETHER_530_HOSTED: PASS
AETHER_530_PAGES: PASS
AETHER_531_SOURCE: COMMITTED
AETHER_531_TEST_CASES: AUTHORED_35
AETHER_531_HOSTED: UNVERIFIED_AT_AUTHORING

ARCHIVE_ORIGIN_SIGNATURES: IMPLEMENTED_OFFLINE
SIGNED_530_HISTORY_REPLAY: IMPLEMENTED
HIGHWATER_CLAIM_BYTE_PARITY: IMPLEMENTED
TRUST_BOOTSTRAP_CLAIM_BYTE_PARITY: IMPLEMENTED
LOCAL_CHALLENGE_SINGLE_USE: AUTHORED

REAL_EXTERNAL_ARCHIVE_READBACKS: 0
INDEPENDENT_ORIGIN_ATTESTATIONS: 0
INDEPENDENT_TRUST_BOOTSTRAPS: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-532

**Independently Retained Archive-Origin Checkpoint, Cross-Administrator Witness Challenge & Anti-Rollback Finality.** A real separate historical retention domain is a prerequisite to acceptance; signed local copies must stay HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses retain each claimed origin beyond its declaring keeper.*

*Six boundaries consume the challenge without repairing a disputed past.*

*Nine commitments recognize no independent archive custody through local signatures alone.*

**Hegemonic. Diodic. Temporal.**
