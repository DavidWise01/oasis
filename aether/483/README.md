# AETHER-483 — External Nonce-Consumption History, Signed Replay & Rollback Challenge

## Verified predecessor

AETHER-482 [hosted qualification run 47000025695](https://github.com/DavidWise01/oasis/actions/runs/47000025695) completed successfully on commit `1e1735c5e931b052c109b6081a281a8f57964a4e`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47000025918) passed. A separate AETHER-332 administrator-challenge workflow failed.

## Qualification

`external.py` validates a bounded append-only sequence of Ed25519-signed **asserted external consumption receipts**. A receipt signs custodian, domain, key ID, sequence number, SHA-256 parent, consumed nonce digest, original archive ID and ZIP commitment, and explicit ADMIT or DENY decision.

Every claim must reconcile with a separately supplied public-key pin and exact original artifact fingerprint. Receipt sequence starts at one, the first predecessor is 64 zeroes, and each subsequent predecessor must match the SHA-256 of the prior signed receipt. Up to 1,024 records may be evaluated. The verifier rejects repeated ADMIT decisions for the same nonce, conflicting ADMIT/DENY histories, forged signatures, rewritten origins, broken parent hashes, replaced custodian identity, and missing or mismatched claimed external heads.

A fully signed history with an asserted matching head remains `SIGNED_CONSUMPTION_HISTORY_CUSTODY_UNPROVEN_HOLD`. A caller-supplied head **does not prove separately retained historical history**. Neither real HTTP readback nor atomic admission by a second custodian is implemented. No code changes or repairs the original archive.

## Adversarial qualification

28 authored test cases cover signed history with HOLD, absent/capacity/malformed records, sequence gaps and reordered histories, two-step chains, truncated history versus a claimed head, key substitution, forged signature, changed custodian/domain, mismatched original ID and digest, duplicate admissions, conflicting signed decisions, denied or missing expected nonce, forbidden repair decision, invalid commitments, and deterministic results.

An offline local prototype completed 28/28 tests. The published workflow `.github/workflows/aether483-external.yml` runs the committed suite; its hosted result requires separate verification.

## Evidence boundary

The phase uses synthetic fixture signing keys and caller-supplied claims. Real external atomic nonce admission, external retention, out-of-band independently enrolled custodian key ownership, and trusted timestamp finality are **unverified**.

```yaml
AETHER_482_HOSTED: PASS
AETHER_483_SOURCE: COMMITTED
AETHER_483_TEST_CASES: AUTHORED_28
AETHER_483_HOSTED: UNVERIFIED_AT_AUTHORING
EXTERNAL_ATOMIC_ADMISSION: NOT_PERFORMED
EXTERNAL_READBACK: NOT_PERFORMED
EXTERNAL_HEAD_CUSTODY: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-484

**Independent External Admission API & Out-of-Band Consumption Retention Qualification.** Require a real separately administered nonce-consumption service, authenticated readback of a retained admission record, immutable history head, independently provisioned signing trust pin, and rollback-resistant challenge across separate sessions. If those prerequisites cannot be observed, keep HOLD and record the absence rather than simulate authority.

### Seed poem · 3 / 6 / 9

*The past remembers the first consumed nonce.*

*The present confronts every duplicate and every conflicting admission.*

*The future inherits no external authority from a history it cannot independently read.*

**Hegemonic. Diodic. Temporal.**
