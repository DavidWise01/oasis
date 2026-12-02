# AETHER-454-RS — Parallel Historical Branch Reconciliation

## Verified input context

AETHER-453 completed successfully in [GitHub run 46887899721](https://github.com/DavidWise01/oasis/actions/runs/46887899721), with its original artifact ZIP acquisition, verification, and HOLD receipt upload all passing. The retained provenance artifact is `15608676646`.

Two independent-in-time **observations**, but only **one GitHub custody domain**, remain:
- Historical AETHER-445 archive `15549768830`, containing `diagnostic.json` reporting `LIVE_444_ACQUISITION_UNAVAILABLE_HOLD`, error `AttributeError`, and *no* AETHER-444 run identity.
- Original AETHER-444 archive `15551485592`, directly rediscovered later, with exact ZIP hash `3652aae91be1f96b320385fbe21df931f870e975fdef44b51ae033709892a505` and member hash `96d32ba2606ebc16fe0ce8732e2ab78a5177e48d466b52bc090a0746f7a73701`.

The AETHER-445 archive ZIP and member SHA-256 are `f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8` and `58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3`.

## New qualification

`reconcile_branches.py` reads both source ZIPs afresh, enforces immutable hashes, verifies the original diagnostic governance, rejects any historical AETHER-445 ID insertion or classification rewrite, and checks the exact original AETHER-444 archive with the frozen AETHER-453 validator.

The only acceptable reconciled classification is `PARALLEL_HISTORICAL_OBSERVATIONS_RECONCILED_GITHUB_HOLD`. It asserts that the two observations are compatible, **not** that 445 knew the 444 run ID. The new workflow retains a JSON receipt only, not the raw historical ZIPs.

The six deterministic test cases and hosted workflow must be validated from their own execution logs. The GitHub writes do not themselves establish test success or live Pages deployment.

## Next — AETHER-455

Add external witness *admission* only after confirming the hosted AETHER-454 digest-preserving receipt. Require a cryptographically verifiable witness key, independent storage retention, exact source commitment, and fresh challenge evidence before considering any extra custody domain. Physical authority remains HOLD.

```yaml
HISTORICAL_445_SOURCE_ID: ABSENT
LATER_453_ORIGINAL_444: VERIFIED_GITHUB
PARALLEL_OBSERVATIONS: DISTINCT
CUSTODY_DOMAINS_VERIFIED: 1
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past preserves the absence it recorded.

The present recognizes a recovered original without changing the past.

The future accepts reconciled evidence without manufacturing a second witness.
