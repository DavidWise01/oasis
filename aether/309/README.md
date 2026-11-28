# AETHER-309-RS — Externally Signed S3 Readback Receipt & Credential Ancestry

Phase 309 introduces an *offline, signer-independent verification boundary* for already-captured AETHER-308 S3 versioned-object readback records. The new phase never modifies AETHER-308 or earlier freezes.

Its externally supplied Ed25519 receipt must bind the exact canonical SHA-256 of both first and second provider readbacks, the S3 object SHA-256, byte length and immutable version **claim**, the AWS STS calling-principal evidence SHA-256, source-history head, AWS request IDs from both readbacks, an explicitly pinned trust plan, and the SHA-256 of the declared provider/custodian/clock ancestry graph.

The verifier rechecks AETHER-308 raw S3 response bytes, returned version ID, Object Lock metadata and exact source high-water scope, and requires **different** AWS request IDs for the two captures. The signed receipt must match these fields exactly. A new SHA-256-linked, synchronous=FULL SQLite WAL ledger accepts one canonical receipt per nonce, stores the full signature-bearing statement, requires correct predecessor receipt hashes and a stable trust-plan pin, and offers read-only recovery with an externally supplied historical sequence/head checkpoint.

### Evidence boundaries

Ed25519 receipt verification proves only that a holder of the pinned key signed the canonical statement. The trust plan's provider, custodian and clock ancestry graph is operator supplied, so nonoverlapping labels are a **declared** separation rather than independently verified organizational ownership. The AWS STS identity is a **calling account identity**, not proof that its account owns the S3 bucket. The AETHER-308 S3 metadata is obtained over TLS with a client-signed SigV4 request, not a provider-signed retention attestation. Two distinct S3 request IDs prove two distinct request identifiers, not an independently authenticated observation interval or remote immutability. The locally stored journal and locally retained high-water pins may still roll back together.

All outcomes remain `operational_authority: HOLD`, `physical_act_allowed: false`, `physical_qualification_percent: 0`, `independent_external_custody_verified: false`, with no external time certification. The verifier performs no network requests, has no write-capable cloud operations, and does not create or sign a receipt for an external custodian.

### Offline regression suite

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/309 -p 'test_*.py' -v

19 authored offline cases use temporary synthetic AWS response fixtures and an ephemeral Ed25519 custodian signing key. They test exact digest binding, request ID substitutions, version/byte mismatches, forged signatures, ancestry cycles and overlap, trust/graph-pin conflicts, nonce replay, history modification and rollback. No live custodian or provider network requests are made during CI.

### Explicit verification and durable journaling

    python3 aether/309/signed_provider_receipt.py append --db /tmp/aether309.sqlite --scope scope307.json --config config308.json --identity sts296.json --first readback-first308.json --second readback-second308.json --trust independently-reviewed-trust309.json --trust-sha256 CANONICAL_TRUST_PLAN_SHA256 --receipt externally-signed-provider-receipt309.json

### Read-only recovery

    python3 aether/309/signed_provider_receipt.py audit --db /tmp/aether309.sqlite --external-seq 1 --external-head HIGHWATER_SHA256

### Next natural bound — AETHER-310-RS

Independently authenticated remote receipt retrieval, custodian-key controller proof, and a provider-request-log cross-check that anchors S3 request IDs and object versions to a remotely administered immutable log. Add provable external key-ancestry and time provenance, not merely three differently named mirrors. Maintain HOLD.
