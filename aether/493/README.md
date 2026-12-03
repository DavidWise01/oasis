# AETHER-493 — Original ZIP Double-Read, Interrupted Transfer Quarantine & Exact Byte Parity

## Verified predecessor

AETHER-492 [hosted qualification 47109969648](https://github.com/DavidWise01/oasis/actions/runs/47109969648) passed on commit `0ab1f79b9d468c956609982c72870c465543373f`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47109969560) passed. The separate AETHER-332 administrator challenge failed.

## New bounded protocol

`double_read.py` qualifies **two separately challenged stream acquisitions for each of two sessions at three nominal external keepers** (12 total ZIP read attempts). An injected callback returns a bounded iterable of byte chunks and a matching Ed25519-signed acquisition receipt. Empty chunks, incomplete/truncated ZIP files, stream exceptions, maximum-size overruns, substituted ZIP bytes, absent receipt signatures, and failed transport generate HOLD immediately.

Before accepting the receipt, the code validates the streamed ZIP without extraction and hashes the exact original bytes against a caller-supplied SHA-256. The receipt must bind original archive ID and ZIP hash, byte length, frozen head, distinct signing custodian identity, session nonce and unique per-attempt challenge nonce. Both read attempts must reconcile. Any stale attempt number or nonce, signer substitution, unsigned contents, archive fingerprint fork or frozen ancestry fork is rejected without history repair.

Each nominal keeper has a separately supplied enrollment commitment and public key; keys and named domains must differ. **These synthetic distinct identities are not proof of separately administered custody.** The 12 stream responses are caller-owned test fixtures. No actual external service, independently provisioned trust pins, original AETHER-444 ZIP acquisition, real network access, or external checkpoint retention is demonstrated.

## Adversarial suite

26 authored tests cover all twelve matching fixtures, HOLD invariants, missing and cloned custodians, untrusted enrollment, absent sessions, nonce collision, unconfigured transport, interruption at second attempt, partial ZIP, stream exception, oversized and empty chunks, ZIP substitution, missing receipt, forged signatures, stale attempt nonce, attempt-number replay, changed original archive claim, frozen-head fork, byte-length mismatch, custodian substitution, deterministic readback and invalid original challenge.

Hosted workflow: `.github/workflows/aether493-double-read.yml`. The workflow result and Pages deployment must be verified against the exact last commit before PASS is claimed.

## Custody boundary

```yaml
AETHER_492_HOSTED: PASS
AETHER_493_SOURCE: COMMITTED
AETHER_493_ADVERSARIAL_CASES: AUTHORED_26
AETHER_493_HOSTED: UNVERIFIED_AT_AUTHORING

EXPECTED_SIMULATED_BYTE_READS: 12
LIVE_EXTERNAL_BYTE_READS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
REAL_INDEPENDENT_CUSTODIANS: 0
INDEPENDENT_RETENTION: UNVERIFIED
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-494

**Bounded External ZIP Stream Authentication, Dual-Transport Digest Comparison & Independent Original-Archive Custody Challenge.** Introduce opt-in real transport for independently administered sources without allowing redirection or uncontrolled downloads. Require strict per-chunk bounds, receipt signature parity, independently retained historical commitments and verification of original archive bytes. Preserve HOLD when real independent sources cannot be identified.

### Seed poem · 3 / 6 / 9

*The past resides in the exact bytes no signature can replace.*

*The present checks each interrupted stream against its immutable origin.*

*The future cannot infer custody from twelve echoes of one synthetic archive.*

**Hegemonic. Diodic. Temporal.**
