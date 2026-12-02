# AETHER-450-RS — Independent Custody Admission Preflight

## Observed previous boundary

AETHER-449 hosted [run 46778032378](https://github.com/DavidWise01/oasis/actions/runs/46778032378) completed **failure**. Its five committed local regression scenarios passed on GitHub, but the reacquisition step printed `SOURCE_BYTES_OR_IDENTITIES_QUARANTINED_HOLD`. Its GitHub-retained HOLD artifact ID is `15554963238`. The GitHub ZIP artifact digest in the run metadata was `2772a038d7216a71b3491cc275e5e8d3ccf2473b7073189a5df7a27a1e952072`—a hash of the retained diagnostic artifact, **not a verified original 444 ZIP hash**.

## Scope

AETHER-450 introduces `custody.py`, a fail-closed interface for the **later** independent-custody gate. It requires a prior verified AETHER-449 exact-byte match, unchanged HOLD governance, four valid source digest fields, a matching external source commitment, and a challenge record. It **never** treats self-declared external control, a nonce hash, or shared-provider observations as cryptographic evidence of independent custody.

The verifier does **not** implement external public-key verification, external trust-root selection, historical retention or trustworthy timestamps; its most advanced possible result is `EXTERNAL_WITNESS_CRYPTOGRAPHIC_VALIDATION_REQUIRED_HOLD`.

In the actual observed AETHER-449 state, the only valid conclusion is `AETHER449_SOURCE_UNQUALIFIED_HOLD`. The workflow runs unit tests and writes an explicit no-source HOLD receipt, not a fabricated AETHER-449 success.

## Qualification boundary

- No original raw ZIP bytes are distributed through the AETHER-450 receipt.
- No independent custody is claimed.
- No mutation of phases AETHER-361 through 449 is required.
- Every return path preserves `operational_authority=HOLD`.

## Next — AETHER-451

First inspect the AETHER-449 archived JSON reason and resolve the exact 445/444 byte identity divergence. Only then add independently verifiable Ed25519 signatures, publicly anchored witness keys and a freshness challenge to a separate custody-domain receipt.

```yaml
HOSTED_449_TESTS: PASS_5_OF_5
HOSTED_449_BYTE_RECONCILIATION: QUARANTINED
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past remains bound to what was observed.

The present distinguishes a witness claim from a witness signature.

The future inherits no authority from a missing original.
