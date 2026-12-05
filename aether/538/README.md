# AETHER-538 — Signed Witness Receipt Origin, Checkpoint Continuity & Archive Readback Challenge

## Verified predecessor

AETHER-537 [36-case hosted CI](https://github.com/DavidWise01/oasis/actions/runs/47465974065), [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47465975292), and MN PRIME passed on exact commit `49c7b3e0e0f6143bc354b0125cc93acd9c36ee0d`. The separate AETHER-332 administrator challenge remained failed; AETHER-538 does not repair it.

## Implementation

`aether/538/origin538.py` implements a persistent, signed two-witness claimed origin ledger over complete original AETHER-537 history. Each witness's Ed25519 signature binds claimed HTTPS receipt and archive URLs (distinct within each statement and between two witnesses), a one-use nonce, strictly increasing epoch, previous AETHER-538 journal hash, signed AETHER-537 source SHA-256/count/tip/disputes, exact source checkpoint count and digest at that original index, witness origin-receipt SHA-256/length, supplied archive-readback SHA-256/length, original AETHER-444 ZIP claim and frozen historical archive digest.

Before recording a challenge, both source copies undergo complete AETHER-537 signed historical replay, including all signatures, hash ancestry, challenge consumption and disputes. The claimed receipts and archive-readback inputs are compared byte-for-byte against their signed SHA-256/length commitments. Matching byte-bound claims become locally retained `MIRROR` with `LOCAL_ORIGIN_ARCHIVE_CUSTODY_UNPROVEN_HOLD`. Valid but conflicting signed receipt or archive copies are retained as permanent `DISPUTE` records, surviving process restart and later agreement.

The previously matching historical prefix digest and count cannot be changed, rolled back or substituted by any subsequent claimant source. Journal entries preserve exact index, previous hash, signed witness statements and canonical SHA-256 digest. The journal stops at 512 entries, bounded to 16 KiB per entry; source history is capped at 8 MiB and each receipt/archive frame at 32 KiB. Cooperating Linux writers use `fcntl.flock` and `os.fsync`; a two-process race enforces one-use local challenge consumption.

## Authority boundary

**No external archive is actually acquired.** Both claimed URLs, source histories, receipt bytes, archive readback bytes and witness signing keys are caller-supplied and locally controlled. A synthetic array of bytes does not establish actual network provenance or any historical relationship to the original AETHER-444 ZIP. Different URL strings do not prove different administrators. There is no independent off-host timestamp, historical enrollment, or immutable third-party commitment; coordinated rollback of all local copies remains possible.

This qualification establishes only local source and replay consistency. Every outcome retains `authority: HOLD`, five unresolved evidence gaps, zero authenticated independent witnesses, and no recovery or historical repair.

## 38 authored adversarial cases

Tests cover local mirror and high-water, restart, fresh/repeated/reversed epoch and nonce, operator aliasing, duplicate witness receipt and archive origins, same-URI origin alias, forged signatures and substituted historical identities, signer/source/receipt/archive hashes and lengths, stale caller tip and signed parent fork, disputing receipt and archive copies retained across restart and later mirror, source growth and rollback, invalid AETHER-537 ancestry, incomplete evidence, truncated/corrupt/digest-tampered journal, nonrepair, unavailable storage and two-process single-use concurrency.

Workflow `.github/workflows/aether538-origin.yml` pins `cryptography==44.0.3`, runs 38 cases and separately enforces custody HOLD. Exact-final-commit GitHub Actions and Pages results require independent inspection.

```yaml
AETHER_537_HOSTED: PASS
AETHER_537_PAGES: PASS
AETHER_538_IMPLEMENTATION: COMMITTED
AETHER_538_CASES: AUTHORED_38
AETHER_538_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_537_SOURCE_ANCESTRY: IMPLEMENTED
RECEIPT_ORIGIN_BYTE_BINDING: IMPLEMENTED_OFFLINE
ARCHIVE_READBACK_BYTE_BINDING: IMPLEMENTED_OFFLINE
HISTORICAL_PREFIX_MONOTONICITY: IMPLEMENTED
SINGLE_USE_LOCAL_CHALLENGE: IMPLEMENTED
SIGNED_DISPUTES: APPEND_ONLY

INDEPENDENT_ORIGINS_AUTHENTICATED: 0
REAL_EXTERNAL_ARCHIVE_ACQUISITIONS: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
HISTORICAL_REPAIR_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-539

**Historical External-Source Publication Proof, Out-of-Band Witness Enrollment & Cross-Session Archive Readback Finality.** Require observed independent network acquisition, separately retained immutable source evidence and independent administrative control before any custody authority is recognized. Keep caller-supplied evidence at HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses retain the receipt beyond the claimant's local archive.*

*Six boundaries compare every source copy to the frozen historical checkpoint.*

*Nine commitments refuse finality until independent custody is actually observed.*

**Hegemonic. Diodic. Temporal.**
