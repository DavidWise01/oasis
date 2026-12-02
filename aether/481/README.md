# AETHER-481 — Signed HTTPS Acquisition and One-Use Nonce Consumption

## Predecessor verification

AETHER-480 [hosted qualification 46997254222](https://github.com/DavidWise01/oasis/actions/runs/46997254222) concluded SUCCESS on commit `b52364f5572a40738945dda8dec4e5b877989bb5`. The corresponding [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/46997254211) passed. The separate AETHER-332 administrator-challenge workflow failed.

## Qualification mechanism

`acquire.py` composes the bounded direct HTTPS readback of AETHER-480 with the separately pinned Ed25519 signed-response verifier of AETHER-479. Network access remains disabled unless the caller explicitly enables it. It requires a separately provided `EndpointPin`, a challenge with original artifact identity, pinned ZIP SHA-256, frozen historical head, minimum epoch and fresh nonce, and an existing local nonce-reservation directory.

Before any transport attempt, a SHA-256 commitment of protocol label, custodian, artifact ID, and nonce is saved with exclusive file creation (`O_CREAT | O_EXCL`), flushed and fsynced. The same nonce cannot be consumed twice through this interface. A failed connection, interrupted attempt, malformed signed response, or signature refusal leaves the nonce consumed. Retries require an explicitly new challenge, not a silently regenerated historical artifact. A readback response is bound to the same URL and challenge nonce and constrained to AETHER-479's bounded signed JSON protocol.

**Trust boundary:** Exclusive local file creation is not a cross-machine atomic reservation or independent rollback protection. A writable local directory can be modified by its owner or replaced. This workflow uses synthetic signed fixture responses and injectable mock transport; it makes no actual independent custodian acquisition and does not download the original archival ZIP. The direct HTTPS default path is explicitly opt-in, and successful TLS plus signatures would still not establish separate custody or time finality.

## Adversarial qualification

20 authored tests cover signed response success with HOLD, disabled network, duplicate nonce, failed transport consuming the nonce, invalid endpoint/nonce before reservation, missing directory, changed nonce/head/original, stale epoch, forged signature, redirects, oversized response, new nonce admission, changed custodian identity, exact durable receipt content, refusal to overwrite, invalid input, and exclusive reservation replay.

Workflow `.github/workflows/aether481-acquire.yml` runs the tests with pinned `cryptography==44.0.3`. Hosted status must be observed on the exact final commit.

## Governance

```yaml
AETHER_480_HOSTED: PASS
AETHER_481_SOURCE: COMMITTED
AETHER_481_TEST_CASES: AUTHORED_20
AETHER_481_HOSTED: UNVERIFIED_AT_AUTHORING
SIGNED_RESPONSE: AETHER_479_V1
DIRECT_HTTPS: AETHER_480_OPT_IN
NONCE_CONSUMPTION: EXCLUSIVE_LOCAL_FILE
LIVE_EXTERNAL_ARCHIVE_ACQUISITION: NOT_PERFORMED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-482

**Cross-Process Nonce Reservation, External Durable Consumption Readback and Duplicate-Admission Challenge.** Verify one-use claims against independently held consumption history rather than a caller-writable local directory, reject lost/rewritten reservations and competing sessions, and preserve HOLD absent actual external retention.

### Seed poem · 3 / 6 / 9

*The past remembers each challenge before the channel opens.*

*The present consumes its nonce without forgiving an interrupted attempt.*

*The future refuses to confuse a signed reply with custody outside the first keeper.*

**Hegemonic. Diodic. Temporal.**
