# OaSIs R41 — Signed checkpoint succession

Synthetic local Ed25519 checkpoints bind a domain, canonical root label, store label, sequence, SHA-256 of the exact predecessor bytes, and complete ordered event digest list. Each generation appends exactly one unique event digest. A caller-supplied expected latest checkpoint digest and public key are required. Verification does not modify input records.

Executed: 18/18 expected outcomes (3 MATCH, 15 HOLD), including one expected limitation: an older valid chain matches its own older pin. R38, R39 and R40 reruns passed 113, 36 and 15 checks respectively; 182 total this turn. The canonical v34 source digest also matched.

Run `python R41_checkpoint_succession.py` with cryptography installed. This is a four-checkpoint in-memory fixture, not an integrated production verifier. The event digests commit to synthetic labels, not recovered event payloads. Separate storage, external latest-pin acquisition, resource bounds, independent custody, physical durability and Lean compilation remain unverified. The full history representation is intentionally simple; its size grows quadratically across checkpoints. All durable authority remains HOLD. Frozen ancestors and legacy transport unchanged.

[Receipt](receipt.json) · [Executable](R41_checkpoint_succession.py) · [Public view](index.html)
