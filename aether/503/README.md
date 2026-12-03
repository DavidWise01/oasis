# AETHER-503 — Dual-Custodian Disclosure Replay, Nonce Succession & Evidence-Gap Registry

## Verified predecessor

AETHER-502 [27-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47147971346) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47147971367) both passed for final commit `b1fbf886f6c6f4ac94e42777fa24b3d421a256a0`. The unrelated AETHER-332 administrator challenge still failed.

## Bound

`gaps.py` introduces a durable append-only **evidence-gap registry** over signed historical disclosure bytes produced under the AETHER-502 scheme. It calls the actual AETHER-502 disclosure replay verifier before accepting any snapshot. The snapshot retains the number of authenticated source records, their SHA-256 head, the exact serialized source byte digest, preserved signed fork count, and five non-removable unresolved-evidence labels.

The immutable unresolved gap set comprises:
- Original AETHER-444 ZIP not acquired.
- External custodian identity not independently verified.
- Independent historical anchor unverified.
- External signed readback unverified.
- Operating-system socket and TLS external evidence unverified.

The registry accepts the next disclosure snapshot only when source record count strictly increases and the prior recorded source SHA-256 head appears at the same historical position in the new disclosure history. It requires signed disclosures from both declared custodians and denies erasure of any previously observed signed fork. The caller supplies an expected local evidence-register tip for compare-and-append. Records use canonical JSON, monotonically increasing local index, previous SHA-256, source head and byte digest, fork count and immutable gap set, followed by the new SHA-256 digest. The file uses advisory `flock`, `os.write`, `fsync` and a 512-record capacity.

**No mechanism exists in this phase to clear any gap.** Even matching Ed25519 signatures from multiple nominal custodians remain insufficient to establish their administrative independence or original ZIP provenance.

## Evidence and power limits

Both AETHER-502 disclosure bytes and AETHER-503 evidence registers are locally supplied. The two custodian identities in tests are simulated using keys generated in one Python process. The exact original AETHER-444 ZIP is never fetched, and no independent anchor keeper or remote custodian actually attests the history. A filesystem owner can erase both records and any caller-held tip; without externally held history this can evade rollback detection. Signed fork information is preserved *relative to the existing files*; it is not externally immutable.

The verifier rejects replay of already consumed disclosure snapshots, smaller historical populations, changed historical prefix, forged signatures, corrupted source ledger, attempted erasure of evidence gaps, missing claimed custodians, storage failures and malformed local history. **Authority remains HOLD**, with zero accepted external witnesses and no historical repair or recovery.

## Adversarial qualification

25 authored tests cover empty register, two signed custodians, process restart, duplicate disclosure replay, new nonce/session challenge succession, persisted fork followed by matching source claims, missing second custodian, forged historical signature, truncated/corrupt source histories, stale local gap anchor, missing retained local history detected by caller-held anchor, deletion not detectable without an external anchor, truncated/corrupt/hash-forked evidence register, gap-set erasure, altered record sequence, replacement of the original authenticated disclosure prefix, old source populations, missing storage, invalid enrollment pins, no repair after corruption and deterministic replay.

GitHub workflow: `.github/workflows/aether503-gaps.yml`. A hosted PASS must be confirmed for the exact final commit, not assumed from source publication.

```yaml
AETHER_502_HOSTED: PASS
AETHER_502_PAGES: PASS
AETHER_503_SOURCE: COMMITTED
AETHER_503_ADVERSARIAL_CASES: AUTHORED_25
AETHER_503_HOSTED: UNVERIFIED_AT_AUTHORING

PERSISTENT_EVIDENCE_GAPS: FIVE_UNRESOLVED
SIGNED_DISCLOSURE_REPLAY: IMPLEMENTED
MONOTONIC_SOURCE_PREFIX: IMPLEMENTED
PERSISTENT_SIGNED_FORK_DISCLOSURE: IMPLEMENTED
NONCE_SUCCESSION: SYNTHETIC
ACTUAL_AETHER_444_ZIP_READBACKS: 0
INDEPENDENT_EXTERNAL_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-504

**Externally Challengeable Evidence-Gap Witness, Dual-Signed Absence Certificate & Historical Commitment Custody Admission.** Require two authentic independent administrations to attest unresolved evidence gaps and retain a frozen historical checkpoint. If independent retention and authenticated original ZIP byte acquisition remain unobserved, permanently classify the attempt HOLD rather than upgrading simulated parity to finality.

### Seed poem · 3 / 6 / 9

*The past lists each missing witness beside its surviving signature.*

*The present keeps the absence visible even when two simulated custodians agree.*

*The future inherits no finality until its evidence survives outside the originating keeper.*

**Hegemonic. Diodic. Temporal.**
