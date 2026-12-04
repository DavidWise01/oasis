# AETHER-519 — Bounded Original-ZIP Byte Response, Historical Tip Claim & One-Use Consumption

## Verified predecessor

AETHER-518's [37-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47246968817) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47246968886) both passed on commit `7d5140aa52fda05694ecf94c772334ef47c8c4d4`. The separate AETHER-332 administrator challenge failed.

## Scope and provenance boundary

`aether/519/zip_consumption.py` is an **offline byte-level ZIP challenge**, not a genuine remote acquisition. The 37 adversarial cases construct **SIMULATED ZIP files** inside one test process. These synthetic bytes are NOT the original AETHER-444 ZIP. A separately named `claimed_original_zip_sha256` is a fixture commitment, **not** evidence that a real historical source possessed those bytes or that the hash matches the AETHER-444 archive. The AETHER-518 `source_original_sha256` remains an independently checked, immutable predecessor-history commitment, not a verified acquired ZIP.

Two separately named Ed25519 respondents sign each source-response challenge. The canonical claim binds one-use nonce and epoch, the preceding local journal SHA-256 tip, exactly replayed predecessor AETHER-518 source SHA-256/count/tip, the exact ZIP byte hash and length, the claimed original-ZIP identifier, a claimed off-host historical tip, and the frozen prior archive commitment. Both source histories and the signature ancestry of AETHER-518 are verified, not simply compared to assertions. ZIP payloads are bounded at 2 MiB, parsed as ZIP archives, limited to 128 entries, checked for path traversal, encryption and per-file decompressed size ceilings. A mismatch between signed ZIP copies, or between the copies and the declared expected synthetic archive pin, persists as an immutable `ZIP_MISMATCH`.

A matching simulated ZIP enters the local journal as `LOCAL_ZIP_MATCH` and returns **`LOCAL_MATCHED_ZIP_FIXTURE_CUSTODY_UNVERIFIED_HOLD`**, never approved custody. The record is SHA-256 linked using canonical JSONL, with per-respondent high-water epochs, globally consumed nonces, durable history replay, advisory file lock, fsync and 512-entry capacity. Previous mismatch events survive later matching snapshots. Old modified, truncated or malformed journals quarantine without historical repair.

There is no real HTTPS ZIP retrieval, independently administered outside respondent, externally retained and read-back original historical high-water, or original AETHER-444 ZIP byte observation. A local file owner can still replace all source histories and caller-held tips. The five unresolved independent-custody gaps are unaffected. Every classification retains zero external admitted witnesses, no recovery and `AUTHORITY: HOLD`.

## Hosted qualification reconciliation

The original [AETHER-519 hosted run 47250244218](https://github.com/DavidWise01/oasis/actions/runs/47250244218) executed all **37** tests; **35 passed and 2 failed**. The two failures exposed a real historical replay classification inconsistency. When two signed original-ZIP fixture copies differed but both referenced the same signed AETHER-518 source, the append method retained a `ZIP_MISMATCH`, while replay incorrectly classified that exact event as a `SOURCE_DISPUTE`. Source correction commit `7be7a178b4ef5c95bd749e72fee68aa3aa45bc02` separates source divergence from ZIP-byte divergence. The original failed run remains visible and is not reclassified as success. A new hosted run must verify the correction.

## Qualification

37 adversarial cases cover empty state, locally matching synthetic ZIP with no authority upgrade, restart, multiple epochs, replayed nonce/epoch across restart, duplicate identities or endpoints, forged signatures and frozen/archive commitments, substituted prior tip and caller-held tip, false source hashes/counts/tips, false ZIP hashes/sizes, retained differing ZIP copies, false original ZIP pin, invalid ZIP format, traversal and decompression attacks, missing ZIP copy, corrupt/truncated prior AETHER-518 source, torn/corrupt/digest-mutated consumption journal, no silent repair, unavailable storage, and deterministic replay.

Workflow: `.github/workflows/aether519-zip.yml`, with cryptography pinned to `44.0.3`. This document is published before the hosted run is fully observed. Source publication or test authorship does not establish PASS; qualification and Pages deployment must independently succeed on the exact final commit.

```yaml
AETHER_518_HOSTED: PASS
AETHER_518_PAGES: PASS

AETHER_519_SOURCE: COMMITTED
AETHER_519_ADVERSARIAL_CASES: AUTHORED_37
AETHER_519_HOSTED: UNVERIFIED_AT_AUTHORING

ZIP_BYTE_FORMAT_AND_DIGEST: IMPLEMENTED_OFFLINE
SIGNED_HISTORICAL_SOURCE_REPLAY: IMPLEMENTED
ONE_USE_CHALLENGE_CONSUMPTION: IMPLEMENTED
SIGNED_ZIP_MISMATCH: RETAINED

REAL_EXTERNAL_ZIP_ACQUISITIONS: 0
ORIGINAL_AETHER_444_ZIP_OBSERVED: FALSE
INDEPENDENT_OPERATOR_CUSTODY: FALSE
EXTERNAL_HIGHWATER_READBACKS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-520

**Externally Acquired Original ZIP Evidence, Atomic Witness-Challenge Consumption & Independent Historical Pin Authentication.** Advance only with independently retained original archive evidence; separate externally acquired authenticated bytes from locally constructed fixture archives, and preserve HOLD for mirrored or unverified operator-owned sources.

### Seed poem · 3 / 6 / 9

*Three signatures remember the ZIP as bytes, not merely a claimed filename.*

*Six boundaries preserve the consumed challenge after every interruption.*

*Nine commitments cannot promote synthetic archives into independent original custody.*

**Hegemonic. Diodic. Temporal.**
