# OaSIs R40 — Signed checkpoint recovery

Separate producer and verifier processes qualify a synthetic SQLite receipt projection against a signed Ed25519 checkpoint and an independently passed, expected SHA-256 pin (held by the same local test harness). The signed body binds root label, store label, count and digest of sorted receipt rows. The verifier opens the database read-only; all 15 cases checked unchanged main database file bytes.

Executed: 15/15 expected classifications, four MATCH and eleven HOLD, including one explicitly expected limitation (old database and old checkpoint match an old trusted pin). R38 and R39 were rerun separately, 113/113 and 36/36. Total 164 expected classifications. Canonical v34 file hash also matched.

Run `python R40_checkpoint_review.py` with cryptography installed. An uncommitted producer exited via os._exit; a separate writable SQLite open performed recovery before the read-only check. This is not a power-loss test. Only a synthetic receipt projection is bound, not the challenge table, all schema metadata or R39 admission. The count is not a trusted monotonic counter; the latest checkpoint pin is provided by the fixture. The test does not prove an independent trust source, authenticated clock, whole-store rollback resistance, cross-host durability or Lean compilation. No candidate was promoted. All durable authority remains HOLD. Frozen ancestors and legacy transport unchanged.

[Receipt](receipt.json) · [Executable](R40_checkpoint_review.py) · [Public view](index.html)
