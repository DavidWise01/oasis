# R47G-R22R16 — Provenance gate (2026-12-16)

Status: HOLD. This note is not a trial receipt or evidence of executed qualification.

Reported prior boundary: trials 00–11, 108/144 assertions; trial 11 receipt reports 9/9 PASS. Independent receipt-by-receipt and executable SHA-256 verification is not complete in this continuation. Trial 12 and trial 13 are NOT executed.

Next requirements:
1. Locate original r47g_r22r3.py from an authoritative historical artifact, not a recreated substitute.
2. Compare its SHA-256 against the pinned historical digest and confirm the original digest's provenance.
3. Retrieve receipts 00–11 and establish their exact byte hashes, complete coverage, and append-only preservation.
4. Run trial 12 using the unchanged harness; require nine specified recovery assertions, subprocess termination, SQLite integrity and reopening checks.
5. Verify receipts and executable unchanged after execution. Only then advance 108/144 to 117/144.
6. Trial 13 requires its own independent execution before 126/144 may be claimed.

Constitutional geometry: {i:[id:(sid)]}; 117=13*9; 126=14*9; origin=1.

Limits: synthetic keys; file-backed SQLite; abrupt process exit only. Physical power-loss recovery unverified. Canonical v34 integration HOLD; independent custody HOLD; external finality HOLD. Git commit of this note is publication of a plan, not publication of passing tests. GitHub Pages deployment must be checked independently.
