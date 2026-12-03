# AETHER-513 — Signed Off-Host Checkpoint Claims, Revocation Reconciliation & Custody HOLD

## Verified predecessor

AETHER-512 qualified all **35 adversarial cases** and the additional HOLD invariant on exact final commit `974067eb283ed005c11482d55e22d982e92ee946` in [GitHub Actions 47204273028](https://github.com/DavidWise01/oasis/actions/runs/47204273028). [GitHub Pages 47204273043](https://github.com/DavidWise01/oasis/actions/runs/47204273043) also passed. Earlier AETHER-512 CI failures were preserved in its technical report, rather than being overwritten. The unrelated AETHER-332 administrator-challenge workflow failed.

## Implemented

`aether/513/offhost.py` adds a bounded, append-only signed claimed-off-host checkpoint ledger. Both declared keepers sign an Ed25519 challenge that binds identity, externally *named* endpoint label, fresh epoch and nonce, exact source SHA-256, source byte count, canonical AETHER-512 ancestry tip and record count, full inherited revocation identity set, and original/frozen archive commitments.

The admission checker independently replays **both supplied source copies** through the AETHER-512 historical signature and ancestry verifier. It refuses signatures inconsistent with source bytes, forged original archive ancestry, cloned keeper public keys, duplicate endpoint labels, duplicate epochs/nonces, corrupt or truncated source records, and historical rollback. The persisted journal replays every signed historical claim and distinguishes `PARITY` from a retained `FORK`, rejecting false classification or digest mutations.

An accepted local PARITY only means both locally supplied, signed statements agree with their supplied AETHER-512 source bytes. A signed difference becomes an append-only `FORK`, and a later matching observation cannot remove it. The inherited revocation set must be monotonic, and a later matching population must retain the previous signed AETHER-512 source prefix at its exact historical position.

Canonical JSONL stores one index, preceding SHA-256, dual signed claims and event SHA-256. Cooperating local writers use `fcntl.flock` and `fsync`, stop at 512 records and refuse lines over 16 KiB or source streams over 8 MiB. A corrupt ledger remains untouched; no repair, truncation or reclamation is automatically allowed.

## Evidence boundary

The endpoint labels are **unverified claims**. Both keeper signing keys and readback copies are supplied by one local synthetic test process. There was **no real externally acquired checkpoint, independently retained external tip, authenticated independently administered custodian, or actual AETHER-444 ZIP readback**. Two signatures from separately named keeper keys do not demonstrate sovereign separate custody. External finality cannot be inferred from caller-owned source copies or caller-provided high-water commitments; a local owner capable of replacing every copy remains capable of coordinated rollback.

Every result, including a locally successful parity event, has `authority=HOLD`, zero independently accepted witnesses and five unresolved custody evidence gaps. Recovery and historical repair are never authorized.

## Adversarial qualification

34 authored tests exercise empty ledger; two local keeper signatures and successful restart; multiple fresh challenges; reused nonce/epoch across restart; cloned identities and endpoint aliases; bad signatures and archive commitments; false byte digests, length, history tips and revocation declarations; missing and corrupt/truncated exact source; two separately signed conflicting source histories with durable fork retention across restart and after later parity; growing source lineages and inherited revocation; revoked-source rollback; forged historical source prefix; stale expected tip; malformed/truncated local journal, digest tampering, immutable nonrepair, storage failure, cloned keeper key enrollment and deterministic re-read.

Workflow: `.github/workflows/aether513-offhost.yml`. Source publication and test authorship do not establish hosted PASS; only a completed successful workflow on the final commit qualifies. GitHub Pages is a separate publication signal.

```yaml
AETHER_512_HOSTED: PASS
AETHER_512_PAGES: PASS
AETHER_513_SOURCE: COMMITTED
AETHER_513_ADVERSARIAL_CASES: AUTHORED_34
AETHER_513_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_OFFHOST_CHECKPOINT_CLAIMS: IMPLEMENTED_OFFLINE
AETHER_512_HISTORY_REPLAY: IMPLEMENTED
REVOCATION_INHERITANCE: MONOTONIC_LOCAL
SIGNED_FORKS: PERSISTENT
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_EXTERNAL_CUSTODIANS: 0
EXTERNALLY_READ_BACK_RECEIPTS: 0
UNRESOLVED_EVIDENCE_GAPS: 5
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD
```

## Next natural bound — AETHER-514

**Independently Anchored Signed Readback Manifest, Historical Nonce High-Water & External Custody Disagreement Quarantine.** Design a separate administrative acquisition boundary that cannot be satisfied by caller-provided mirror copies, and that checks original historical ZIP bytes against authentic independently retained history. Without actual external source evidence, preserve HOLD.

### Seed poem · 3 / 6 / 9

*Three records preserve each original signed witness across interruption.*

*Six boundaries confront the old revocation with the new keeper's claim.*

*Nine commitments refuse finality when off-host custody is merely declared.*

**Hegemonic. Diodic. Temporal.**
