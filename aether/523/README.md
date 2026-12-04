# AETHER-523 — Independent Source Attestation Claims, Enrollment Continuity & Off-Host Finality HOLD

## Qualified predecessor

AETHER-522's exact-final-commit [37-case qualification](https://github.com/DavidWise01/oasis/actions/runs/47258329605) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47258329542) passed on commit `a5ede7431cdb2eaea15f3c2498c39f137140342f`. Its initial 37-test fixture-class-identity failure and correction remain preserved. The separate AETHER-332 administrator challenge continues to fail.

## Implemented AETHER-523 boundary

`aether/523/collection523.py` creates a bounded, append-only, Ed25519-signed source-collection journal, preserving the complete AETHER-522 historical high-water ancestry. Two separately enrolled collector keys must have distinct identities, claimed domains and public keys; they may not reuse source custodian key identities. The locally claimed endpoint labels are also required to differ.

Each signed claim binds the local historical journal's exact previous SHA-256 tip, monotonic epoch, one-use nonce, entire supplied AETHER-522 source bytes SHA-256 and length, signed source record count and head, inherited number of signed disputes, claimed historical anchor, original AETHER-444 ZIP identifier and frozen historical commitment. Both copies undergo full historical AETHER-522 signature and journal ancestry replay before any entry is recorded. Replayed/older nonces and epochs, stale caller-held tips, forked parent, falsified source bytes, corrupt or truncated source, incompatible operator enrollment, and broken historical prefix are rejected.

Matching source and anchor claims are explicitly recorded as `MIRROR` and classified `SIMULATED_COLLECTION_MIRROR_CUSTODY_UNPROVEN_HOLD`. Conflicting source or high-water claims remain durably recorded as `DISPUTE` after restart and after a later matching sample; no historic dispute is rewritten into parity. Canonical JSONL uses index, parent SHA-256, signed claims and event SHA-256, with cooperating local writer flock/fsync, 512-record ceiling, 16-KiB per-record and 8-MiB raw source limit. A Linux two-process adversarial test verifies that only one writer can consume a shared expected-tip challenge; this is **not** cross-machine atomic finality.

## Verification boundary

**There is no network acquisition in this phase.** Both collector private keys and both source readback copies are generated or retained in one test process. Endpoint names, claimed domains and high-water digests are source-owned declarations rather than independently authenticated off-host observations. The original AETHER-444 ZIP remains unobserved. No independent custodian administration, remote source retrieval, external tip witness or distributed finality is demonstrated. A local filesystem administrator can still coherently roll back all local copies and expected heads.

No path authorizes original-archive restoration or historical repair. Every output has `authority: HOLD`, zero independent witnesses and five unresolved evidence gaps.

## Qualification

37 authored adversarial tests cover enrollment and signatures, two-operator mirror, fresh/older/replayed epochs and nonces after restart, cloned identities/keys/domains/endpoint claims, frozen/original commitment substitution, malicious prior head, bad source hash/length/count/tip, conflicting anchors retained across restarts and later mirrors, population growth/rollback, corrupted or truncated input sources, missing copies, torn or tampered local record history, nonrepair, storage errors, deterministic restart, prior-custodian identity re-enrollment, and a two-process single-use challenge race.

Workflow `.github/workflows/aether523-collection.yml` pins `cryptography==44.0.3`, runs the 37 cases, then asserts the unaltered HOLD invariant. Hosted and Pages results are separate; their successful execution on the final commit is needed before declaring PASS.

```yaml
AETHER_522_HOSTED: PASS
AETHER_522_PAGES: PASS
AETHER_523_SOURCE: COMMITTED
AETHER_523_TESTS: AUTHORED_37
AETHER_523_HOSTED: UNVERIFIED_AT_AUTHORING

SOURCE_ATTESTATION: SIGNED_LOCAL
COLLECTOR_ENROLLMENT_SEPARATION: LOCAL
PERSISTENT_NONCE_CONSUMPTION: IMPLEMENTED
SIGNED_DISPUTE_RETENTION: IMPLEMENTED
CROSS_PROCESS_SINGLE_USE: AUTHORED_REGRESSION

REAL_EXTERNAL_SOURCE_ACQUISITIONS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_ADMINISTRATIVE_CUSTODY: FALSE
EXTERNAL_HIGHWATER_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-524

**Externally Retained High-Water Manifest, Operator-Scoped Acquisition Witness & Original Archive Custody Challenge.** Establish an authenticated independently operated acquisition channel and externally retained historic source fingerprint, requiring an actually acquired original ZIP rather than locally signed source mirrors. Preserve HOLD until these observations exist.

### Seed poem · 3 / 6 / 9

*Three witnesses preserve the keeper behind every historical source.*

*Six boundaries consume the challenge without surrendering the original ancestry.*

*Nine commitments refuse finality while claimed independence remains a local signature.*

**Hegemonic. Diodic. Temporal.**
