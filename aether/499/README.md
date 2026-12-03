# AETHER-499 — Persistent PREPARE/COMMIT Receipt Reservation and Crash Quarantine

## Exact verified predecessor

AETHER-498's original [hosted qualification 47133327746](https://github.com/DavidWise01/oasis/actions/runs/47133327746) failed due to a protocol-tagged signature receipt replay parsing defect and blank-line handling. The original result remains visible. The corrective [commit 89efb16e](https://github.com/DavidWise01/oasis/commit/89efb16ed5b01309c1cd1558bbf5fbe396d4be84) passed [hosted qualification 47135658827](https://github.com/DavidWise01/oasis/actions/runs/47135658827). A Pages run for the correction commit was cancelled by concurrency; the predecessor's earlier Pages deployment passed. The separate AETHER-332 administrator-challenge workflow continues failing.

## AETHER-499 implementation

`journal.py` provides a local append-only, canonical JSONL SHA-256 journal for transaction tickets, which bind a challenge identity, original ZIP SHA-256, frozen historical head SHA-256 and separately signed receipt commitment SHA-256. Each transaction appends an explicit `PREPARE` event, `fsync`s it, then appends a matching `COMMIT` event and `fsync`s again. Every event binds its immutable index, previous event hash, transaction identity and new digest. Cooperative concurrent writers are serialized by `flock` and rejected by expected committed count and prior frozen tip comparisons.

An interrupted writer may leave a fully durable unmatched `PREPARE`. This is intentionally **not rolled back**. The next replay identifies the pending event as `ORPHANED_PREPARE_RECOVERY_QUARANTINE_HOLD` and forbids all new append transactions while preserving historical bytes. An incomplete final line, reordered index, altered ancestry, unknown transaction marker, duplicate challenge or commit without a matching prepare also fails closed.

The journal does not rewrite an orphaned `PREPARE` into a committed transaction, delete it, or automatically authorize recovery. It is a **two-record durable journal, not an atomic transaction**: a crash between the records is a retained quarantine state. File owner control, advisory lock bypass, directory metadata durability and physical power-loss behavior remain outside the simulated qualification. Rollback is detectable only when a trustworthy historic tip or committed count survives independently. The supplied expected tip is not itself independently authenticated.

## Adversarial qualification

25 authored regression cases: empty replay, completed two-event transaction, reopen, two successive transactions, consumed challenge replay, stale head and commit-count rejection, deliberate interruption after PREPARE, strict orphan quarantine with no repair, missing expected tip, bad evidence ticket, partial record, blank line, malformed JSON, index fork, SHA-256 parent fork, mutated signed receipt digest, COMMIT without PREPARE, mismatched externally asserted tip/count, deleted ledger detected with a held tip, rollback invisible without a held tip, unavailable directory, deterministic replay, and nested prepare refusal.

Workflow `.github/workflows/aether499-journal.yml` checks the 25 synthetic cases and authority HOLD. No independently retained external archive or original AETHER-444 ZIP is obtained. Hosted status must be confirmed on the exact final commit.

```yaml
AETHER_498_ORIGINAL_HOSTED: FAIL
AETHER_498_CORRECTED_HOSTED: PASS
AETHER_499_SOURCE: COMMITTED
AETHER_499_ADVERSARIAL_CASES: AUTHORED_25
AETHER_499_HOSTED: UNVERIFIED_AT_AUTHORING

DURABLE_PREPARE_AND_COMMIT: IMPLEMENTED
COOPERATIVE_WRITER_LOCK: IMPLEMENTED
CRASH_ORPHAN_QUARANTINE: IMPLEMENTED
AUTOMATIC_HISTORY_REPAIR: REFUSED
INDEPENDENT_FROZEN_TIP_CUSTODY: NOT_ESTABLISHED
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-500

**Independent Committed-Tip Receipt, Cross-Process Crash Recovery Refusal & Dual-Custodian Journal Convergence.** Bind the journal to separately signed tip receipts from two claimed custody domains and refuse silent repair of orphaned prepares or competing transaction orders. Independently retained finality remains unverified unless actually observed from independently controlled administrators.

### Seed poem · 3 / 6 / 9

*The past preserves the unfinished preparation beside every completed transaction.*

*The present refuses to rewrite the interruption as a successful inheritance.*

*The future accepts finality only where custody survives beyond the journal's own keeper.*

**Hegemonic. Diodic. Temporal.**
