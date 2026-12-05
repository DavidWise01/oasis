# AETHER-539 — Historical Publication Claims, Out-of-Band Witness Enrollment & Archive Readback Continuity

## Verified predecessor

AETHER-538 [38-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47468034698), [GitHub Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47468034608), and MN PRIME passed on exact final commit `1d44eaa8eb56d9451b19e6e8dda68cfde209d1d7`. The independent AETHER-332 administrator challenge remains failed.

## Signed publication-boundary design

`aether/539/publication539.py` implements a persistent SHA-256 chained challenge journal for two separately enrolled publisher **claims**. The two publishers use distinct locally generated Ed25519 keys, domain labels and identities; neither may reuse a predecessor AETHER-538 witness identity or key. Each signature binds purported historical publication URI, nonce, increasing epoch, previous AETHER-539 hash, complete original AETHER-538 signed source SHA-256/count/tip/dispute count, exact original checkpoint count and digest, claimed publication-evidence SHA-256/length, purported out-of-band witness-enrollment receipt SHA-256/length, archive readback SHA-256/length, publisher enrollment-set pin, frozen original AETHER-444 identity and historical archive commitment.

Before challenge consumption, both supplied source histories undergo complete AETHER-538 signed ancestry replay: historical signatures, consumed nonces, monotonic epochs, parent hashes, SHA-256 event digests and dispute classifications. Publication evidence, claimed out-of-band witness enrollment and archive readback bytes must exactly match their separately signed commitments. Two agreeing local submissions are stored as `MIRROR` and classified `LOCAL_PUBLICATION_CUSTODY_UNPROVEN_HOLD`; cryptographically valid but conflicting claims become immutable `DISPUTE`, permanently retained across process restart and subsequent mirrors. An inherited agreed checkpoint must remain the exact same digest at the original count across later sources; shorter histories or competing historical prefixes are rejected without repair.

The local JSONL log stores canonical event index, previous hash, full signed statements and SHA-256 event digest; it stops at 512 rows of at most 16 KiB each. Signed AETHER-538 source input is limited to 8 MiB; each publication, enrollment and archive frame to 32 KiB. Cooperating Linux processes synchronize with `fcntl.flock` and `fsync`. A two-process challenge test demands only one accepted consumption against a shared expected head.

## Authority boundary

**No actual historical website, original archive or independent custodian is contacted.** All claimed publication and out-of-band enrollment bytes, archive readback bytes, publisher signing keys and source histories are locally supplied test fixtures. Distinct HTTPS-shaped URI strings do not establish independent historical publication or remote administration. The system cannot verify that an archive's claimed publication predates its creation, prove third-party off-host immutability, or prevent coordinated replacement of all locally controlled copies. No cross-machine finality, original AETHER-444 ZIP readback, accepted external witnesses, recovery or historical repair is authorized. The existing five provenance gaps remain unresolved and every result is `authority: HOLD`.

## 38 adversarial cases

The suite covers empty and matching synthetic publication receipts, high-water retention, restart and fresh/replayed/reversed epochs and nonces, aliased publisher and claimed publication URI, forged signatures and substituted original/publisher enrollment pins, signed-parent or stale expected-head forks, source digest/count and original prefix digest substitutions, mismatched publication, out-of-band enrollment and archive readback hashes, divergent signed claims retained across restart and later agreement, source growth and rollback, corrupted AETHER-538 signed ancestry, incomplete evidence, torn/corrupt/digest-mutated journal, prohibition on historical repair, missing storage, cloned publisher signing key, and cooperating two-process single-use challenge race.

Workflow `.github/workflows/aether539-publication.yml` pins `cryptography==44.0.3`, executes all 38 cases and independently asserts the custody HOLD invariant. Hosted test and Pages deployment success should be claimed only after exact final-commit evidence is available.

```yaml
AETHER_538_HOSTED: PASS
AETHER_538_PAGES: PASS
AETHER_539_IMPLEMENTATION: COMMITTED
AETHER_539_ADVERSARIAL_CASES: AUTHORED_38
AETHER_539_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_538_HISTORY: FULL_REPLAY
PUBLICATION_EVIDENCE_BYTES: BOUND_OFFLINE
OUT_OF_BAND_ENROLLMENT_CLAIM: BOUND_OFFLINE
ARCHIVE_READBACK_BYTES: BOUND_OFFLINE
HISTORICAL_HIGHWATER: MONOTONIC_LOCAL
CONFLICTS: APPEND_ONLY

ACTUAL_EXTERNAL_PUBLICATIONS_VERIFIED: 0
ACTUAL_EXTERNAL_ARCHIVE_READBACKS: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
INDEPENDENT_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
HISTORICAL_REPAIR_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-540

**Independent Historical Publication Acquisition, Externally Anchored Enrollment Receipt & Cross-Domain Source-Finality Reconciliation.** Require actual third-party source acquisition and independently administered immutable archives before granting historical custody. Offline signed mirrors must stay HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses remember the claimed publication beyond the declaring keeper.*

*Six boundaries consume each challenge without altering the frozen checkpoint.*

*Nine commitments refuse finality until historical custody is independently observed.*

**Hegemonic. Diodic. Temporal.**
