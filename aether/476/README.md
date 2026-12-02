# AETHER-476 — Frozen-Head Ancestry, Omitted-Event Detection & Revocation Chronology

## Verified predecessor

AETHER-475 [hosted run 46985296712](https://github.com/DavidWise01/oasis/actions/runs/46985296712) concluded **SUCCESS** on exact commit `6e54342f807449b080ae104566d086c9030a27ea`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/46985296694) also succeeded. The unrelated AETHER-332 administrator-challenge workflow failed.

## New qualification

The offline `frozen.py` evaluator builds and compares an asserted `FrozenHead` snapshot against the original immutable, replay-qualified AETHER-475 lifecycle events. Every snapshot records:

- Exact historical event count and SHA-256 cumulative head.
- Canonical hashes of retired-key records and historical conflict records.
- A claimed custodian identity and custody-domain label.

The frozen prefix must be present in its entirety and pass AETHER-475 signature/epoch/revocation qualification. The computed prefix cumulative SHA-256, retirement digest, and conflict digest must all match the frozen claim before any subsequent events are evaluated.

A suffix can include a properly enrolled successor signing continued history. Reuse of a retired key, invalid successor ancestry, forged signatures, and rollback are rejected. A frozen record cannot be shortened, reordered, or made to omit a previously preserved equivocation without the prefix reconciliation failing.

Important limitation: a holder able to rewrite *both* the event history and its caller-supplied frozen checkpoint can manufacture a self-consistent story. This program does not independently authenticate the supplied snapshot, verify its actual storage domain, or prove wall-clock revocation chronology. Matching history is not independent historical finality.

## 23 adversarial tests

The authored suite covers frozen-prefix success, missing/malformed anchors, truncation, empty/capacity cases, reordered retirement events, deleted/replaced evidence, altered signatures, forged cumulative head, altered revocation and conflict digests, valid successor history, retired-key replay after a frozen boundary, preserved successor equivocation, previously frozen conflict survival and attempted deletion, malformed custody metadata, repeatability and invalid freeze creation.

Workflow: `.github/workflows/aether476-frozen.yml`. These are synthetic locally defined histories, not real independently acquired external archive receipts. Hosted qualification status must be checked against final committed bytes.

## Governance

```yaml
AETHER_475_HOSTED: PASS
AETHER_476_SOURCE: COMMITTED
AETHER_476_TEST_CASES: AUTHORED_23
AETHER_476_HOSTED: UNVERIFIED_AT_AUTHORING

EXTERNAL_FROZEN_HEAD: CALLER_SUPPLIED_ONLY
OUT_OF_BAND_READBACK: NOT_PERFORMED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-477

**Independent Head Readback, Split-History Challenge & Cross-Session Persistence Qualification.** Retain the externally readback frozen head and exact original-event ancestry across independent process sessions. Reject caller-held head substitution, simultaneous incompatible histories, and cross-run rollback. Without separately authenticated external custody, all purported independent heads remain unverified and authority stays HOLD.

### Seed poem · 3 / 6 / 9

*The past holds the frozen witness and its earliest signature.*

*The present refuses a repaired chain whose parent has disappeared.*

*The future remembers conflict even when a newer key disputes its inheritance.*

**Hegemonic. Diodic. Temporal.**
