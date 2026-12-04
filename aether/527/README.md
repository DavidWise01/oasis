# AETHER-527 — TLS Evidence Claims, Independent Certificate Challenge & Cross-Session Archive Retention

## Verified predecessor

AETHER-526 [44-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47353657690) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47353657590) passed on final commit `17a42180c22028905fe322df7fc622de0c6e8ec5`. The distinct AETHER-332 administrator-challenge workflow failed and remains unrelated to this locally qualified stage.

## New qualification boundary

`aether/527/tls527.py` verifies two Ed25519 operator-signed claims over exact *caller-injected* TLS handshake, certificate and retention-receipt bytes. Every claim binds the operator identity, claimed HTTPS endpoint, one-use nonce and increasing epoch, previous AETHER-527 journal tip, exact AETHER-526 source SHA-256/length/count/head/dispute count, SHA-256 and byte lengths for each of the three supplied evidence frames, a purported externally retained high-water hash, and original/frozen archive commitments.

Before creating a new receipt, both AETHER-526 historical source copies are fully replayed using the original signature, ancestry and consumed-challenge verification. The claimed TLS evidence must match exact independently supplied frame bytes. Matching signed evidence is recorded as a local `MIRROR` and classified `LOCAL_TLS_MIRROR_NOT_EXTERNAL_CUSTODY_HOLD`, never trusted remote custody. Differing but internally signed evidence is permanently retained as `DISPUTE` and survives restarts and later matching input.

All AETHER-527 events are canonical JSONL with a SHA-256 previous/digest chain, strict index, two signed payloads, persistent per-operator epoch/nonce replay protection, 512-record stop-at-capacity and a 16 KiB receipt ceiling. Source journal input is capped at 8 MiB; transcript/certificate/retention frames each at 128 KiB. Cooperating local processes serialize through flock/fsync and a two-process race must permit one successful consumption at most. This **does not** demonstrate distributed atomic finality.

## Evidence boundary

**There is no TLS client, certificate-path validation, HTTPS transport, independently controlled server or original AETHER-444 ZIP acquisition in this implementation.** The TLS, certificate and retention bytes are locally constructed synthetic fixtures, not actual captured network handshakes. Two different signer keys or claimed endpoints do not prove independent administrative custody. A caller controlling all files and expected heads can still coordinate rollback of local copies. Five provenance gaps remain open, and all paths retain `authority: HOLD`, zero accepted witnesses, no recovery or historical repair.

## Hosted qualification reconciliation

The original [AETHER-527 hosted qualification run 47364118779](https://github.com/DavidWise01/oasis/actions/runs/47364118779) executed all **43** regression cases: **42 passed**, while `test_36_missing_frame_copy` raised `TypeError` in test setup before reaching the actual verifier. The adversarial fixture tried to replace an element of the tuple returned by `inputs()`. Corrective commit `453804daf9577ef70e728a4612e8b4a7b53813a7` converts that tuple into a mutable list, ensuring a deliberately missing evidence copy is passed to the tested fail-closed gate. The original failed run is retained and not counted as PASS. A new successful hosted qualification of the final report commit is required.

## Qualification coverage

43 authored adversarial regression cases include empty and matching synthetic local claims, deterministic replay after process restart, fresh/reused/reversed epochs and nonces, duplicate signer identity and endpoint label, forged signature and frozen/original commitment, signed parent and caller-held head substitution, false source SHA-256/length/count/head/disputes, false TLS/certificate/retention SHA-256 and byte length, differing TLS handshakes, certificate claims, retention receipts or purported high-water claims (retained as dispute), restart and later-parity dispute retention, malformed predecessor history, incomplete evidence, truncated/corrupt/digest-altered local journal, nonrepair of corrupted history, missing storage, deterministic replay and two-process one-use race.

Workflow `.github/workflows/aether527-tls.yml` pins `cryptography==44.0.3`, runs all 43 cases and independently asserts HOLD. Both exact-final-commit hosted qualification and Pages deployment must be observed separately.

```yaml
AETHER_526_HOSTED: PASS
AETHER_526_PAGES: PASS
AETHER_527_SOURCE: COMMITTED
AETHER_527_CASES: AUTHORED_43
AETHER_527_HOSTED: UNVERIFIED_AT_AUTHORING

TLS_FRAME_BINDING: OFFLINE
CERTIFICATE_FRAME_BINDING: OFFLINE
SOURCE_526_SIGNED_ANCESTRY: REPLAYED
ARCHIVE_RETENTION_RECEIPT: LOCAL_CLAIM
ONE_USE_LOCAL_CHALLENGE: IMPLEMENTED

OBSERVED_REAL_TLS_HANDSHAKES: 0
INDEPENDENT_CERTIFICATE_VALIDATION: FALSE
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
EXTERNALLY_RETAINED_ANCHORS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-528

**Independent TLS Peer-Certificate Path Qualification, Actual Network Source Acquisition & Off-Host Retention Receipt Reconciliation.** Admit independent source custody only after live verified transport, separately administered historical retention, and exact original-archive evidence have been observed. Local fixtures will remain HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses challenge the claimed server before naming any source original.*

*Six boundaries consume one transcript challenge across every restart.*

*Nine commitments refuse authority when a simulated handshake impersonates a distant keeper.*

**Hegemonic. Diodic. Temporal.**
