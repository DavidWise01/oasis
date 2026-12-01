# AETHER-416-RS — Original AETHER-409 Artifact SHA-256 Reconciliation

**Disposition: HOLD / actual hosted execution unverified.** Available connected GitHub legacy commit status and PR-associated Actions lookups for AETHER-415 returned empty entries. Those lookups are not exhaustive for push-triggered runs. No actual AETHER-415 source receipt or AETHER-409 ZIP has been observed here.

## New boundary

AETHER-415 admitted the *AETHER-411* archive bytes and extracted a claimed SHA-256 and identifiers for an embedded *AETHER-409* report. AETHER-416's `reconcile_original.py` does not trust the embedded hash merely because it was published in a valid AETHER-411 ZIP. It independently re-queries the exact AETHER-409 run `head_sha=02900cf7121b47dd62005dc821be165f8bd0b51d` and workflow `.github/workflows/aether409-acquire.yml`, checks exact run ID, event, attempt and completion, then retrieves the run's full artifact listing.

The listing must identify the precise, nonexpired `aether409-live-acquisition-hold` artifact ID that AETHER-415 extracted from AETHER-411. Only then is the original artifact downloaded. The bounded ZIP is limited to 1 MiB with one safe member (`aether409-results/acquisition.json` or `acquisition.json`) of at most 64 KiB. The SHA-256 of the **exact received uncompressed JSON member bytes**, not merely canonicalized JSON or ZIP metadata, must equal the nested `underlying_aether409_report_sha256` in AETHER-415. A distinct complete received ZIP SHA-256 is recorded.

The original JSON must preserve every HOLD flag and carry an allowed AETHER-409 evidence classification, with `INJECTED_TEST` origins rejected. A reported full three-way correlation requires a positive source run ID, but that still remains within a **single GitHub-controlled custody domain**.

Success is `ORIGINAL_AETHER409_BYTES_RECONCILED_HOLD`; absence, incomplete runs and contradictions are separate HOLD classifications. A digest match cannot authenticate whether the GitHub-hosted original report's input observations were independently truthful, or establish a trusted historical timestamp.

## Regression and live workflow

19 adversarial test methods were authored to check SHA mismatch, altered JSON bytes, original source identity substitution, run/attempt differences, artifact ownership, expiry, incomplete API pages, injected tests, forged authority, corrupt ZIPs, extra members and traversal. **Regression tests and hosted CI were not execution-verified during authoring.**

`.github/workflows/aether416-original-reconciliation.yml` runs the tests and then invokes the actual AETHER-413 → 414 → 415 acquisition chain under the Actions read-only token; it records each intermediate HOLD receipt. AETHER-416 then requests and validates original AETHER-409 ZIP bytes and unconditionally attempts to upload the receipts.

```sh
python3 -m unittest discover -s aether/416 -p 'test_*.py' -v

GITHUB_TOKEN=<actions-read-token> python3 aether/416/reconcile_original.py \
 --aether415 /path/to/real-aether415.json \
 --output aether416-results/original.json
```

No older phase AETHER-361–415 was modified. Operational authority remains HOLD, physical acts are disallowed, physical qualification is 0%, independent historical root custody is unverified, trusted timestamp is unverified, and historical finality is unverified.

## AETHER-417-RS — Next natural bound

**Run the already authored tests and collect actual hosted execution evidence**, rather than appending more unexecuted evidence wrappers. Then reconcile the original AETHER-409 report's claims with real Actions job metadata and step outcomes, reproducing any specific failure. If the API remains inaccessible, inspect an actual HTTP status or workflow registration record, not merely an empty PR-associated run query.
