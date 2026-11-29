# AETHER-357-RS — Two-Witness Split-View Detection

AETHER-357 adds a bounded, fail-closed, **two-witness signed tree-head comparison** over the frozen AETHER-356 append-only history. It preserves all earlier phase files.

## Evidence design

The canonical SHA-256-pinned plan binds the entire AETHER-356 plan, its signed old/new tree heads, its consistency proof, the log identity, and exactly two separately *declared* observers. Each witness entry pins a unique witness ID, endpoint label, controller label, Ed25519 public PEM and raw-byte SHA-256. These distinctions are structural and do **not** prove independent beneficial ownership.

The caller supplies two signed observation records for each historical epoch: old and new. Each record contains the witness ID, endpoint claim, controller claim, frozen tree-head SHA-256, log ID, tree size, root hash, claimed UTC observation time, strictly positive sequence, 32-byte nonce, and Ed25519 signature. No timestamp field is treated as authenticated time.

For each epoch the verifier first authenticates both signatures, then rejects mutually incompatible tree size/root pairs as `SPLIT_VIEW_DETECTED:old` or `SPLIT_VIEW_DETECTED:new`. Only after checking both supplied views agree does it compare them with the exact frozen tree-head SHA-256, root and size. Later witness records must increase their own sequence and never regress their UTC claim or tree size. Both historical and current witness pairs must fall within the plan's declared time window.

The full `qualify` call invokes frozen AETHER-356's consistency verification, which invokes AETHER-355 and the AETHER-354 native RSA source chain. The new witness gate itself makes no network request, authenticates no third-party domain ownership, and has no live transport-identity check.

## Threat boundary

This phase compares **four supplied signed observations**, not independently retrieved endpoint evidence. One controller could hold two signing keys, invent two endpoint labels, and make both agree on a false history. Matching observations cannot exclude a split view shown to other clients, nor does a declared https endpoint establish who controls it. The code explicitly leaves `outside_transport_authenticated=false`, `witness_keys_independently_authenticated=false`, `beneficial_control_separation_verified=false`, `historical_preexistence_verified=false`, `split_view_globally_excluded=false`, `physical_act_allowed=false`, `physical_qualification_percent=0`, and `operational_authority=HOLD`.

## Regression suite

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/357 -p 'test_*.py' -v

18 authored synthetic cases include full frozen AETHER-356 qualification under two different Ed25519 keys, conflicting valid signatures for old and new epochs, tampered signatures, frozen-head substitution, stale or non-integer sequences, backward/late claimed UTC, substituted endpoint and controller labels, reused declared keys/controllers, missing observer records, inconsistent tree-head hashes, log substitution and false independent-custody promotion. A GitHub workflow is configured; **execution results are not inferred from file publication**.

## Offline qualification

    python3 aether/357/split_view_witness.py --plan357 PLAN357.json --plan356 PLAN356.json --plan355 PLAN355.json --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --oldhead355 OLD_HEAD.json --inclusion355 INCLUSION.json --newhead356 NEW_HEAD.json --consistency356 CONSISTENCY.json --witnesses357 FOUR_SIGNED_OBSERVATIONS.json --plan-sha256 PLAN357_SHA256 --prior354-sha256 PRIOR354_SHA256 --external-old-root OLD_ROOT_SHA256 --external-new-root NEW_ROOT_SHA256

All inputs are local. This program exits with status 1 in HOLD state; it never grants operational or physical authority.

## Next bound — AETHER-358-RS

**Authenticated independent witness acquisition, actual external checkpoint retrieval, and split-view gossip.** Require verified service and key provenance, independently timestamped historical checkpoints, a second trusted acquisition channel, and an actual consistency proof from a third-party source. Model an equivocating operator who presents separate valid histories to different groups, and use independently exchanged signed records to detect it. Until independent custody and origin are proven, HOLD.
