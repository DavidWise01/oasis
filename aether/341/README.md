# AETHER-341-RS — Trust-Root Challenge and Two Custodian Responses

AETHER-341 extends frozen AETHER-340 with a separately keyed **Ed25519 trust-root challenge** and two Ed25519-signed custodian responses. It verifies local signature and ancestry consistency. It does **not** claim that the root key is independently administered, that a challenge was issued before responses in real time, that custodians are distinct legal operators, or that source AWS response origin was authenticated.

The pinned plan binds the original AETHER-340 plan and two receipt hashes, a trust-root public PEM and SHA-256, a declared controller label distinct from both custodian controller labels, an expected challenge ID, a separately supplied previous-challenge SHA-256, a minimum sequence and bounded claimed validity window (1–900 seconds).

The trust root must not reuse either custodian public key. The signed challenge binds the pinned plan, frozen second-receipt high-water head, previous challenge digest, current challenge sequence, issuer identity claim, issuer nonce of exactly 32 bytes and issue/expiry UTC claims. The two responses must use the **original AETHER-340 custodian keys** and match the signed challenge SHA-256, original controller and custodian identity, exact high-water head, distinct nonces, consecutive response sequences and strictly ordered response-time claims within the claimed challenge window.

The verifier invokes frozen AETHER-340 `verify`. The full `qualify` path additionally invokes frozen AETHER-340 `qualify`, which requalifies AETHER-339 rotation/high-water checks and AETHER-338 native RSA readback consistency, without editing earlier phase files.

## Boundaries

- A caller-supplied previous-challenge SHA-256 is **not** an independent outside high-water. An attacker with control of the plan and trust-root key may replace both.
- Distinct PEM public keys, IDs and controller labels do not establish independent beneficial control, separate signing-key custody or trusted issuer identity.
- Claimed UTC sequence and validity-window consistency are not proof of authenticated elapsed time.
- The signing protocol in this phase is an offline verifier, not a live challenge service.

Unconditionally retained: `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `trust_root_independently_authenticated=false`, `custodians_independently_controlled=false`, `fresh_challenge_externally_verified=false`, `authenticated_elapsed_time_verified=false`, `external_custody_verified=false`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/341 -p 'test_*.py' -v

17 authored adversarial tests use synthetic Ed25519 trust-root and custodian keys plus frozen AETHER-340 fixtures. Tests cover root-signature forgery, custodian-signature forgery, root key/controller reuse, challenge sequence rollback, changed historical high-water and previous-challenge hashes, oversized validity window, response replay, custodian substitution, nonce reuse, expiration and response-order rollback. Source readback is **not** test execution; GitHub Actions must establish a separate pass.

## Full read-only qualification

    python3 aether/341/trust_root_challenge.py --plan341 PLAN341.json --plan-sha256 PIN341 --plan340 PLAN340.json --plan339 PLAN339.json --plan338 PLAN338.json --capture338 CAPTURE338.json --rotation339 ROTATION339.json --prior339 PRIOR339.json --checkpoint339 CHECKPOINT339.json --receipts340 RECEIPTS340.json --external-prior-sha256 INDEPENDENTLY_HELD_PRIOR_PIN --challenge341 SIGNED_CHALLENGE341.json --answers341 TWO_SIGNED_ANSWERS341.json --bundle312 BUNDLE312.json --archive336 ARCHIVE336.json --plan337 PLAN337.json

No private signing keys or AWS secrets should be committed. The saved challenge artifacts must be retained outside the test fixture to evaluate a real protocol. GitHub and 0root.ai share owner lineage and do not count as independent custodians.

## Next natural bound — AETHER-342-RS

**Externally registered challenge, independently observed timestamps, and split custodian ownership.** Require each custodian to answer a challenge whose issuer signature and pre-response high-water are independently retained, then test a single controller replacing the full challenge, custody and AWS evidence chain. Remain HOLD unless independently authenticated source and custody are established.
