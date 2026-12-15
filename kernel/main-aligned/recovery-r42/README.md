# OaSIs R42 — Compact continuity

A domain-separated SHA-256 incremental commitment binds each previous commitment and event digest. Ed25519 checkpoints also bind the exact previous checkpoint bytes, sequence, root, store and current event digest. Verification requires the original ordered payload list; hashes alone cannot reconstruct payloads.

Executed locally: 20/20 new classifications, 5 MATCH and 15 HOLD. R38–R41 rerun: 182/182; total 202/202. Canonical v34 and predecessor source digests matched. At 100 generations, the R41-format repeated-history serialization used 374942 bytes and R42 used 50992 bytes (86.40% reduction). The separate payload bytes total 1392, excluded from both checkpoint totals. Event references fall from 5050 to 100, excluding other metadata. The comparison is a constructed synthetic benchmark, not a production storage measurement.

The in-memory verifier limits input to 128 records, 2048 bytes per record and 256 bytes per nonempty payload. It checks complete ordered payloads and uniqueness, with a caller-pinned signed tip. An older valid chain with its older pin still matches. No streaming parsing, persistent archive, real event custody, external freshness, crash durability or full Lean certification is established. The caps apply after input allocation. All durable authority remains HOLD.

Run `python R42_compact_continuity.py` with cryptography installed.

[Receipt](receipt.json) · [Executable](R42_compact_continuity.py) · [Public view](index.html)
