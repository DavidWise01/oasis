# AETHER-496 — Socket-Bound DNS Pinning, TLS Host Identity & Archive Acquisition

## Verified predecessor

AETHER-495 [hosted qualification 47122785976](https://github.com/DavidWise01/oasis/actions/runs/47122785976) passed against commit `40e6768b7e26b4dc8c54b982d782da56d0ba638d`. Its [Pages deployment 47122785853](https://github.com/DavidWise01/oasis/actions/runs/47122785853) passed. The unrelated AETHER-332 administrator-challenge workflow failed.

## Implementation

`socket_transport.py` includes a real **opt-in** HTTPS transport, `pinned_https_get(endpoint,approved_ip,enabled=False)`. It rejects all numeric-IP hostnames, invalid original-host paths, private and non-global approved IP addresses, and mismatched enrollment commitments. It connects to the **numeric approved IP address** directly using `socket.create_connection`; checks `getpeername()` against that address before and after the TLS handshake; performs certificate-chain and original hostname verification using `ssl.create_default_context()` and `wrap_socket(server_hostname=endpoint.host)`; writes a simple HTTP/1.1 GET with the original Host header; refuses redirections, unknown status, HTTP compression and transfer encoding; enforces a Content-Length bounded at 2 MiB; and rejects truncated or trailing byte responses.

The source also provides `resolve_public`, a DNS lookup with global-address screening, but the live fetcher **does not itself resolve the hostname**, preventing independent re-resolution within its TCP connection. Production callers must establish and audit the independently approved address list before invoking the explicitly enabled fetcher.

`qualify` is a separate **offline injected transport** experiment. It checks two nominally distinct, caller-supplied pinned endpoints, a fresh nonce per endpoint, reported peer-IP equality, simulated TLS identity and no-redirect flags, exact ZIP integrity and SHA-256, original frozen-head commitment, and Ed25519 receipt signature. Its callback-provided peer and TLS flags are not independently verified by the socket API. Accordingly, fixture success is `TWO_SOCKET_CLAIMS_CUSTODY_UNPROVEN_HOLD`, not real connection qualification.

## Critical limitations

No live network fetch occurred in the hosted tests. The live downloader does not acquire a signed custodian receipt on its own; that requires a separately implemented, authenticated acquisition protocol. It has not been demonstrated against an actual independently managed archive holder. No out-of-band custodian enrollment, certificate SPKI pinning, historical ZIP provenance, or independently retained finality is established. The original AETHER-444 ZIP was not acquired.

The new transport is intended as a security-conscious building block, not proof of complete DNS-rebinding or supply-chain resistance; DNS answers, endpoint enrollment and operating-system network controls still need independent qualification. In particular, an independent custodian's physical or organizational independence is not inferred from the endpoint hostname, TLS identity or signing key.

## Adversarial tests

27 authored tests cover signed synthetic transport parity; network-disabled default; loopback, link-local and private IP rejection; invalid enrollment; cloned keys; missing endpoints; nonce replay; unconfigured or unavailable DNS; non-public DNS; failed transport; wrong claimed peer; missing TLS verification; proxy, redirect and HTTP status refusal; truncated or changed ZIP bytes; stale nonce; changed original SHA-256 and frozen head; forged signature; invalid transfer; malformed original target and deterministic replay.

Hosted workflow: `.github/workflows/aether496-socket.yml`. The workflow performs no network requests and must be checked against the exact last commit before hosted PASS is claimed.

```yaml
AETHER_495_HOSTED: PASS
AETHER_496_SOURCE: COMMITTED
AETHER_496_TEST_CASES: AUTHORED_27
AETHER_496_HOSTED: UNVERIFIED_AT_AUTHORING

OPT_IN_SOCKET_BOUND_HTTPS_FETCHER: IMPLEMENTED
TLS_HOSTNAME_VERIFICATION: IMPLEMENTED
PEER_CHECK_GETPEERNAME: IMPLEMENTED
HOSTED_REAL_NETWORK_FETCHES: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_SIGNING_CUSTODY: UNVERIFIED
INDEPENDENT_ORIGINAL_ARCHIVE_RETENTION: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-497

**Live TLS Socket Receipt Binding, External Archive Custodian Enrollment & Immutable Acquired-Bytes Checkpoint.** Require an independently authenticated custodian signing key and a signed response bound to the exact bytes acquired through the pinned TLS connection. Compare original ZIP against separately retained historical commitments. If independently controlled custody cannot be demonstrated, preserve HOLD.

### Seed poem · 3 / 6 / 9

*The past remembers the exact bytes, not the address that claims to hold them.*

*The present verifies the connected socket before trusting the signed story.*

*The future inherits continuity only through evidence retained beyond its creator.*

**Hegemonic. Diodic. Temporal.**
