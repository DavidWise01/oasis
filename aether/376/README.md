# AETHER-376-RS — Externally Pinned Archive Capture Reconciliation

**Disposition: HOLD. No actual external custodial history or trusted timestamp was established.**

This read-only, standard-library phase checks exactly three *supplied* archive captures against a separately supplied SHA-256 of an anchor manifest, with an event challenge commitment and strict UTC ordering. It compares each decoded capture byte-for-byte through SHA-256 to the expected checkpoint digest and preserves the distinction between a valid reported HTTPS policy and authenticated independent transport evidence.

## Qualification

```bash
python3 -m unittest discover -s aether/376 -p 'test_*.py' -v
```

23 locally executed adversarial tests passed before publication. Cases cover body and log-key mutation, anchor pin replacement, challenge rewriting, duplicate or missing source, UTC impossibility, pre/post-event order, invalid URLs, malformed and oversized base64, false size types, missing receipt hashes, the fixed-pin detection counterexample and all-input coordinated repinning when the pin is mutable.

Exact-byte agreement is restricted to 65,536 bytes per record, canonical base64, three unique source labels, and committed SHA-256. The claim of retrieval via `SYSTEM_CA_HTTPS` remains caller-reported metadata; a `receipt_sha256` is only a syntax-validated commitment, not a proof of signature or custody. The source URLs are checked for a simple HTTPS scheme but no network request is performed; they are not sufficient for secure untrusted URL acquisition. This module must not be used as an SSRF-safe URL fetcher.

## Evidence limitations

The caller may construct all three matching capture records, all timestamps, log-key digest and anchor hash. If the separately fixed historical anchor hash is genuinely held beyond the controller's access, rewrites are detectable; if the anchor hash is also replaced, alternate synthetic histories remain possible. This phase does not demonstrate either external retention or trusted publication time.

No earlier AETHER-361–375 source is modified. All outcomes retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

CI workflow: `.github/workflows/aether376-external-evidence.yml`. Hosted execution needs its own GitHub Actions run evidence; code and readback alone do not prove it.

## AETHER-377-RS — Next natural bound

Qualify a real independent archive provider and obtain reproducible historical evidence: exact HTTPS response bytes and TLS verification results, source identity, authoritative publication/timestamp proof, an outside-held immutable anchor and a documented custody separation test. Do not elevate HOLD merely because three remote endpoints agree.
