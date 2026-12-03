# AETHER-494 — Opt-In Bounded HTTPS ZIP Transport and Dual-Source Receipt Parity

## Verified predecessor

AETHER-493's [hosted qualification 47116223866](https://github.com/DavidWise01/oasis/actions/runs/47116223866) completed successfully on commit `af724d8df34f1fc8a3c4fb93f4a88982a3aae6e5`; [Pages deployment 47116223902](https://github.com/DavidWise01/oasis/actions/runs/47116223902) passed. The separate AETHER-332 administrator challenge failed.

## Implementation

`dual_transport.py` adds a bounded HTTPS ZIP fetcher that is **disabled unless explicitly called with `enabled=True`**. It requires a pinned exact HTTPS hostname and conventional port, refuses embedded credentials, redirect following, numeric IP literals, localhost and `.local` hostnames, and reads at most 2 MiB with an 8-second request timeout. Standard system TLS certificate validation applies; the implementation does **not** pin resolved IPs, certificate SPKI, or independent endpoint ownership. DNS rebinding resistance is not independently qualified, and source enrollment remains caller controlled. Never feed untrusted hostnames to the optional live fetcher without separate network allowlist controls.

The read-only `qualify` function uses **two separately named, pinned sources**, a fresh nonce per source, an injected byte acquisition function, and an injected Ed25519-signed receipt provider. It checks the exact ZIP bytes, structural integrity without extraction, expected original ZIP SHA-256, byte equality between sources, original archive ID, frozen head SHA-256, byte length, source identity and signed nonce. It refuses missing or cloned source keys, duplicate hostnames, unapproved URLs, malformed ZIPs, interrupted transfers, forged signatures, stale challenge receipts and conflicting historical commitments.

The code is deliberately fail-closed: even successful byte/signature parity yields `DUAL_HTTPS_SOURCE_PARITY_CUSTODY_UNPROVEN_HOLD`. A caller-supplied URL or signing key cannot prove independent administrative custody, and a valid TLS certificate cannot by itself establish historically independent archival retention.

## Adversarial suite

27 authored Python tests cover two matching synthetic signed sources, default network disabled, missing source, untrusted enrollment, non-HTTPS and hostname mismatch, embedded credentials, cloned key or host, missing/replayed nonces, unconfigured transport, timeout, truncated or oversized ZIP, substituted exact ZIP bytes, forged receipt, stale nonce, wrong original ZIP/frozen head, source substitution, failing or missing receipt, byte-length fork, deterministic output and invalid original input.

The hosted workflow `.github/workflows/aether494-dual-transport.yml` runs the tests using only injected transports. **It never contacts external archive hosts**. The original AETHER-444 ZIP has not been acquired or verified in this phase. Hosted status must be checked against the exact final commit before reporting PASS.

## Custody limits

```yaml
AETHER_493_HOSTED: PASS
AETHER_494_SOURCE: COMMITTED
AETHER_494_ADVERSARIAL_CASES: AUTHORED_27
AETHER_494_HOSTED: UNVERIFIED_AT_AUTHORING

LIVE_FETCHER: OPT_IN_DISABLED_BY_DEFAULT
HOSTED_NETWORK_FETCHES: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
DUAL_SOURCE_PARITY: SYNTHETIC_ONLY
TLS_PUBLIC_KEY_PINNING: NOT_IMPLEMENTED
DNS_REBINDING_PROTECTION: UNVERIFIED

INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-495

**External Archive Endpoint Allowlisting, IP-Rebinding Defense & Independently Retained ZIP Finality Challenge.** Qualify DNS resolution and connection binding, disallow private or loopback address redirection, independently pin source public keys and custody enrollments, then verify original ZIP bytes against externally retained historical commitments. Keep HOLD where these cannot be independently observed.

### Seed poem · 3 / 6 / 9

*The past names its keeper but demands the bytes.*

*The present rejects the path that changes beneath a trusted name.*

*The future confers no custody from a certificate without independent historical proof.*

**Hegemonic. Diodic. Temporal.**
