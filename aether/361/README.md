# AETHER-361-RS — Historical Receipt and Coordinated Repinning Resistance

AETHER-361 introduces a **fixed external historical receipt hash** against the frozen AETHER-360 two-channel custody ledger. It provides a bounded offline stress test for the difference between cryptographic self-consistency and genuine independently held historical evidence. All frozen predecessor source files remain unchanged.

## Cryptographic contract

A SHA-256-pinned AETHER-361 plan binds the exact source AETHER-360 plan and signed custody-batch hashes, an Ed25519 historical-issuer public PEM and raw-byte SHA-256, a declared issuer identity, a historical receipt identifier, a separately supplied receipt SHA-256, and a maximum claimed historical UTC time. The issuer key and controller label must not repeat either declared AETHER-360 custody signer.

A signed AETHER-361 historical receipt includes the exact source AETHER-360 plan SHA-256, custody-batch SHA-256, recipient acknowledgment batch SHA-256, receipt ID, issuer claim, claimed issuance UTC, a 32-byte nonce and Ed25519 signature over the canonical record. The verifier validates all three ancestry commitments and requires the independently supplied receipt SHA-256 to match both the plan and the signed receipt. It rejects time claims earlier than the two custody records and later than the pinned cutoff.

The dedicated `challenge` function accepts a candidate rewritten AETHER-360 plan, rewritten custody batch and rewritten historical receipt. If the candidate actually differs, the test checks whether it remains compatible with the **unchanged historical receipt hash** and ancestor commitments. This is a **fixed-pin mismatch detector**, not an authenticated third-party challenge protocol.

The full `qualify` entrypoint invokes frozen AETHER-360 qualification (including all predecessor checks) after validating the historical receipt pin and signature.

## Limits

Any operator controlling the signing keys and every supplied external hash can create a coherent replacement. Matching a caller-supplied receipt and pinned digest **does not prove** that a third party actually retained it, that a public key belongs to an independent custodian, or that its issuance time predates the observed event.

Only a historical record retrieved and authenticated from an independently operated authority, using an externally trusted signing key and immutable prior publication evidence, can support an independent-custody claim. This implementation performs no network retrieval and retains `independent_custodian_authenticated=false`, `independent_historical_retrieval_verified=false`, `trusted_timestamp_verified=false`, `independent_beneficial_control_verified=false`, `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`.

## Test suite

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/361 -p 'test_*.py' -v

18 authored synthetic tests exercise a valid historical receipt, full frozen AETHER-360 integration, fixed externally pinned receipt immutability, alternate fully re-signed receipts, forged historical signatures, changed source AETHER-360/acknowledgment/custody hashes, impossible claimed timestamps, changed frozen plans or custody data, reused issuer signing key or controller, coordinated locally repinned branches, missing attacker variation, and the **critical self-controlled-anchor counterexample** where a rewritten receipt and rewritten external hash still match.

The GitHub workflow is configured for offline regressions. Authored source or test count alone **is not execution evidence**.

## Offline CLI

    python3 aether/361/historical_repinning.py --plan361 PLAN361.json --plan360 PLAN360.json --plan359 PLAN359.json --plan358 PLAN358.json --plan357 PLAN357.json --plan356 PLAN356.json --plan355 PLAN355.json --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --oldhead355 OLDHEAD.json --inclusion355 INCLUSION.json --newhead356 NEWHEAD.json --consistency356 CONSISTENCY.json --witnesses357 WITNESSES.json --gossip358 GOSSIP.json --acks359 ACKS.json --custody360 CUSTODY.json --receipt361 RECEIPT.json --plan-sha256 PLAN361_SHA256 --prior354-sha256 PRIOR354_SHA256 --prior-custody-sha256 PRIOR_CUSTODY_SHA256 --external-receipt-sha256 EXTERNAL_RECEIPT_SHA256 --external-old-root OLD_ROOT --external-new-root NEW_ROOT

Read-only; always nonzero/HOLD.

## Next natural bound — AETHER-362-RS

**Actual external historical retrieval and trusted issuer verification.** Require a public, previously published receipt from an independently controlled timestamp/transparency service; independently pin the service's public key and receipt identity; verify immutable old publication time and compare against an authenticated second retrieval channel. Test same-controller coherent re-signing while a genuinely outside root remains fixed. Keep all operational authority on HOLD.
