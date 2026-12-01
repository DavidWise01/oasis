# AETHER-432-RS — Dual Original Artifact Ancestry

**10/10 regression tests executed locally, PASS. Exact committed Git blob identity matched both tested files (2/2). Hosted CI execution: unverified. Operational authority: HOLD.**

## Finding

Source AETHER-431 may verify the original AETHER-427 and AETHER-428 artifact ZIP bytes separately. That is not equivalent to proving that 428 consumed precisely the same 427 artifact. The 428 report as frozen lacks a separately attested, explicit upstream ZIP/member digest and run/job/artifact linkage. AETHER-432 therefore does not promote two individually verified ZIPs to cross-artifact provenance.

The new `ancestry.py` consumes two AETHER-431 read-only receipts, checks immutable HOLD, phase ordering, archive and member SHA-256 shapes, positive original run/attempt/job/artifact IDs, and whether the original AETHER-428 report itself says its AETHER-427 input was qualified. Even if both independent receipts are valid, it classifies `BOTH_ORIGINAL_ARTIFACTS_OBSERVED_LINK_UNPROVEN_HOLD`, with a deterministic joint fingerprint and `ancestry_link_verified=false`. Missing bytes, false 428 upstream qualification, forged authority or malformed IDs remain distinct HOLD failures.

**Local execution:**
```
python3 -m unittest discover -s aether/432 -p 'test_*.py' -v
```
10 tests passed in the local container. The exact source blobs were confirmed equal to GitHub after upload:
- `aether/432/ancestry.py`: `f4a127df769d9cee5834c16e8fdbe31f2867ffcb`
- `aether/432/test_ancestry.py`: `0fa927fa635527c5350368c8ab70639bf187b78c`

No real GitHub Actions run or source ZIP bytes were observed during this qualification. All AETHER-361–431 files remain unchanged; independent custody, trusted time, historical finality and physical authority remain HOLD.

**Next: AETHER-433-RS** — Define a forward-only, explicit upstream receipt reference. Do not backfill it into the frozen AETHER-428 report.
