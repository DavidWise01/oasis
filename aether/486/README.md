# AETHER-486 — Monotonic External Epoch Claims, Recreated Database Replay & Signed Finality Challenge

## Verified predecessor

AETHER-485's hosted [qualification run 47003993715](https://github.com/DavidWise01/oasis/actions/runs/47003993715) succeeded on `b63be4c8ee38833a3e667c35b2067f42e6ea1ed0`. Its [Pages workflow](https://github.com/DavidWise01/oasis/actions/runs/47003993806) also passed. The unrelated AETHER-332 administrator challenge failed.

## Qualification

`epoch.py` evaluates caller-supplied, cryptographically signed claims of monotonic external consumption epochs. Each Ed25519-signed checkpoint commits to an original artifact identifier, original ZIP SHA-256, a locally observed historical head, a fresh challenge nonce digest, sequence epoch, predecessor checkpoint commitment, and declared external signer identity.

A valid first checkpoint starts at epoch 1 with a zero predecessor. Each subsequent epoch must increment exactly one, bind the preceding signed checkpoint hash, use a distinct challenge nonce, preserve the original archive commitment and verify against a separately supplied public-key pin. The challenger can provide a minimum epoch, a previously held newest checkpoint commitment, and a current reconstructed local history head.

The comparator rejects short histories relative to a retained minimum epoch; malformed or substituted signers; changed original archive fingerprints; reused nonce commitments; incorrect predecessor ancestry; forged signatures; a claimed current head that disagrees with the newest signed epoch; and a supposedly current checkpoint that differs from an earlier independently *asserted* digest.

**Critical finality limitation:** A public-key pin or minimum epoch supplied by the same party that controls the local archive is not an independent historical witness. This module performs no external API call, does not verify separately provisioned signer ownership, and does not secure the newest checkpoint in outside custody. The 25 fixtures are synthetic; successful signature and epoch reconciliation is `SIGNED_MONOTONIC_CLAIMS_CUSTODY_UNPROVEN_HOLD`, never approval.

## Adversarial qualification

25 authored unit tests exercise valid two-epoch claims, absent/malformed and over-capacity records, frozen epoch replay, reconstructed old local heads against a newer checkpoint, matching or conflicting held commitments, reordered/missing history, bad parent, repeated challenge nonce, signature forgery, post-signature mutation, custodian substitution, modified original ZIP hash, replaced signing key, same-provider assertion, malformed hash, invalid challenge, deterministic digest and claimed-signature-without-independent-storage boundary.

The workflow `.github/workflows/aether486-epoch.yml` executes the adversarial suite with pinned `cryptography==44.0.3`. Hosted qualification requires observation on the final published commit.

```yaml
AETHER_485_HOSTED: PASS
AETHER_486_SOURCE: COMMITTED
AETHER_486_ADVERSARIAL_CASES: AUTHORED_25
AETHER_486_HOSTED: UNVERIFIED_AT_AUTHORING

MONOTONIC_CLAIM_CHAIN: IMPLEMENTED
RECREATED_LOCAL_HEAD_CHALLENGE: IMPLEMENTED
REAL_EXTERNAL_EPOCH_SERVICE: NOT_CONTACTED
INDEPENDENT_CHECKPOINT_RETENTION: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-487

**Independent Epoch Custodian Enrollment, Challenge-Response Readback & Anti-Equivocation Across Multiple Sessions.** Require independently controlled key enrollment and durable epoch anchors on an external service, then challenge two sessions with fresh nonces to detect signer split history and retroactive receipt replacement. Until actual independent key custody and network readback are demonstrated, preserve HOLD.

### Seed poem · 3 / 6 / 9

*The past binds every epoch to its predecessor.*

*The present challenges an old head with a newer memory.*

*The future grants no finality to a witness held by the same hand.*

**Hegemonic. Diodic. Temporal.**
