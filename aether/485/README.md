# AETHER-485 — Cross-Session Signed Admission, Persistent Denial & Historical Continuity

## Verified predecessor

AETHER-484 hosted [run 47002985615](https://github.com/DavidWise01/oasis/actions/runs/47002985615) succeeded against commit `5de6022d8b390c37778e9fb095b6bd3c40f69dd6`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47002985675) succeeded. The unrelated AETHER-332 challenge failed.

## New experiment

`service.py` implements a **local stand-in** for an external durable admission service. SQLite `BEGIN IMMEDIATE` serializes cooperating processes. Each request appends exactly one Ed25519-signed `ADMIT` or `DENY` receipt, keyed to an original artifact ID, original ZIP SHA-256, nonce commitment and challenge identifier. A repeated nonce creates a signed DENY event rather than silently returning an earlier success. The record chain binds sequence, SHA-256 predecessor, receipt signature and cumulative head. Offline readback verifies the full sequence and signature against a supplied key, retains historical DENY events and optionally challenges a separately supplied old head.

A synthetically signed readback is **not independent external retention**. This code performs no remote HTTPS or external admission. The service key and database are caller-controlled test fixtures. SQLite's atomic transactions do not guarantee immutable retention after database replacement, and a purported independently pinned head is merely a function argument.

## Adversarial qualification

24 authored tests cover first ADMIT, duplicate DENY, persisted denial, separate readback invocation, second nonce, missing database, matching/forked caller-held head, restoration of an empty database, truncation relative to a previously held head, signature/head mutation, sequence fork, key substitution, erased journal, malformed original and nonce, unavailable signer/directory, corruption-blocked append, repeated denials, deterministic readback and invariant HOLD.

A particularly important case deletes the local database and demonstrates that the same admission can occur again. Because Ed25519 deterministic signatures and the reconstructed event payload can reproduce the same SHA-256 head, an original head **alone** may not expose this rewind/replay when the exact same input is reconstructed. Genuine independent, monotonic consumption authority must therefore be separate from this local service.

The committed workflow `.github/workflows/aether485-service.yml` runs the 24 tests using pinned `cryptography==44.0.3`. Hosted result is unverified until observed on the final source commit.

## Governance

```yaml
AETHER_484_HOSTED: PASS
AETHER_485_SOURCE: COMMITTED
AETHER_485_TEST_CASES: AUTHORED_24
AETHER_485_HOSTED: UNVERIFIED_AT_AUTHORING
SIGNED_ADMIT_AND_DENY: IMPLEMENTED_LOCALLY
CROSS_SESSION_READBACK: LOCAL_TEST_FIXTURE
REMOTE_INDEPENDENT_ATOMIC_ADMISSION: NOT_PERFORMED
INDEPENDENT_HISTORY_HEAD: NOT_RETAINED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-486

**Monotonic External Consumption Epochs, Recreated-Database Replay & Independently Signed Finality Anchor.** Qualify the precise attack where reconstructed local histories reproduce an old head. Require an external monotonic epoch or separately retained irreversible consumption challenge that cannot be recreated from caller-held signatures. Refuse authority absent genuine external custody.

### Seed poem · 3 / 6 / 9

*The past records every denial as a durable witness.*

*The present discovers the history a recreated ledger can counterfeit.*

*The future demands a separate monotonic keeper before granting finality.*

**Hegemonic. Diodic. Temporal.**
