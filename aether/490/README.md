# AETHER-490 — Frozen Three-Witness Revocation Anchors & Independent Recovery Refusal

## Verified predecessor

AETHER-489 [hosted qualification 47024290312](https://github.com/DavidWise01/oasis/actions/runs/47024290312) passed on commit `1945ae8a378d904e4381f1b3dd246d8a5eebe57b`. Its [GitHub Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47024289935) passed. The separate AETHER-332 administrator-challenge workflow failed.

## AETHER-490 qualification

`finality.py` imports the native AETHER-489 signed three-witness succession/revocation verifier rather than inventing a separate trust algorithm. A `Frozen` anchor binds exact event count, canonical SHA-256 of the historical event prefix, digest of signed retirement events, digest of signed ballots, and a declared holder label. The frozen historical prefix must be present in its entirety, byte-identically reconstruct its three commitments and independently pass AETHER-489 cryptographic replay before additional post-freeze events are assessed.

The verifier refuses truncated/reordered/replaced histories, substituted original archive commitments, altered frozen retirement or ballot digests, invalid signatures, revoked-key reuse after the freeze, unauthorized succession and replaced succession ancestry. New signed conflicts are retained as `PRESERVED_HISTORICAL_EQUIVOCATION_HOLD`, with the number of conflicts reported. Asymmetric three-witness continuation and conflicting recent heads remain HOLD.

A caller's successful claim to matching historical SHA-256 is **not independently observed external custody**. The declared holder and any `claimed_external_head` are inputs, not authenticated external readbacks. Rewriting both the original event stream and its caller-held frozen snapshot can construct a different self-consistent history. This implementation provides no remote retrieval or independent witness enrollment.

## Recovery authority

Even complete cryptographic parity returns `FROZEN_REVOCATION_PARITY_CUSTODY_UNPROVEN_HOLD`. With `recovery_requested=True`, the explicit result is `UNAUTHORIZED_INDEPENDENT_RECOVERY_HOLD`. The return structure never grants accepted witnesses, recovery authorization, repair authority, or independent custody status.

## Adversarial qualification

28 authored tests cover frozen prefix parity, explicit recovery refusal, missing/malformed snapshot, truncated history, removed/replaced ballots, reordered history, altered archive identity, forged revocation/ballot digests, caller-supplied external head parity/fork, signed revocation after freeze, valid successor enrollment, retired-key replay, replaced succession ancestry, missing retirement, forged retirement, preserved equivocation before and after rotation, conflicting three-witness heads, asymmetric continuation, deterministic replay, invalid snapshot creation, capacity, malformed tail, and retirement with attempted recovery.

Workflow: `.github/workflows/aether490-finality.yml`. The workflow runs synthetic signed evidence; its hosted conclusion must be independently observed for the exact final commit.

```yaml
AETHER_489_HOSTED: PASS
AETHER_490_SOURCE: COMMITTED
AETHER_490_ADVERSARIAL_CASES: AUTHORED_28
AETHER_490_HOSTED: UNVERIFIED_AT_AUTHORING

FROZEN_REVOCATION_ANCHORS: CALLER_SUPPLIED
HISTORICAL_CONFLICT_EVIDENCE: RETAINED_IN_REPLAY
INDEPENDENT_REMOTE_ANCHOR_READBACK: NOT_PERFORMED
THREE_EXTERNAL_CUSTODIANS: NOT_ESTABLISHED
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-491

**Frozen-Anchor Split-History Challenge, External Custodian Receipt Acquisition & Multi-Session Recovery Quarantine.** Compare competing frozen revocation anchors obtained from separate independently retained custody sources. Refuse recovery after conflicting anchors, historical deletion, forked revocations or missing original ZIP ancestry. Do not represent synthetic readbacks as real independent custody.

### Seed poem · 3 / 6 / 9

*The past freezes every retirement beside its original signature.*

*The present confronts the successor with the history it cannot replace.*

*The future grants no recovery to a record whose keeper cannot be independently found.*

**Hegemonic. Diodic. Temporal.**
