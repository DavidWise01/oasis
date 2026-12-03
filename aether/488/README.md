# AETHER-488 — Three-Witness Signed Epoch Arbitration & Cloned-Key Refusal

## Verified predecessor

AETHER-487 [hosted qualification run 47016600929](https://github.com/DavidWise01/oasis/actions/runs/47016600929) completed successfully on `cfab7de510c98d1fdd7d8dccc2dd31d92d01fcf0`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47016601034) passed. The unrelated AETHER-332 administrator-challenge workflow failed.

## Qualification protocol

The read-only, offline `arbitration.py` verifier requires **exactly three separately identified, caller-supplied witness enrollment pins** with distinct public keys, declared custody domains, and key IDs. Each enrollment's canonical SHA-256 commitment must match its public key and identity. Each signer must answer an independently specified session-and-nonce challenge with an Ed25519-signed ballot binding original archive ID and ZIP SHA-256, historical epoch, prior frozen head, new epoch head, signed witness identity and challenged session.

The arbitration gate rejects missing third witnesses, duplicated identity or key, reused domain or nonce, untrusted enrollment digest, altered artifact identity, missing/signature-forged responses, old epochs, conflicting signed heads, conflicting predecessor ancestry, and a previous head mismatching the challenger-provided frozen commitment. One witness producing two different valid signed ballots is retained as explicit equivocation evidence, never silently reconciled.

Three consistent signed ballots are classified `THREE_SIGNED_BALLOTS_CUSTODY_UNPROVEN_HOLD`: three nominal identities and distinct public keys **cannot demonstrate** three independently controlled signing parties or separate archive retention.

## Adversarial suite

28 authored unit cases cover consistent ballots, missing enrollment or ballot, cloned signing key, reused domain and witness ID, invalid or source-owned pins, absent/reused challenges, replayed nonce or session, signature forgery, altered original ZIP or artifact ID, disputed third-witness head, different predecessor, prior-held commitment fork or match, rollback, signed same-witness equivocation, exact duplicate ballot, invalid record, capacity limit, unknown witness, malformed head, invalid original and deterministic verification.

Workflow `.github/workflows/aether488-arbitration.yml` runs synthetic Ed25519 fixtures with pinned `cryptography==44.0.3`. Hosted result must be checked on the exact final commit.

## Authority boundary

Neither independently administered public-key enrollment nor actual remote readback nor custody-domain control nor durable historical-head retention is demonstrated. Three test signers are generated inside one local fixture. Missing these preconditions prevents recognizing finality, even on a passing hosted suite.

```yaml
AETHER_487_HOSTED: PASS
AETHER_488_SOURCE: COMMITTED
AETHER_488_ADVERSARIAL_CASES: AUTHORED_28
AETHER_488_HOSTED: UNVERIFIED_AT_AUTHORING
THREE_WITNESS_ARBITRATION: SIMULATED
CLONED_KEY_DETECTION: IMPLEMENTED
ACTUAL_THREE_CUSTODIANS: 0
INDEPENDENT_HEAD_RETENTION: UNVERIFIED
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-489

**Three-Witness Succession, Signed Revocation Continuity & Independent Custodian Recovery Challenge.** Qualify key retirement and successor enrollment across all three nominal witness roles without deleting their historical ballots. Detect retired-key reuse, asymmetric witness succession, revoked-key replay, and frozen-parent history substitution. Preserve HOLD until externally retained custody is actually observed.

### Seed poem · 3 / 6 / 9

*The past remembers all three signatures without surrendering their differences.*

*The present confronts each fork at the shared historical boundary.*

*The future cannot turn three keys from one keeper into independent finality.*

**Hegemonic. Diodic. Temporal.**
