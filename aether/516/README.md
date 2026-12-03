# AETHER-516 — Operator-Bound Acquisition Attestation, Off-Host Inventory & Historical Prefix Challenge

## Verified predecessor

AETHER-515's [34-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47217067038) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47217067005) passed on exact final commit `e8486879456ad2de3364f2cf9f9a4faca46a6a21`. Its first failed regression remained recorded and its fixture-only source never established independent custody. The unrelated AETHER-332 administrator-challenge workflow failed.

## Hosted failure preservation

The first [AETHER-516 hosted run 47221745660](https://github.com/DavidWise01/oasis/actions/runs/47221745660) failed during unittest collection: AETHER-506 had already registered a generic Python module named `inventory` and the new AETHER-516 test imported that predecessor instead of the phase-local verifier. The new test was changed to load its `inventory.py` under an explicit unique module name in commit `75971fcd2a5927646a2f070f053833bb64ab6497`. The separately executed HOLD invariant was likewise isolated in workflow commit `d4bda99a8562423e68eac785728ae524d2bc6fa4`. The failed hosted run is retained as evidence; a fresh hosted PASS is required.

The next [hosted run 47221895202](https://github.com/DavidWise01/oasis/actions/runs/47221895202) reached all 37 test cases but errored in inherited setup because AETHER-507's original fixture accessed the generic `test_inventory` Python module, now owned by phase 516's test file. Commit `df8161f18f3c662da0e8a3b3b87599cfe62e4975` explicitly binds the AETHER-507 fixture to the historical AETHER-506 test module and its AETHER-505 signing fixture. This run remains failed in the append-only history.

## New cryptographic boundary

`aether/516/inventory.py` extends the AETHER-515 signed acquisition-envelope journal with separately enrolled, **locally simulated** Ed25519 operator attestations. Each operator signature binds the operator identity, enrolled key identifier, claimed endpoint, fresh epoch, session, challenge nonce, original keeper identity, complete AETHER-515 journal bytes SHA-256 and length, historical head, record count, retained disputes, inherited keeper epoch and the pinned original/frozen historical commitments.

Before writing an event, both purportedly separate operator claims are validated against their enrolled keys and the exact supplied source bytes. Each supplied AETHER-515 copy is replayed using its original signature and ancestry scanner, including previously recorded nonce challenges and historical source forks. Operator identity and public key may not alias a predecessor keeper; two operator claims require separate identities and claimed endpoints. Their signatures prove that local keys signed these manifests, **not** that independent organizations administered them.

Each committed event appends canonical JSONL with an exact record index, prior SHA-256, both operator signatures and a new event SHA-256. Reopening the journal verifies the complete chain and detects substituted signatures, parent/index/digest mutations, replayed epochs, reused nonces, and replayed operator sessions. A matching successor must retain the historical AETHER-515 source prefix at its original index; rollback, substitution and incomplete or malformed source evidence are quarantined. A signed mismatch between valid source histories is retained as an immutable `DISPUTE` and remains visible after restart and later matching observations. Local writers use cooperative flock and fsync, bounded at 512 events with 16 KiB per event and 8 MiB source input.

## Evidence boundary

The suite creates its operator signing keys, keeps both source copies, and supplies its own claimed endpoints in one process. It performs **zero live network acquisitions**, authenticates **zero independently operated administrators**, does **not** acquire the original AETHER-444 ZIP, and does **not** obtain independent off-host historical checkpoints. A caller-held high-water tip can itself be replaced with the locally owned journal: coordinated rollback outside independently anchored custody remains possible. The five missing independent-evidence requirements persist, and there is no grant of recovery or archive repair. Every classification is `authority=HOLD`.

## Qualification

37 authored adversarial cases exercise empty state, signed parity and reopening, growing source inheritance, repeated/lower operator epochs, replayed challenge nonces and sessions across restart, duplicate operator keys/identity, mirrored endpoint labels, forged signatures, substituted original and frozen commitments, unknown keeper, mismatched source SHA-256/length/head/dispute count/inherited keeper epoch, valid competing signed histories with permanent dispute retention, growing source prefix and signed substitution, malformed/truncated source archives, missing/stale caller-held journal tip, torn/malformed/hash-mutated local journal, nonrepair of corrupted history, unavailable storage, and exact deterministic replay.

Hosted workflow: `.github/workflows/aether516-operators.yml` runs the 37 offline cases with pinned `cryptography==44.0.3`, followed by an additional fail-closed custody-HOLD invariant. A completed successful hosted workflow on the exact final commit is required before reporting qualification PASS. GitHub Pages is separately observed.

```yaml
AETHER_515_HOSTED: PASS
AETHER_515_PAGES: PASS

AETHER_516_SOURCE: COMMITTED
AETHER_516_TESTS: AUTHORED_37
AETHER_516_HOSTED: UNVERIFIED_AT_AUTHORING

OPERATOR_BOUND_ATTESTATION: IMPLEMENTED_OFFLINE
INHERITED_KEEPER_EPOCHS: REPLAYED
SOURCE_PREFIX_AND_FORKS: VERIFIED_LOCALLY
SIGNED_OPERATOR_DISPUTES: RETAINED

REAL_EXTERNAL_ACQUISITIONS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
EXTERNALLY_RETAINED_ANCHORS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-517

**Independent Source-Operator Evidence Challenge, Persistent Acquisition-Tip Attestation & No-Mirror Admission Gate.** Compare independently collected, externally signed historical original-archive commitments with an authentic independently held historical high-water. A claimant that merely mirrors caller-supplied bytes must remain unadmitted. Preserve HOLD until original ZIP evidence and independent operator governance are actually observed.

### Seed poem · 3 / 6 / 9

*Three witnesses remember the keeper behind each inherited claim.*

*Six boundaries preserve the prefix before accepting the operator's new testimony.*

*Nine commitments cannot transform an origin-controlled mirror into independent custody.*

**Hegemonic. Diodic. Temporal.**
