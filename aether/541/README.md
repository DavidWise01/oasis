# AETHER-541 — Live Immutable Publication Readback, Exact Git-Byte Parity and Custody HOLD

## Verified predecessor

AETHER-540 hosted [33-case qualification](https://github.com/DavidWise01/oasis/actions/runs/47471951541) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47471951515) passed on final commit `88da12668d8725b384cc351858d5bbecf1b24f03`. Its HTTPS acquisition primitive was previously exercised with mocked connections only. The separate AETHER-332 administrator challenge remains failed.

## What changes

`live541.py` adds a concrete, **real-network** acquisition runner rather than accepting user-crafted transport descriptors as proof of successful acquisition. It first uses `git show` against the *frozen full AETHER-540 commit*, reading **exact historical bytes** from:

- `aether/540/README.md`
- `aether/540/acquisition540.py`

It computes each SHA-256 *before attempting any HTTPS fetch*, constructs two immutable `raw.githubusercontent.com/DavidWise01/oasis/<commit>/<path>` URLs and invokes the actual `acquisition540.acquire` for each. This function validates the system CA chain, TLS 1.2+, hostname and SNI; captures leaf certificate DER fingerprint and negotiated TLS version; refuses redirects, non-200 responses, compressed responses, oversized bodies and predeclared-digest mismatches. The new runner then independently verifies the exact returned bytes and byte length against the frozen Git source.

A successful attempt records both source SHA-256 hashes, lengths, exact immutable URLs, TLS certificate fingerprints, protocol versions, and a one-use SHA-256 challenge into a local persistent canonical JSONL receipt journal with `fcntl.flock`, `fsync`, parent digest, index and bounded storage. A stale head, repeated nonce or corrupted journal fails closed. The original journal is never repaired. The hosted workflow uploads the run's verdict and local receipt journal as a GitHub Actions artifact with 30-day retention.

## Qualification structure

`.github/workflows/aether541-live.yml` has two distinct jobs: **30 unit/adversarial regressions**, including mocks for positive and negative transport behavior; and a **live acquisition job** requiring two successful real HTTPS reads before it can pass. It fetches the full Git history (`fetch-depth: 0`) so the exact immutable AETHER-540 source blobs are available before the remote acquisition. A live network error, missing source, changed HTTPS bytes, or TLS certificate failure causes the live job to fail; the result is classified as HOLD, not silently treated as independent custody. Even if live acquisition passes, the result is always `LIVE_TLS_SOURCE_PARITY_NOT_CUSTODY_HOLD`.

**Two reads under a single GitHub owner and service are not two independent custodians.** The original AETHER-444 ZIP is still unobserved; a Git commit does not establish separately controlled historical archival authority. A GitHub Actions artifact is not an immutable third-party historical checkpoint and may be subject to account control and expiry. The local receipt journal cannot detect coherent local rollback without a separately retained expected head. The module explicitly includes an adversarial test demonstrating this unresolved limitation.

## Tests

30 regression cases cover frozen commit/path pinning, exact SHA-256 parity, invalid certificate fingerprints, wrong TLS flags, receipt schema checks, initial and repeated challenge consumption, restart, stale head, defective local Git source, simulated live network failure, second-path readback corruption, journal truncation, tampered SHA-256 ancestry, nonrepair, storage failure, cross-process competing challenges, exact-head rollback detection and coordinated local rollback that remains outside this phase's protection.

## Evidence boundary

The live hosted step must be *independently checked* before claiming any actual network success. If it passes, at most two **GitHub-hosted source transport readbacks** are observed; none is the original AETHER-444 ZIP. No independent archival custodian, trusted historical publication timestamp, or immutable externally administered checkpoint has been authenticated.

```yaml
AETHER_540_HOSTED: PASS
AETHER_540_PAGES: PASS
AETHER_541_SOURCE: COMMITTED
AETHER_541_UNIT_CASES: AUTHORED_30
AETHER_541_UNIT_HOSTED: UNVERIFIED_AT_AUTHORING
AETHER_541_REAL_TLS_HOSTED: UNVERIFIED_AT_AUTHORING

FROZEN_COMMIT: 88da12668d8725b384cc351858d5bbecf1b24f03
FROZEN_SOURCE_COUNT: 2
EXPECTED_SHA256: DERIVED_FROM_FROZEN_GIT_BLOBS_BEFORE_NETWORK
HTTP_SOURCE_ORIGIN: raw.githubusercontent.com
TLS_SYSTEM_CA: REQUIRED
HOSTNAME_CHECK: REQUIRED
REDIRECTS: REJECTED
LIVE_ACQUISITION_RECEIPT: ARTIFACT_IF_PRODUCED

INDEPENDENT_HISTORIC_CUSTODIANS: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
HISTORICAL_REPAIR_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-542

**Independently Administered Publication-Source Witness, Persistent External Checkpoint and Cross-Runner Readback Replay.** Authenticate external custody authority outside the original GitHub account, preserve a historically independent source high-water claim and compare exactly retained byte evidence before considering any change in authority.

### Seed poem · 3 / 6 / 9

*Three witnesses may observe a published source without owning its archive.*

*Six boundaries bind exact network bytes to the original frozen commitment.*

*Nine commitments retain HOLD until history survives independently administered custody.*

**Hegemonic. Diodic. Temporal.**
