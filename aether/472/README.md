# AETHER-472 — Acquisition Provenance & Immutable External Receipt Ancestry

## Predecessor

AETHER-471 [GitHub Actions run 46970956431](https://github.com/DavidWise01/oasis/actions/runs/46970956431) passed against its final published predecessor commit. The separate GitHub Pages workflow failed, as did AETHER-332 administrator challenge.

## Protocol

`provenance.py` is an **offline, read-only evidence-claim verifier**, not a real network client. Each signed Ed25519 receipt binds protocol `AETHER-472-v1`, sequence number, previous receipt SHA-256, original artifact ID, original ZIP SHA-256, acquired ZIP SHA-256, acquisition endpoint label, claimed custody domain, asserted TLS peer fingerprint, timestamp string and key ID. A signing key must be independently supplied as a caller-side trust pin.

Receipt hashes use canonical JSON of the signed payload and signature bytes. The initial parent is 64 zeroes. Receipt sequences start at 1 without gaps. A bounded chain permits at most 1024 receipts. A supplied head claim must match the computed digest; **a caller-supplied matching head alone is not an independent external anchor**.

## Fail-closed cases

- Absent evidence: `NO_EXTERNAL_RECEIPTS_HOLD`.
- Missing or malformed metadata: `PROVENANCE_METADATA_INVALID_HOLD`.
- Broken sequence, ancestry or replay: `RECEIPT_REPLAY_OR_ANCESTRY_FORK_HOLD`.
- Original and acquired ZIP hash divergence: `ORIGINAL_BYTE_PARITY_FORK_HOLD`.
- Same declared provider: `SAME_PROVIDER_CLAIM_HOLD`.
- Missing separately provided key: `UNPINNED_ACQUISITION_SIGNER_HOLD`.
- Forged signature or altered signed fields: `ACQUISITION_SIGNATURE_INVALID_HOLD`.
- Supplied head differs: `EXTERNAL_HEAD_FORK_HOLD`.
- Matching signed chain and claimed head: `ASSERTED_HEAD_MATCH_CUSTODY_UNPROVEN_HOLD`.

An HTTPS-looking endpoint and TLS fingerprint supplied in a receipt **do not demonstrate actual TLS channel authentication**. A signed timestamp is not a trusted timestamp. The verifier does not possess the original ZIP bytes or fetch a real external archive. No claim establishes separate physical retention or independent custody.

## Qualification

22 authored adversarial test cases cover signed single- and double-receipt fixture chains, asserted head, missing/invalid records, capacity, duplicate/backward/forked sequence, wrong original digest and ID, invalid TLS metadata, same-provider assertion, missing trust pin, signature forgery, timestamp and endpoint mutation, head divergence and deterministic receipts.

Workflow: `.github/workflows/aether472-provenance.yml`. Hosted execution must be observed separately.

## Governance

```yaml
AETHER_471_HOSTED: PASS
AETHER_472_SOURCE: COMMITTED
AETHER_472_TEST_CASES: AUTHORED_22
AETHER_472_HOSTED: UNVERIFIED_AT_AUTHORING
LIVE_EXTERNAL_ACQUISITION: NOT_PERFORMED
TRUSTED_TIMESTAMP: UNVERIFIED
INDEPENDENT_EXTERNAL_ANCHOR: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-473

**Dual-domain independent readback and witness-supplied anchored-head qualification.** Require a genuine out-of-band retained receipt head from a separately authenticated custodian, independently acquired original archive ZIP bytes, mutually independent custodian enrollment, timestamp evidence and exact readback. Distinguish *repeated GitHub observations* from *independent external retention*. No repair or authority upgrade on absent evidence.

### Seed poem · 3 / 6 / 9

*The past does not rewrite its first witness.*

*The present traces every receipt through its inherited parent.*

*The future accepts no second keeper invented by its first.*

**Hegemonic. Diodic. Temporal.**
