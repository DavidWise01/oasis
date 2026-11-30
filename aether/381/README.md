# AETHER-381-RS — Public Checkpoint Acquisition & Historical Publication Boundary

**Disposition: HOLD.** This phase implements reproducible, opt-in retrieval of a checkpoint byte stream and comparison against a separately supplied publication claim and historical root hash. No independent historic publication or verified timestamp is established by this phase.

## Reproducible capture

The default `acquire(...)` path performs **no HTTP request**; it records `NOT_ATTEMPTED`. An operator must explicitly inject a fetcher (including the `public_https` transport). The opt-in transport uses Python's system TLS certificate validation, refuses HTTP redirects, requests identity content encoding, enforces 1–65,536 bytes and a 1–15 second timeout, and records the SHA-256 and base64 of exact bytes. URL policy refuses credentials, fragments, query strings, unusual ports and selected private-looking names. **This is not a hardened SSRF-safe fetcher** because DNS resolutions and proxy forwarding are not constrained. Only trusted, operator-reviewed public endpoints may be supplied.

## Publication claim reconciliation

The `verify(...)` gate checks preserved capture bytes against a plan-pinned hash and an independently supplied SHA-256 value for a publication-claim object. It checks that the record ID and source label are consistent, then tests *claimed* chronology (publication predates the challenged event and is no later than retrieval). The publication record name, operator label and date remain **caller-controlled assertions**; this does not authenticate an archive, sign a checkpoint, validate an RFC3161 timestamp, or establish that the pin existed before the event. Earlier AETHER-380 provides a separate signed-root inclusion proof; this phase does not compose it into a single authenticated historical claim.

## Qualification

```bash
python3 -m unittest discover -s aether/381 -p 'test_*.py' -v
```

24 adversarial methods are committed: valid synthetic capture, default network opt-out, scheme and local-host restrictions, credentials and port rejection, changed plan pin, tampered bytes/digests, authority-state mutation, extra fields, false TLS metadata, error and compressed/oversized bodies, changed independent publication pin, swapped archive identity, post-event and impossible dates, invalid record ID, immutable anchor rejection, and full-controller coordinated repinning. The short-record-ID fixture was corrected in a follow-up commit.

No local or GitHub Actions test success is claimed without executing and observing the exact committed suite. The workflow is `.github/workflows/aether381-public-checkpoint.yml`.

## Immutable authority

Every output retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `external_root_authenticated=false`. A supplied external pin is not independent until its publication provenance is authenticated out of band. A signature or a public HTTPS origin cannot alone prove historical timestamp or custody.

Frozen phases AETHER-361–380 remain unchanged.

## AETHER-382-RS — Next natural bound

Compose authenticated signed-root inclusion, opt-in exact HTTPS capture and genuinely externally timestamped immutable publication evidence. Collect independently controlled public records with verification against externally authenticated key provenance, then check consistency across successive signed roots. Preserve HOLD until the independent witness itself is demonstrated.
