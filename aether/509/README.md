# AETHER-509 — TLS Acquisition Transcript Binding, Operator Claims & Provenance HOLD

## Verified predecessor

AETHER-508's [28-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47170525193) passed on commit `6146193c6c564b72f2b9c39d34c343a4b1d07e5d`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47170525454) **failed**. The unrelated AETHER-332 administrator challenge also failed. Neither failure has been altered or represented as a PASS.

## Original hosted regression and correction

The original [AETHER-509 hosted run 47197460013](https://github.com/DavidWise01/oasis/actions/runs/47197460013) failed with 15 failing cases and one error: fixture endpoint pins referenced predecessor AETHER-507 witness-journal bytes while the tests supplied the subsequent AETHER-508 acquisition-journal bytes. This prevented expected fixture observations from being admitted. Corrective commit `13008fa07caeda1a3b5ca2af9ca1179ef2fbaabc` binds the test endpoint pins to the exact submitted AETHER-508 bytes. The first hosted failure remains visible. A corrected qualification requires an independently observed hosted PASS; no earlier failed history is rewritten.

## Bounded provenance implementation

`aether/509/transcripts.py` extends the AETHER-508 local source-acquisition chain with a dual-operator, append-only signed capture-transcript journal.

A `Capture` records the declared witness identity, exact host and HTTP path, SHA-256 of the peer's DER TLS certificate, SHA-256 and length of acquired bytes, provenance class, HTTP response code, and redirect/proxy flags. A `SignedClaim` binds the canonical SHA-256 of that capture manifest to the custodian's enrolled Ed25519 signing key, a fresh epoch and nonce, original ZIP SHA-256, frozen historical commitment, exact preceding AETHER-508 source-acquisition head, and record count. The verifier replays the underlying AETHER-508 canonical SHA-256 journal and verifies each signed commitment before appending a record.

`tls_capture` is an **opt-in network routine**: it uses operating-system TCP/TLS hostname and certificate-chain checks, requires a pre-pinned SHA-256 of the exact peer DER certificate, enforces a pinned response-byte SHA-256 and length, and rejects missing Content-Length, redirects, HTTP error responses, transfer encoding, truncated bytes and oversized input. It does not run during the unit tests. The suite instead constructs `synthetic_capture` records that explicitly identify themselves as injected fixtures.

The journal records signed captures and exact source ancestry in canonical JSONL with index, previous SHA-256 and new SHA-256. Cooperative file writes are serialized using advisory `flock`; each complete event is `fsync`ed. Each nonce/epoch is consumed across process restarts. Two independently **claimed** operators are required; equal declared administrator identities are refused. Valid signed histories with conflicting content commitments are retained as `FORK` records; a later matching witness statement cannot delete a previous fork.

The historical inventory is bounded to 512 events, each up to 16 KiB. The maximum TLS payload is 2 MiB. Synthetic parity returns `SYNTHETIC_TRANSCRIPT_PARITY_CUSTODY_UNPROVEN_HOLD`; an opt-in TLS capture would return an observation-only HOLD, never independent-custody approval.

## Explicit trust and custody boundary

**Neither source has been independently authenticated as an external custodian.** TLS chain and hostname verification demonstrate a secure connection to an endpoint authorized for the hostname, not distinct administrative control, continuous retention, historical original ZIP custody, or externally anchored finality. The witness enrollment, source labels and signed transport metadata are still controlled by the caller; Python data objects are constructible, and a field saying `OS_TLS_OBSERVED` is not nonforgeable. Operator independence requires independently administered evidence beyond distinct domain strings, certificates or signing keys.

No live TLS request is executed by the hosted tests; no AETHER-444 original ZIP bytes were acquired; no independently retained prior tip or outside-operator evidence was observed. A local file administrator can still replace a local journal and caller-held expected head. Historic fragments are detected against retained local evidence but are not intrinsically tamper-proof against the holder of all copies. The five unresolved gaps, zero witnesses, and **AUTHORITY: HOLD** remain mandatory.

## 34 adversarial tests

The suite covers empty and matching fixture replay, process restart, epoch succession, nonce and epoch replay, signature forgery, substituted original and frozen archive commitments, altered signed transcript digests, certificate fingerprint tampering, distinct legitimate TLS certificates with the same content, common operator claim, mirrored host/witness identity, substituted host, proxy/redirect and wrong pinned content hash, upstream acquisition-head substitution, corrupt source journal, divergent signed content retained as fork across restart, matching succession after fork, stale expected head, partial/noncanonical/corrupt local records, no historical repair, unavailable storage, endpoint/peer-certificate pin prevalidation without network, malformed timeout prevalidation, and deterministic replay.

CI workflow: `.github/workflows/aether509-transcripts.yml`. The exact final commit's hosted result and Pages run must be observed independently before reporting PASS.

```yaml
AETHER_508_HOSTED: PASS
AETHER_508_PAGES: FAIL

AETHER_509_SOURCE: COMMITTED
AETHER_509_TEST_CASES: AUTHORED_34
AETHER_509_HOSTED: UNVERIFIED_AT_AUTHORING

CERTIFICATE_DER_SHA256_TRANSCRIPT: IMPLEMENTED
OPT_IN_PINNED_OS_TLS_CAPTURE: IMPLEMENTED
TESTED_LIVE_NETWORK_ACQUISITIONS: 0
SIGNED_ACQUISITION_ANCESTRY: IMPLEMENTED
CLAIMED_COMMON_OPERATOR: REJECTED
SIGNED_HISTORICAL_FORKS: RETAINED
EXTERNAL_INDEPENDENT_ANCHOR: UNVERIFIED

ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-510

**Immutable Peer-Certificate Pin Succession, External Custodian Independence Evidence & Frozen Acquisition Transcript Replay.** Preserve TLS certificate rotations with separately signed historic enrollment continuity. Acquire verifiable externally held checkpoints and original archived bytes before any upgrade of historical authority, and quarantine unverified independence or endpoint-owner substitutions.

### Seed poem · 3 / 6 / 9

*The past retains each certificate, signed transcript and competing claim.*

*The present distinguishes secure transport from the keeper of its history.*

*The future may not confer finality on provenance manufactured by the origin.*

**Hegemonic. Diodic. Temporal.**
