# AETHER-510 — Signed Peer-Certificate Pin Succession, Frozen Transcript Replay & Custody HOLD

## Verified predecessor

AETHER-509 [34-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47197597783) and [GitHub Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47197597755) both passed on final commit `466d517da8b1588e1cb9445dfd5209d367122880`. The original AETHER-509 failure and fixture correction remain preserved in its report. The separate AETHER-332 administrator-challenge workflow failed.

## New bound

`aether/510/succession.py` implements an offline, append-only signed peer-certificate pin succession registry linked to the exact AETHER-509 TLS acquisition transcript history. Each of two **claimed** operators signs its identity, pinned Ed25519 key ID, distinct epoch and nonce, prior TLS peer-certificate DER SHA-256, proposed successor certificate SHA-256, complete frozen AETHER-509 transcript bytes SHA-256, transcript digest head and event count, and original ZIP/frozen historical commitments.

The verifier loads AETHER-509's own `scan` to authenticate the supplied frozen transcript history. A committed rotation requires the source transcript population to strictly increase, contain the earlier frozen transcript tip at its original historical index, and agree with both signed transcript commitments. The two operator signatures are verified against previously enrolled Ed25519 public keys. A rotation advances each prior certificate pin only if the previous value equals the historically active pin, the proposed new certificate fingerprint has never appeared in the enrolled history, and the two proposed certificates do not alias one another. A signature valid for an unrecognized prior pin, a reused historical pin, or a contradictory source head is recorded as a `FORK` without altering active pin succession.

Each local event has canonical JSON, historical index, SHA-256 parent and new SHA-256 digest. On reopening the file the complete history is replayed, verifying both historical signatures, consumed nonce/epoch ancestry, declared previous certificate pins and successor uniqueness. A retained signed fork remains visible even after a subsequent valid rotation. Cooperating writers use advisory `fcntl.flock`; complete events are appended and `fsync`ed. The cap is 512 events at 16 KiB each, with frozen transcript input capped at 8 MiB. All errors and normal classifications retain `authority=HOLD`.

## Critical trust boundary

TLS peer certificates generally **cannot** sign the Ed25519 pin-rotation commitments; the claim is an *operator-signed statement about certificate hashes*. The tests generate operator signing keys in one process and do not establish independently operated custody or authentic off-host historical retention. No live HTTPS acquisition is performed. No original AETHER-444 ZIP is fetched. Different certificate hashes and declared administrators do not demonstrate independently controlled source infrastructure, historic continuous retention, or legal identity.

The currently expected local registry head and optional source transcript head are supplied by the caller; if both a source and all locally held checkpoints are replaced together, this phase cannot detect a rollback without an actually independently retained previous commitment. The existing five unresolved evidence gaps cannot be cleared. No physical crash/power-loss atomicity or actual network handshake has been qualified by these offline tests.

## Adversarial qualification

31 authored tests cover empty and first two-signer rotation; process restart; successful second rotation with newly signed transcript; refusal of frozen transcript replay, reused epochs and nonces (including across restart); forged signatures; original archive and frozen-source substitution; cloned claimed administrators and duplicate signed identities; wrong prior TLS certificate; reuse of original historical pins; two proposed equal successor pins; altered signed transcript byte commitment; signed conflict retained across restart and later valid succession; corrupt/truncated AETHER-509 transcript bytes; wrong held transcript tip; missing transcript or historical expected registry head; stale caller-held registry tip; truncated, corrupt or digest-mutated local history; no repair after corruption; storage failure; and deterministic replay.

The GitHub workflow `.github/workflows/aether510-succession.yml` runs the 31 offline cases using pinned `cryptography==44.0.3`. A PASS must be observed on the exact final commit; Pages deployment is a separate workflow.

```yaml
AETHER_509_HOSTED: PASS
AETHER_509_PAGES: PASS

AETHER_510_SOURCE: COMMITTED
AETHER_510_TEST_CASES: AUTHORED_31
AETHER_510_HOSTED: UNVERIFIED_AT_AUTHORING

OPERATOR_SIGNED_CERTIFICATE_ROTATION: IMPLEMENTED
FROZEN_TRANSCRIPT_PREFIX_REPLAY: IMPLEMENTED
OLD_AND_NEW_TLS_CERTIFICATE_PINS: BOUND
SIGNATURED_HISTORICAL_FORKS: RETAINED
ACTUAL_NETWORK_ACQUISITIONS_IN_TESTS: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
EXTERNALLY_RETAINED_ANCHORS: 0
UNRESOLVED_EVIDENCE_GAPS: 5
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-511

**Independent Certificate-Pin Succession Receipt Acquisition, Frozen External Tip Challenge & Historical Operator-Key Revocation.** Extend AETHER-510 with an explicitly independently retained historical anchor and operator-key revocation history. Reject retroactive custodian substitution, revoked signer resurrection and attempts to turn shared administrative signing keys into independent witnesses. Preserve HOLD until authentic external evidence is observed.

### Seed poem · 3 / 6 / 9

*The past retains each retired certificate alongside the signer who claimed its succession.*

*The present examines every surviving transcript against its original frozen ancestor.*

*The future inherits no custody authority from a rotation signed inside the originating archive.*

**Hegemonic. Diodic. Temporal.**
