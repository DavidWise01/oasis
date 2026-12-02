# AETHER-478 — Durable External Head Exchange & Key-Pinned Readback Boundary

## Verified predecessor

AETHER-477's [hosted qualification 46991960763](https://github.com/DavidWise01/oasis/actions/runs/46991960763) passed on final commit `884686a965325a3d108d599646e889a9fac8a7e9`. The associated [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/46991960793) passed. The separate AETHER-332 administrator-challenge workflow failed.

## New qualification

`remote.py` evaluates **caller-supplied remote-head claims** using an Ed25519 key pinned separately from the response. A signed readback binds original ZIP SHA-256, artifact identity, frozen event count and head, asserted HTTPS endpoint and custodian domain, enrollment commitment, fresh challenge nonce, and monotonically constrained response epoch. The verifier rejects malformed or substituted endpoints, same-provider claims, unenrolled signing identities, signature forgeries, stale nonce, head substitution, and rollback. A separate comparison detects divergent claimed histories across two listed custodian domains.

The code deliberately **does not perform HTTP/TLS network I/O**, authenticate actual remote server identity, demonstrate separate control of storage, or establish independent trust-pin provenance. An attacker who controls both the asserted external record and the supposed external enrollment can manufacture an internally consistent signed claim. Even matching valid signatures and challenge nonce remain `KEY_PINNED_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD`. Two matching claimed domains likewise do not imply physical or administrative independence.

## Authored adversarial qualification

25 unit tests cover successful synthetic signature with HOLD, missing/mismatched pins, substitution of custodian identity, changed originals, signature forgery, stale epochs and event counts, mutated heads, nonce replay, endpoint/domain confusion, HTTP downgrade, embedded URL credentials, same-provider re-use, switched public keys, malformed pins, invalid initial commitments, challenge mismatch, dual-claim match/fork and missing second readback.

Locally, the 25-case adversarial prototype passed; the published hosted workflow `.github/workflows/aether478-remote.yml` must still be independently observed. No production external endpoint or independent custodian credentials were provided or contacted.

## Governance

```yaml
AETHER_477_HOSTED: PASS
AETHER_478_SOURCE: COMMITTED
AETHER_478_ADVERSARIAL_TEST_CASES: AUTHORED_25
AETHER_478_HOSTED: UNVERIFIED_AT_AUTHORING
REAL_REMOTE_ACQUISITION: NOT_PERFORMED
REMOTE_TLS_IDENTITY: UNVERIFIED
OUT_OF_BAND_TRUST_PIN: NOT_ESTABLISHED
EXTERNAL_FROZEN_HEAD: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-479

**Authenticated Remote Transport, Pinned Endpoint Identity & Independent Witness Retention Challenge**. Build a narrowly scoped opt-in HTTPS readback adapter that forbids redirects, private/internal destinations, source-domain relabeling, and mutable/caller-controlled credential substitution. It must verify authenticated endpoint identity, exact signed response bytes, a nonce issued outside the response, and separately retained checkpoint commitments. Keep HOLD unless authenticated real-world acquisition and independent retention are actually demonstrated.

### Seed poem · 3 / 6 / 9

*The past persists beyond its first keeper.*

*The present challenges each claimed remote memory with a fresh witness.*

*The future refuses an inherited authority that cannot prove its separate custody.*

**Hegemonic. Diodic. Temporal.**
