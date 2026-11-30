# AETHER-379-RS — Opt-In HTTPS Acquisition & Historical Custody Boundary

**Disposition: HOLD. Independent archive history, authenticated key provenance, and trusted publication time remain unverified.**

AETHER-379 adds a bounded, read-only HTTPS response acquisition path with a default **no-network** policy. Calling `capture(plan, pin)` returns `REMOTE_UNAVAILABLE / NOT_ATTEMPTED` and performs no network request. An operator can explicitly provide `https_fetch`, which makes one system-CA TLS GET, rejects redirects, disallows compressed payloads, and reads at most one byte beyond the configured 1–65,536-byte limit. A transport injection interface permits deterministic testing without live archive traffic.

The verifier records canonical base64 exact bytes, SHA-256, reported UTC acquisition time, source URL, a declared anchor hash and a labeled transport mode; malformed or changed captures fail closed. Host validation rejects explicit IP hosts, internal/local suffixes, URL credentials, arbitrary ports, query and fragment fields. **This is not a hardened SSRF-safe fetcher:** DNS resolution, proxies, and resulting network routes are not pinned. The opt-in HTTPS path must only be used with operator-reviewed public domains in a trusted network environment; it cannot safely fetch attacker-selected URLs.

## Regression

```bash
python3 -m unittest discover -s aether/379 -p 'test_*.py' -v
```

23 test methods were executed locally and passed against the qualification implementation. They cover no-network default, HTTPS URL constraints, redirects, timeouts, network errors, HTTP failures, compressed and oversized bodies, altered bytes/hashes, changed plans, malformed captures, HOLD mutation, hostile host strings, fabricated transport assertions, coherent caller-controlled anchor repinning, and quarantine.

GitHub CI: `.github/workflows/aether379-retrieval.yml`. Hosted Actions execution must be separately confirmed.

## Evidence boundaries

SHA-256 matching verifies the captured bytes against a **supplied** commitment; it cannot prove when the commitment existed or who retained it. `SYSTEM_CA_HTTPS` indicates that the production Python TLS path was selected; it is not a portable TLS attestation artifact. `issuer_claim` remains a claim, not an authenticated identity. The current release does not perform an independent historical archive fetch or trusted timestamp validation. Frozen phases AETHER-361–378 remain unchanged.

Every outcome retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `provider_control_verified=false`.

## AETHER-380-RS — Next natural bound

Anchor historical data to an actual independently archived public transparency record. Preserve the exact response bytes, signed checkpoint, log-key source and independent timestamp evidence; verify against an externally held anchor whose publication predates the challenged event. Do not elevate historical authority from locally verified signatures or system-CA TLS alone.
