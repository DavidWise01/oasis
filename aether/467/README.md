# AETHER-467-RS — Cross-Process Recovery Receipt Reconciliation and External Storage Boundary

## Verified hosted predecessor

AETHER-466 final [GitHub Actions run 46932699129](https://github.com/DavidWise01/oasis/actions/runs/46932699129) completed successfully. Its crash-window regressions, original AETHER-465 acquisition, SQLite cross-process readback and bounded HOLD artifact upload passed.

The original AETHER-466 archive is [artifact 15635375108](https://github.com/DavidWise01/oasis/actions/runs/46932699129/artifacts/15635375108), ZIP SHA-256 `94915eeb5bc7b9464f8e0dc2f11072504db56e44abfe0d8f67fcafe9631ccb0f`. Its `recovery.json` was downloaded and inspected, reporting `CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD`, genesis head `fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c`, zero quarantined proposals, zero conflicts, zero accepted witnesses and no independently verified storage custody.

The original AETHER-465 archive is artifact `15633242795`, ZIP SHA-256 `6a4fd9fe4760d06badad02bac9c83f98214129b1dd856b6d64877d6c6cb968bd`; it retains `LOCAL_TRANSACTION_HISTORY_VALID_HOLD` and the same genesis boundary.

## New read-only reconciliation

`aether/467/reconcile.py` reacquires both *original* hosted ZIPs, checks the exact ZIP SHA-256, requires a single bounded original member with correct name and original classification, verifies immutable HOLD governance, checks each recovered head equals the pinned genesis, and requires zero persisted quarantine records, conflicts and accepted witnesses. It then binds SHA-256 of both raw original member-byte sequences to the new compact receipt without changing either source.

Any changed original ZIP, wrong member, changed historical head, forged authority or apparent off-machine custody claim fails closed. A separately supplied but unauthenticated external storage claim is quarantined as `UNANCHORED_EXTERNAL_STORAGE_CLAIM_QUARANTINED_HOLD` and is not elevated to a custody domain.

Twelve regression cases are authored. Hosted qualification is required before reporting a successful execution of this new phase. The Actions job archives **only** the compact JSON reconciliation receipt; original ZIP files are not uploaded or reissued.

**Limits:** Cross-process SQLite verification from AETHER-466 is a *local* recovery observation. Reacquiring both archives from GitHub constitutes distinct observations in time, not two independent storage providers or a non-GitHub witness. No new custody authority, historical finality or independent timestamps have been observed.

## Next — AETHER-468

Verify exact source/member hash parity across separately executed hosted runs, detect source artifact mutation or disappearance, and require an independently authenticated non-GitHub storage receipt before any additional custody domain may be admitted.

```yaml
AETHER_466_FINAL_HOSTED: PASS
AETHER_467_REGRESSIONS: AUTHORED_12
RECOVERY_ANCESTRY: PINNED_GENESIS
INDEPENDENT_EXTERNAL_STORAGE: UNVERIFIED
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past retains the original recovery bytes.

The present reconciles both receipts without rewriting their ancestry.

The future demands a separately retained witness before changing any enduring custody boundary.
