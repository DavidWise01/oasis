# AETHER-465-RS — Persistent Quarantine Transactions & Concurrent-Writer Recovery

## Verified predecessor

AETHER-464 [GitHub Actions run 46927747434](https://github.com/DavidWise01/oasis/actions/runs/46927747434) concluded success. Its replay, competing-branch regression, original AETHER-463 receipt acquisition and historical HOLD checks passed. The original hosted AETHER-464 artifact is `15632242076`, ZIP SHA-256 `66b6362077769d96992f2b6af33c4313c90311d5bbceb7b6f86e891e4ad502b8`, with classification `QUARANTINE_GENESIS_REPLAYED_NO_PROPOSALS_HOLD`.

The pinned source manifest hash remains `9dd0a3e264238cfba167685825229f817b71842cd6e3b73e820c6150069eae79`, accepted registry hash `6b85ebb7de4eedc1b2cc14d44c244df06a40cf8845b3a13e89b2c7800ea282e1`, and quarantine genesis `fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c`.

## Local persistent transactional qualification

`aether/465/persistent.py` requires the exact original AETHER-464 HOLD receipt, then uses SQLite WAL + FULL synchronous durability + `BEGIN IMMEDIATE` to serialize writers to one local database file. An append-only quarantine table binds proposal digest, explicit operation identity, expected prior head, sequence and receipt hash. A separate persistent conflict journal records rejected stale-head attempts without editing historical quarantine entries.

One of two competing writers to the same genesis must win; the other must receive `STALE_QUARANTINE_HEAD_REJECTED_HOLD`. An exact duplicate operation is replayed without a write. Reuse of an operation ID with changed payload fails closed. Restart rereads the pinned root and recomputes every historical hash; deliberate mutation yields a chain-fork classification.

Twelve authored deterministic tests exercise initialization, one write, restart, competing writers, replay, ID reuse, conflict persistence, historical alteration, root alteration, lack of witness authority, invalid original receipt and invalid proposal.

**Boundaries:** Local SQLite commits are transactional inside one OS-managed file. This does not establish atomicity across hosts, remote clients, durable off-machine retention, independent custody, privileged-operator tamper resistance, external trusted timestamping, or irreversible physical storage. The current hosted workflow uses an empty local database and archives only a compact HOLD receipt. No real external witness is registered, and no persistent database is published as an external trusted authority.

## Next natural bound — AETHER-466

Qualify crash-window recovery and write-ahead-log failure behavior under injected storage errors, followed by explicit readback from a separately launched process. Preserve quarantine and original witness custody boundaries.

```yaml
AETHER_464_HOSTED: PASS
LOCAL_SQLITE_WAL: IMPLEMENTED
CONCURRENT_WRITER_TESTS: AUTHORED
EXTERNAL_CUSTODY: UNVERIFIED
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past retains its original quarantine ancestry.

The present serializes competing writers without admitting their claims.

The future recovers persistent records without granting unseen authority.
