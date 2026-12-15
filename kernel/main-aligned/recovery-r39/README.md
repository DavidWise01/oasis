# OaSIs R39 — Temporal review qualification

R39 binds a challenge ID, issuance and expiry to two role-separated Ed25519 signatures. Exact registered challenge and half-open time interval are required. A SQLite transaction inserts one receipt per challenge using a primary key, so two concurrent connections cannot both consume it. All authority remains HOLD.

Executed with Python 3.13.5, SQLite 3.46.1 and cryptography 46.0.4: 36/36 classifications, four eligible, 32 held, four retained receipts in the test database. The concurrent pair produced one eligible and one HOLD. An injected insert failure rolled back without a new receipt; retry succeeded. R38 was separately rerun (113/113). Total executed classifications this turn: 149. The tested v34 monolith digest also matched its historical pin.

Run `python R39_temporal_review.py` with cryptography installed. The test database is temporary and removed after the harness exits. New SQLite connections do not constitute a cold restart. Keys and times are synthetic; no independent trust, external clock, restored-snapshot resistance, OS crash recovery, real payment, or full Lean certification established. Error handling covers database operations after connection, not all possible initialization failures. Frozen ancestors and legacy transport are untouched. This is an append-only qualification, not a production deployment.

[Receipt](receipt.json) · [Executable](R39_temporal_review.py) · [Public view](index.html)
