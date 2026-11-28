# AETHER-310-RS — Exact Remote Receipt, Signed Provider-Log Claim & High-Water Anchor

AETHER-310 adds an **opt-in, read-only HTTPS evidence acquisition** layer around the AETHER-309 signed receipt for a specific S3 versioned object. It preserves all prior frozen phases. The plan is SHA-256 pinned and fixes: full AETHER-309 trust-plan digest, source graph digest, exact receipt bytes SHA-256, signed log bytes SHA-256, remote anchor bytes SHA-256, distinct HTTPS endpoint URLs, pinned Ed25519 provider-log and anchor public-key bytes, and expected remote high-water sequence/head.

Three public HTTPS GETs use the existing AETHER-264 DNS IP-pinning/TLS hostname validation and AETHER-294 exact-byte observation parser. Each response must be canonical JSON with a matching pinned raw SHA-256. The custodian receipt must match the original AETHER-309 signed receipt, and the full AETHER-309 offline verification is re-run against the pinned STS evidence, both original AETHER-308 S3 request records, source high-water and declared ancestry graph. The separately signed provider-log statement must contain the exact S3 request IDs, the original readback digests, source head, object digest and version. The separately signed remote anchor binds the SHA-256 of that log, the custodian receipt, and the expected external sequence/head.

The local journal accepts at most two explicitly initiated observation windows with unique nonces and a stable plan pin. Each complete acquisition atomically records the original transport observations under a SHA-256-linked SQLite WAL manifest with synchronous FULL. Its **read-only recovery audit** revalidates the stored raw bytes, all signing-key pins, the binding fields and an optional separately stored high-water sequence/head.

## Assurance boundary

The signed provider-log record is an **application-defined statement**, not AWS CloudTrail native validated provenance or a provider-issued signed receipt. Distinct HTTPS hosts and different Ed25519 keys do not independently establish separate controlling organizations. Signed high-water record bytes do not prove an immutable or externally administered archive. A local witness graph and a local historical pin may be rolled back in tandem. Two GETs do not authenticate elapsed time. Authentication of controller ownership and provider provenance remains **unverified**.

**All outputs remain** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, and all external custody/time/provider-authentication flags false. The public GitHub and 0root.ai mirrors share one owned source ancestry.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/310 -p 'test_*.py' -v

19 authored regressions generate synthetic S3 response evidence and ephemeral local signing keys; mock all HTTPS traffic. They cover forged provider-log and anchor signatures, changed request identifiers, substituted bytes and URLs, reused keys, nonce replay, partial acquisition failure, stored-journal corruption and remotely pinned high-water rollback. Offline CI does not contact AWS or an external custodian.

## Explicit opt-in acquisition

    python3 aether/310/remote_provider_log.py capture --db /tmp/aether310.sqlite --plan plan310.json --scope scope307.json --config config308.json --identity identity296.json --first first308.json --second second308.json --trust trust309.json --receipt receipt309.json --plan-sha256 PLAN_SHA256 --trust-sha256 TRUST_SHA256 --nonce fresh-window-nonce-310

## Read-only audit

    python3 aether/310/remote_provider_log.py audit --db /tmp/aether310.sqlite --plan plan310.json --scope scope307.json --config config308.json --identity identity296.json --first first308.json --second second308.json --trust trust309.json --receipt receipt309.json --plan-sha256 PLAN_SHA256 --trust-sha256 TRUST_SHA256 --external-seq 1 --external-head INDEPENDENTLY_HELD_SHA256

## Next natural bound — AETHER-311-RS

Verify a *native* AWS CloudTrail log-file integrity digest or other verifiable provider-origin record, bind AWS request IDs to the exact S3 version/readback, and distinguish the log-delivery custodian from the same AWS account with explicitly validated multi-source lineage. Leave provider, custody and physical authority in HOLD until independently validated evidence exists.
