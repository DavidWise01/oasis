# AETHER-489 — Three-Witness Signed Revocation & Immutable Succession Qualification

## Verified predecessor

AETHER-488 hosted [qualification run 47021476676](https://github.com/DavidWise01/oasis/actions/runs/47021476676) passed against `ed017887419cae3802ba23861b732f3734eab8f4`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47021476570) also passed. The unrelated AETHER-332 administrator challenge failed.

## New bounded offline protocol

`succession.py` replays an append-only ledger of three nominal witness identities, Ed25519-signed historical ballots, and Ed25519-signed revocation events. Each initial key enrolls at generation one, with a zero predecessor commitment. A successor may enroll only after the predecessor signed its revocation, only at generation+1, and only by binding the exact previous enrollment SHA-256. A witness must retain its declared custody domain across key changes; no public key or domain may be reused by a different nominal witness.

Any ballot signed with a retired key *after* its retirement event is refused. Earlier signed ballots are not discarded when a new key arrives. If a nominal witness signs competing heads in one historical epoch, `HISTORICAL_EQUIVOCATION_PRESERVED_HOLD` retains an explicit conflict record even after legitimate key rotation. A new common epoch requires all three witness identities to have observed it and their previous/current head pair to agree. Asymmetric succession, missing third signatures, altered originals, forged signatures, conflicting head histories, cloned public keys and broken enrollment ancestry remain HOLD.

Events contribute to a chained SHA-256 audit digest; the event order represents the caller-supplied input order rather than independently demonstrated real-world chronology. This is a read-only simulator; it performs no network I/O and cannot independently recover deleted events or prove separate custody.

## Adversarial qualification

28 authored tests cover three-signature baseline, missing third witness, signed key succession, rotated-key continuation, retired-key replay, unsigned revocation, wrong succession parent or changed domain, cloned successor public key and genesis custody domain, signed same-epoch equivocation before/after rotation, cross-witness head fork, asymmetric epoch, forged revocation and ballot, altered original ZIP, stale epoch, unknown key generation, empty revocation rationale, repeated retirement, malformed event, capacity, invalid genesis parent, no ballots and deterministic replay.

GitHub Actions workflow: `.github/workflows/aether489-succession.yml`. Hosted status must be observed against the final published commit, not inferred from authored fixtures.

## Evidence boundary

```yaml
AETHER_488_HOSTED: PASS
AETHER_489_SOURCE: COMMITTED
AETHER_489_TEST_CASES: AUTHORED_28
AETHER_489_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_REVOCATION_AND_SUCCESSION: SIMULATED
HISTORICAL_CONFLICT_EVIDENCE: PRESERVED_IN_INPUT_LEDGER
REAL_EXTERNAL_ENROLLMENT: NOT_PERFORMED
INDEPENDENT_HISTORICAL_RETENTION: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-490

**Three-Witness Succession Finality, Frozen Revocation Anchors & Independent Recovery Refusal.** Bind every key-generation transition to an externally retained checkpoint, challenge cross-session history replacement and prove irreversible retired-key consumption. Refuse automatic recovery or authority when historical anchors are only caller-held claims.

### Seed poem · 3 / 6 / 9

*The past remembers each signed head before the key retires.*

*The present keeps three inheritances without erasing their conflicts.*

*The future demands custody beyond the hands that wrote the ledger.*

**Hegemonic. Diodic. Temporal.**
