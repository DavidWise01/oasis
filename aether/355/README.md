# AETHER-355-RS — Signed Transparency Inclusion and Historical Checkpoint

AETHER-355 adds a cryptographic **RFC6962-style Merkle inclusion proof** and Ed25519-signed tree-head verification for the frozen AETHER-354 versioned CloudTrail source capture and its signed checkpoint. It does not modify frozen predecessor phases.

## Evidence contract

The SHA-256-pinned plan binds exact canonical hashes of AETHER-354 source plan, source capture, and signed checkpoint; it also pins an Ed25519 observer public PEM and its raw-byte SHA-256, observer identifier, log identifier, and maximum claimed checkpoint UTC time. The observer key and controller label must be distinct from those claimed in AETHER-354.

The inclusion leaf is SHA256(0x00 || canonical JSON of `{schema:"AETHER-355/leaf-v1",capture354_sha256,checkpoint354_sha256,source354_plan_sha256}`). Internal tree nodes are SHA256(0x01 || left || right). The verifier validates a nonempty bounded tree, leaf index and size, each binary audit-path sibling, the calculated Merkle root, and equality to the *separately supplied* external root hash. It checks an Ed25519 signature on a canonical tree-head record with exact log identifier, tree size, root SHA-256, previous root pin, and claimed UTC issuance time.

The signed UTC issuance claim must be no later than the pinned cutoff, and no earlier than the frozen AETHER-354 checkpoint's claimed issuance time. The successful full `qualify` path then calls frozen AETHER-354's full `qualify`, including its AETHER-312 native RSA digest and log qualification. SHA-256 source and witness ancestry are thus checked without modifying earlier code.

## Trust and time boundary

Merkle inclusion and a signed tree head prove **internal membership in a root signed by the supplied observer key**, not real historical inclusion at a trusted time. The root and observer public key remain caller-supplied unless separately registered against an actual independently administered transparency log or external custodian. The code does not retrieve a public checkpoint from a third-party transparency service and does not authenticate beneficial ownership. A controller with all keys could generate the complete tree and all timestamps after the fact.

A log's `previous_root_sha256` field is checked for format only; independently verifying incremental tree-size growth, chronological source availability, externally witnessed consistency proofs, and off-operator trust anchors remains future work.

**Always HOLD:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_log_operator_authenticated=false`, `historical_publication_independently_verified=false`, `trusted_time_verified=false`, `physical_qualification_verified=false`.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/355 -p 'test_*.py' -v

16 authored synthetic adversarial tests cover exact Merkle inclusion with native frozen-AETHER-354 verification, changed external root, forged signing key, wrong audit node, changed leaf and leaf index, trailing/incomplete proof paths, tree-size mismatch, checkpoint time beyond cutoff or predating the source, reused observer key/controller, changed frozen capture, changed source checkpoint and HOLD invariants.

Test execution has **not** been independently observed; committed test cases and a configured CI workflow are not CI qualification evidence. No actual outside transparency service or AWS source is contacted in unit tests.

## Offline qualification

    python3 aether/355/transparency_checkpoint.py --plan355 PLAN355.json --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --treehead355 TREEHEAD355.json --proof355 PROOF355.json --plan-sha256 PLAN355_SHA256 --prior354-sha256 PRIOR354_SHA256 --external-root-sha256 EXTERNALLY_RETAINED_ROOT

The tool only checks submitted files; it does **not** attest that a root was independently retained or registered before a specified deadline. It exits nonzero even for internally consistent HOLD evidence. Never publish AWS secrets or private signing keys.

## Next natural bound — AETHER-356-RS

**Independently retrieved transparency checkpoint with consistency proof.** Verify a real external transparency provider's authenticated signing key, fetch a historical tree head from a channel outside the local controller, and prove an append-only extension from a previously held root to the new root. Test split-view, root rollback, common-operator re-signing, and missing or contradictory third-party timestamp. Until genuine external trust and historically prior custody are established, remain HOLD.
