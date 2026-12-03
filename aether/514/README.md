# AETHER-514 — Signed Readback Manifest, Nonce High-Water & Custody Dispute HOLD

## Verified predecessor

AETHER-513 [34-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47208103754) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47208103607) both passed on final commit `82e1fc4cc1c495148701c1604be4626c76991841`. The separate AETHER-332 administrator-challenge workflow failed.

## Bound

`aether/514/manifest.py` binds two **claimed** keeper identities to independently signed, canonical manifest messages describing the exact supplied AETHER-513 checkpoint journal bytes: SHA-256, length, historical source head, record count, retained upstream fork count, claimed external anchor SHA-256, and frozen original archive commitments.

A `round` integer acts as a per-keeper monotonic nonce high-water. Each new local journal event rejects reused/lower round numbers and duplicated challenge nonces even after process restart; every signed historic round and nonce is verified on replay. An attempted mutation to a stored signature, parent digest, record index or event digest quarantines the entire journal. The historical result remains append-only, bounded to 512 events, each at most 16 KiB, protected against cooperating writer races by advisory flock and fsync after append.

Each input source copy is independently parsed and verified by the existing AETHER-513 signature and history scanner. Both signed manifests must match the exact bytes of their corresponding copy. A pair of matching source snapshots and **matching claimed external anchor commitments** records a local `PARITY` event. Divergent signed source histories or contradictory anchor claims record an immutable `DISPUTE` event instead of fusing custody histories. Once recorded, that dispute remains present on restart and after later matching evidence. For a matching successor, the full previously observed source prefix must remain at its original index; replayed old populations, changed prefixes, stale expected heads and corrupt source input fail closed.

## Evidence limits

The keeper key pairs and source copies in regression tests are generated inside one local test process, with no actual external independent keeper or original AETHER-444 ZIP acquired. Claimed external anchor hashes are not independently read back or authenticated. A copied manifest signed by a second local key is not evidence of separate administrative control. This implementation **never grants external finality, custody authority or historical repair**. The five missing evidence requirements persist and all outcomes have `authority: HOLD`.

A locally held checkpoint can detect divergence only while that checkpoint survives; a filesystem owner able to replace all journal and caller-held tip copies can still perform coordinated rollback. Neither atomic distributed transactions, real off-host acquisition nor independent historical archive retention is qualified by this offline test suite.

## Import-identity reconciliation

The predecessor module is imported under its canonical `offhost` name instead of re-evaluating the same Python source under a second dynamic module identity. This preserves the original AETHER-513 Keeper class during cryptographic replay and regression fixture construction. Corrective source commit: `d7c2cd312c74d8d0a0a14fb02baaed0626a0ce08`.

## Qualification

35 authored adversarial tests cover initial and successive parity, durable high-water on restart, repeated/lower rounds, replayed nonces, duplicate keeper identity/key, forged signatures and frozen original commitments, incorrect source bytes/count/tip/length, conflicting anchor and source histories with persistent dispute, source lineage growth, replayed older source or substituted history prefix, missing/invalid/truncated sources, stale or absent caller-held tip, corrupt/truncated hash-linked journal, nonrepair of corrupted source, missing storage, and deterministic full replay.

Hosted workflow: `.github/workflows/aether514-manifest.yml`. A completed PASS on the exact final commit is required for hosted qualification. GitHub Pages is independently checked.

```yaml
AETHER_513_HOSTED: PASS
AETHER_513_PAGES: PASS
AETHER_514_SOURCE: COMMITTED
AETHER_514_ADVERSARIAL_CASES: AUTHORED_35
AETHER_514_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_READBACK_MANIFEST: IMPLEMENTED_OFFLINE
NONCE_HIGHWATER: RETAINED_APPEND_ONLY
SOURCE_HISTORICAL_PREFIX: CHECKED
CUSTODY_DISAGREEMENT: RETAINED_AS_DISPUTE

INDEPENDENT_EXTERNAL_RECEIPTS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
UNRESOLVED_EVIDENCE_GAPS: 5
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-515

**Persistent External-Acquisition Envelope, Signed Nonce High-Water Inheritance & Independent Source-Operator Challenge.** Authenticate genuinely off-host historical receipts and original ZIP readback through independently administered endpoints; a manifest produced solely by the originating process shall not satisfy external custody. Preserve HOLD until those external observations exist.

### Seed poem · 3 / 6 / 9

*Three witnesses retain the original receipt's disputed ancestor.*

*Six boundaries preserve each increasing nonce beyond simulated agreement.*

*Nine commitments refuse authority when independent custody is still absent.*

**Hegemonic. Diodic. Temporal.**
