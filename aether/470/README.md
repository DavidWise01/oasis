# AETHER-470 — Signed External Checkpoint & Custodian Authentication Boundary

## Verified predecessor

AETHER-469 [hosted run 46966792267](https://github.com/DavidWise01/oasis/actions/runs/46966792267) concluded SUCCESS on commit `265a1f69ff32dd93ec2782a7e10a11f45473e663`. Its [Pages workflow](https://github.com/DavidWise01/oasis/actions/runs/46966792459) also succeeded. A separate AETHER-332 administrator challenge failed on the same commit and must not be conflated with the AETHER-469 result.

## Signed claim protocol

`checkpoint.py` verifies canonical JSON domain-separated claims using Ed25519 and a **caller-supplied, independently pinned public key**. Bound fields: protocol `AETHER-470-v1`, original artifact ID, exact ZIP SHA-256, asserted observed-at string, key ID, custodian ID, and claimed custody domain. A matching signature proves possession of the corresponding pinned signing key; a claimed timestamp, independently retained original bytes, and external custody **are not proved**.

The public key pin must be provisioned outside the checkpoint; taking a key from the same untrusted claim would permit arbitrary self-signing. A matching textual `custody_domain` that differs from GitHub is **only a claim**. Test signatures use ephemeral fixture keys, not real independent witness material.

## Fail-closed rules

- Original identity or digest mismatch: `ORIGINAL_PARITY_FORK_HOLD`.
- Same declared GitHub custody domain: `SAME_PROVIDER_DOMAIN_HOLD`.
- No separate trusted key pin or custodian mismatch: `CUSTODIAN_PIN_MISMATCH_HOLD`.
- Signature substitution, missing signature or modified signed fields: `SIGNATURE_INVALID_HOLD`.
- Signature verifies and identities match: `SIGNATURE_VERIFIED_CUSTODY_UNPROVEN_HOLD`.

All outcomes: `authority=HOLD`, `accepted_witnesses=0`, `recovery_authorized=false`, `original_reissued=false`, `separate_custody_verified=false`, `independent_retention_verified=false`, `timestamp_independently_verified=false`.

## Qualification

18 authored adversarial unit tests exercise good signatures, forgeries, member parity forks, key substitution, custodian/domain spoofing, unverified pins, timestamp tampering, malformed commitments and deterministic output. The GitHub Actions workflow installs `cryptography==44.0.3` then runs the tests. **Hosted result is not assumed until observed.**

## Next natural bound — AETHER-471

Independent checkpoint **acquisition** and original-byte retention evidence: verify independent custodian API provenance, independently provisioned trust pins, complete original ZIP parity, signed timestamps or suitable trusted time proofs, and a second domain's independently retained record. Refuse authority elevation if any are absent.

```yaml
AETHER_469_HOSTED: PASS
AETHER_470_TEST_CASES: AUTHORED_18
AETHER_470_SIGNATURE_PROTOCOL: ED25519
REAL_EXTERNAL_CHECKPOINT: NOT_OBSERVED
EXTERNAL_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

### Seed poem · 3 / 6 / 9

*The past preserves its original commitment.*

*The present verifies signatures without inventing a second keeper.*

*The future inherits proof only when independent custody can be observed.*

**Hegemonic. Diodic. Temporal.**
