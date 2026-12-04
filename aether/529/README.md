# AETHER-529 — Pinned Trust-Anchor Channel, Claimed Remote Retention & Single-Use Source Challenge

## Verified predecessor

AETHER-528 [44-case qualification](https://github.com/DavidWise01/oasis/actions/runs/47388646110) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47388646101) passed on final commit `6bb91a6d13ad7f0e7e9c172e003fe656973b56a2`. The earlier 41-error and 5-error runs and corrective fixes remain preserved. The separately failed AETHER-332 administrator challenge is not overridden.

## New qualification

`aether/529/channel529.py` introduces a frozen **allowlist of SHA-256 root-certificate fingerprints** and operator-signed channel claims. Unlike AETHER-528, a valid chain under an arbitrary root is not enough: the chain's exact root PEM digest must also match a root fingerprint supplied when the ledger was created.

Each channel claim binds enrolled operator identity, claimed HTTPS endpoint, one-use nonce/epoch, preceding AETHER-529 journal tip, SHA-256/count/tip/disputes of exact independently replayed AETHER-528 signed history, exact caller-supplied archive byte digest and length, pinned root fingerprint, a purported remote retention checkpoint, and the original/frozen archive identity. Certificate path, hostname and validity-time checks reuse the actual X.509 verifier of AETHER-528.

The full AETHER-528 predecessor history is replayed before writing, and a matching pair of locally provided source/archive/certificate data records `MIRROR` with `PINNED_LOCAL_CHANNEL_NO_INDEPENDENT_CUSTODY_HOLD`. Two cryptographically valid but conflicting archive bytes, retention checkpoints or root claims are retained as `DISPUTE`, not adjudicated by a locally held preferred copy. The canonical JSONL ledger is SHA-256 linked, bounded to 512 receipts, and enforces one-use challenges and per-operator high-water epochs across restart. Cooperating local Linux processes serialize via flock/fsync, and a two-process test demands only one consumption of a challenge against the same expected head.

## Strict authority boundary

This phase does **not** perform live TLS, network acquisition, DNS validation, CT checking, OCSP checking or actual original AETHER-444 ZIP retrieval. Both trust roots and alleged external retention checksums are caller-supplied. Adding a pin for a local CA makes that CA's identity consistent across records but does not make it independently trusted or prove separately administered custody. There is no verification that the original archive bytes existed at an independently operated historical source. A local storage operator can still coherently replace all ledger copies and expected heads. The five provenance gaps remain open; no witnesses are accepted, recovery and historical repair remain prohibited, and every classification preserves `authority: HOLD`.

## Hosted first-run failure reconciliation

The first [AETHER-529 hosted run 47394288860](https://github.com/DavidWise01/oasis/actions/runs/47394288860) failed in 31/34 fixture setups: a new signed **AETHER-528** journal was incorrectly passed to AETHER-528's `history()`, which is a verifier of its **AETHER-527 predecessor** format. The AETHER-527 parser correctly rejected the AETHER-528 schema before the new AETHER-529 cases could execute. Source commit `a6d1ce334cc45fa53c52e17c8844f9dc3f27f719` adds an exact AETHER-528 `inspect_journal()` replay wrapper to preserve the original signature, hash and nonce ancestry. The new wrapper additionally enforces a bounded 8-MiB raw history input; the test's expected negative classification was updated in `e629b4ed3f46ee5169eae2e94958ad306aa5daec`. The original failed run is retained and is not counted as qualification PASS.

## 34 adversarial cases

The suite tests matching locally pinned chain without authority promotion, restart, fresh/replayed/reversed epochs and nonce, duplicate operator and endpoint, forged signatures and archive pins, stale/signed prior tips, false source SHA/count, false archive hash/length, unallowlisted claimed root, alternate independently generated root, endpoint mismatch, corrupted predecessor history, missing input copy, archive disagreement, retained high-water disputes after restart and later parity, truncated/corrupt/digest-changed journal, nonrepair, missing storage, deterministic replay and a two-process one-use race.

Workflow `.github/workflows/aether529-channel.yml` pins `cryptography==44.0.3`, executes 34 tests and asserts a separate immutable HOLD invariant. GitHub Actions and Pages success must be observed on the exact final commit.

```yaml
AETHER_528_HOSTED: PASS
AETHER_528_PAGES: PASS
AETHER_529_IMPLEMENTATION: COMMITTED
AETHER_529_ADVERSARIAL_CASES: AUTHORED_34
AETHER_529_HOSTED: UNVERIFIED_AT_AUTHORING

CERTIFICATE_ROOT_PIN_ALLOWLIST: IMPLEMENTED_OFFLINE
X509_HOSTNAME_TIME_PATH: VERIFIED_WITH_CALLER_ROOT
SIGNED_528_SOURCE_REPLAY: IMPLEMENTED
CONFLICTED_RETENTION_RECEIPTS: APPEND_ONLY
CROSS_PROCESS_CHALLENGE: AUTHORED

ACTUAL_NETWORK_ACQUISITIONS: 0
INDEPENDENT_TRUST_ROOTS: 0
REAL_ORIGINAL_444_ZIP_OBSERVED: FALSE
EXTERNALLY_AUTHENTICATED_RETENTION: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-530

**Independent Trust-Bootstrap Provenance, Real TLS Readback and Anti-Rollback External High-Water Witness.** Any authority change requires actual separately administered acquisition and a frozen historical archive commitment read from a custody domain not controlled by the issuer. Repeatable local signed copies must never grant original archive custody.

### Seed poem · 3 / 6 / 9

*Three witnesses trace each root beneath its certificate path.*

*Six boundaries consume each challenge without silently repairing its history.*

*Nine commitments refuse external finality while the trust anchor remains a local claim.*

**Hegemonic. Diodic. Temporal.**
