# AETHER-367-RS — Compact Merkle Consistency and Frozen-Pin Stress

**Disposition: HOLD. Independent historical custody and trusted timestamps remain unverified.**

AETHER-367 adds an RFC6962-style compact Merkle consistency verifier using SHA-256 domain-separated leaves/nodes and unbalanced largest-power-of-two splits. Earlier AETHER phases remain unchanged. Unlike the complete-prefix-disclosure qualification in 364 and 365, this verifier accepts only the old/new root hashes, tree sizes and bounded consistency proof.

## Contract and tests

- Strict tree sizes 1–64, non-boolean integers, lowercase SHA-256 digests, at most twelve sibling proof nodes.
- Equal-sized trees must have identical roots and an empty proof; increasing sizes verify incremental append-only ancestry with the RFC6962 consistency traversal.
- Separately supplied SHA-256 historical checkpoint pin and new checkpoint pin are compared to a pinned local plan. Three *unauthenticated* observer reports must agree on the two checkpoint hashes.
- 20 regression methods, including **all 2,080 old/new tree-size pairs** (1 <= old <= new <= 64), tampering, truncation, extra nodes, rollback, observer conflict and a fully coordinated all-input repinning counterexample.

Run locally or in GitHub Actions:

```bash
python3 -m unittest discover -s aether/367 -p 'test_*.py' -v
```

The implementation and suite were authored in Python. A closely corresponding local implementation passed 20/20 test methods before publication. GitHub-hosted execution requires its own evidence.

## Trust boundary

This phase does NOT authenticate signatures, establish trusted log identity, retrieve a live third-party checkpoint, or prove that the old pin predates a disputed history. The caller may replace the whole plan, both checkpoints, both roots and all observer claims and generate a self-consistent fork. A mathematically valid proof is only append-only consistency **relative to roots whose authenticity must be proven independently**.

Output always retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## Next natural bound — AETHER-368-RS

Compose an authenticated signature-pinned log checkpoint with compact inclusion AND consistency proofs. Bind external trust-root provenance to a genuinely outside service rather than a self-declared source; distinguish cryptographic validity, live retrieval, trusted time, and independent control as separate gates.
