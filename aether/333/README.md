# AETHER-333-RS — Signed Challenge Issuance and Claimed Freshness Bound

AETHER-333 extends AETHER-332's two-administrator challenge-response ledger with an **Ed25519-signed issuer envelope**, a pinned issuer key, an earlier pinned challenge high-water, and bounded issuance/expiration *claims*. The complete AETHER-332 signed response set, challenge batch and AETHER-330 capture hash are bound into each signed issuance record. Earlier frozen modules are imported, not rewritten.

The plan binds the AETHER-332 source plan and response SHA-256s, AETHER-330 high-water-capture SHA-256, the issuer's public PEM and fingerprint, issuer identity claim, preexisting high-water checkpoint hash, challenge ID, and maximum validity window (1–900 seconds). The original checkpoint includes a sequence, previous challenge ID, source AETHER-330 hash, and recorded UTC claim. The signed issue includes the new ID, previous-checkpoint hash, sequence increment by exactly one, independent 256-bit issuer nonce, two administrator response hashes, challenge batch hash, claimed issuance time and claimed expiry. Duplicate challenge IDs, backward clock claims, bad signatures, excessive validity windows, changed issuer keys, substituted responses, altered source evidence and replayed/nonconsecutive high-waters all fail closed. Full qualification re-runs frozen AETHER-332 and ancestors through AETHER-326.

## Assurance boundary

The issuer's key and the prior checkpoint are **supplied by the same caller as the evidence** unless separately authenticated. Cryptographic signatures prove possession of signing keys and consistent claimed fields; they do not prove live issuance, true nonce entropy, temporal order, independent control of issuer/administrators, or valid freshness now. The issuance envelope binds completed response hashes for offline audit; **it does not prove that issuance preceded the responses**. That requires a real externally authenticated challenge/response transport and independently trusted clock.

Always `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `challenge_issuer_independently_authenticated=false`, `challenge_freshness_independently_verified=false`, `administrator_custody_independently_verified=false`, `external_clock_authenticated=false`, `external_highwater_custody_verified=false`.

## Offline adversarial tests

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/333 -p 'test_*.py' -v

17 authored synthetic tests cover distinct issuer keys, signed issue metadata, replay, changed response/batch, changed prior checkpoint, unauthorized issuer substitution, nonconsecutive sequences, invalid time claim and expiry bounds, reused nonce, mutated AETHER-330/332 sources, and full frozen ancestry. **No production AWS calls** are performed.

## Full qualification (offline)

    python3 aether/333/signed_challenge_issuance.py --plan PLAN333.json --plan-sha256 PIN333 --source332-plan PLAN332.json --responses332 RESPONSES332.json --source330-plan PLAN330.json --capture330 CAPTURE330.json --prior333 PRIOR_HIGHWATER333.json --issuance333 SIGNED_ISSUE333.json --source331-plan PLAN331.json --record331 RECORD331.json --source329-plan PLAN329.json --root328 ROOT328.json --prior329 PRIOR329.json --receipts329 RECEIPTS329.json --external-baseline-sha256 BASELINE_PIN --root328-sha256 ROOT328_PIN --plan327 PLAN327.json --plan325 PLAN325.json --plan326 PLAN326.json --bundles BUNDLES326.json --capture326 CAPTURE326.json --witness327 SIGNED327.json --pub327 PUBLIC327.pem --statements328 STATEMENTS328.json --pubkeys328 PUBLIC_PEM_PATHS328.json

Production private keys and credentials must never be committed. GitHub and 0root.ai are same-owner mirrors, not separate trusted time/issuance witnesses.

## Next natural bound — AETHER-334-RS

Implement **pre-issuance nonce registration and externally retained challenge-response transport**, where the issuer signs its independent challenge *before* administrators respond, archived registration timestamps and checkpoint versions come from an externally authenticated clock, and challenge IDs are one-time use across custody domains. Preserve HOLD until real external provenance and independent control are established.
