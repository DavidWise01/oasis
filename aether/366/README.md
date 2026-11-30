# AETHER-366-RS — Pinned Inclusion, Bounded Merkle Proofs, and Coordinated Repinning

**Disposition: HOLD — no authenticated historical retrieval or independent operator verified.**

This read-only Python qualification adds a compact inclusion proof over the same domain-separated SHA-256 Merkle construction used by AETHER-364. It evaluates a supplied AETHER-365-format Ed25519-signed checkpoint, SHA-256-pinned log public key, separately supplied historical checkpoint SHA-256, bounded inclusion proof, target history digest, and three unsigned observer exports.

## Verification contract

- RFC6962-style leaf hashing `SHA256(0x00 || leaf_bytes)` and node hashing `SHA256(0x01 || left || right)` with the largest-power-of-two split.
- Exact proof traversal for any disclosed tree size 1–64 and any valid leaf index. Reject missing/extra siblings, index and size errors, changed leaf content and roots.
- Exact checkpoint schema, declared log identity, claimed UTC format, Ed25519 signature, pinned log key and historical checkpoint digest.
- Exactly three distinct observer labels reporting the same checkpoint, history leaf and index; all are caller-controlled exports, not authenticated independent witnesses.
- No mutation or release of frozen AETHER-361–365 source.

## Qualification

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/366 -p 'test_*.py' -v
```

20 regression test methods include the exhaustive 2,080 leaf-index/size combinations from 1 through 64, invalid proof length, modified siblings, leaf and checkpoint alteration, key and pin replacement, observer equivocation, boolean-index coercion, and the **complete attacker-repinning counterexample**. Local Python suite: **20/20 passed** before GitHub publication. Hosted CI needs separate verification.

The result classification `OFFLINE_PINNED_INCLUSION_HOLD` is not an authenticated third-party inclusion assertion: a controller with the log key, old pin and observer exports can produce an internally valid alternative.

## Non-negotiable boundary

`operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `independent_custody_verified=false`; `trusted_timestamp_verified=false`; `historical_finality_verified=false`.

## AETHER-367-RS — Next natural bound

Externally sourced, independently authenticated log checkpoint and historical timestamp; verify inclusion and consistency against *previously* published append-only evidence held outside the controller's authority. Do not equate signature validity with independent custody.
