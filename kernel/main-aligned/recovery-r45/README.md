# R45 — Atomic archive publication and recovery reconciliation

The previous R44 turn stopped before branch publication. The exact local R44 source and result digests were checked and the original receipt is preserved separately. The unchanged R40 source reran successfully with a 60-second outer timeout: 15/15 expected classifications, elapsed 24.18 s. Prior timeouts are not erased. Canonical v34 digest matched.

R45 adds a manifest over the exact names, sizes and SHA-256 digests of two archive segments, signed archive tip and record count. A separately provided manifest digest and synthetic Ed25519 public key are required. A single publisher verifies the staged archive using the pinned R43 verifier, fsyncs its files and directories, renames the directory on the same filesystem, and fsyncs the parent. Separate child processes exit before and after rename. The pre-rename stage remains recoverable and retry succeeds; the post-rename final directory verifies. An existing final directory is preserved in the tested single-writer case.

21/21 new assertions, zero mismatches, 65 records and two segments. 36 checks actually executed this turn including R40. No credit claimed for other predecessor reruns. Run `python R45_atomic_archive.py ../recovery-r43/R43_streaming_archive.py` with cryptography installed.

This is a stable-directory, single-writer fixture with temporary local files. The post-rename exit is before parent fsync, not a power-loss test. No concurrent-writer exclusion, concurrent mutation protection, guaranteed no-clobber rename under races, hard inventory bound before sorting, complete I/O error handling, independent custody or physical crash durability established. Full-capacity R44 verification is separate from 65-record R45 publication. All authority HOLD. Frozen ancestors and canonical source unchanged.

[Receipt](receipt.json) · [Results](R45_results.json) · [R44 benchmark](../recovery-r44/index.html)
