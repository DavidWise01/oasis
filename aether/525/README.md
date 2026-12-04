# AETHER-525 — Authenticated Readback Transcript Claims, Operator Handshake & High-Water Reconciliation

## Baseline

AETHER-524 [44-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47336949210), [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47336949022), and MN PRIME passed on final commit `eff1bf0dc9a47da9669ec65d432353a4fbb590a5`. The separate AETHER-332 administrator-challenge workflow failed.

## New source

`aether/525/transcript525.py` adds an append-only, Ed25519-signed transcript ledger for **claimed** remote readback handshakes. Each of two locally enrolled source operators signs its own identity, HTTPS source URI claim, epoch, single-use nonce, exact predecessor SHA-256 head, full frozen operator enrollment pin, a SHA-256 *request claim*, exact AETHER-524 journal SHA-256, byte length, event count, historic tip and dispute count, claimed off-host high-water, claimed original ZIP commitment and frozen archive fingerprint.

The verifier replays the complete signed AETHER-524 source independently for both supplied copies. It checks each exact source against the operator-signed statement, refuses identities and endpoint aliases, verifies signatures and enrollment pins, enforces increasing per-operator epochs and one-use nonce challenges, and refuses stale caller-held tips. Later matching histories must retain the earlier original source prefix at its original event index. Conflicting signed claims remain a durable `DISPUTE` across restart and later matching observations, while equal signed histories are recorded as `MIRROR`, **not independent custody**.

The journal stores canonical JSONL rows with exact index, previous SHA-256 and digest, including both signed claims. Replay validates all original signature and journal ancestry, rejects damaged or truncated data, and never silently repairs history. Capacity is bounded to 512 entries, 16 KiB per row and 8 MiB per supplied predecessor journal. Cooperating local processes serialize with `fcntl.flock` and `fsync`. A two-process race verifies that only one writer can consume the same signed handshake and expected head.

## Explicit verification boundary

The transcript, signed request hash and HTTPS source addresses are caller-supplied claims. **There is no HTTP client, independent TLS session capture, externally authenticated remote source, independently controlled operator credential, independently acquired high-water or actual original AETHER-444 ZIP in this implementation.** The request hash is bound by its Ed25519 signature, but no separate request-body bytes or remote HTTP exchange are authenticated. Two keys created by the same process do not prove administrative independence. A single local operator may still roll back all source and journal copies along with its expected head.

Every branch returns `authority: HOLD`, no accepted witnesses, five unresolved provenance gaps and no restoration or historical repair authority.

## 38 authored adversarial cases

Empty and signed mirror; deterministic restart; increasing/replayed/lower epochs; used nonce across process restart; alias identity and URI; forged signature; substituted operator enrollment/original ZIP/frozen pins; signed parent substitution; missing and stale expected tip; falsified source digest/length/count/head/disputes; competing remote high-water and request-hash claims; durable dispute across restart and later mirror; source growth and rollback; missing, corrupt or truncated predecessor evidence; partial, malformed or rehashed local journal; no silent repair; missing storage; deterministic replay; and a two-process shared-challenge consumption race.

Workflow `.github/workflows/aether525-transcript.yml` pins `cryptography==44.0.3`, executes all 38 cases and separately verifies HOLD. **Qualification PASS requires observed hosted success on the exact final commit; Pages deployment is separate.**

```yaml
AETHER_524_HOSTED: PASS
AETHER_524_PAGES: PASS
AETHER_525_SOURCE: COMMITTED
AETHER_525_TEST_CASES: AUTHORED_38
AETHER_525_HOSTED: UNVERIFIED_AT_AUTHORING

ED25519_HANDSHAKE_SIGNATURES: IMPLEMENTED_OFFLINE
SOURCE_524_ANCESTRY: FULL_REPLAY
OPERATOR_ENROLLMENT_PIN: BOUND
LOCAL_ONE_USE_CHALLENGES: IMPLEMENTED
SIGNED_DISPUTES: APPEND_ONLY

REAL_NETWORK_READBACKS: 0
ORIGINAL_AETHER_444_ZIP_OBSERVED: FALSE
EXTERNALLY_RETAINED_HIGHWATER: UNOBSERVED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-526

**Externally Anchored Request-Response Bytes, Independent Operator Channel Evidence & Atomic Consumption Finality.** Establish independently verified external source receipt and high-water evidence before accepting original archive custody. Locally fabricated signed transcripts alone must remain HOLD.

### Seed poem · 3 / 6 / 9

*Three witnesses preserve every claimed response beyond its signed request.*

*Six boundaries consume each handshake without rewriting the inherited history.*

*Nine commitments refuse finality where the remote source was never independently observed.*

**Hegemonic. Diodic. Temporal.**
