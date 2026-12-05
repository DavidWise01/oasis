# AETHER-534 — Durable Custodian Enrollment Receipt, High-Water Cross-Readback & Session Quarantine

## Verified predecessor

AETHER-533's [34-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47439507570), [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47439507454), and MN PRIME passed on exact final commit `385cdf3e29c6b41aa48d5eada7c67670c3d50dff`.

## Implemented verification boundary

`aether/534/enrollment534.py` introduces two custodian-signed **enrollment receipt and cross-readback claims** bound to exact predecessor AETHER-533 ancestry. Each signature binds custodian identity and enrolled domain, increasing epoch, consumed nonce, prior AETHER-534 digest, complete signed AETHER-533 source SHA-256/count/head/dispute count, exact prefix event digest at a signed count, enrollment-receipt SHA-256 and byte length, purported independent readback SHA-256 and byte length, immutable custodian enrollment-set commitment, historical original ZIP pin and frozen archive digest.

Both AETHER-533 source histories undergo complete Ed25519 signature, hash, nonce and ancestry replay before recording a new receipt. Each custodian's enrollment and purported remote readback bytes are compared exactly to the signed claims. Matching claims produce a local `MIRROR`, never a verified remote custodian; differences yield immutable `DISPUTE`, retained on restart and later matching observations. After a matching prefix checkpoint, future matching source inputs must retain the exact historical event digest at the original count, rejecting rollback or fork substitutions.

The journal is canonical SHA-256 linked JSONL, 512 receipt stop-at-capacity, 16 KiB per event, 8 MiB AETHER-533 signed source bound and 32 KiB each claimed enrollment and high-water readback. Cooperative Linux processes use `fcntl.flock` and `fsync`. A two-process challenge test requires that no more than one writer can consume the same signed challenge and expected head.

## Strict custody boundary

**There is no actual off-host readback, independently provisioned custodian, externally immutably retained enrollment proof, cross-machine atomic transaction or original AETHER-444 ZIP acquisition.** Both claimed custodian domains, all signing keys and the alleged remote high-water bytes remain caller-controlled local test fixtures. Locally valid signatures and prefix replay cannot establish independence; a coherent rollback of all filesystem copies and supplied high-water could still escape detection. No recovered authority is granted, no historical repair performed. The five unresolved provenance gaps and zero accepted external witnesses remain.

## Hosted qualification failure and correction

The first [AETHER-534 hosted run 47452591483](https://github.com/DavidWise01/oasis/actions/runs/47452591483) completed all 36 tests but failed (24 failures and one error). The shared fixture created an `EnrollmentReadback` with positional arguments misaligned: the `enrollment_pin` field was populated with the source digest, and the later fields shifted, making almost all valid local signed examples fail the protocol's safety gate before their intended assertions. This was a **fixture defect, not evidence of external custody**. Corrective commit `2cdc2f4a406a70cc8c5d85508a052f45c5b93173` restores the field order and signed enrollment pin. The initial failure remains visible and does not count as PASS. A new full hosted run and Pages deployment on the final report commit are required.

## Adversarial qualification

36 authored adversarial cases cover signed mirror, high-water retention, deterministic restart, increasing and replayed epochs/nonces, aliased custodian, substituted enrolled domain, forged signature, altered custodian/original pins, signed parent and stale caller head, falsified source digest/count/prefix tip and enrollment/readback hashes, independently signed contradictory claimed enrollment receipts and remote high-water, dispute retention on restart and later mirror, source growth and rollback, corrupted predecessor ancestry, missing readback, truncated/corrupt/digest-tampered AETHER-534 history, no historical repair, unavailable storage, and two-process one-use challenge race.

Workflow `.github/workflows/aether534-enrollment.yml` pins `cryptography==44.0.3`, runs all 36 adversarial cases and separately asserts custody HOLD. Hosted qualification and Pages deployment must be checked on the **exact final commit**.

```yaml
AETHER_533_HOSTED: PASS
AETHER_533_PAGES: PASS
AETHER_534_IMPLEMENTATION: COMMITTED
AETHER_534_CASES: AUTHORED_36
AETHER_534_HOSTED: UNVERIFIED_AT_AUTHORING

ENROLLMENT_RECEIPT_HASHES: VERIFIED_OFFLINE
SIGNED_533_SOURCE_REPLAY: IMPLEMENTED
PREFIX_HIGHWATER: MONOTONIC_LOCAL
SIGNED_DISPUTES: APPEND_ONLY
ONE_USE_LOCAL_CHALLENGE: AUTHORED_REGRESSION

REAL_EXTERNAL_ENROLLMENT_READBACKS: 0
INDEPENDENT_CUSTODIANS: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-535

**Externally Administered Custodian Receipt, Dual-Source High-Water Readback & Immutable History Challenge.** A genuinely independent archival source and retained historic commitments, rather than local signatures and endpoint labels, remain the prerequisites for any custody authority change.

### Seed poem · 3 / 6 / 9

*Three witnesses preserve an enrollment beyond its declaring keeper.*

*Six boundaries consume each challenge without rewriting the frozen prefix.*

*Nine commitments recognize no finality until history survives independent custody.*

**Hegemonic. Diodic. Temporal.**
