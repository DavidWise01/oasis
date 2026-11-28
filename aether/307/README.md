# AETHER-307-RS — S3 Provider Metadata and High-Water Reconciliation

Phase 307 adds a **read-only offline reconciliation gate** between the existing AETHER-297 owner-bound S3 metadata snapshot and AETHER-306 signed high-water receipt. It does not issue new network requests automatically or modify any earlier frozen phase.

A narrowly scoped, canonical configuration fixes AWS region, bucket, object key, non-null version ID, 12-digit expected bucket owner, historical source head, witness journal sequence/head, expected raw high-water SHA-256 and a minimum UTC retention deadline.

Both AETHER-297 snapshot reports must pass checks for all four operations (GetBucketVersioning, GetObjectLockConfiguration, HeadObject, GetObjectRetention). The verifier validates raw XML/base64 SHA-256, response host and allowed header list, original parsed metadata, explicit bucket and key pins, account-owner pin and version ID. It rejects absent or suspended versioning, disabled bucket Object Lock, different object-lock modes/dates, cross-account substitution and retention dates below the required minimum. AETHER-306 high-water raw bytes are separately hash-pinned and its Ed25519 signature is verified against the configured public key; the statement must bind the expected witness sequence/head, challenge nonce, packet SHA-256 and source head.

A complete reconciled batch is recorded in an append-only SQLite WAL journal with synchronous FULL, unique nonce, canonical SHA-256 hash chain, historical rollback checks and optional externally supplied high-water sequence/hash. Each output remains HOLD with physical qualification 0%.

**Assurance boundary:** These are HTTP/TLS and SigV4-client metadata observations, not provider-signed, independently attested immutable storage receipts. A successful expected-owner response is not proof of independently controlled AWS account credentials, externally independent key ownership or remote custody. Two matching provider observations do not establish authenticated elapsed time. A self-operated signer can attest its own high-water claims; the owned GitHub and 0root.ai mirrors are one ancestry. Caller-held high-water pins can be rolled back together with their local SQLite journal. Nothing in AETHER-307 authorizes ACT.

## Offline tests

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/307 -p 'test_*.py' -v

The 18 regression cases use fixed dummy AWS credentials, mocked S3 response bodies and an ephemeral Ed25519 key. No real AWS account, external custodian or endpoint is contacted by the offline workflow.

## Offline reconciliation

    python3 aether/307/provider_highwater_reconciliation.py record --db /tmp/aether307.sqlite --scope pinned-provider-scope.json --provider-first aether297-readback1.json --provider-second aether297-readback2.json --config pinned-aether306-config.json --packet signed-aether305-packet.json --highwater signed-aether306-highwater.json --nonce checkpoint-307-unique

## Read-only ledger recovery

    python3 aether/307/provider_highwater_reconciliation.py audit --db /tmp/aether307.sqlite --external-seq 1 --external-head EXTERNALLY_RETAINED_SHA256

## Next natural bound — AETHER-308-RS

Obtain real, permission-scoped, independently operated provider identity evidence and immutable object-version readbacks; challenge remote high-water custodians for exact original bytes across an independently authenticated observation interval. Treat every unverifiable source ancestry, untrusted clock, or missing provider signature as HOLD.
