# OaSIs R43 — Segmented streaming archive

R43 reads bounded JSONL frames from numbered segments. Each frame retains the original payload as hex, the signed checkpoint body, and signature. Exact record count and latest pin are supplied by the caller. The verifier checks sequence, predecessor digest, incremental commitment, original payload digest, and Ed25519 signature. An isolated temporary SQLite index enforces event uniqueness across segments.

Executed: 20/20 new classifications, 6 MATCH and 14 HOLD, including the expected limitation of an old archive with its old pin. R38–R42 rerun: 202/202; total 222/222. Canonical v34 and all five predecessor source SHA-256 values matched. The 1024-record archive occupied 462599 bytes in 16 segments; input file content hashes were unchanged in every test.

Bounds: 4096 records, 64 per segment, 2048 bytes per newline-terminated frame, 256 original payload bytes. SQLite page cache request 64 KiB, not a hard process memory bound. The verifier streams frames; the test harness separately reads whole files for before/after comparisons. Scratch index space grows with unique events; B-tree index operations are not strictly constant-time. Peak memory, maximum-size positive run, concurrent archive mutation, crash-safe archive publication, external freshness and independent custody remain unqualified. The archive and scratch database are temporary fixtures, not retained production records. The predecessor format is not silently migrated. Frozen ancestors, legacy transport and durable authority remain unchanged; HOLD.

Run `python R43_streaming_archive.py` with cryptography installed.

[Receipt](receipt.json) · [Executable](R43_streaming_archive.py) · [Public view](index.html)
