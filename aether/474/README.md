# AETHER-474 — Out-of-Band Witness Enrollment and Cross-Custodian Equivocation

## Verified predecessor

AETHER-473 [hosted Actions run 46979797463](https://github.com/DavidWise01/oasis/actions/runs/46979797463) completed successfully on commit `4601a959f26324fdd1ab6c8e386cacc7d63aebf5`; its [Pages workflow](https://github.com/DavidWise01/oasis/actions/runs/46979797558) also succeeded. The separate AETHER-332 challenge failed.

## Qualification design

The offline, read-only `witness.py` evaluator accepts caller-supplied witness enrollment records and signed checkpoint-head claims. Enrollment commitments bind witness identity, asserted custody domain, signing key ID, Ed25519 public-key bytes, epoch, and predecessor enrollment digest with canonical SHA-256 JSON. Every witness starts at epoch 1 with a zero predecessor; each successor must advance one epoch and identify the exact previous enrollment commitment, with the same asserted domain. All claims are checked against the provided original artifact ID and pinned ZIP SHA-256. Verification uses the enrollment's pinned public key, not a key from an untrusted claim.

Competing **validly signed** checkpoint heads from the same witness across one or more key epochs yield `CROSS_EPOCH_EQUIVOCATION_HOLD`. Different heads signed by different listed witnesses yield `CROSS_CUSTODIAN_CONFLICT_HOLD`. Invalid signatures and altered original commitments are rejected before a conflicting history is credited.

No witness enrollment is independently authenticated. The inputs are synthetic and domain strings are asserted; enrollment commitments are not actually stored by an external custodian. Distinct listed identities do not prove independent retention or real-world custodian separation. The classifier counts claimed identities for diagnostics but accepts **zero** witnesses for authority.

## Adversarial qualification

23 authored cases cover two matching signed claims, absent enrollments or claims, capacity, malformed keys, original-provider re-use, invalid genesis/epoch succession, duplicate enrollment, unregistered signer, forged signature, original commitment forks, malformed heads, cross-witness conflict, same-witness equivocation, changed signature-covered head, valid successor key ancestry, wrong successor parent/domain, successor historical equivocation, invalid original and deterministic readback.

CI workflow: `.github/workflows/aether474-witness.yml`. Check hosted execution independently before claiming PASS.

## Immutable governance

```yaml
AETHER_473_HOSTED: PASS
AETHER_474_SOURCE: COMMITTED
AETHER_474_TEST_CASES: AUTHORED_23
AETHER_474_HOSTED: UNVERIFIED_AT_AUTHORING

REAL_OUT_OF_BAND_ENROLLMENT: NOT_PERFORMED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
EXTERNAL_RETENTION: UNVERIFIED
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-475

**Frozen witness enrollment commitments, separately signed key-revocation chains and historical non-equivocation readback.** Record explicit retirement and replacement without allowing repudiation of previously signed conflicting histories. Require external custody before recognizing independent witness authority, and preserve HOLD on a conflict or missing evidence.

### Seed poem · 3 / 6 / 9

*The past binds every enrollment to its prior witness.*

*The present keeps competing signatures visible without reconciling away the conflict.*

*The future refuses borrowed authority from an unverified keeper.*

**Hegemonic. Diodic. Temporal.**
