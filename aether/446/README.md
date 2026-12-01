# AETHER-446-RS — Archived AETHER-445 vs Fresh Original AETHER-444 Byte Reacquisition

**Local regression:** 16/16 PASS.
**Exact Git blob parity with executed source:** 2/2 MATCH.
**Original hosted Actions runs and ZIPs:** UNOBSERVED.
**Authority:** HOLD.

## The new evidence gate

The original AETHER-445 final source commit is `e7f0fc8d282d493882e82d5f33af2f86cb04dd8c`. Its `source-diagnostic-receipt` job may upload `aether445-original444-diagnostic-receipt-hold`, which contains a report about the AETHER-444 original ZIP and JSON. Such a report is not independent evidence of AETHER-444 execution.

AETHER-446 requires the **original AETHER-445 run ID, attempt-specific job, run-owned unexpired artifact ZIP and its single bounded `diagnostic.json` member**. It validates the archived source report's immutable HOLD fields, original AETHER-444 run/attempt/job/artifact IDs, original AETHER-444 ZIP SHA-256, uncompressed JSON SHA-256 and inner diagnostic classification. It then uses the unchanged frozen AETHER-445 verifier to **download the original AETHER-444 ZIP again** and compare the two independently-in-time GitHub-domain observations.

A perfect comparison produces only `GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD`. It records the 445 archive/member hashes, 444 original ZIP/member hashes and source IDs, while retaining `distinct_custody_domains=1` and `independent_original_444_custody=false`. This is a **fresh API reread inside one provider**, not independent custody, trusted timestamp, historical finality or physical authorization.

Source unavailability, mismatched original bytes, different run identities, changed inner classifications and forged HOLD fields are refused. Original phases AETHER-361–445 are not modified.

## Executed local qualification

```sh
python3 -m unittest discover -s aether/446 -p 'test_*.py' -v
```

**16/16 PASS.** Tests used locally constructed ZIP archives and deliberate mutations: successful fixture comparison, single custody domain, unavailable run/ZIP/fresh source, substituted pinned commit or attempt, artifact owner fork, additional ZIP entry, forged authority, changed original ZIP or JSON hash, changed original job identity or inner diagnosis, custody false and historical finality false.

The exact local executed bytes were compared against GitHub after publishing:
- `aether/446/reconcile.py`: `3c38c48b9398d9775a8ef87035ec1abf88e30d83`
- `aether/446/test_reconcile.py`: `a43bd044ae8156a3ef24c544891e9d85491623fc`

## Hosted workflow and limitation

`.github/workflows/aether446-reconcile.yml` executes the committed 16 tests, discovers the exact pinned AETHER-445 source run or accepts its run ID, retrieves the original 445 job/artifact ZIP, and calls the frozen AETHER-445 live source verifier to reacquire the original AETHER-444 bytes. It archives a concise JSON-only HOLD receipt without uploading raw original ZIPs.

At publication, no genuine hosted AETHER-445 run or AETHER-444 ZIP had been observed through the available connection. The GitHub connector's commit-run lookup is PR-associated and does not prove that a push workflow ran or did not run. A committed workflow is not execution evidence.

## Next — AETHER-447-RS

Prioritize obtaining a genuine AETHER-446 run ID and original archive receipt. If the registration or API remains unavailable, report the exact access/permission or pagination blocker. If bytes are actually reacquired, distinguish same-domain requery from externally retained independent custody before considering further finality.
