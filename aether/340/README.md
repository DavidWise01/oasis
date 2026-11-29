# AETHER-340-RS — Dual Custodian Receipts over Pinned High-Water

AETHER-340 extends the frozen AETHER-339 rotation-window high-water with two **separately keyed Ed25519 signed custody receipt claims**, binding both receipts to the exact prior checkpoint, current AETHER-339 signed checkpoint, AETHER-338 captured AWS readback and its key-rotation manifest.

The pinned plan binds all source SHA-256 values, exactly two declared custodian IDs, unique controller and domain labels, unique custodian public keys and their PEM fingerprints, and a minimum receipt sequence. Each signed receipt includes a 32-byte nonce, the bound prior and current hashes, claimed custodian domain and controller, a sequence and previous receipt hash. The second receipt must link to the first. The receipts must advance consecutively beyond the AETHER-339 checkpoint, and the claimed observation timestamps may not go backward.

AETHER-340 fails on shared signing key, controller/domain reuse, AETHER-339 witness-key reuse, replayed nonce, changed prior, broken predecessor hash, substituted capture or rotation manifest, invalid signature, timestamp regression, source modification, or a sequence rollback. The full `qualify` command also executes frozen AETHER-339 `qualify`, which runs AETHER-338 native RSA readback checks.

## Critical evidence boundary

Two different signatures from different keypairs and domain labels do not prove two distinct beneficial owners, independent management of signing secrets, independent AWS provider origin or external trusted time. The earlier checkpoint SHA-256 supplied as a CLI argument may be held by the same operator. In that case no physical or custody independence has been demonstrated.

**Always HOLD:** `operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `independent_custody_verified=false`; `independent_administrator_verified=false`; `aws_key_origin_independently_authenticated=false`; `externally_authenticated_time_verified=false`; `beneficial_controller_separation_verified=false`.

## Regression suite

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/340 -p 'test_*.py' -v

17 authored offline adversarial tests use synthetic Ed25519 keys, synthetic AETHER-339 rotation-window fixtures and mocked AWS key-list contents. These tests do not perform live AWS readbacks or prove external custody. Test pass status requires actual execution, not source readback.

## Full frozen-chain readback

    python3 aether/340/dual_custody_highwater.py --plan340 PLAN340.json --plan-sha256 PIN340 --plan339 PLAN339.json --plan338 PLAN338.json --capture338 CAPTURE338.json --rotation339 ROTATION339.json --prior339 PRIOR339.json --checkpoint339 CHECKPOINT339.json --receipts340 RECEIPTS340.json --external-prior-sha256 EXTERNALLY_HELD_PRIOR_PIN --bundle312 BUNDLE312.json --archive336 ARCHIVE336.json --plan337 PLAN337.json

The command is read-only and prints a bounded result; it intentionally never grants operational authority. Keep all production private keys and sensitive custody material outside the public GitHub repository.

## Next natural bound — AETHER-341-RS

**Independently held custodian challenge and trust-root provenance.** Acquire independent third-party credential/custody attestations and a challenge signed *before* the new checkpoint, with separately authenticated provider request identities and high-water anchored by an outside observer. Test a single controller holding both signatures or rewriting the full source chain. Continue HOLD until this evidence is independently established.
