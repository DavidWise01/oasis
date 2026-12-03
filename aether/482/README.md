# AETHER-482 — Cross-Process Nonce Consumption & External History Challenge

## Verified predecessor

AETHER-481's [hosted run 46998491182](https://github.com/DavidWise01/oasis/actions/runs/46998491182) completed successfully against commit `0c975a7cf5917ca952506c0844e70c20879aca32`. Its [Pages workflow](https://github.com/DavidWise01/oasis/actions/runs/46998491238) passed. The separate AETHER-332 administrator-challenge workflow failed.

## Qualification scope

`consumption.py` introduces a local SQLite nonce registry. A SHA-256 commitment of protocol, custodian, original artifact ID and challenge nonce serves as the unique primary key. Each cooperating process uses `BEGIN IMMEDIATE` with an atomic unique-key insertion, `synchronous=FULL` and a write-ahead log to refuse concurrent duplicate admissions. Ambiguous storage outcomes remain HOLD and must not trigger an automatic retry. `readback` confirms local persisted consumption without implying custody.

The optional `reconcile` function compares a caller-supplied external consumption claim with the local digest and expected historical head, checks custodian/key identity against an out-of-band *input* public key, and verifies its Ed25519 signature. **This operation does not contact an independent custodian, retrieve any external history, or prove that a signing key is externally controlled.** Matching signed claims are classified `SIGNED_EXTERNAL_CLAIM_CUSTODY_UNPROVEN_HOLD`.

## Deliberate failure boundary

The local test explicitly deletes its own database and demonstrates that a fresh store may accept the same nonce again. This is evidence that SQLite's local transaction isolation is insufficient for independent finality. A malicious operator who rewrites or removes the local registry can defeat historical replay prevention unless a genuinely independent, authenticated external consumption record survives.

## Adversarial qualification

25 authored tests cover first insertion, duplicate rejection, distinct nonces/custodians, malformed identifiers, unavailable directory, local readback, missing or malformed rows, signed external-claim parity, absent external evidence, mismatched receipt and head, custodian substitution, forged signatures, key substitution, same-provider assertion, **five simultaneous independent processes (one acceptance, four duplicate denials)**, deletion/recreation, and deterministic SHA-256 commitments.

The local predecessor prototype executed all 25 cases successfully; the committed implementation and its GitHub-hosted workflow must be separately verified. Workflow: `.github/workflows/aether482-consumption.yml`.

## Immutable governance

```yaml
AETHER_481_HOSTED: PASS
AETHER_482_SOURCE: COMMITTED
AETHER_482_ADVERSARIAL_CASES: AUTHORED_25
AETHER_482_HOSTED: UNVERIFIED_AT_AUTHORING

CONCURRENT_LOCAL_RESERVATION: SQLITE_BEGIN_IMMEDIATE
EXTERNAL_CONSUMPTION_READBACK: NOT_PERFORMED
DELETED_LOCAL_DATABASE_REPLAY: DEMONSTRATED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-483

**External Nonce-Consumption Authority, Immutable Receipt Replay & Independent Rollback Challenge.** Require an independently managed service that atomically admits or rejects nonces and retains an authenticated append-only historical head. Challenge actual remote readback from a separately controlled domain, distinguish failed transport from absent history, reject restored local databases, and preserve HOLD until externally retained evidence is authenticated.

### Seed poem · 3 / 6 / 9

*The past remembers the nonce before the first connection.*

*The present resists concurrent hands reaching for the same history.*

*The future cannot confer independent authority upon a replaceable local ledger.*

**Hegemonic. Diodic. Temporal.**
