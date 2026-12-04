# AETHER-530 — Trust Bootstrap, Exact Source Readback & External High-Water Claims

## Verified predecessor

AETHER-529 [34-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47394449965) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47394449873) passed on exact final commit `0b10bc7ea1e810608e85e320bf771a62d865a7da`. Its initial failed predecessor-format qualification remains in the original AETHER-529 report. The separate AETHER-332 administrator challenge failed.

## AETHER-530 implementation

`aether/530/bootstrap530.py` introduces a signed, persistent **trust-bootstrap and archive-retention claim** boundary. Two AETHER-529 enrolled operators sign independent nonce and monotonic epoch claims, frozen operator enrollment set, preceding AETHER-530 digest, full signed AETHER-529 source SHA-256/count/tip/dispute count, candidate archive SHA-256/length, claimed externally retained high-water bytes SHA-256/length, and original/frozen archive identities.

Before recording a challenge, the verifier replays the complete original AETHER-529 signed journal, preserving all historical commitments, previous heads, consumed nonces, signature validation and conflict classification. Each provided archive byte stream and purported external anchor are checked against the exact signing statement. Identical signed copies result in `MIRROR` and **`CALLER_ROOT_BOOTSTRAP_CUSTODY_UNPROVEN_HOLD`**, while valid disagreement results in an append-only `DISPUTE` retained after restart and subsequent mirrors.

A canonical JSONL journal stores exact indices, previous SHA-256, complete signed witness statements and event digest. Capacity is limited to 512 entries, each no more than 16 KiB. AETHER-529 history input is capped at 8 MiB, archive inputs at 2 MiB and anchor inputs at 32 KiB. Cooperating writers use `fcntl.flock` and `fsync`; a two-process race checks that only one writer can consume a challenge against the shared expected head.

## Evidence boundary

**This phase does not open an HTTPS connection or independently read the original AETHER-444 ZIP.** The claimed high-water receipts, trust-root fingerprints, candidate archive bytes and signing keys are supplied by the same local fixture process. Valid signatures, exact bytes, different URL names and replay protection cannot establish a separately administered custodian or an off-host immutable historical anchor. Cross-machine atomic finality is not implemented, and coherent rollback of all caller-controlled history copies remains possible. The five independent provenance gaps stay unresolved. No independently accepted witnesses, recovery or historical repair.

Every outcome returns `authority: HOLD`. **A hosted CI PASS qualifies the local safety protocol, not independent historical custody.**

## 32 adversarial cases

Empty ledger, matching synthetic mirrors, process restart, fresh and replayed epochs/nonces, aliasing identities and origins, forged signatures and enrollment/original pins, stale and signed parent forks, falsified historical source/ZIP/anchor hashes, divergent ZIP and claimed external anchor receipts, permanent dispute retention across restarts and later matching claims, corrupted AETHER-529 signed ancestry, missing evidence copies, torn/corrupt/modified local journal, nonrepair of historical data, missing storage, deterministic replay and two competing local processes attempting the same signed challenge.

Workflow `.github/workflows/aether530-bootstrap.yml` pins `cryptography==44.0.3`, runs the full 32 cases and separately checks that authority remains HOLD. A successful hosted qualification and Pages publication on the **exact final commit** must be observed before deployment is marked PASS.

```yaml
AETHER_529_HOSTED: PASS
AETHER_529_PAGES: PASS
AETHER_530_SOURCE: COMMITTED
AETHER_530_TEST_CASES: AUTHORED_32
AETHER_530_HOSTED: UNVERIFIED_AT_AUTHORING

TRUST_BOOTSTRAP_SIGNATURES: OFFLINE
SOURCE_529_HISTORICAL_REPLAY: IMPLEMENTED
CLAIMED_HIGHWATER_BYTE_BINDING: IMPLEMENTED
ONE_USE_LOCAL_CHALLENGE: IMPLEMENTED
DURABLE_DISPUTES: APPEND_ONLY

ACTUAL_NETWORK_ACQUISITIONS: 0
INDEPENDENT_TRUST_BOOTSTRAPS: 0
REAL_ORIGINAL_444_ZIP_OBSERVED: FALSE
EXTERNALLY_AUTHENTICATED_HIGHWATER: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-531

**Independent Archive-Origin Attestation, Transparent Trust-Bootstrap Readback & Cross-Domain High-Water Finality.** Actual off-host historical source and independently administered immutable retention are required for any authority advancement. Continue HOLD for caller-created signatures, roots and alleged remote high-water.

### Seed poem · 3 / 6 / 9

*Three witnesses bind the claimed archive to its original history.*

*Six boundaries consume each challenge without erasing disputed inheritance.*

*Nine commitments refuse finality until external custody is truly independent.*

**Hegemonic. Diodic. Temporal.**
