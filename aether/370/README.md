# AETHER-370-RS — Bounded HTTPS Evidence Acquisition & Exact-Byte Capture

**Status: HOLD — independently retained historical evidence not established.**

The read-only acquisition adapter adds a production transport path using Python's system-CA TLS verification and a strictly validated HTTPS URL matching a caller-supplied host, alongside an injected offline transport for deterministic regressions. Redirects, URL credentials, URL fragments, nonstandard ports, encoded HTTP response bodies, non-200 responses, oversized bodies and body-digest mismatches fail closed. Body bytes are retained as base64; SHA-256 is computed over the exact captured bytes. The normal transport makes at most one bounded GET to its preconfigured destination, subject to system DNS/proxy configuration; it does not pin resolved IPs or prove independent network paths. Use only with a trusted operator-supplied host.

The plan and its `expected_body_sha256` are themselves caller-supplied and SHA-256-pinned. The `source_key_sha256` is a carried declared commitment, **not** a verified public key in this phase. Neither a successful HTTPS response nor a claimed retrieval UTC time proves that a receipt existed historically or that its publisher is independently controlled. No external historical receipt was fetched or independently checked as part of this phase.

## Execution

```sh
python3 -m unittest discover -s aether/370 -p 'test_*.py' -v
```

23 offline adversarial regression methods cover valid capture, TLS-only URL policy, host mismatch, redirect denial, changed body digest, response-size rejection, compressed-response denial, HTTP errors, timeout, TLS errors, network failure, altered plan pin, credentials/port/fragment denial, boolean bounds, altered encoded capture bytes, forbidden HOLD mutation, invalid/valid failure records, a full caller-controlled repin counterexample, empty body capture, and mocked-transport labeling.

A local implementation of the 23-case suite passed before repository publication. GitHub-hosted qualification requires separate run evidence.

## Outputs

Each capture records the source ID, URL, declared source-key hash, declared TLS transport policy, HTTP status, capture timestamp claim, raw body bytes (base64), SHA-256 and explicit state (`PRESENT`, `REMOTE_UNAVAILABLE`, `INVALID`). A capture record is validated separately against the frozen plan.

For clarity, `transport_tls_policy=SYSTEM_CA_HTTPS` means the normal transport was selected; it is not a remotely attested TLS handshake transcript. `INJECTED_TRANSPORT` means an offline or custom transport was supplied. A source-identity claim does not establish independent beneficial ownership.

## Immutable authority

`operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`. Frozen phases 361–369 remain unchanged.

## Next natural bound — AETHER-371-RS

Tie captured bytes to a verified, signed historical checkpoint and an authenticated service trust root. Validate reproducible remote snapshots from separately administered systems and independently preserved historical pin provenance. Keep each gate distinct: transport, content, signature, inclusion, time, beneficial control. Preserve HOLD.
