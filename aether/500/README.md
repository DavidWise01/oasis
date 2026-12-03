# AETHER-500 — Dual-Custodian Signed Tip Convergence & Crash Recovery Refusal

## Verified AETHER-499 predecessor

AETHER-499 passed its [25-case GitHub Actions qualification (run 47135879320)](https://github.com/DavidWise01/oasis/actions/runs/47135879320) and [Pages deployment (run 47135879151)](https://github.com/DavidWise01/oasis/actions/runs/47135879151) on the final commit `54b03d0a155777e4fb03c15c0087601ad07327b1`. The unrelated AETHER-332 administrator-challenge workflow failed.

## New bounded replay protocol

`convergence.py` imports the AETHER-499 append-only journal replay scanner. It verifies the original journal bytes, including canonical JSON, SHA-256 linked ancestry, transaction ordering and incomplete PREPARE quarantine, before consulting any receipt. Orphaned PREPARE cannot be silently marked committed or removed. The caller may require an exact prior historical tip, but a **caller-supplied tip is not independent historical custody**.

Two nominal custodians each present an enrollment SHA-256 commitment for their distinct Ed25519 public key, key ID and declared domain, and each must supply two independently challenged signed tip receipts. The receipt signs the exact journal head, record count, committed transaction count, original archive artifact ID, original ZIP SHA-256, frozen historical checkpoint, custodian identity, session and nonce.

The verifier rejects duplicate signing keys or domains, missing challenges, nonce replay, signer substitution, forged receipts, missing sessions, altered original ZIP ancestry and frozen commitments, and any disagreement on the journal tip or its event/commit counts. Authenticated disagreements are retained as explicit `SIGNED_TIP_ANCESTRY_FORK` records, with a `CROSS_CUSTODIAN_OR_SESSION_SPLIT` conflict when claims disagree. Success in the simulated cryptographic replay results in `DUAL_SIGNED_TIP_PARITY_CUSTODY_UNPROVEN_HOLD`.

## Evidence limitations

This is an **offline caller-held fixture**. The signers, keys, historical tips, challenges and claimed domains can all be created within one process, so there are no independently operated custodians, remote receipt acquisition, externally retained immutable checkpoint or independently acquired original AETHER-444 archive. Signature parity is not evidence of the signers' legal or physical independence. The historical journal is only as complete as its input; deletion of the entire ledger plus replacement of all caller-held heads may evade detection without authentic external evidence.

The prior AETHER-498 failed hosted run and its later corrected PASS remain recorded separately; AETHER-500 does not rewrite or authorize repair of any earlier evidence.

## 26 authored adversarial cases

The test suite covers four matching signed receipts; local tip binding; matching and forked prior tip; orphaned PREPARE quarantine; truncated or corrupt journal; deleted local history with and without a retained claimed tip; missing or cloned signers, domains and enrollment commitments; incomplete two-session challenges; repeated nonce; missing and duplicate signed responses; forged signatures; replaced original archive or frozen head; competing signed tip and transaction count; replayed nonce; substituted signer key; deterministic replay; and invalid immutable artifact ID.

The hosted workflow is `.github/workflows/aether500-convergence.yml`, pinned to `cryptography==44.0.3`. Its result and Pages deployment must be observed on the last exact commit before reporting PASS.

```yaml
AETHER_499_HOSTED: PASS
AETHER_499_PAGES: PASS
AETHER_500_SOURCE: COMMITTED
AETHER_500_ADVERSARIAL_CASES: AUTHORED_26
AETHER_500_HOSTED: UNVERIFIED_AT_AUTHORING

LOCAL_JOURNAL_REPLAY: IMPLEMENTED
TWO_NOMINAL_CUSTODIANS: SIMULATED
SIGNED_TIP_READBACKS: FOUR_SYNTHETIC
SIGNED_HISTORICAL_FORKS: PRESERVED
ORPHANED_PREPARE: RECOVERY_REFUSED
LIVE_EXTERNAL_READBACKS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-501

**Cross-Session Custodian Enrollment Persistence, Signed Frozen-Tip Consumption & Historical Fork Retention.** Make the declared enrollment and signed tip challenge consumption persistent across process restarts, refuse replay with newly generated challenge inputs, and ensure fork evidence is never erased or reclassified as accepted continuity. Retain HOLD without independently controlled external witnesses.

### Seed poem · 3 / 6 / 9

*The past retains each prepared transaction and each competing signature.*

*The present checks both custodians against one unfalsified historical ancestor.*

*The future earns no recovery from a consensus assembled inside one keeper.*

**Hegemonic. Diodic. Temporal.**
