# AETHER-498 — Durable Signed Acquisition Ledger, Restart Replay & Rollback Quarantine

## Verified predecessor

AETHER-497 [hosted qualification 47129993876](https://github.com/DavidWise01/oasis/actions/runs/47129993876) passed on commit `ac8934d94456afaf8d4885174336de995707df88`. [Pages deployment 47129993963](https://github.com/DavidWise01/oasis/actions/runs/47129993963) also passed. The separately failing AETHER-332 administrator challenge remains outside AETHER qualification.

## Implementation

The Python module `aether/498/ledger.py` implements a local append-only JSONL ledger of Ed25519-signed ZIP acquisition receipts. Each canonical event binds the declared signer identity/key, original archive artifact ID and ZIP SHA-256, historical frozen head, byte count, session ID, and nonce. Each record has a sequence index, the previous record's SHA-256 commitment, its complete signed payload, its signature bytes, and a canonical event digest.

The parser rejects records whose canonical serialization differs from exact retained bytes, missing newline after an interrupted write, invalid signatures, reordered indices, substituted ancestry, wrong original/frozen ZIP commitment, duplicate challenged sessions/nonces, and excessive record count (1,024) or bytes. The append path acquires an advisory `flock`, validates all retained history, checks the caller's expected sequence count and historical head, appends exactly one line using `os.write`, and `fsync`s the file. Each subsequent process restart can reopen the ledger and recompute its full authenticated head.

There is **no authorized repair**: corrupted or partial records halt qualification, and failed append attempts never silently remove historical records.

## Historical and storage limitations

Local filesystem owners can edit or delete the entire ledger. **A SHA-256 chain by itself does not prevent rollback**: detection is possible only relative to a separately held, unmodified expected historical head or count supplied at verification time. The caller's expected head is an input, not proof of external retention. Advisory locking coordinates cooperating processes only; malicious writers can ignore it. `fsync` covers file contents but not independent directory metadata durability on initial creation. The code does not implement a transactional, crash-atomic interprocess journal; an interrupted/short write is quarantined on subsequent replay. Separate real-world custodian enrollment, externally anchored readback, anti-rollback guarantees and actual acquisition of AETHER-444 original archive bytes are **not demonstrated**.

The repository's native Python CI runs only synthetic Ed25519 fixtures against temporary local files. The resulting classification is always HOLD, including after a complete signature/ancestry replay.

## Adversarial suite

27 authored tests: empty-ledger replay, first append, process-style reopen and digest parity, two-custodian continuation, replayed nonce/session, mismatched externally asserted head/count, deleted local history detected with a held anchor, rollback invisible without that anchor, truncated newline, blank extra record, corrupt JSON, mutated signed payload, corrupted record digest, substituted ancestor parent, reordered index, noncanonical JSON, missing append anchor, stale competing writer, invalid receipt signature, substituted original archive, substituted frozen historical head, invalid enrolled signing key, deterministic readback, no repair after corruption, and missing storage directory.

Workflow `.github/workflows/aether498-ledger.yml`. Do not claim hosted PASS until the exact final commit's Actions run completes successfully.

```yaml
AETHER_497_HOSTED: PASS
AETHER_498_SOURCE: COMMITTED
AETHER_498_ADVERSARIAL_TESTS: AUTHORED_27
AETHER_498_HOSTED: UNVERIFIED_AT_AUTHORING

LOCAL_APPEND_ONLY_LEDGER: IMPLEMENTED
LOCAL_FSYNC_AND_ADVISORY_LOCKING: IMPLEMENTED
SIGNED_ANCESTRY_REPLAY: IMPLEMENTED
INDEPENDENT_ANTI_ROLLBACK_ANCHOR: NOT_ESTABLISHED
EXTERNAL_ARCHIVE_ACQUISITION: NOT_PERFORMED
AETHER_444_ORIGINAL_ZIP_ACQUIRED: FALSE

INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-499

**Cross-Process Receipt Reservation, Crash-Atomic Commit Recovery & Independent Frozen-Tip Acquisition.** Add explicit prepare/commit records and deterministic crash recovery under concurrent writers without permitting receipt reuse or deletion of quarantined history. An independently retained historical tip must be authenticated before any rollback authority can be considered.

### Seed poem · 3 / 6 / 9

*The past records the original signature and every interruption.*

*The present reconciles the durable chain without erasing an ancestor.*

*The future cannot call a locally retained hash independent historical custody.*

**Hegemonic. Diodic. Temporal.**
