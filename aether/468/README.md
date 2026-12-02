# AETHER-468-RS — Cross-Run Original Artifact Parity & Disappearance Qualification

## Verified predecessor

AETHER-467's final [GitHub Actions run 46934927428](https://github.com/DavidWise01/oasis/actions/runs/46934927428) completed successfully: twelve authored regressions, exact original AETHER-465 and AETHER-466 ZIP acquisitions, recovered-genesis comparison and bounded HOLD receipt upload all passed.

The original reconciliation receipt is [artifact 15637187524](https://github.com/DavidWise01/oasis/actions/runs/46934927428/artifacts/15637187524), ZIP SHA-256 `001c1e9ab57b3554f5aeeb6a2eefda006ea6d7086e5de4ca29eac61a2ad685d6`.

## Three immutable archives

| Phase | Original artifact ID | ZIP SHA-256 | Member |
| --- | --- | --- | --- |
| AETHER-465 | `15633242795` | `6a4fd9fe4760d06badad02bac9c83f98214129b1dd856b6d64877d6c6cb968bd` | `transaction.json` |
| AETHER-466 | `15635375108` | `94915eeb5bc7b9464f8e0dc2f11072504db56e44abfe0d8f67fcafe9631ccb0f` | `recovery.json` |
| AETHER-467 | `15637187524` | `001c1e9ab57b3554f5aeeb6a2eefda006ea6d7086e5de4ca29eac61a2ad685d6` | `reconciliation.json` |

`aether/468/parity.py` takes the three independently-in-time reacquired GitHub original archives. It requires the pinned original ZIP hashes, correct unique bounded JSON members, immutable HOLD governance and classification, the same original quarantine genesis, zero accepted witnesses, and matching SHA-256 member hashes referenced inside AETHER-467's original reconciliation. It retains only a small hash-and-classification receipt, not reissued originals.

An absent artifact is `SOURCE_DISAPPEARED_HOLD`, modified ZIP `SOURCE_ZIP_MUTATED_OR_FORKED_HOLD`, missing/incorrect member `SOURCE_MEMBER_FORK_HOLD`, incorrect history or member parity `CROSS_RUN_MEMBER_ANCESTRY_FORK_HOLD`. Any classification or authority fork refuses success.

Twelve adversarial tests are authored: successful matching triple archives, missing source, mutation, wrong history, changed member, accepted-witness count fork, modified original, deterministic readback, and HOLD. GitHub-hosted execution must be verified independently before claiming that this phase passed.

**Boundary:** These are three original GitHub artifacts and multiple GitHub observations, not three independent custodians. GitHub artifact expiration or deletion can remove all three originals. No non-GitHub storage retention, trusted timestamp, physical disk protection or historical finality has been demonstrated.

## Next — AETHER-469

Qualify an independently retained, externally pinned source parity checkpoint if a real non-GitHub custodian can be established. Otherwise preserve the single-provider boundary while testing original artifact expiration and loss-of-availability classification without creating substitute historical bytes.

```yaml
AETHER_467_FINAL_HOSTED: PASS
AETHER_468_REGRESSION_CASES: AUTHORED_12
ORIGINAL_ARCHIVES: THREE_PINNED
EXTERNAL_CUSTODIANS: 0
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past retains its original archive ancestry.

The present rereads exact bytes and rejects all counterfeit history.

The future requires evidence beyond the first keeper before recognizing another custody domain.
