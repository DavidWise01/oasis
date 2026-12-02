# AETHER-464-RS — Quarantine Head Replay and Concurrent-Branch Detection

## Grounded predecessor

AETHER-463 hosted run [46918976755](https://github.com/DavidWise01/oasis/actions/runs/46918976755) completed successfully. The hosted regression tests, pinned AETHER-462 manifest acquisition, empty-quarantine receipt validation and artifact upload passed.

The original AETHER-463 artifact [15626202571](https://github.com/DavidWise01/oasis/actions/runs/46918976755/artifacts/15626202571) was downloaded and inspected. The exact `quarantine.json` has an empty proposal array and accepted count zero. Its immutable source manifest digest is `9dd0a3e264238cfba167685825229f817b71842cd6e3b73e820c6150069eae79`; accepted registry digest `6b85ebb7de4eedc1b2cc14d44c244df06a40cf8845b3a13e89b2c7800ea282e1`; quarantine genesis and head `fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c`. Its source artifact ZIP SHA-256 is `42c7901cd7b4071e21e2247526e362414723dd30f9f24aa0c697f46fe7810a8a`.

## New AETHER-464 gate

`replay.py` rereads and validates the pinned genesis receipt. It can classify up to 32 supplied candidate chain records (maximum 64 proposal receipts per candidate), independently verifying each hash-chain edge and exact unchanged source and accepted-registry SHA-256 identifiers.

Candidate outcomes remain explicit: `QUARANTINE_GENESIS_REPLAYED_NO_PROPOSALS_HOLD`, `QUARANTINE_PREFIX_EXTENSION_OBSERVED_UNCOMMITTED_HOLD`, and `COMPETING_QUARANTINE_BRANCHES_DETECTED_HOLD`. It rejects mutations of the accepted registry, malformed chain receipts and historical ancestry forks.

The repository includes twelve authored regression tests, covering duplicate heads, valid prefix extension, competing same-parent branches, deeper forks, corrupted receipt hashes, wrong accepted-registry ancestry, bounded input and HOLD semantics. The hosted workflow rereads the genuine AETHER-463 quarantine artifact, verifies its ZIP hash, runs tests and preserves the **no-candidate genesis replay** as a bounded HOLD artifact. Competing histories are tested with explicitly synthetic fixtures; **no real concurrent proposals have been observed**.

A source-valid branch is not committed to persistent independent storage by this verifier. This is read-only **fork detection**, not an atomic cross-process compare-and-swap, a proven append-only external ledger, or custody-domain independence.

## Next — AETHER-465

Qualify an actual persistent compare-and-swap or append-only recovery mechanism with restart and competing-writer tests, preserving the pinned AETHER-463 source and quarantining any historical divergence. Separate operational storage authority from independent custody.

```yaml
AETHER_463_HOSTED: PASS
AETHER_464_REGRESSION_TESTS: AUTHORED_12
PINNED_GENESIS: fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c
ACCEPTED_WITNESSES: 0
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past preserves its original quarantine head.

The present compares competing histories without merging unverified claims.

The future inherits each branch's evidence while granting no unwitnessed authority.
