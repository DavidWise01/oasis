# AETHER-461-RS — Historical Source Digest Reproducibility

## Verified preceding evidence

AETHER-460 hosted [GitHub Actions run 46907112548](https://github.com/DavidWise01/oasis/actions/runs/46907112548) completed successfully. Its tests, pinned AETHER-459 receipt reread, explicit unregistered-external-custodian result, and bounded HOLD artifact upload passed.

AETHER-460 retained `aether460-custodian-evidence-absent-hold` artifact `15617878773` with ZIP SHA-256 `418e834b77699940489f34b3d0ec6ebb80a4e0f40be578b655f7788daf1266a2`, reporting `EXTERNAL_CUSTODIAN_EVIDENCE_NOT_SUBMITTED_HOLD`.

## Exact historical source pins

| Source | Original artifact | ZIP SHA-256 | JSON member SHA-256 |
| --- | --- | --- | --- |
| AETHER-444 | 15551485592 | `3652aae91be1f96b320385fbe21df931f870e975fdef44b51ae033709892a505` | `96d32ba2606ebc16fe0ce8732e2ab78a5177e48d466b52bc090a0746f7a73701` |
| AETHER-445 | 15549768830 | `f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8` | `58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3` |

`reproduce.py` validates the prior AETHER-460 receipt; refuses forks of HOLD governance or the source commitment; reacquires both historical ZIPs and checks their exact SHA-256 digests, unique bounded members, member hashes and original HOLD authority. It issues a compact digest receipt only when all four hashes agree.

`test_reproduce.py` contains eight deterministic regression cases. The hosted workflow reacquires the actual archived ZIPs, verifies the pinned AETHER-460 artifact hash and inner receipt, runs regressions, reruns the complete four-hash qualification and uploads a bounded JSON receipt. It does not upload the original ZIPs.

A result of `FOUR_HISTORICAL_DIGESTS_REPRODUCED_GITHUB_HOLD` demonstrates byte reproducibility within the same GitHub provider, **not** a new custodian, external retention or historical finality. AETHER-445's earlier acquisition failure remains unchanged.

## Next — AETHER-462

Bind the new reproducibility receipt to an append-only external-evidence manifest with immutable source digests and explicit empty witness registry. Any future external custodian must provide separately observed trust anchors and possession evidence.

```yaml
AETHER_460_HOSTED: PASS
AETHER_461_TESTS: AUTHORED_8
SOURCE_DIGESTS: FOUR_PINNED
EXTERNAL_CUSTODIAN: NOT_REGISTERED
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past retains every byte it preserved.

The present repeats each digest without changing its historical witness.

The future accepts only an external custodian whose evidence exists beyond the first.
