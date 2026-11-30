# AETHER-368-RS — Signed Checkpoints + Inclusion + Consistency Composition

**Disposition: HOLD. No independent historical custody verified.**

This offline read-only qualifier composes the frozen AETHER-365 Ed25519 checkpoint signature verifier, AETHER-366 compact Merkle inclusion verifier, and AETHER-367 compact append-only consistency verifier. The historical checkpoint digest is pinned by a caller-supplied plan SHA-256 and a separate caller-supplied digest; all inputs are strict schemas. Three synthetic observer reports must agree on both checkpoint hashes, the included history digest, and the leaf index. The new phase does not modify AETHER-361–367.

## Contract

The old and new checkpoints must share a declared log ID. Both Ed25519 signatures are verified against one pinned public key. The old checkpoint must match the fixed historical digest; the successor checkpoint must match the plan. The target leaf must satisfy inclusion in the successor Merkle root, and compact consistency must establish that the old root is an append-only prefix of the successor. Trees remain bounded to sizes 1–64. There is no independent source discovery or live retrieval.

## Qualification

```sh
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/368 -p 'test_*.py' -v
```

15 authored adversarial cases exercise valid composite HOLD, frozen plan and historical pins, forged old/new signatures, altered included leaf, consistency proof tampering, observer equivocation, duplicate observers, checkpoint size manipulation, and a coherent full-controller repinning counterexample. The new Python source passed syntax compilation before publication; **full integration execution and GitHub Actions results are unverified until independently observed**.

## Trust-boundary proof

A coherent adversary can replace the caller-supplied log key, signed old/new checkpoints, old historical hash, both proof lists and all three observer exports. Such a synthetic replacement can pass *cryptographic* gates yet cannot establish who retained the old checkpoint or when. No trusted timestamp, independently authenticated historical key, external log, or independent beneficial controller is proven.

`operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `independent_custody_verified=false`; `historical_finality_verified=false`; `trusted_timestamp_verified=false`.

## AETHER-369-RS

Provenance qualification: externally recorded log key and old-checkpoint pin, independently retrieved signed tree heads, authenticated timestamp and cross-log consistency. Distinguish missing evidence, verification failure and remote-unavailable states without upgrading HOLD.
