# AETHER-533 — Dual-Custodian Prefix Proof, Enrollment Separation & Local Challenge Finality

## Verified predecessor

AETHER-532 [33-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47432913532) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47432913468) passed on exact final commit `258d2ee877350355d8bac6cebda64979ba8139fc`. The separate AETHER-332 administrator challenge remains failed.

## New implementation

`aether/533/prefix533.py` implements an append-only, Ed25519-signed two-custodian **exact prefix-proof challenge journal**. Two separately enrolled claimed custodians must use distinct identities, domains and signing keys, and cannot reuse either AETHER-532 administrator identity or key. Each signed prefix proof binds the custodian, claimed origin URL, increasing epoch, one-use nonce, previous AETHER-533 journal head, full signed AETHER-532 source SHA-256/count/tip/disputes, exact prefix count and original event digest at that count, claimed off-host receipt hash and byte length, enrollment commitment, original historical AETHER-444 ZIP identity claim and frozen archive SHA-256.

Both supplied histories undergo **full AETHER-532 signed ancestry replay**, verifying every retained signature, parent, nonce and conflict against frozen administrator enrollment. Prefix proofs are compared to the exact digest in the original event at their claimed count, not reconstructed from a new lineage. After agreeing on a high-water prefix, any later matching source must retain the exact earlier digest at the original count. Forged source substitutions, old-population rollback, prefix forks, repeated or reversed challenges, stolen identities, missing source bytes and truncated or corrupted journal fail closed.

Events preserve complete signed claims, index, previous SHA-256 digest, classification and canonical event digest. Matching locally held proof copies are recorded as `MIRROR` and return `LOCAL_DUAL_CUSTODIAN_PREFIX_HOLD`. Conflicting signed evidence is recorded immutably as `DISPUTE`, including after restart and later matching claims. The 512-event journal has a 16-KiB row ceiling, source bound of 8 MiB and claimed receipt bound of 32 KiB. Cooperating local processes use `fcntl.flock` and `fsync`; an adversarial two-process test requires that only one writer consume a shared challenge and expected head.

## Authority boundary

**The custodian keys, claimed domains and supposedly off-host receipt bytes are generated and controlled by the local testing process. No independent administrator or external archival service has been authenticated; no original AETHER-444 ZIP was acquired.** Local key separation does not establish distinct administrative control, and local filesystem locking does not establish cross-machine atomic finality or immutable off-host history. A coherent rollback of all local copies remains possible. No path grants archive recovery or historical repair.

All outcomes remain `authority: HOLD`, five unresolved provenance gaps and zero accepted independent witnesses. CI qualification establishes consistency of the implemented local rules, not the authenticity of historic custody.

## Qualification

34 authored adversarial regression cases cover local matching proof, exact persisted high-water, restart, increased/replayed/older epochs and nonces, identity/domain aliasing, forged signatures and original/enrollment pins, substituted signed or caller-held parents, source digest/count or anchored digest forgery, off-host receipt mismatch and retained conflict across restart and later agreement, growing source prefix and old-history rollback, malformed source, missing evidence copies, truncated/corrupt/digest-tampered local journal, no historical repair, missing storage, cloned custodian key, deterministic replay and cooperating two-process challenge single-use.

Workflow `.github/workflows/aether533-prefix.yml` pins `cryptography==44.0.3`, executes 34 cases and asserts the full unchanged custody-HOLD invariant. GitHub Actions qualification and Pages deployment must be confirmed on the **exact final commit**.

```yaml
AETHER_532_HOSTED: PASS
AETHER_532_PAGES: PASS
AETHER_533_SOURCE: COMMITTED
AETHER_533_CASES: AUTHORED_34
AETHER_533_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_532_ANCESTRY: FULL_REPLAY
DUAL_CUSTODIAN_KEYS: SEPARATE_LOCAL_ENROLLMENTS
PREFIX_DIGEST_AT_COUNT: VERIFIED_OFFLINE
HIGHWATER_ANTI_ROLLBACK: IMPLEMENTED
LOCAL_ONE_USE_CHALLENGE: IMPLEMENTED
SIGNED_DISPUTES: APPEND_ONLY

INDEPENDENT_ARCHIVE_CUSTODIANS: 0
OFFHOST_PREFIX_PROOFS_ACQUIRED: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-534

**Durable Custodian Enrollment Receipt, Independent High-Water Cross-Readback & Cross-Session Finality Quarantine.** Require independently acquired original source bytes and an externally administered immutable history before any authority change. Continue HOLD for locally fabricated copies and signatures.

### Seed poem · 3 / 6 / 9

*Three witnesses preserve the prefix beneath the claimed archive.*

*Six boundaries refuse every repeated challenge across inherited sessions.*

*Nine commitments leave custody at HOLD until independence survives external observation.*

**Hegemonic. Diodic. Temporal.**
