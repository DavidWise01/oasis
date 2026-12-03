# AETHER-491 — Cross-Custodian Frozen-Anchor Split History & Recovery Quarantine

## Verified predecessor

AETHER-490 [hosted qualification 47028279723](https://github.com/DavidWise01/oasis/actions/runs/47028279723) completed successfully on commit `7436c8666782b98254cba68c8e9a6058786cccbf`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47028279747) succeeded. The separate AETHER-332 administrator-challenge workflow failed.

## New bounded reconciliation

`split_anchor.py` evaluates **synthetic, caller-supplied signed readbacks** from three nominal keeper identities across at least two independently challenged fixture sessions each. Every keeper presents a canonical SHA-256 enrollment commitment for its domain, key ID and public key; keys and declared domains must be distinct.

Each Ed25519-signed readback binds original artifact ID and ZIP SHA-256, frozen event prefix digest, signed revocation digest, signed ballot digest, frozen event count, session identifier and nonce. The verifier rejects missing keepers, cloned signing keys, duplicate custody domains, omitted session readbacks, reused or substituted challenges, forged signatures, original ZIP substitution, malformed frozen anchors and repeated session responses.

Within-witness divergent frozen anchors are preserved as `KEEPER_SPLIT_HISTORY`; between-witness discrepancies are preserved as `CROSS_CUSTODIAN_FROZEN_FORK`. Both result in `SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD`, with conflict entries attached. The canonical tuple can be compared to an earlier independently *asserted* frozen anchor, but the claim is not proof of external custody. Explicit `recovery_requested` always returns `INDEPENDENT_RECOVERY_NOT_AUTHORIZED_HOLD` on otherwise consistent synthetic signed histories.

## Adversarial qualification

28 authored regression cases cover consistent multi-session readback, recovery refusal, missing or cloned keepers, reused custody domains, bad enrollment digests, missing sessions or challenges, reused nonces, replayed sessions, duplicate responses, forged signatures, changed original ZIP/artifact IDs, both same-keeper and cross-keeper split histories, asserted frozen-parent mismatch/match, malformed anchor, keeper substitution, invalid records, bounded capacity, deterministic replay, changed revocation and ballot ancestry, and zero external custody authority.

Workflow `.github/workflows/aether491-split-anchor.yml` executes the synthetic Ed25519 suite with pinned `cryptography==44.0.3`. Its hosted outcome must be observed on the final commit before claiming PASS.

## Critical evidence boundary

No remote API is contacted. All six readbacks are generated within one fixture process; their signatures do not prove independently controlled signing keys, storage, physical custody or external readback. No original archive ZIP bytes are acquired, and no recovery or historical repair is authorized.

```yaml
AETHER_490_HOSTED: PASS
AETHER_491_SOURCE: COMMITTED
AETHER_491_ADVERSARIAL_CASES: AUTHORED_28
AETHER_491_HOSTED: UNVERIFIED_AT_AUTHORING

SIMULATED_KEEPERS: 3
SIMULATED_READBACKS: 6
LIVE_EXTERNAL_READBACKS: 0
ORIGINAL_EXTERNAL_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-492

**Original ZIP Byte Readback, Signed Custodian Receipt Parity & Cross-Session Acquisition Challenge.** Integrate live opt-in transport with exact original ZIP-byte digest comparison and signed frozen-anchor receipts. Reject wrong ZIP ancestry, stale receipt replay, internally controlled keeper substitution and missing independent retention. Do not elevate authority without real independently authenticated evidence.

### Seed poem · 3 / 6 / 9

*The past preserves the original bytes beyond any later signature.*

*The present confronts each competing keeper with the immutable archive.*

*The future authorizes no recovery where custody is only an echoed claim.*

**Hegemonic. Diodic. Temporal.**
