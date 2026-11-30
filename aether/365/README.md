# AETHER-365-RS — Frozen Signed Checkpoint, Prefix Ancestry and Historical Pin

**Disposition: HOLD.** No authenticated live external retrieval, independent operator custody, or trusted publication timestamp is established by this implementation.

## Implementation

The offline verifier validates two canonical Ed25519-signed checkpoints from a declared log identity, an externally supplied historical checkpoint SHA-256, a fixed service public-key digest, and exact old/new disclosed leaf sequences using the AETHER-364 Merkle-root function. Three unique observer labels must agree on both checkpoint hashes. The historical digest must match the pinned plan and the signed old checkpoint. The successor list must preserve every old leaf and must include the target history digest.

The SHA-256 old checkpoint pin is **only a caller-supplied input**. The program never authenticates where it was stored, who controlled that store, or when it was published. A syntactically valid signed UTC claim is not independent timestamp evidence. Replacing every supplied key, signed checkpoint, old pin, leaf list and observation can create an internally consistent alternate history. That essential counterexample is part of the test suite.

The implementation uses full disclosed lists (1–64 leaves), **not** an independently sourced succinct Merkle consistency proof; the synthetic observers are not signed and their labels do not establish separate control.

## Qualification command

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/365 -p 'test_*.py' -v
```

19 authored adversarial cases cover legitimate synthetic ancestry, two checkpoint modifications, changed historical pin, plan or key pin, rewritten old and successor prefixes, missing history, mismatching observers, duplicate/missing observers, log identity mismatch, successor pin, invalid signature encoding, boolean size, rollback, coordinated all-input repinning, and fail-closed quarantine. **Execution must be confirmed separately**. An Actions workflow is defined in `.github/workflows/aether365-checkpoints.yml`.

## Immutable evidence boundary

Frozen AETHER-361–364 source remains untouched. The checker is read-only and always returns `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_publication_verified=false`, `historical_timestamp_verified=false`, and `historical_finality_verified=false`. The success classification is explicitly `OFFLINE_CHECKPOINT_CONSISTENT_HOLD`.

## AETHER-366-RS

Add a captured reproducible external transparency inclusion/consistency proof against a service identity rooted independently of the repository, and check historical retrieval from genuinely independent custody locations. If independent provenance cannot be established, reject claims of historical finality and retain HOLD.
