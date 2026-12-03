# AETHER-501 — Persisted Custodian Enrollment, Signed Tip Consumption & Historical Fork Retention

## Predecessor evidence

AETHER-500's original [hosted CI run 47139292300](https://github.com/DavidWise01/oasis/actions/runs/47139292300) failed one test because `test_23_old_nonce_replay` passed the nonce argument twice; the other 25 tests passed. The corrective test-only [commit bb6553ca](https://github.com/DavidWise01/oasis/commit/bb6553ca8396a7f9c018c7a5bebc9adc9a5ed918) preserves the failed historical run and does not alter the verifier. The original [AETHER-500 Pages run 47139292491](https://github.com/DavidWise01/oasis/actions/runs/47139292491) also failed. A corrected hosted PASS and live Pages deployment must not be claimed without separately observed successful runs. The independent AETHER-332 administrator-challenge workflow continues failing.

## New qualification boundary

`registry.py` implements a bounded append-only, canonical JSONL ledger of keeper enrollments, consumed signed historical-tip challenges and preserved historical forks. Each event binds its sequence index, parent SHA-256, event kind, record payload and deterministic SHA-256 digest. Both local history replay and writes refuse malformed, truncated, reordered, substituted or noncanonical records.

**ENROLL:** locks and retains a declared custodian identity, domain, Ed25519 key ID and public key. The first complete enrollment is immutable; later attempted substitution is rejected. Reused custody domain or public key across identities is refused.

**CONSUME:** verifies a pinned signer's Ed25519 signature over a tip record binding custodian, challenged session and nonce, original archive artifact ID and SHA-256, frozen historical head, journal tip, event count and commit count. Challenge consumption survives process reopen. A consumed nonce/session cannot be replayed by regenerating fresh caller arguments. The provided expected tip must match the signed tip.

**FORK:** stores the same authenticated claim as a permanent contrary receipt when its signed journal tip differs from the caller-provided expected tip. On replay, fork records remain in history and classify as `HISTORICAL_FORK_RETAINED_HOLD`. While any historical fork is retained, ordinary CONSUME is refused. The system does not reclassify an old dispute as accepted continuity or authorize deletion/repair.

The `Registry` serializes cooperating writers with `fcntl.flock` and persists each complete event using `os.write` and `os.fsync`. Write admission includes optimistic expected-head and expected-record-count checks, an event cap of 1,024 and a maximum canonical line length of 8,192 bytes. Interrupted writes are quarantined at replay instead of repaired.

## Evidence limitations

Enrolled domains and signing keys are supplied by one caller and are not independently controlled or authenticated by an external authority. The registry is locally mutable by its filesystem owner; deletion of every local record may be undetectable without an *actually independently retained* earlier tip. File `fsync` does not establish power-loss atomicity of initial directory metadata. No original AETHER-444 ZIP was acquired. No real remote receipts, remote retention or independent custody were verified.

The presence of a `FORK` event preserves the declared conflict **inside the retained file**; it does not protect that file against a malicious administrator deleting it. Convergent local signatures still yield HOLD.

## Adversarial tests

27 authored tests cover first enrollment, two identities, process-reopen digest parity, signed tip consumption and durable replay denial, reused session with new nonce, reused nonce with new session, substituted signing key and cloned domain/key, immutable fork recording and fork blocks future consumption, mismatched tip and false-fork rejection, stale CAS head/count, deletion detected with an original held tip, deletion invisible without the tip, interrupted final line, corrupted digest, noncanonical serialization, forged tip signature, substituted original ZIP commitment, unavailable storage path, no automatic repair after corruption and deterministic replay.

The GitHub workflow `.github/workflows/aether501-registry.yml` runs synthetic Ed25519 tests only. Hosted CI and Pages status must be confirmed for the exact final commit.

```yaml
AETHER_500_ORIGINAL_HOSTED: FAIL_1_OF_26
AETHER_500_FIX_COMMIT: bb6553ca
AETHER_500_ORIGINAL_PAGES: FAIL
AETHER_501_SOURCE: COMMITTED
AETHER_501_TEST_CASES: AUTHORED_27
AETHER_501_HOSTED: UNVERIFIED_AT_AUTHORING

PERSISTENT_ENROLLMENT: IMPLEMENTED
PERSISTENT_CHALLENGE_CONSUMPTION: IMPLEMENTED
IMMUTABLE_LOCAL_FORK_CLASSIFICATION: IMPLEMENTED
CRASH_TRUNCATION: QUARANTINED
LIVE_INDEPENDENT_CUSTODIAN_READBACKS: 0
AETHER_444_ORIGINAL_ZIP_ACQUIRED: FALSE
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-502

**Cross-Process Fork Disclosure, Dual-Custodian Enrollment Evidence & Independently Retained Consumption Anchor.** Carry prior signed forks across process and externally checked custody domains. Verify persistent challenge consumption against a separately administered historical checkpoint; deny re-enrollment substitutions and archive head rollback. Do not elevate authority on synthetic verification alone.

### Seed poem · 3 / 6 / 9

*The past preserves each signature, including those that contradict its history.*

*The present remembers consumed challenges beyond the life of one process.*

*The future inherits no independent finality from records held by a single keeper.*

**Hegemonic. Diodic. Temporal.**
