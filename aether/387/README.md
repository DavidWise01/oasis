# AETHER-387-RS — Real Rekor v1 Checkpoint Observation and Structural Qualification

**Status: HOLD. External historical custody, authentic Rekor signature under a trusted key, and trusted timestamp remain unverified.**

## Real public endpoint observed

On November 30, 2026, the public Rekor v1 GET endpoint was accessible via public web retrieval at:

`https://rekor.sigstore.dev/api/v1/log`

The returned JSON contained an active log with reported tree ID `1193050959916656506`, tree size `4067269612`, root hash `7458bcf898b39bd7866c54096fe1738d19c90a3b35c60c24be7e4d34ea301164`, and a signed tree head beginning `rekor.sigstore.dev - 1193050959916656506`. Two inactive shard records were also present. **This is a public-source observation, not an authenticated, timestamped historical receipt or an exact captured-response file saved in the repository.** The endpoint may return different values as the log grows.

References:
- [Live Rekor v1 API](https://rekor.sigstore.dev/api/v1/log)
- [Official Sigstore Rekor overview](https://docs.sigstore.dev/logging/overview/)
- [Rekor architecture specification](https://github.com/sigstore/architecture-docs/blob/main/rekor-spec.md)
- [Sigstore TUF-distributed trust](https://docs.sigstore.dev/cosign/signing/overview/)

Sigstore explicitly warns that a log's own public-key endpoint is not an independent trusted key source. Sigstore distributes trust-root material through The Update Framework (TUF), but this phase does **not** validate a TUF chain.

## Implementation

`rekor_v1.py` supports explicitly opt-in collection from one hardcoded HTTPS API endpoint and an offline byte-verification path. The default acquisition makes no network call. A strict JSON parser bounds response size to 16,384 bytes and verifies that each supplied signed-note origin, decimal tree size and base64 root hash agree with the corresponding root and size fields in the API response. It parses inactive shards and rejects duplicate tree IDs and malformed responses.

The signed-note signature text is treated as **unverified metadata**, not a valid Ed25519/ECDSA signature or independent witness. Raw response SHA-256 may be compared with a separately supplied digest; control of that digest is itself unverified. The opt-in acquisition is not invoked by CI. No historical timestamp validation or independent custody attestation is performed. The real remote JSON was observed through public web retrieval but *not independently re-fetched by the committed code*.

## Qualification

```bash
python3 -m unittest discover -s aether/387 -p 'test_*.py' -v
```

20/20 local regression tests passed on the qualification source. Cases cover legitimate sample format, no-network default, injected raw response, fixed byte digest, altered root, log ID, size and origin, missing signature line, invalid base64, duplicate shard, unknown or missing response fields, negative or boolean tree sizes, oversized bodies, malformed JSON, authority injection and all-input repinning.

**Hosted GitHub Actions execution still requires its own run evidence.** CI lives in `.github/workflows/aether387-rekor-public-checkpoint.yml`.

## Preserved boundary

Every result retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `independently_trusted_key_verified=false`.

## AETHER-388-RS — Next natural bound

Add actual Sigstore TUF root-of-trust verification and a checkpoint signature verifier using a genuinely authenticated, externally distributed Rekor key. Capture and retain exact response bytes with provenance. Distinguish TUF key validity, signature validity, log inclusion, consistency and independent historical timestamp as different gates; maintain HOLD until each necessary proof is established.
