# AETHER-517 — Independent Source-Operator Challenge, Persistent Tip Attestation & No-Mirror Gate

## Verified predecessor

AETHER-516's [37-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47222024916) and [GitHub Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47222024915) both passed on exact final commit `57575c4a1ef5ceedcb62a4c3ef7d5341be2970a5`. Two earlier failed AETHER-516 hosted runs remain documented. The unrelated AETHER-332 administrator-challenge workflow failed.

## New trust boundary: NO MIRROR ≠ independent custody

`aether/517/nomirror.py` implements a bounded, append-only **operator-signed acquisition-tip challenge** over exact AETHER-516 inventory bytes.

Each of two originally enrolled Ed25519 operator keys signs the operator/key identity, claimed endpoint, fresh monotonic epoch and nonce, **the previous AETHER-517 challenge-journal tip**, SHA-256 of the full AETHER-516 source, exact byte length, record count, historical source tip, retained dispute count, a claimed off-host historical anchor SHA-256, and pinned original/frozen archive fingerprints.

Both claimed source copies are re-scanned through the predecessor's signed ancestry verifier, not merely compared by claimed digest. The verifier checks operator signatures, disallows key or identity aliases, requires two distinct claimed endpoint labels, verifies one-use challenge nonces and monotonic epochs across process restarts, and requires the previous journal tip in both newly signed challenges. A later matching source must retain its earlier historic source prefix at the original index; a shorter source, substituted historic branch, forged signature or malformed/truncated journal fails closed.

Two matching signed source copies are **explicitly classified `MIRROR`** and recorded as `MIRRORED_BYTES_NO_INDEPENDENT_CUSTODY_HOLD`, *not* as independently acquired parity. Two authentic but inconsistent source histories become an immutable `DISPUTE` event. Every prior dispute remains visible after restart and after any later mirror event. The journal retains complete signed claims, SHA-256 parent and event digest in canonical JSONL with 512-record capacity, 16 KiB per event, cooperating-writer file locks and `fsync`.

A declared external anchor SHA-256 is included in the signature but **not checked against any independently administered source**. This stage records and challenges that claim without elevating it into a trusted witness. In the offline fixture suite, two different endpoint labels, two signatures and matching bytes all remain under the control of a single local test process.

## Critical evidence boundary

There is **no actual network acquisition, independent historic anchor readback or original AETHER-444 ZIP acquisition** in this phase. The no-mirror rule refuses to treat duplicate source bytes as positive independent custody. Detecting shared bytes is not itself enough to prove whether operators are organizationally separate; even distinct bytes would not establish independent operation without authenticated outside provenance. A locally owned journal and caller-held expected tip can still be coordinated and rolled back together. Five unresolved evidence gaps remain, with zero accepted external witnesses, no recovery or historical repair, and **AUTHORITY: HOLD**.

## 36 adversarial regression cases

The offline suite covers empty and signed mirror cases, different locally enrolled operator keys with matching source bytes, restart parity, one-use challenge epochs and nonces (including restart), duplicate operator/endpoint labels, forged signature and original/frozen archive substitutions, signed previous-tip replacement, missing/stale caller-held tips, altered source SHA-256, byte count, record count and historical head, valid diverging operator inventories, immutable dispute across restart and subsequent mirror, genuine growing source ancestry, signed source rollback and historic prefix substitution, missing/truncated/corrupt source, torn or malformed local journal, event digest rewriting, no repair of corrupt history, unavailable storage, cloned operator enrollment and deterministic readback.

Hosted workflow: `.github/workflows/aether517-nomirror.yml`. Hosted qualification and Pages deployment are separate and must be checked on the **exact final commit**.

```yaml
AETHER_516_HOSTED: PASS
AETHER_516_PAGES: PASS

AETHER_517_SOURCE: COMMITTED
AETHER_517_ADVERSARIAL_CASES: AUTHORED_36
AETHER_517_HOSTED: UNVERIFIED_AT_AUTHORING

OPERATOR_SIGNED_TIP_CHALLENGE: IMPLEMENTED_OFFLINE
MATCHING_SOURCE_COPIES: MIRROR_NOT_CUSTODY
SIGNED_DISAGREEMENT: APPEND_ONLY_DISPUTE
CHALLENGE_NONCE_AND_EPOCH: PERSISTENT
ORIGINAL_HISTORICAL_SOURCE_PREFIX: REPLAYED

REAL_EXTERNAL_ACQUISITIONS: 0
INDEPENDENT_OPERATOR_CUSTODY: FALSE
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_EXTERNAL_ANCHORS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-518

**Immutable Off-Host Tip Response, Authenticated Custodian Independence & One-Use External Challenge Consumption.** A true outside witness must supply the exact original independently held checkpoint and prove it was retained under separate administrative control, not solely a local signature or common mirror. No positive historical admission without observed original archive evidence.

### Seed poem · 3 / 6 / 9

*Three witnesses challenge the origin that signed every claimed acquisition.*

*Six boundaries preserve the tip, nonce and disputed prefix beyond the mirror.*

*Nine commitments refuse to call locally duplicated evidence independent custody.*

**Hegemonic. Diodic. Temporal.**
