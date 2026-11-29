# AETHER-334-RS — Pre-Issuance Registration & Ordered Challenge Transport

AETHER-334 introduces an **offline, observation-only** pre-issuance registration envelope and two signed transport receipts above frozen AETHER-333. Earlier phases and their files remain unchanged. It does not create challenges, contact AWS, or send remote messages.

The SHA-256 pinned plan binds the entire AETHER-333 plan and signed issuance, AETHER-332 plan and administrator signed responses, AETHER-330 saved high-water and AETHER-333 prior checkpoint. The registration uses the AETHER-333 issuer Ed25519 key to sign challenge ID and issuer nonce, batch and high-water identifiers, exact predecessor, issue/expiry claims, monotone registration sequence and complete response-set hash. Two **distinct** transport public keys must each sign an ordered receipt for the corresponding administrator response. The second transport receipt must hash-link to the first; both must hash-link to the signed registration.

The verifier rejects forged or swapped signatures, reused transport keys, shared issuer/transport keys, changed source hashes, mismatched challenge IDs, absent version identifiers, out-of-order transport sequence, broken predecessor hashes, registration outside the signed issue window, and transport timestamps that claim to be earlier than registration or later than expiry.

**Important qualification boundary:** The frozen AETHER-333 issuer envelope already includes the hashes of both responses. AETHER-334 therefore **cannot establish the real-world temporal order** of challenge issuance, registration and responses. The issued/registration/transport UTC fields are supplied claims, not externally authenticated timestamps. Storage version IDs are likewise claims, not observed S3 versioned readback. Two different Ed25519 keys do not prove two independent administrators. This phase validates local signed record consistency only.

Always `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `issuer_independently_authenticated=false`, `administrator_independence_verified=false`, `remote_transport_origin_verified=false`, `trusted_chronology_verified=false`, `external_highwater_custody_verified=false`.

## Offline adversarial regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/334 -p 'test_*.py' -v

17 authored synthetic regression tests cover signed registration, two transport signatures, challenge replay, changed response hashes, early/late registration, backward/expired transport, signature or identity substitution, reused keys, missing storage versions and mutation of frozen source records. No production AWS credentials or network access are used.

## Offline signed-record check

    python3 aether/334/preissuance_transport.py --plan PLAN334.json --plan-sha256 PIN334 --source333-plan PLAN333.json --issue333 SIGNED_ISSUE333.json --source332-plan PLAN332.json --responses332 RESPONSES332.json --capture330 CAPTURE330.json --prior333 PRIOR333.json --registration334 SIGNED_REGISTRATION334.json --transport334 SIGNED_TRANSPORT334.json

The check invokes the frozen AETHER-333 **offline** `check` function and its source pins, but does not run the entire AETHER-333 ancestral `qualify` graph. Full frozen ancestry remains a **separate required qualification gate**.

## Next natural bound — AETHER-335-RS

Use externally observed immutable provider event versions and independently authenticated timestamping to establish that issuer registration occurred **before** administrator responses, not merely that signed self-reported times are ordered. Explicitly test post-hoc fabrication of the entire consistent timeline and cross-account shared-controller collusion. Maintain HOLD unless authentic remote chronology and key custody are proven.
