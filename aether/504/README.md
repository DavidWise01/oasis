# AETHER-504 — Dual-Signed Absence Certificates and Historical Custody Admission HOLD

## Verified predecessor

AETHER-503 [25-test hosted qualification (run 47149682276)](https://github.com/DavidWise01/oasis/actions/runs/47149682276) passed on commit `ccc6e26375c5e87d7042b30afa2251a194d2efab`. Its [Pages workflow (run 47149682156)](https://github.com/DavidWise01/oasis/actions/runs/47149682156) **failed**. The separate AETHER-332 administrator challenge also failed. Preserve these outcomes; no historical repair or substituted PASS.

## New evidence boundary

`aether/504/certificates.py` verifies two nominally distinct Ed25519 custodians that sign an explicit **absence-of-independent-evidence certificate**, never a positive custody grant. Each signature binds custodian and enrolled key identity, round/session/nonce, original archive artifact ID, original ZIP SHA-256, frozen historical SHA-256, exact AETHER-503 gap-register head and event count, the five unresolved custody gaps and literal assertion `ABSENCE_NOT_AUTHORITY`. The AETHER-503 history is rechecked using its existing scanner before any certificate admission.

Each complete certificate comprises two signatures from separately declared identities with different domains and keys, unique session identifiers/nonces, an exact round identity, and a canonical JSONL transaction record. The record is hash linked, appended while holding an advisory `flock`, and `fsync`ed. Reopening the file replays every historical signature, refuses malformed/truncated records, rejects consumed rounds/sessions/nonces, and retains any conflicting signed head/count claim.

**A conflict is recorded as `CONFLICT` rather than treated as matching evidence.** The replay reports a retained conflict even if subsequent matching absence attestations are appended. A corrupted signature, changed record hash, historical gap rollback or false promotion is quarantined. No automatic modification or removal of historical evidence is authorized.

The journal is capped at 512 records, each no greater than 16,384 bytes. The unchanged five unresolved gaps are embedded in every signed claim. There is no API for setting `authority=PASS`, clearing a gap, admitting a witness or authorizing recovery. Simulated certificate parity always classifies HOLD.

## Evidence limits

The two custodian signing keys in the regression tests originate inside one process. **These are two simulated signers, not two independent administrators.** A matched pair of signed absence certificates is evidence only that these keys made matching statements. No actual external original AETHER-444 ZIP readback, independent keeper enrollment, independently administered historical anchor, network acquisition or independent external retention was observed. A local filesystem owner can still erase all local history and supplied expected heads; append-only software does not ensure sovereign nonrepudiation against that owner.

The workflow runs only fixtures. No physical crash/power-failure atomicity, network peer acquisition or distributed transaction finality is claimed. A retained `CONFLICT` is not permission to reconcile by rewriting the past.

## Adversarial qualification

30 authored tests exercise empty and matching certificates, restart, two rounds, duplicate consumed round, replayed session or nonce, cloned identity, domain substitution, forged signature, wrong original ZIP/frozen head, forged authority assertion, attempted gap deletion, signed tip/count splits, retained disputes across restart/follow-up, mismatched custodian rounds, missing/corrupt AETHER-503 source history, stale local certificate head, truncated/blank certificate lines, changed historical signature, changed historical digest, unavailable storage, no repair after corruption, deterministic replay and untrusted enrollment.

Hosted workflow: `.github/workflows/aether504-absence.yml`. Only a successfully completed run against the exact final commit qualifies as hosted PASS.

```yaml
AETHER_503_HOSTED: PASS
AETHER_503_PAGES: FAIL
AETHER_504_SOURCE: COMMITTED
AETHER_504_ADVERSARIAL_CASES: AUTHORED_30
AETHER_504_HOSTED: UNVERIFIED_AT_AUTHORING

DUAL_SIGNED_ABSENCE: IMPLEMENTED_OFFLINE
FIVE_UNRESOLVED_GAPS: IMMUTABLE
SIGNED_CONFLICTS: RETAINED_LOCALLY
INDEPENDENT_HISTORICAL_ANCHOR: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-505

**Externally Retained Absence-Certificate Readback, Cross-Process Attestation Succession & Provenance-Gated Admission.** Compare independently acquired historical certificate bytes and immutable original ZIP custody claims across separate custodians. Exclude replay, coerced key aliases and caller-owned mirror copies; preserve HOLD whenever actual external custody cannot be demonstrated.

### Seed poem · 3 / 6 / 9

*The past signs its missing witness without pretending it has appeared.*

*The present binds the absence to two accountable claims and retains their disagreement.*

*The future grants no finality until independent history can answer the challenge.*

**Hegemonic. Diodic. Temporal.**
