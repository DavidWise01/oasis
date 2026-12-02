# AETHER-480 — Pinned DNS, Direct HTTPS Readback and Acquisition Transport Boundary

## Verified predecessor

AETHER-479 hosted [run 46996107455](https://github.com/DavidWise01/oasis/actions/runs/46996107455) completed successfully against commit `9cf8df0c545557fb17a322bea03dccf3d9e32a26`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/46996107197) passed. The unrelated AETHER-332 administrator challenge continued to fail.

## New protocol

`https.py` offers an **explicitly opt-in**, direct HTTPS readback primitive. The default request is disabled. Input is a pinned exact DNS hostname, HTTPS URL, externally generated nonce, and timeout. It forbids source-provider GitHub, localhost, local/test/internal suffixes, URL credentials, fragments, non-443 ports and literal IP endpoints.

The adapter resolves DNS at request time and rejects the **entire DNS answer set** if even one address is non-global, malformed, or unexpected. It connects to the selected already-vetted numeric address rather than resolving again in the socket layer, limiting DNS rebinding and internal-network redirection. It uses the standard TLS CA trust store, verifies the certificate against the original hostname, and sends a fixed HTTP/1.1 GET request without proxy support. Redirects, failures, nonidentity content encoding and oversized bodies are refused. The body limit is 16 KiB. A timed direct socket is used.

The adapter exposes injectable resolver and dialer hooks **for deterministic unit tests**. Production callers must use the default direct DNS/socket/TLS path and must not mistake a mock callback for a real transport. This is not cryptographic pinning of a certificate public key; it is DNS hostname binding plus standard certificate validation. An actual independent enrollment of the remote custodian, historical archive-byte parity and externally retained checkpoint head are **not** performed by this module.

Response content is intentionally not treated as evidence of authority: the AETHER-479 Ed25519 claim verifier or a successor must validate the response separately, and even that would not establish physical or administrative independence.

## Adversarial qualification

25 authored Python tests cover disabled network, correct endpoint, HTTP downgrade, wrong host, URL credentials/fragment, localhost/GitHub/IP domain, nonstandard port, invalid nonce and timeout, public DNS, private/loopback/mixed DNS, absent or failed DNS, DNS capacity, connection errors, disabled TLS hostname verification, synthetic TLS readback, exact selected numeric destination, link-local metadata IP rejection and invalid address families.

The workflow `.github/workflows/aether480-https.yml` runs deterministic mocked tests with **no live remote acquisition**. Verify the hosted conclusion on the final commit before claiming that qualification passed.

## Security and evidence limits

- URL host matching does not prove an out-of-band enrollment or custodian independence.
- Standard CA validation authenticates an HTTPS endpoint, **not** independent archive retention.
- The mocked TLS path is a test double and is not a live authenticated channel.
- Neither HTTP readback nor caller-held receipts permit historical repair.
- No active remote endpoint is configured or contacted by this qualification.

```yaml
AETHER_479_HOSTED: PASS
AETHER_480_SOURCE: COMMITTED
AETHER_480_TEST_CASES: AUTHORED_25
AETHER_480_HOSTED: UNVERIFIED_AT_AUTHORING
HTTPS_NETWORK: EXPLICIT_OPT_IN
DIRECT_PINNED_DNS_IP: IMPLEMENTED
SYSTEM_TLS_HOSTNAME_VERIFICATION: IMPLEMENTED
REAL_EXTERNAL_ACQUISITION: NOT_PERFORMED
INDEPENDENT_EXTERNAL_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-481

**End-to-End Signed HTTPS Receipt Acquisition, Replayed Nonce Refusal & Independently Retained Original ZIP Challenge.** Combine actual direct TLS acquisition with a pinned Ed25519 identity and exact original-byte commitment. Require live externally retained timestamp and checkpoint proof before recognizing a new custodian; without it, preserve HOLD.

### Seed poem · 3 / 6 / 9

*The past retains its byte-for-byte inheritance.*

*The present connects to the named keeper without trusting a redirected road.*

*The future will not mistake a secured channel for independent historical custody.*

**Hegemonic. Diodic. Temporal.**
