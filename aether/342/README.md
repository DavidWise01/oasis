# AETHER-342-RS — External-Registration Claims & Split Custodian Transport

AETHER-342 extends the frozen AETHER-341 signed challenge and dual custodian answers with a distinct **observer-signed registration** and **two separately keyed transport receipts**. All records are offline inputs. This phase checks signatures, deterministic ancestry, nonce and sequence constraints, and **claimed** chronology. It does not assert a genuine independent observer, provider-origin timestamps, distinct beneficial owners, or actual live registration before administrator responses.

## Protocol and frozen ancestry

The SHA-256-pinned plan binds the exact frozen AETHER-341 plan, signed challenge, two answers, frozen AETHER-340 plan and custody receipts; an Ed25519 observer public key and controller claim; two distinct transport-witness public keys and controller claims; an explicitly supplied earlier registration hash; and exact sequence progression. Observer, transport, trust-root, and custodian signing keys must all be distinct, as must declared controller labels.

The observer signs a challenge registration containing the challenge SHA-256, prior-registration SHA-256, AETHER-340 high-water receipt head, a 32-byte nonce, sequence, and a UTC registration-time **claim**. Two transport witnesses independently sign receipts binding the exact original challenge, corresponding custodian answer hash, registration SHA-256, and prior receipt chain. The second receipt must point to the first. All three nonces must be distinct; transport sequences must increase one by one; their self-declared timestamps must be ordered after registration, no earlier than the corresponding answer, and within the challenge expiry claim. A registration timestamp must be no later than the first answer timestamp claim.

The offline `verify` path re-runs frozen AETHER-341 `verify` after new source pin and signature checks. The full `qualify` path re-runs frozen AETHER-341 `qualify`, including AETHER-340 and its AETHER-339/338 qualification checks. All prior source files remain unchanged.

## Critical adversarial boundary

A signed registration with an apparently earlier timestamp **does not prove it actually existed before custodian responses**. A single operator controlling the observer, trust-root, transport and custodian private keys may generate a complete plausible sequence later. Separate public keys and different declared controller strings are not independent key ownership or external trust-root provenance. The prior-registration hash is supplied, not verified from independently held history. GitHub and 0root.ai mirrors share owner lineage.

**Always HOLD:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `external_registration_independently_authenticated=false`, `independent_witness_key_custody_verified=false`, `trusted_challenge_response_chronology_verified=false`, `beneficial_controller_independence_verified=false`, `aws_key_origin_independently_authenticated=false`.

## Regression suite

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/342 -p 'test_*.py' -v

18 authored offline synthetic test cases cover valid signature bindings, HOLD governance, corrupted observer and transport signatures, shared custodian/observer keys, duplicate controllers, changed prior registration, frozen source tampering, registration after an answer, broken receipt predecessor, substituted answer hashes, reused nonces, transport before response, and expiry or sequence rollback. Do not report a pass count until the cases actually execute.

## Full frozen-chain qualification

    python3 aether/342/external_registration_gate.py --plan342 PLAN342.json --plan-sha256 PIN342 --plan341 PLAN341.json --plan340 PLAN340.json --plan339 PLAN339.json --plan338 PLAN338.json --capture338 CAPTURE338.json --rotation339 ROTATION339.json --prior339 PRIOR339.json --checkpoint339 CHECKPOINT339.json --receipts340 RECEIPTS340.json --external-prior-sha256 INDEPENDENT_PRIOR_PIN --challenge341 CHALLENGE341.json --answers341 ANSWERS341.json --registration342 REGISTRATION342.json --transport342 TRANSPORT342.json --bundle312 BUNDLE312.json --archive336 ARCHIVE336.json --plan337 PLAN337.json

Qualification is read-only and never grants physical authority. Private signing keys, AWS credentials, and potentially identifying signed custody records must not be committed to a public repository.

## Next natural bound — AETHER-343-RS

**Provider-observed registration before response, rather than a signed assertion of order.** Require a trusted external append-only checkpoint of the challenge registration captured before each custodian signs. Validate externally authenticated provider observation time, independent key custody, and bounded nonce reuse across sessions. Test complete post-hoc regeneration of issuer, observer, custodian and transport signatures against an independently retained earlier record. HOLD until real independence is established.
