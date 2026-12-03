# AETHER-508 — Pinned TLS Readback Separation & Historical Anchor Challenge

## Verified predecessor

AETHER-507 completed [27-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47159591153) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47159591083) successfully on final commit `849bd04d0f0c8ff2790f7973c52c46c245c7b535`. Its separate AETHER-332 administrator challenge failed.

## Implementation and observation boundary

`aether/508/tls_boundary.py` adds `real_tls_get`, an **opt-in live transport function** that uses Python's operating-system TCP socket plus the standard library SSL context with certificate verification and TLS hostname matching. It constructs a restricted HTTPS port-443 GET request against a declared pinned hostname and exact path, requires an HTTP 200 status with one exact Content-Length, refuses automatic redirects, proxies, chunked transfer, compression, missing content length, unexpected status, oversized headers or payload, truncated responses, and SHA-256 mismatch against a previously declared expected digest. It returns byte content and a declared TLS observation only when that real execution path succeeds.

The `fixture` constructor is separate: it labels its outputs `INJECTED_FIXTURE` and declines overrides of `transport` and `tls_verified`. The hosted suite uses **only offline injected fixture observations and does not execute real network readback**. Importantly, Python dataclass objects and flags are still caller-constructible; **a marker reading OS_TLS_VERIFIED is not a nonforgeable attestation** and can never itself prove independent custody. A DNS name, successful TLS connection, certificate or cryptographic file match also does not prove separate administration, historic retention or custody identity.

`Admission` validates the supplied exact AETHER-507 signed witness-journal ancestry through the predecessor replay scanner. Two differently named and differently hosted pinned source endpoints must match two declared witness identities, match their observation identities and exact pinned payload SHA-256, and refuse any indicated redirect or proxy. The journal's nonce is durably consumed. Matching injected fixture payloads classify `SIMULATED_SOURCE_PARITY_CUSTODY_UNPROVEN_HOLD`. A signed-source discrepancy is preserved as a durable `SIMULATED_FORK`; a later matching fixture cannot remove the earlier fork. Actual network observations, if invoked by a future caller, classify `REAL_TLS_OBSERVATION_CUSTODY_UNPROVEN_HOLD` regardless of matching bytes.

A bounded append-only JSONL local journal retains the two observation manifests, source signed head, nonce, parent SHA-256, record index and event digest. Cooperating writers use advisory `flock`; complete records are `fsync`ed. Replay checks canonical records, monotonic indexing, duplicate challenge denial, parent chain and digest, and preserves historic fork status. Truncated, malformed, replayed or mutated histories classify HOLD without historical repair.

## Evidence and safety limitations

**No real AETHER-444 original ZIP archive was acquired.** No independent external custody or original historical keeper was authenticated. This does not prove externally anchored finality. Even an opt-in real HTTPS observation would prove only that the TLS endpoint served the observed bytes at acquisition time, not that its administrator is separate from the originating operator or that the endpoint retained the original archive continuously. DNS pins can resolve to infrastructure under common control; an OS certificate is not a verified institutional provenance claim. A local owner can still delete and replace both journal and expected head. No evidence gap is cleared; zero accepted external witnesses and **AUTHORITY: HOLD**.

The sample acquisition routine does not follow redirects and has intentionally limited HTTP support. It does not implement immutable DNS resolution pinning, separate endpoint operator identity proofs, signed off-host checkpoints, client-authenticated TLS, distributed crash atomicity or independent external readback retention. Those remain future work, not implied by the unit suite.

## Adversarial tests

28 authored tests cover empty and matching offline observations, restart, challenge succession and nonce replay after restart, mirrored host/identity refusal, substituted endpoint observation, mismatched expected digest, proxies, redirects, non-200 HTTP, truncated/corrupt predecessor history, fixture TLS-label refusal, persistent source divergence and later matching continuity, stale journal head, interrupted/corrupted local record, historic digest mutation, no historical repair, missing storage, syntactically invalid HTTP path, invalid timeout and byte-budget fail closed without any network call, and deterministic restart.

The workflow `.github/workflows/aether508-tls.yml` runs 28 fixture-only cases with pinned `cryptography==44.0.3`. Source commits and documentation do not imply a passing hosted test. The exact last commit's Actions result and separate Pages deployment must be verified before declaring PASS.

```yaml
AETHER_507_HOSTED: PASS
AETHER_507_PAGES: PASS
AETHER_508_SOURCE: COMMITTED
AETHER_508_ADVERSARIAL_TESTS: AUTHORED_28
AETHER_508_HOSTED: UNVERIFIED_AT_AUTHORING

REAL_TLS_GET: IMPLEMENTED_OPT_IN
REAL_TLS_EXECUTIONS_IN_TESTS: 0
INJECTED_FIXTURES: SEPARATELY_LABELED
SIGNED_WITNESS_LEDGER_REPLAY: IMPLEMENTED
PERSISTENT_DIVERGENCE_QUARANTINE: IMPLEMENTED
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
EXTERNALLY_RETAINED_ANCHORS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-509

**TLS Acquisition Transcript Binding, External Operator Independence Challenge & Replay-Safe Original ZIP Provenance.** Bind raw bytes, server certificate digests and strictly captured source identity to an externally retrievable signed transcript; distinguish independently operated custodians from DNS aliases and caller-owned mirrors. Require independently held historical commitments and original ZIP acquisition before any admissibility upgrade. Retain HOLD when those facts remain unobserved.

### Seed poem · 3 / 6 / 9

*The past retains every certificate, challenged byte and disputed ancestor.*

*The present separates an observed socket from the keeper who governs its history.*

*The future cannot inherit finality from a network name without independent custody.*

**Hegemonic. Diodic. Temporal.**
