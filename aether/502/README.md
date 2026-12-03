# AETHER-502 — Cross-Process Signed Fork Disclosure and Registry-Tip Challenge

## Verified predecessor

AETHER-501 [hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47145275744) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47145275843) both passed on final commit `45de4c2f6bcf64aaaf212163ea08c381d8e8fc88`. The separate AETHER-332 administrator-challenge workflow failed.

## New bounded protocol

`disclosure.py` builds an **offline append-only disclosure register** over the AETHER-501 registry scanner. Two nominally distinct Ed25519 signing custodians are pinned by declared custodian identity, domain, key ID, public key and canonical enrollment SHA-256. A signed disclosure claim binds the original archive identity, original ZIP SHA-256, frozen historical head SHA-256, AETHER-501 registry head, registered record count, current historical fork count, and a newly challenged session and nonce.

The verifier checks the **actual supplied AETHER-501 registry bytes**, not only an unauthenticated claimed hash. It rejects invalid/corrupt registry ancestry, caller-supplied expected-head mismatches, spoofed signers, altered signed archive history, false signatures and reused session/nonces. When an authenticated signed claim disagrees with the observed registry head/count/fork count, it is **retained as a signed `FORK` disclosure** rather than rewritten as a matching continuity claim.

Each disclosure event commits an event index, prior event SHA-256, signed canonical claim and signature, event kind (`MATCH` or `FORK`), and a new digest. On process restart the file is scanned from the beginning, verifying signatures, ancestry, canonical JSON, consumed challenges, and all retained fork events. Truncated writes, blank lines, corrupted ancestry, altered signatures and unavailable storage classify HOLD and cannot be automatically repaired.

Local advisory `flock` serializes cooperating writers; `os.fsync` persists each complete line. The cap is 1,024 events, maximum 8,192 bytes per event. Any historical fork remains disclosed on subsequent replays even if later matching attestations are also added.

## Critical boundary

Two independently *named* signers, pinned enrollment hashes and cryptographically correct signatures do **not** establish independently controlled custody. Neither the AETHER-501 registry nor the AETHER-502 disclosure log is stored by an independently verified external keeper. The expected registry head is caller supplied, and a local administrator can replace both ledgers without detection unless an authenticated historical checkpoint survives separately. The tests are synthetic and make no network requests. **No original AETHER-444 ZIP has been acquired.** No external custody, independent readback, finality, historical repair or recovery authority is claimed.

## Adversarial suite

27 authored tests cover empty and matching disclosure logs, restart and deterministic readback, two signing custodians, signed historical fork retention and follow-up, consumed session and nonce denial across restarts, stale local disclosure head, stale externally claimed AETHER-501 registry head, missing/corrupted registry input, forged signature, substituted original archive and frozen commitment, substituted signing key and artifact identity, truncated/blank/corrupt/reordered disclosure records, invalid historical signature after checksum recomputation, no repair after corruption, unavailable storage and invalid enrollment.

Hosted workflow `.github/workflows/aether502-disclosure.yml` executes all 27 fixture-based tests. A completed successful run on the final commit is required before reporting hosted PASS.

```yaml
AETHER_501_HOSTED: PASS
AETHER_501_PAGES: PASS

AETHER_502_SOURCE: COMMITTED
AETHER_502_ADVERSARIAL_CASES: AUTHORED_27
AETHER_502_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_DISCLOSURE_LEDGER: IMPLEMENTED
REGISTRY_HEAD_CROSSCHECK: IMPLEMENTED
FORK_ANCESTRY_RETENTION: IMPLEMENTED
SESSION_NONCE_REPLAY_DENIAL: IMPLEMENTED
INDEPENDENT_EXTERNAL_CHECKPOINT: UNVERIFIED
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
EXTERNAL_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-503

**Dual Custodian Historical Disclosure Replay, Consumed Nonce Succession and Independent Evidence Gap Register.** Distinguish a cryptographically valid but caller-controlled simulated custodian from an independently enrolled external keeper. Persist the evidence gap and deny upgrades to finality when external retention/readback is missing, even if all local histories converge.

### Seed poem · 3 / 6 / 9

*The past keeps every contrary signature beside its original ancestry.*

*The present confronts each keeper with a retained historical checkpoint.*

*The future accepts no custody from agreement generated within one archive.*

**Hegemonic. Diodic. Temporal.**
