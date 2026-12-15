# R44 — Maximum archive capacity

Original execution: 12/12 new classifications, 6 MATCH and 6 HOLD. Full capacity 4096 records, 64 segments, 1860359 bytes. Verification 0.741823 seconds; repeat 0.728573 seconds. Reported peak RSS 101276 KiB; includes runtime and may reflect inherited high-water. Timings exclude startup and inventory hashing.

Original turn confirmed 207 predecessor checks plus 12 new; R40 timed out twice and received no new credit. The publication was interrupted. Exact original benchmark source and results are now published alongside R45, which records a successful R40 rerun separately.

Run `python R44_capacity.py ../recovery-r43/R43_streaming_archive.py` with cryptography installed. Synthetic fixture only; no strict memory bound or physical durability claim. Authority HOLD.

[Receipt](receipt.json) · [Results](R44_results.json) · [R45 reconciliation](../recovery-r45/index.html)
