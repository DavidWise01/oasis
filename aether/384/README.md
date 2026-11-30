# AETHER-384-RS — Signed Succession and Historical Root Consistency

**Status: HOLD. Signed consistency is not external publication provenance.**

This phase composes the frozen AETHER-367 bounded RFC6962 consistency algorithm with Ed25519 signatures over two successive checkpoints. The old signed checkpoint is SHA-256 pinned to a separately supplied trust plan, and the plan has a separately supplied SHA-256 commitment. Both signed roots must share a log ID, have bounded tree sizes (1–64), and satisfy an RFC6962 consistency proof. The claimed issue times must be chronologically ordered before the challenge claim.

## Contract and attack model

A signature proves the signed byte content matches the **supplied** Ed25519 key; a consistency proof proves append-only succession between the supplied Merkle roots. Neither establishes the beneficial owner of the key, public publication of the earlier checkpoint, nor independently verifiable historical time.

If the purportedly frozen trust pin is outside an attacker’s control, rewriting the old checkpoint or key is rejected. If the attacker can replace all signed checkpoints, keys, and external pins, the consistency proof can remain valid in the rewritten history. The suite includes both scenarios.

## Regression qualification

```sh
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/384 -p 'test_*.py' -v
```

24 authored test methods cover legitimate two-to-four-leaf tree growth, trust and old checkpoint pin substitution, forged signatures, new-root and proof forks, missing/extra proof nodes, reversed or bool-coerced sizes, log-ID changes, claimed time ordering, invalid dates, unexpected fields, equal-size preservation and forks, maximum-size checks, frozen root replacement, all-input repinning and quarantine.

GitHub workflow: `.github/workflows/aether384-signed-consistency.yml`. Local or hosted PASS should not be claimed unless actual logs show execution. No public transparency service was contacted and no independently authenticated historical key or timestamp was obtained.

## Fixed HOLD state

All results retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `operator_identity_authenticated=false`, and `external_root_authenticated=false`. AETHER-361–383 remain unchanged.

## AETHER-385-RS — Next natural bound

Acquire an actual historical root from an independently administered public log, prove its key provenance and publication time against records not controlled by the subject, and only then verify append-only succession against the externally fixed old root. Reject coherent replacements under repinned keys and publication claims; preserve HOLD until independent provenance can be reproduced.
