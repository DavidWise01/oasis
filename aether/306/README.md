# AETHER-306-RS — Remote Controller, Witness & High-Water Acquisition

This phase adds a read-only, opt-in HTTPS acquisition verifier for an AETHER-305 signed challenge packet. The acquisition config pins the canonical AETHER-305 identity plan and complete challenge packet by SHA-256, the signed high-water receipt bytes and high-water signing key by SHA-256, the expected AETHER-305 witness journal sequence/head, and the exact controller/witness/high-water URLs.

Each capture uses AETHER-264 bounded public-IP HTTPS acquisition through AETHER-294's exact-byte observation validator. Controller and witness HTTP response bytes must match the **exact canonical preimages** of their frozen AETHER-305 signature statements, which AETHER-305 verifies under the operator-pinned plan. The high-water response must be a canonical Ed25519 signed AETHER-306 receipt binding the challenge nonce, packet digest, source head, witness journal sequence/head and remote high-water receipt nonce. All three response hosts must be distinct, though distinct hostnames do NOT prove separate controllers.

Every complete, accepted capture is appended as one atomic SQLite WAL batch using synchronous=FULL and a canonical SHA-256 head chain. A new capture requires a unique nonce and no changes to the pinned config. Two observation windows are supported. The read-only recovery auditor rechecks all original raw body bytes, receipt signatures, source pin continuity, manifest hashes and externally provided historical high-water sequence/head.

## Limits

The service ownership and separate custody of all keys, controller endpoints, TLS domains and high-water storage are **NOT established** by these checks. A self-operated signer can produce internally consistent receipts. The high-water sequence/head is a caller-specified claim; this phase does not contact an independently authenticated journal operator to prove actual retention or historical immutability. Successful transport over three hosts is not three independent witnesses. The collector does not establish authenticated elapsed time; the past does not promote physical authority. GitHub and the public 0root.ai mirror remain one owned source ancestry.

Every output preserves `operational_authority: HOLD`, `physical_act_allowed: false`, `physical_qualification_percent: 0`, and explicit unverified custody indicators. Earlier frozen phases are not edited.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/306 -p 'test_*.py' -v

The 18 authored regressions use ephemeral Ed25519 fixture keys and a mock HTTPS collector. No live external service, credential, or user-provided URL is contacted by the offline workflow.

## Opt-in acquisition

    python3 aether/306/remote_witness_acquisition.py capture --db /tmp/aether306.sqlite --config pinned-306-config.json --plan pinned-305-plan.json --packet signed-305-packet.json --config-sha256 SHA256_OF_CANONICAL_CONFIG --nonce fresh-window-nonce-306

## Read-only recovery

    python3 aether/306/remote_witness_acquisition.py audit --db /tmp/aether306.sqlite --config pinned-306-config.json --plan pinned-305-plan.json --packet signed-305-packet.json --config-sha256 SHA256_OF_CANONICAL_CONFIG --external-seq 1 --external-head INDEPENDENTLY_RETAINED_64HEX

## Next natural bound — AETHER-307-RS

Prove that the externally hosted high-water data is **actually** retained under an independent custodian, not merely signed by caller-pinned keys: challenge provider authorization, read back exact versioned bytes and signed receipts from externally authenticated endpoints, distinguish controlled operator mirrors from truly distinct source ancestry, and require separately authenticated time evidence. Remain HOLD.
