# AETHER-522 — High-Water Acquisition Proof, Custodian Separation & One-Use Receipt

## Verified predecessor

AETHER-521's exact-final-commit [38-test GitHub Actions qualification](https://github.com/DavidWise01/oasis/actions/runs/47253995044) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47253995107) passed at commit `cf215d2a8a8b1289d5a8663854295cec5f7c532d`. Its initial 36/38 run remains documented as a failed fixture-construction attempt. The separate AETHER-332 administrator-challenge workflow has failed independently.

## New historical boundary

`aether/522/highwater.py` adds a two-custodian signed, append-only, SHA-256-ancestral high-water challenge journal over exact AETHER-521 signed history. Newly enrolled Ed25519 custodian identities, domains and public keys cannot duplicate one another or any frozen AETHER-521 keeper identity/key.

Each signed high-water claim binds its custodian, claimed endpoint, one-use nonce, monotonically increasing epoch, exact preceding AETHER-522 journal tip, entire supplied AETHER-521 raw byte SHA-256, source record count/tip, inherited conflict count, a claimed externally retained high-water tip, and frozen and original ZIP identities.

Admission replays **each** supplied AETHER-521 source via that phase's complete signed ancestry scanner. It verifies that claimed source bytes, count, head and historical disagreements agree with actual supplied records. Identical signed source/high-water claims classify `MIRROR`, explicitly **not** independent custody. Contradictory signed high-water or source claims become immutable `DISPUTE` events that remain visible through restarts and subsequent matches. A later matching population cannot remove the previously retained original signed source prefix, and a shorter population is rejected. Replayed epochs/nonces and stale expected tips cannot produce two successful commits.

The implementation retains canonical JSONL records under a 512-entry, 16 KiB per-entry ceiling and an 8 MiB source ceiling. Cooperating processes use advisory `fcntl.flock` and fsync. A Linux two-process race regression checks that one signed challenge can commit at most once to a shared local journal; this **does not** prove cross-machine atomic finality.

## Provenance boundary

**Both signing-key pairs and both historical source copies are caller-supplied fixtures under common local administration.** Claimed off-host endpoints and signed SHA-256 values are not remote readbacks, nor externally retained authenticated high-water evidence. No original AETHER-444 ZIP was independently acquired, and separate genuine administrative custody was not demonstrated. Historical ancestry is locally preserved, but a shared filesystem owner retaining all journal copies and expected-tip values can replace them coherently.

There is no network acquisition or external-custodian grant in this stage. All outcomes retain `authority: HOLD`, zero admitted witnesses, five unresolved independent provenance gaps, and neither automatic recovery nor historical repair.

## Hosted failure reconciliation

The first [AETHER-522 hosted qualification 47258204488](https://github.com/DavidWise01/oasis/actions/runs/47258204488) failed at fixture setup for all 37 cases, before any new verdict could be tested. AETHER-521's historical `Keeper` class had been loaded under `aether521_readback_impl` by its original test suite, whereas the new verifier separately imported the identical source under `aether521_frozen_source`. Python consequently treated the classes as distinct despite identical bytes and enrollment commitments. Corrective commit `9a2764a6e0d108d657694c9d34e1041bafd96932` reuses the original module identity when present and loads that same identity otherwise. The failed CI execution remains preserved; only a separate successful hosted replay can qualify this phase.

## Qualification

37 authored cases test initial and successive signed high-water mirrors, deterministic restart, epoch and challenge-nonce replay, cloned endpoints and identities, signature and archive substitution, signed prior-tip and expected-tip mismatch, altered source SHA/count/tip/disputes, contradictory externally claimed high-water retained after restart and later parity, exact ancestor growth and rollback, corrupted/truncated source and local ledger, digest tampering, no silent historical repair, missing storage, cloned new custodian signing key, historical prior-keeper re-enrollment, and two-process single-use challenge consumption.

Workflow: `.github/workflows/aether522-highwater.yml` with pinned `cryptography==44.0.3`. Completed hosted CI and Pages on the **exact final commit** must be separately observed.

```yaml
AETHER_521_HOSTED: PASS
AETHER_521_PAGES: PASS
AETHER_522_SOURCE: COMMITTED
AETHER_522_ADVERSARIAL_CASES: AUTHORED_37
AETHER_522_HOSTED: UNVERIFIED_AT_AUTHORING

INDEPENDENT_HIGHWATER_CLAIMS: SIGNATURES_VERIFIED_OFFLINE
CUSTODIAN_KEY_SEPARATION: QUALIFIED_LOCALLY
SIGNED_HISTORICAL_SOURCE_REPLAY: IMPLEMENTED
ONE_USE_CHALLENGE: COOPERATING_LOCAL_PROCESSES
CONFLICTED_CUSTODY_CLAIMS: RETAINED_AS_DISPUTE

ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_HIGHWATER_READBACKS: 0
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-523

**Independently Collected Source Attestation, Persistent Operator Enrollment Authentication & Off-Host Challenge Finality.** Replace claimed remote endpoints with actual independently administered acquisition and immutable prior historical anchors. Reject any operator who can control every source and its expected high-water in one custody domain. Until live independent original ZIP and history are observed, preserve HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses preserve the original source through each claimed keeper.*

*Six boundaries consume the same challenge only once, even across competing processes.*

*Nine commitments refuse authority until high-water survives outside its origin.*

**Hegemonic. Diodic. Temporal.**
