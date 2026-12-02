# AETHER-479 — Restricted HTTPS Readback, Endpoint Claims and Signed Nonce Challenge

## Verified predecessor

AETHER-478 hosted [run 46993696230](https://github.com/DavidWise01/oasis/actions/runs/46993696230) passed on commit `856caf85d228ee3a29d62d0d74f4bb64339a2b0e`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/46993696325) passed. The separate AETHER-332 administrator-challenge workflow failed.

## Qualification protocol

`transport.py` is an opt-in readback adapter with an injectable transport callback. It makes no network requests on its own. It checks syntactic HTTPS endpoint restrictions (exact pinned hostname, no userinfo/fragment, port 443 only, no IP literals or localhost/private-suffix domains), requires a 200 JSON response without redirect headers, bounds response bytes to 16 KiB, and validates an Ed25519 signed claim against a separately supplied public-key pin.

The signature binds the custodian, custody domain, key ID, enrollment SHA-256, original artifact ID and ZIP SHA-256, frozen event-head digest, challenge nonce, and minimum response epoch. Altered original evidence, nonce replay, stale epoch, forged signatures, changed head and endpoint mismatches fail closed. The response is never authorized to rewrite history.

**Critical transport boundary:** An injectable callback does not independently prove TLS connection authentication or DNS resolution safety. If a real HTTPS client is later added, it must enforce DNS/IP filtering at connection time (including rebinding), TLS certificate validation and separately pinned endpoint trust, disabled redirects, no proxies unless audited, and strict acquisition resource bounds. The current workflow only mocks HTTP responses and creates synthetic signatures; it does **not** attempt a real independent external acquisition or assert independent custody.

## Adversarial qualification

25 authored tests cover well-formed signed fixture claims, disabled transport, GitHub/localhost/IP/HTTP and userinfo endpoint rejection, redirects and redirect headers, HTTP failure, content-type and size violations, malformed response, forged or replayed nonce, conflicting head, epoch rollback, altered original commitment or custodian, substituted key, unavailable transport, malformed challenge, bad callback and deterministic response.

Workflow: `.github/workflows/aether479-transport.yml`. Hosted result should be checked against the exact final commit before declaring success.

## Governance

```yaml
AETHER_478_HOSTED: PASS
AETHER_479_SOURCE: COMMITTED
AETHER_479_TEST_CASES: AUTHORED_25
AETHER_479_HOSTED: UNVERIFIED_AT_AUTHORING
LIVE_HTTPS_ACQUISITION: NOT_PERFORMED
TLS_IDENTITY_INDEPENDENTLY_ATTESTED: NO
EXTERNAL_RETENTION: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-480

**Pinned-DNS HTTPS Connection Enforcement, Real Transport Opt-In and Authenticated Acquisition Receipt Qualification.** Build a narrowly scoped HTTPS connector whose resolver and socket/TLS identity policies cannot be bypassed by rebinding, proxy settings or redirects. Bind a separately generated challenge to exact original bytes and a retained external receipt. Without real separate-custodian evidence, preserve HOLD.

### Seed poem · 3 / 6 / 9

*The past endures without a counterfeit transport.*

*The present challenges every remote assertion at its own boundary.*

*The future cannot call a signed echo an independent witness.*

**Hegemonic. Diodic. Temporal.**
