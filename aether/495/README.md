# AETHER-495 — Endpoint Allowlisting, DNS Drift Challenge & Signed Original ZIP Guard

## Verified predecessor

AETHER-494's [hosted qualification 47121493291](https://github.com/DavidWise01/oasis/actions/runs/47121493291) passed on `60395a47250e6adaa4b10ee893dc3c6959f946ab`. [Pages deployment 47121493359](https://github.com/DavidWise01/oasis/actions/runs/47121493359) passed. The unrelated AETHER-332 administrator challenge failed.

## Qualification

The read-only `endpoint_guard.py` validates two caller-enrolled, distinct HTTPS archive endpoints and checks a supplied resolver before and after each simulated transfer. A claimed DNS answer must contain only globally routable addresses, without duplicates. The transfer's claimed peer IP must appear in the original resolution and be globally routable. A changed post-transfer DNS set or two claimed distinct custodians sharing a peer address is rejected. Every fetched ZIP must be structurally valid and its exact bytes must hash to the pinned original SHA-256. An Ed25519-signed transfer receipt binds original artifact identity, claimed peer address, archive and frozen head SHA-256, ZIP length, source identity and a fresh challenged nonce. Incorrect ancestry, nonce, signature or byte contents remain HOLD.

### Critical threat-model boundary

**The resolver and transport are injected simulations.** The source does not independently inspect an OS socket's connected peer address or pin TCP/TLS establishment to the validated DNS result. Checking a caller-reported peer IP **cannot prove DNS-rebinding resistance**: a malicious or compromised transport may report a different address from the actual socket. Production use requires a real adapter that validates its socket peer against a resolved, policy-approved public address before TLS authentication, disables redirects/proxies and address re-resolution to another destination, and preserves the hostname for TLS certificate validation. DNS, certificate and distinct custodian administration must be independently observed. This implementation does not establish those properties.

Public-IP acceptance is intentionally narrower than ordinary parsing: private, loopback, link-local, reserved, multicast and other non-global addresses are rejected. Both result and signature validation preserve `AUTHORITY: HOLD`. The existing AETHER-444 original ZIP bytes are not acquired in this phase; the test ZIP archive is locally generated.

## Adversarial regression

27 authored tests cover two matching source fixtures, loopback/private/IPv6-link-local IP rejection, malformed IP, missing enrollment, bad enrollment hash, HTTP and embedded credentials, cloned signing key, repeated nonce, missing resolver, private or mixed DNS answers, changed DNS answers, unpinned/private claimed connection peer, shared claimed peer, transport interruption, truncated and substituted ZIPs, altered frozen head, stale receipt nonce, forged signature, deterministic output and malformed original target.

The hosted workflow `.github/workflows/aether495-endpoint.yml` runs only fixture-based tests with `cryptography==44.0.3` and makes no actual network acquisitions. Qualification must be checked on the exact final commit before reporting PASS.

```yaml
AETHER_494_HOSTED: PASS
AETHER_495_SOURCE: COMMITTED
AETHER_495_ADVERSARIAL_CASES: AUTHORED_27
AETHER_495_HOSTED: UNVERIFIED_AT_AUTHORING

DNS_PUBLIC_ADDRESS_FILTER: IMPLEMENTED_OFFLINE
DNS_DRIFT_DETECTION: IMPLEMENTED_OFFLINE
OS_SOCKET_PEER_BINDING: NOT_IMPLEMENTED
DNS_REBINDING_RESISTANCE: UNPROVEN
REAL_EXTERNAL_ZIP_READBACKS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-496

**Socket-Verified DNS Pinning, TLS Peer Identity & Rebinding-Resistant Archive Acquisition.** Introduce a separately tested transport adapter binding an approved public IP to its actual connected peer while validating the intended original hostname under TLS. Fail closed on proxy redirects, connection mismatch, DNS rebinding and retained-host-key substitution. Distinguish local adapter tests from real independent custody, and preserve HOLD until original historical ZIP evidence is independently acquired.

### Seed poem · 3 / 6 / 9

*The past holds original bytes beyond the name of their keeper.*

*The present challenges the very socket beneath each signed claim.*

*The future confers no custody until independent origins survive the same test.*

**Hegemonic. Diodic. Temporal.**
