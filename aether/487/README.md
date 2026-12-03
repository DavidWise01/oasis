# AETHER-487 — Independent Enrollment Claims, Cross-Session Epoch Challenge & Anti-Equivocation

## Verified predecessor

AETHER-486 [hosted qualification 47008681760](https://github.com/DavidWise01/oasis/actions/runs/47008681760) concluded SUCCESS on exact commit `2aebbf5a025986b08e39a0e46f81e5a2c0f42f2a`. The [Pages workflow 47008681587](https://github.com/DavidWise01/oasis/actions/runs/47008681587) also passed. The separate AETHER-332 administrator challenge failed.

## AETHER-487 qualification

The offline `challenge.py` verifier accepts a claimed out-of-band enrollment pin, two or more separately requested challenge IDs with fresh nonce values, and Ed25519-signed epoch observations. Each observation is cryptographically bound to its declared keeper identity, original artifact ID and ZIP SHA-256, signed historical epoch, predecessor head, current head, session ID, and exact challenge nonce.

The verifier requires the enrollment digest to agree with the presented public key and claimed identity. It checks signatures using the pinned public key and rejects source-provider identity, mismatched originals, malformed epochs and hashes, missing sessions, nonce replay, duplicate session responses, altered signed answers, and inconsistent predecessor heads across adjacent observed epochs.

Two different valid signed heads at the same epoch, or two distinct signed responses within a single challenged session, are classified `SIGNED_CROSS_SESSION_EQUIVOCATION_HOLD` with explicit conflict records. Two matching signatures from separate fixture sessions are classified `SIGNED_CROSS_SESSION_PARITY_CUSTODY_UNPROVEN_HOLD`.

**Crucial boundary:** The enrollment pin, nonce challenges, signed responses, and asserted session separation are entirely caller supplied. A correctly signed fixture proves that its generated key signed its message, not that the key was enrolled or held in independent custody. The code performs no actual network readback, remote attestation, independently retained checkpoint acquisition, or secure session isolation. Same-epoch historical agreement also does not prove complete custody ancestry outside the observed segment.

## Adversarial test coverage

27 authored Python tests include two-session matching signatures, missing sessions, bounded capacity, same-epoch equivocation, single-session conflict, duplicate response, nonce replay, unrequested session, malformed and repeated challenges, untrusted enrollment, same-provider source, substituted signing key, signature forgery, original ZIP and artifact substitution, wrong witness identity, malformed epoch/head, matching adjacent epochs, adjacent-epoch ancestry fork, invalid records, deterministic readback and preserved zero-witness authority.

Workflow: `.github/workflows/aether487-challenge.yml`. The hosted result is not asserted until observed on the final committed SHA.

```yaml
AETHER_486_HOSTED: PASS
AETHER_487_SOURCE: COMMITTED
AETHER_487_ADVERSARIAL_TESTS: AUTHORED_27
AETHER_487_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_CROSS_SESSION_CHALLENGES: IMPLEMENTED_OFFLINE
SAME_EPOCH_EQUIVOCATION: EXPLICITLY_REJECTED
INDEPENDENT_KEY_ENROLLMENT: UNVERIFIED
LIVE_REMOTE_SESSION_READBACK: NOT_PERFORMED
INDEPENDENT_CHECKPOINT_RETENTION: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-488

**Cross-Custodian Independent Key Provisioning, Signed Epoch-Head Arbitration & Three-Witness Finality Challenge.** Extend the two-session protocol to three separately pinned signers with independently retained historical commitments. Reject cloned signing keys across nominal custodians, competing epoch histories, missing third witnesses, and replayed historical arbitration. Preserve HOLD until real independent custody can be demonstrated.

### Seed poem · 3 / 6 / 9

*The past preserves each signed inheritance.*

*The present confronts competing epochs with separate challenges.*

*The future cannot infer independent finality from signatures held by one hand.*

**Hegemonic. Diodic. Temporal.**
