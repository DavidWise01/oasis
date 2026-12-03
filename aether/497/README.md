# AETHER-497 — Original ZIP Byte-to-Receipt Binding & Immutable Acquisition Checkpoint

## Predecessor and exact regression correction

AETHER-496's original [hosted run 47128199495](https://github.com/DavidWise01/oasis/actions/runs/47128199495) failed 1 of 27 authored tests: `test_21_stale_nonce` passed the nonce twice to its fixture helper, raising TypeError before qualification. This historical failure remains visible and has **not** been rewritten. The surgical fixture correction was committed as [`f0eba2ab`](https://github.com/DavidWise01/oasis/commit/f0eba2ab63a5f8f4b52be16a923f50d681e9937f); the subsequent [hosted AETHER-496 qualification 47129813396](https://github.com/DavidWise01/oasis/actions/runs/47129813396) passed. The earlier original Pages workflow passed, but a later Pages deployment on the correction commit was cancelled by concurrency. The unrelated AETHER-332 administrator-challenge workflow is still failing.

## AETHER-497 bounded protocol

`receipt_binding.py` binds two synthetically acquired, structurally valid ZIP byte streams to two **separately claimed and pinned** Ed25519 signer identities. Each acquisition response includes the exact byte stream, a signed receipt and declarations of the socket peer, TLS validation, proxy absence and redirect absence. The signed message commits original archive artifact ID and exact ZIP SHA-256 and byte count, declared custodian and host, immutable frozen checkpoint SHA-256, challenge session ID, nonce, declared connected peer and TLS verification flag.

The verifier refuses: missing or cloned custodian public keys, altered enrollment commitments, duplicate nonce challenges, unavailable acquisition, invalid ZIP, altered original bytes, mismatched byte length or historical checkpoint, replayed session nonce, forged signature, changed custodian identity, proxy/redirect declaration, missing TLS declaration, and mismatched socket-peer claims. A canonical acquisition checkpoint SHA-256 is computed from original archive identity, frozen checkpoint and readback count; if a previous checkpoint is explicitly provided, it must match.

**Caution:** the acquisition checkpoint is reconstructed from caller inputs; it is not a remotely retained historical anchor or a signature over independently known history. The callback is injected, so reported TLS and socket-peer values are **not** operating-system verified here. No real network request, true external custodian enrollment, original AETHER-444 archive byte acquisition, or independent historical retention is claimed. The result remains `SIGNED_BYTE_RECEIPTS_CUSTODY_UNPROVEN_HOLD` even when the cryptographic checks pass.

## Adversarial qualification

25 authored tests include two signed matching byte fixtures, deterministic acquisition checkpoint, expected and forked previous checkpoint, missing/cloned/untrusted custodian identities, missing/replayed session nonces, absent/interrupted acquisition, redirect/proxy and TLS refusal, truncated/substituted ZIP bytes, missing receipt, wrong signer identity, mismatched byte length/frozen history, stale nonce, mismatched claimed peer, forged signature and malformed original target.

Hosted workflow: `.github/workflows/aether497-receipts.yml`. Its success is unverified until GitHub reports a completed run on the exact final commit. Only offline fixtures execute in CI.

```yaml
AETHER_496_ORIGINAL_HOSTED: FAIL_1_OF_27
AETHER_496_CORRECTED_HOSTED: PASS
AETHER_497_SOURCE: COMMITTED
AETHER_497_TEST_CASES: AUTHORED_25
AETHER_497_HOSTED: UNVERIFIED_AT_AUTHORING

ZIP_BYTES_IN_FIXTURE: VERIFIED_SYNTHETIC_ONLY
SIGNED_RECEIPT_BINDING: IMPLEMENTED
LIVE_SOCKET_OBSERVED: FALSE
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIAN_ENROLLMENT: UNVERIFIED
EXTERNAL_FROZEN_CHECKPOINT_RETENTION: UNVERIFIED
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-498

**Persisted Acquisition Checkpoint, Cross-Process Signed Receipt Replay & Immutable Original ZIP Ancestry.** Add append-only local persistence of exact readback receipts and original archive commitments, qualify interrupted writes, process restart, corruption, rollback, conflicting signer receipts and repeated acquisition challenges. Preserve HOLD until external independently administered custody is demonstrated.

### Seed poem · 3 / 6 / 9

*The past keeps the failed test as part of its witness.*

*The present binds each exact byte to the signature that claims to retain it.*

*The future accepts no historical authority from a checkpoint only its creator can rewrite.*

**Hegemonic. Diodic. Temporal.**
