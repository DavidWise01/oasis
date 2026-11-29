# AETHER-356-RS — Signed Merkle Append-Only Consistency

AETHER-356 adds RFC6962-style **append-only consistency verification** between frozen AETHER-355's signed historical tree head and a new signed tree head. No prior-phase source is modified.

## What the verifier checks

The new plan SHA-256-pins the entire frozen AETHER-355 plan, exact historical tree head, new tree head and consistency proof, plus the log ID, pinned observer key, and a maximum claimed UTC time.

Both heads must carry the same log identity and verify under the AETHER-355 Ed25519 observer public key. The new head must not decrease tree size or UTC claim, must cite the exact previous historical root hash, and must not exceed the pinned time bound. The verifier checks the old and new roots against two *separately supplied* external root pins.

The consistency algorithm implements the RFC6962 hash-domain separation inherited from AETHER-355. It checks a bounded list of binary Merkle consistency nodes and rejects missing, extra, malformed, or root-incompatible audit paths. An equal-size comparison is allowed only when the two roots are identical and the proof is empty.

On the successful path, the code calls frozen AETHER-355 `qualify`: old root inclusion in the historical tree is checked, as is frozen AETHER-354 versioned S3 capture and its AETHER-312 native RSA signed-digest chain. **Implementation integration is authored; runtime passage is not inferred from the source.**

## Trust boundary

Even valid signed historical and current roots do not prove either existed at the claimed time. If an operator owns both private keys, generates both trees and supplies both pins, they can manufacture an internally consistent history after the fact. No actual externally operated transparency service is fetched, no authenticated third-party key is independently rooted, and no external custody is established.

A `previous_root_sha256` claim on the new head and a cryptographic consistency proof are necessary for internal append-only history, but neither independently proves beneficial-control separation or external historic precommitment.

All result fields keep `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_log_operator_verified=false`, `preexisting_third_party_checkpoint_verified=false`, `authenticated_external_retrieval_verified=false`, `trusted_utc_verified=false`, and `split_view_excluded=false`.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/356 -p 'test_*.py' -v

18 authored tests cover a synthetic extension from 2 leaves to 3, the full frozen AETHER-355 native qualification path, HOLD invariants, mismatched pinned historical/new roots, forged Ed25519 signatures, log substitution, decreasing tree size, UTC claims outside the allowed range, wrong previous-root link, corrupted or missing/extra consistency nodes, proof-size substitution, equal-sized split-view roots, and tampering with pinned historical head.

All test materials are synthetic. CI execution, successful regression passage, and real third-party checkpoint retrieval remain separately unverified until observed.

## CLI

    python3 aether/356/append_only_consistency.py --plan356 PLAN356.json --plan355 PLAN355.json --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --oldhead355 OLD_HEAD355.json --inclusion355 INCLUSION355.json --newhead356 NEW_HEAD356.json --consistency356 CONSISTENCY356.json --plan-sha256 PIN356 --prior354-sha256 PRIOR354_PIN --external-old-root OLD_ROOT_SHA256 --external-new-root NEW_ROOT_SHA256

The CLI is offline, read-only and always exits nonzero for HOLD.

## Next natural bound — AETHER-357-RS

**Witnessed consistency across independently administered transparency endpoints.** Read signed historical/current roots from independently controlled sources with an authenticated issuer key and externally observable receipt time, then test equivocation using two concurrently fetched views. Add provider-specific signed checkpoint format verification, tamper-evident mirror evidence and anti-repinning proof. Until genuine externally authenticated custody is shown: HOLD.
