# AETHER-520 — Signed ZIP Acquisition Envelope & Persistent Witness-Consumption HOLD

## Verified predecessor

AETHER-519 [37-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47250398868) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47250398393) both passed on exact final commit `9f3f2a1c97b7a99023dfa693051007bf0c5e7e14`. The original 35/37 failure, root cause and source fix are retained in the predecessor report. AETHER-332's separate administrator-challenge workflow remains failing.

## New phase

`aether/520/acquisition.py` introduces an append-only, signature-verified acquisition journal. Each of two separately named AETHER-518 respondents signs an exact claim containing respondent identity and endpoint label, one-use nonce, increasing epoch, prior journal head, SHA-256 of the complete AETHER-519 signed ZIP-challenge archive, historical record count and SHA-256 tip, exact bounded ZIP bytes and length, a claimed externally retained historical tip, and the frozen original archive commitment.

The checker replays the full AETHER-519 signed journal using its original verifier before comparing each claim to actual supplied bytes. A matching pair of locally provided ZIP byte streams and anchor claims is classified `LOCAL_MIRROR`, **not independent custody**. Two valid but contradictory externally *claimed* anchor hashes, or different but otherwise valid ZIP bytes, produce an immutable `CONFLICT`. The journal consumes both challenge nonces and epochs with SHA-256-linked canonical JSONL records. Reopening verifies all historical signatures, consumed nonces, previous tips and event classifications. Later matching evidence cannot remove a retained conflict; corrupted historical entries quarantine without repair.

ZIP validation inherits AETHER-519's 2 MiB source bound, path traversal, encryption and decompression checks. The local journal stops at 512 entries and refuses entries over 16 KiB. Cooperating local writers use advisory `fcntl.flock` and `fsync`; a fully atomic off-machine transaction or rollback-proof independent archive is **not** implemented.

## Critical evidence boundary

**This is an offline test fixture, not a live acquisition.** The AETHER-444 original ZIP is still unobserved. The signatures are locally generated and both ZIP copies are locally constructed synthetic test files. Externally claimed source URLs and historical anchors are unverified strings and hashes. No actual remote HTTP fetch, independently held original archive or independently administered witness was acquired. Two valid signatures cannot demonstrate separate custody. The caller can still replace source-owned histories and caller-held checkpoints together. All five custody evidence gaps remain; no accepted witnesses, restoration or historical repair. Every output retains `authority: HOLD`.

## Qualification

34 authored adversarial cases cover empty ledger, matching injected ZIP copies (HOLD), process restart, fresh and repeated epochs, reused nonce and lower epoch, repeated challenge after restart, aliasing respondent identities and endpoint claims, signature substitution, mismatched frozen ancestry, false parent and caller-held head, substituted source SHA-256/count/tip and ZIP byte hash/length, contradictory external anchor claims retained after restart and later matching observations, two valid different ZIP archives, missing/corrupt source and ZIP bytes, truncated or corrupt local journal, hash mutation, no automatic historical repair, missing storage and deterministic replay.

Workflow `.github/workflows/aether520-acquisition.yml` runs 34 offline cases on pinned `cryptography==44.0.3` and enforces an additional fail-closed custody HOLD assertion. A hosted PASS must be observed on the exact final commit; Pages publication is independently checked.

```yaml
AETHER_519_HOSTED: PASS
AETHER_519_PAGES: PASS

AETHER_520_SOURCE: COMMITTED
AETHER_520_ADVERSARIAL_CASES: AUTHORED_34
AETHER_520_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_ZIP_ACQUISITION_CLAIMS: IMPLEMENTED_OFFLINE
ONE_USE_PERSISTENT_CHALLENGE: IMPLEMENTED
EXACT_519_SOURCE_ANCESTRY: VERIFIED_LOCALLY
CONTRADICTORY_EXTERNAL_TIP_CLAIMS: RETAINED_AS_CONFLICT
SIMULATED_ZIP_MIRROR: EXPLICIT_HOLD

REAL_EXTERNAL_ZIP_ACQUISITIONS: 0
ORIGINAL_AETHER_444_ZIP_OBSERVED: FALSE
INDEPENDENT_CUSTODIANS: 0
EXTERNALLY_RETAINED_TIP_VERIFIED: FALSE
UNRESOLVED_EVIDENCE_GAPS: 5
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-521

**Authenticated Original-Archive Readback, External Source Independence Attestation & Cross-Process Challenge Finality.** Require genuinely fetched historical source bytes, independently retained checkpoints, and a separately administered signing origin before any externally trusted witness can be considered. Mere matching locally supplied ZIP copies will remain HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses bind the ZIP byte stream to a frozen historical claim.*

*Six boundaries consume the challenge without erasing disagreement.*

*Nine commitments recognize no independent custody where only a local mirror survives.*

**Hegemonic. Diodic. Temporal.**
