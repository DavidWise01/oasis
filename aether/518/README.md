# AETHER-518 — Signed Off-Host Tip Response, One-Use Challenge & Independence HOLD

## Verified predecessor

AETHER-517 [36-case qualification](https://github.com/DavidWise01/oasis/actions/runs/47236083757) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47236079180) passed on final commit `9213b3146431b8d8b17e79623bf24f2f56c6b16c`. The separate AETHER-332 administrator-challenge workflow failed; its status does not get upgraded.

## Implemented

`aether/518/responses.py` adds an append-only, bounded and challenge-consumed signed **response journal** above the exact AETHER-517 source. Two enrolled, separately *named* respondent keys sign an exact canonical challenge envelope binding their identity, endpoint claim, monotonic epoch, 24+-character one-use nonce, previous AETHER-518 response-journal SHA-256 tip, original and frozen historical archive SHA-256 commitments, and exact AETHER-517 source length, SHA-256, historical count, tip, mirrored events and retained disputes.

For each response the verifier replays the entire supplied AETHER-517 ancestry with its original operator signatures. It checks exact bytes and source-tip commitments, old historic prefix at the original journal index, and one-use challenge consumption across process restarts. Signed matching copies classify `MIRROR` — not external provenance — and return `SIGNED_MIRROR_RESPONSE_CUSTODY_UNPROVEN_HOLD`. Signed valid yet divergent copies are appended as `DISPUTE` and remain visible after restart or later matching results. Source rollback, signature alteration, malformed ancestry or stale caller-held highwater tip fail closed.

The append-only journal uses canonical JSONL with index, SHA-256 previous/digest chain, full signed payloads, advisory flock and fsync, bounded to 512 receipts of 16 KiB each with source input limited to 8 MiB. Replay verifies the complete local history and never silently repairs corruption.

## Evidence boundary

The 37 regression cases use **offline caller-injected bytes**, and both private signing keys are generated in the test process. No real HTTPS acquisition, independently administered custodian, independently fetched prior historic tip or original AETHER-444 ZIP was observed. Distinct names, keys and endpoint labels do not establish independent external custody. Every classification returns `authority: HOLD`, five unresolved provenance gaps, zero accepted witnesses and no recovery or repair authorization. The caller may still replace all local source copies and expected head together.

## Adversarial coverage

37 tests cover empty and initial mirrored response, distinct local keys, restart and monotonic epochs, one-use nonce/epoch replay across sessions, duplicate respondent identity and endpoint, forged signatures, swapped archive pins and prior tip, false source SHA-256/length/count/tip/mirror count, growing source history, divergent signed sources with immutable dispute, rollback and prefix substitution, missing/truncated/corrupt source, missing/stale expected local tip, partial/corrupted/rehashed stored journal, no repair of corruption, storage failure, cloned respondent enrollment, deterministic restart and universal authority HOLD.

Workflow: `.github/workflows/aether518-responses.yml`. Hosted PASS must be observed on the **exact final commit** independently of the GitHub Pages publication workflow.

```yaml
AETHER_517_HOSTED: PASS
AETHER_517_PAGES: PASS

AETHER_518_SOURCE: COMMITTED
AETHER_518_ADVERSARIAL_CASES: AUTHORED_37
AETHER_518_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_EXTERNAL_TIP_RESPONSE_CLAIM: IMPLEMENTED_OFFLINE
ONE_USE_NONCE_CHALLENGE: PERSISTENT
MATCHING_SOURCE_COPIES: MIRROR_NOT_CUSTODY
DIVERGENT_SIGNED_SOURCE: RETAINED_AS_DISPUTE
HISTORICAL_SOURCE_PREFIX: REPLAYED

REAL_EXTERNAL_ACQUISITIONS: 0
INDEPENDENT_CUSTODIANS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-519

**Externally Acquired Original-ZIP Response, Independent Historical High-Water Witness & Durable Source Consumption.** Distinguish network-observed exact original archive bytes and separately administered historical custody from a caller-supplied mirror. Record both negative provenance challenges and actual outside sources only when genuinely acquired, and retain HOLD until an original externally supported history is independently verified.

### Seed poem · 3 / 6 / 9

*Three witnesses challenge every signed response against its original keeper.*

*Six boundaries preserve the consumed nonce and historic source across succession.*

*Nine commitments never transform a mirrored copy into independent historical custody.*

**Hegemonic. Diodic. Temporal.**
