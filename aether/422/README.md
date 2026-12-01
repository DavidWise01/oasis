# AETHER-422-RS — First Unresolved Phase & Job-Step Evidence

**Local regression qualification: 16/16 PASS.** Both locally executed Python files match exact GitHub returned blob SHA-1 identities. **AETHER-421 hosted run ID and artifact: not observed through the available connected commit-status and PR-run checks.** These searches do not rule out push-triggered Actions runs.

## Concrete advance

`first_failure.py` consumes the original AETHER-421 matrix JSON receipt. It verifies all HOLD flags, exact thirteen-phase order 405–417, run ID and attempt, per-phase classification allowlist, recalculated pass count and `all_correlated_pass`. If every phase is correlated it returns `ALL_THIRTEEN_REPORTED_CORRELATED_HOLD`, which is **only a report-level statement**; it does not grant historical finality. If any phase is unresolved, it deterministically selects the first in phase order.

Missing jobs, missing/expired artifacts, and incomplete jobs are explicitly `EVIDENCE_OR_EXECUTION_UNAVAILABLE_NOT_TEST_FAILURE`. A genuine reported nonpassing phase with a valid job ID is checked against GitHub's exact job endpoint for run ID, run attempt and `historical-matrix (NNN)` identity. Only the job's own returned step conclusions can select a first named failure. Missing step failures are classified `NONPASS_WITHOUT_NAMED_FAILURE_HOLD`, not invented. Contradictory source, job, phase or authority is quarantined.

This phase identifies the original failing **Actions step**, not an underlying cryptographic algorithm defect, and intentionally does not retrieve full log bytes or assert a remediation until those are observed.

## Local execution evidence

Run in the same source directory:

```sh
python3 -m unittest discover -s aether/422 -p 'test_*.py' -v
```

Sixteen tests actually executed locally and passed. They cover first-unresolved selection, all-reported-pass without authority, missing job/artifact distinctions, absent failed step, wrong job/run/phase, false summary totals, unknown statuses, source authority escalation, wrong job conclusion and disallowed foreign hosts.

Exact source blob pins (locally computed and confirmed by GitHub readback):
- `aether/422/first_failure.py`: `beaaf36e6b99fcc5a7f5ca65361af75a6e5a7981`
- `aether/422/test_first_failure.py`: `4f960d44e47b9e052862098942eedb1a2618da45`

`.github/workflows/aether422-first-failure.yml` repeats the regression suite, invokes the actual AETHER-421 matrix intake using `actions:read`, then writes an AETHER-422 triage receipt and uploads all available HOLD evidence even if intake is unavailable. **The hosted workflow is committed, not observed as executed.**

## Limits and governance

Every output preserves `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`. AETHER-361–421 remain unchanged.

## Next: AETHER-423-RS

Obtain an actually executed AETHER-422 triage receipt and the **bounded full GitHub job log** for the exact first nonpassing job. Bind received log bytes to the job ID, run ID and attempt before reproducing the original failure. If a run is still unobserved, repair actual workflow registration/API permission evidence rather than assuming a cryptographic defect.
