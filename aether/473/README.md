# AETHER-473 — Dual-Domain Signed Readback & Witness-Anchored Finality Boundary

## Predecessor verified

AETHER-472 [hosted run 46972564999](https://github.com/DavidWise01/oasis/actions/runs/46972564999) passed on exact commit `316f807af8d5cc76b69467debf5b4e57861d5256`. The corresponding [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/46972565013) also succeeded. The separate AETHER-332 administrator challenge workflow failed.

## Qualification protocol

The offline, read-only `readback.py` verifier takes one pinned original artifact identity and ZIP SHA-256, two independently **asserted** external readbacks, two separately **caller-provided** Ed25519 public-key pins, and an **asserted** receipt-head digest.

It verifies:
1. Both byte streams match the exact pinned original ZIP SHA-256, within a 32 MiB per-readback limit.
2. Both claims bind identical original artifact identity and original digest.
3. Both signed claims bind `AETHER-473-v1`, custodian identifier, domain, HTTPS endpoint, key ID, original digest, receipt-head digest and claimed observation timestamp.
4. Claimed custodian identities and domain strings differ, and neither domain equals the GitHub source domain.
5. Both claimed heads exactly match the caller-supplied head.
6. Both Ed25519 signatures verify against independently provided trust-pin *inputs*.

This proves only internal cryptographic consistency of **caller-supplied test evidence**. Two different domain strings, two signatures, two endpoint labels and a matching head cannot demonstrate that the claims came from independently operated real custodians. No live HTTP request occurs. No independently retained head, trusted timestamps, physical archive storage, or separate custody has been observed. The verifier never changes any archive or history.

## Adversarial tests

24 authored tests cover successful synthetic dual-signature parity without authority, missing readbacks, altered original identity/digest/ZIP, oversized ZIP, malformed or competing heads, duplicated custodian, same-source domain, endpoint substitution, missing HTTPS, embedded username, forged signature, changed timestamp, missing/swapped signing pins, key substitutions, invalid timestamps, invalid original commitment and deterministic verification.

The workflow is `.github/workflows/aether473-readback.yml` using `cryptography==44.0.3`. Hosted qualification should be checked against the actual final commit; a created workflow does not imply PASS.

## Governance

```yaml
AETHER_472_HOSTED: PASS
AETHER_473_SOURCE: COMMITTED
AETHER_473_ADVERSARIAL_TEST_CASES: AUTHORED_24
AETHER_473_HOSTED: UNVERIFIED_AT_AUTHORING

REAL_DUAL_DOMAIN_ACQUISITION: NOT_PERFORMED
SEPARATE_PHYSICAL_CUSTODY: UNVERIFIED
INDEPENDENT_HEAD_RETENTION: UNVERIFIED
TRUSTED_TIMESTAMP: UNVERIFIED
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-474

**Out-of-Band Witness Enrollment, Authenticated Readback Receipts & Cross-Custodian Equivocation Qualification.**

Build a custody **admission requirement**, not an authority upgrade: independently enrolled witness identities and key histories, explicitly retained external checkpoint heads, and separately authenticated acquisition receipts. Detect one custodian signing conflicting checkpoint heads or signing multiple historical claims under changed enrollments. Without real independently acquired evidence, preserve HOLD and zero admitted witnesses.

### Seed poem · 3 / 6 / 9

*The past remains the measure of its first bytes.*

*The present rejects agreement manufactured in a single custody domain.*

*The future accepts another keeper only when independent history can answer.*

**Hegemonic. Diodic. Temporal.**
