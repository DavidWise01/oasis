# AETHER-526 — Byte-Bound Request/Response Claims, External High-Water & Atomic Local Consumption

## Verified predecessor

AETHER-525's [38-case qualification](https://github.com/DavidWise01/oasis/actions/runs/47347970820), [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47347970755), and MN PRIME passed on exact final commit `96d754dbe7ff31243444163ef982adf0f33278ca`. The separate AETHER-332 administrator challenge failed.

## New implementation

`aether/526/exchange526.py` is a bounded, append-only, cryptographically signed **offline HTTP-exchange claim ledger**. Each of two enrolled AETHER-525 operators signs a challenge nonce, monotonic epoch, source endpoint claim, preceding AETHER-526 ledger tip, frozen operator enrollment pin, exact AETHER-525 signed-history hash/count/tip/disputes, full request SHA-256 and byte length, full response SHA-256 and byte length, exact claimed high-water contents SHA-256 and byte length, original ZIP identity, and frozen historical fingerprint.

Every supplied predecessor AETHER-525 history is replayed with its original signatures and record hashes; each request, response and high-water fixture is matched byte-for-byte to the corresponding signature. No bytes are fetched from a network. Equal signed claim and byte sets are explicitly marked `MIRROR` and return `SIGNED_LOCAL_HTTP_MIRROR_CUSTODY_UNPROVEN_HOLD`. Valid divergent requests, responses, anchors or prior source histories are retained as immutable `DISPUTE` and survive restart and later matching claims. Later agreeing historical sources must preserve the exact ancestor prefix at its originally committed position; rollback, stale caller tip, reused nonce/epoch and conflicting reader claims are refused.

Canonical JSONL receipts contain event index, SHA-256 previous head, both complete signed payloads and canonical event digest. Replay checks all signatures, classification, ancestry and nonce high-water. The ledger stops at 512 records of 16 KiB maximum each, with maximum 8 MiB predecessor history, 128 KiB each request/response and 16 KiB high-water fixture. Cooperating Linux processes use `fcntl.flock` and `fsync`; one adversarial test starts two processes that attempt to consume the same challenge and expected head. Only one can succeed, and the other must reject the stale head. This is **not** a remotely atomic, rollback-proof custody transaction.

## Trust and execution boundary

The simulated HTTP request, response and claimed external checkpoint bytes are made by the test fixture and injected by the caller. A `https://` source claim is text, not evidence that an HTTPS handshake or TLS peer authentication occurred. Binding the SHA-256 of caller-supplied high-water bytes to an operator signature does **not** establish independently administered archival retention. The actual original AETHER-444 ZIP was not acquired, and both operator signing keys remain controlled by the local fixture process. A shared administrator can still replace the whole local journal together with any caller-held high-water reference.

There are **zero real remote exchanges, zero independent historical anchors and zero authenticated external custodians**. No branch authorizes archive recovery or historical repair. All outputs preserve five unresolved custody gaps and `authority: HOLD`.

## Adversarial qualification

44 authored regression cases cover empty and locally mirrored requests, durable restart, new/replayed/lower epochs and nonces across restart, operator and endpoint aliasing, forged signature, substituted enrollment/original/frozen pins, signed and caller tip substitution, false predecessor source digest/count/tip/disputes, false request hash/length, false response hash/length, false high-water hash/length, contradictory signed request/response/anchor copies, permanent disputes across restart and later parity, growing original source ancestry and rollback, missing/truncated/corrupt predecessor source, missing input copies, torn/rehashed/corrupt local journal and no silent repair, missing storage, deterministic readback and a two-process single-use challenge race.

Workflow: `.github/workflows/aether526-exchange.yml` executes 44 cases with pinned `cryptography==44.0.3` and a separately asserted custody-HOLD invariant. Hosted qualification and Pages publication must be checked on the **exact final commit** before PASS is reported.

```yaml
AETHER_525_HOSTED: PASS
AETHER_525_PAGES: PASS
AETHER_526_SOURCE: COMMITTED
AETHER_526_ADVERSARIAL_CASES: AUTHORED_44
AETHER_526_HOSTED: UNVERIFIED_AT_AUTHORING

REQUEST_RESPONSE_BYTE_BINDING: IMPLEMENTED_OFFLINE
SOURCE_525_SIGNATURE_REPLAY: IMPLEMENTED
SIGNED_HIGHWATER_BYTES: CLAIMED_ONLY
ONE_USE_HANDSHAKE: PERSISTENT_LOCAL
TWO_PROCESS_RACE: AUTHORED
HISTORICAL_DISPUTES: APPEND_ONLY

REAL_REMOTE_HTTP_EXCHANGES: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-527

**Externally Observed Source Handshake, Independent TLS/Certificate Evidence & Cross-Session Archive Retention.** Separate genuine remote acquisition from caller-supplied transcript text, authenticate a separately controlled historical retention point and compare independently observed original ZIP bytes. The gate remains HOLD without externally verifiable evidence.

### Seed poem · 3 / 6 / 9

*Three witnesses preserve the bytes behind every claimed exchange.*

*Six boundaries consume each challenge without mutating its ancestral source.*

*Nine commitments refuse original custody where every remote record is local.*

**Hegemonic. Diodic. Temporal.**
