# AETHER-364-RS — Bounded Merkle Prefix and Cross-Observer Qualification

**Disposition: HOLD. No independent historical publication or trusted timestamp established.**

This phase adds a Python standard-library-only, read-only transparency stress evaluator. Phases 361–363 remain unchanged. The evaluator takes a frozen SHA-256 commitment to a plan, an old leaf sequence, an append-only successor sequence, and three caller-supplied observer reports. Leaf values must be 32-byte digests represented as lowercase hex.

## Mathematical contract

The binary Merkle root uses SHA-256 domain separation: `H(0x00 || leaf_digest)` for leaves; `H(0x01 || left || right)` for nodes. Split at the largest power of two strictly below the subtree size (RFC6962-style unbalanced tree). This is a **full-prefix-disclosure consistency check**—not a succinct RFC6962 consistency proof and not proof of live log membership.

The verifier checks:

- SHA-256-pinned plan, old root, new root and expected history commitment.
- Exact old-prefix equality `new_leaves[:old_size] == old_leaves`.
- Both recalculated roots and history inclusion in the *disclosed list*.
- Exactly three distinct observer labels and three matching reports for both roots and sizes.
- Bounds of 1–64 leaves, with strict integer sizes and fail-closed report schema.
- Claimed retrieval UTC format only. The fields are not trusted historical timestamps.

## Adversarial regression

```bash
python3 -m unittest discover -s aether/364 -p 'test_*.py' -v
```

19 authored test methods include unchanged prefix, modified predecessor, falsified frozen old root, successor-root mismatch, bad plan pin, absent history, dissenting observer, duplicated or missing observer, timestamp-format failure, sequence rollback, capacity bound, and **all-input coherent repinning**. The last counterexample is intentional: an attacker who can replace the plan, prefix, roots and three observer reports can produce an internally consistent alternate world. Distinct labels do not authenticate different controllers.

GitHub Actions: `.github/workflows/aether364-prefix-transparency.yml`. Committed tests are not execution evidence until run and independently reported.

## Boundaries

`independent_publication_verified=false`, `historical_timestamp_verified=false`, `historical_finality_verified=false`, `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`.

No network retrieval, trusted log signatures, witness identity authentication, trusted timestamps, or externally fixed old publication root are implemented. This phase makes no external historical finality claim.

## Next natural bound — AETHER-365-RS

Constrain an externally pinned historical checkpoint against independently sourced, authenticated append-only log consistency and inclusion proofs. Verify public log identity and signed-checkpoint ancestry across truly separately administered locations, while preserving permanent HOLD absent outside custody evidence.
