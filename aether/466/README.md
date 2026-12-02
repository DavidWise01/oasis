# AETHER-466-RS — Crash-Window Recovery, WAL Failure Injection & Separate-Process Readback

## Original predecessor

The final AETHER-465 [GitHub Actions run 46930641440](https://github.com/DavidWise01/oasis/actions/runs/46930641440) passed. The retained original `transaction.json` is in artifact `15633242795`, ZIP SHA-256 `6a4fd9fe4760d06badad02bac9c83f98214129b1dd856b6d64877d6c6cb968bd`. Its original classification was `LOCAL_TRANSACTION_HISTORY_VALID_HOLD`, with zero quarantine proposals and zero accepted external witnesses.

## New bounded recovery suite

`aether/466/recover.py` exercises actual SQLite WAL transactions from the prior AETHER-465 engine and launches separate Python processes to inspect recovery evidence. Two subprocess crash windows call `os._exit(77)`: before a database COMMIT, and immediately after COMMIT. The expected observations are: uncommitted insert absent after restart, committed insert present after restart. Each readback validates SQLite quick-check, the original manifest/registry anchor and every quarantine hash-chain edge.

The `test_recover.py` suite also injects a write failure using an SQLite trigger that aborts insert, tests explicit rollback, stores a real stale-head conflict and verifies it after restart, checks idempotent recovery and corruption rejection, and requires zero accepted external witnesses.

There are **12 authored regression test cases**. The hosted job runs them, independently reacquires the exact original AETHER-465 receipt with pinned ZIP digest, establishes a fresh local database and verifies a separate-process readback. The hosted output is a bounded JSON HOLD receipt; the local SQLite file is intentionally not uploaded as a source of independent archival authority.

**Verification boundary:** A passed crash test shows recovery under these injected process-exit scenarios, not a power-cut or disk-controller failure. `PRAGMA synchronous=FULL` is configuration, not proof of physical persistence. SQLite's local serialization is not distributed atomicity. No external custodian, trusted timestamp or second custody domain has been observed.

## Next natural bound — AETHER-467

Qualify cross-process repeated acquisition of the AETHER-466 receipt, externally anchored source records and durable conflict evidence; classify unobserved off-machine custody as HOLD and preserve original historical artifacts without repair.

```yaml
AETHER_465_FINAL_HOSTED: PASS
AETHER_466_REGRESSION_TESTS: AUTHORED_12
WAL_CRASH_WINDOWS: BEFORE_AND_AFTER_COMMIT
SEPARATE_PROCESS_READBACK: REQUIRED
ACCEPTED_EXTERNAL_WITNESSES: 0
INDEPENDENT_CUSTODY_DOMAINS: 1
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past records the committed boundary.

The present distinguishes a crash from durable continuation.

The future inherits only independently reproduced history, without granting unseen custody.
