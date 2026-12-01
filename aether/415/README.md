# AETHER-415-RS — Actual AETHER-411 ZIP Byte Admission

**Disposition: HOLD.** The connected GitHub status and PR-run lookup for AETHER-414 returned no matching run IDs. These limited queries do not prove there are no push-triggered runs. No real AETHER-414 artifact locator or AETHER-411 ZIP was acquired in this authoring session.

## New verification boundary

The AETHER-414 phase verifies that AETHER-411 run and artifact *metadata* match a previously declared AETHER-413 boundary. AETHER-415 adds verification of the **actual archive and report bytes**. `archive_byte_admission.py` consumes a source-pinned AETHER-414 locator, then independently queries the exact AETHER-411 Actions run and its artifact list before downloading the named `aether411-evidence-triage-hold` ZIP.

Admission requires source commit `59d21e599ea033ac88ed0d55e48e05e1ba581a30`, workflow `.github/workflows/aether411-intake.yml`, exact run ID and attempt, completed run, and a single nonexpired artifact whose ID and source run agree with the prior locator. The archive size is bounded at 1 MiB, and its only accepted member is `aether411-output/intake.json` (or `intake.json`), capped at 64 KiB. Extra members, path traversal, symlinks, malformed JSON and incomplete listings are rejected. The GitHub API token is stripped on archive-host redirect.

The archive's **complete received ZIP SHA-256**, ZIP byte count, embedded raw JSON SHA-256, and JSON byte count are retained; those fingerprints do not prove externally held custody. The JSON is checked for all HOLD flags and its distinct source meaning:

- An AETHER-411 `HOSTED_RECEIPT_TRIAGED_HOLD` report may describe an **AETHER-409** source run and artifact; this embedded identity is *not* the AETHER-411 source run itself. Its AETHER-409 commit, run ID, attempt, artifact ID, exact report hash and triage classification must have valid shapes and admit no simulated PASS.
- `RUN_NOT_OBSERVED_HOLD` remains an unknown source outcome; no run ID can be fabricated for it.
- `AETHER411_EVIDENCE_QUARANTINE_HOLD` remains quarantined evidence, not proof of an underlying cryptographic failure.
- Any missing AETHER-414 locator or contradiction emits explicit `UPSTREAM_LOCATOR_NOT_OBSERVED_HOLD`, `UPSTREAM_ARTIFACT_BYTES_UNOBSERVED_HOLD`, or `AETHER415_ARCHIVE_QUARANTINE_HOLD`.

The successful archive-content classification is **`UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD`**. It proves bounded consistency with GitHub API and received bytes, not independent historical authentication or successful crypto execution.

## Qualification and hosted run

```sh
python3 -m unittest discover -s aether/415 -p 'test_*.py' -v
GITHUB_TOKEN=<actions-read-token> python3 aether/415/archive_byte_admission.py \
  --locator /path/to/actual-aether414-locator.json \
  --output aether415-output/archive-qualified.json
```

22 adversarial test methods were authored for report/run/attempt mismatches, archive tampering, unsafe members, false authority, incomplete API pages, simulated origins and correct ZIP/hash attribution. **Tests were not execution-verified in this session.**

The `.github/workflows/aether415-archive-bytes.yml` workflow runs those tests, then performs the AETHER-413 and AETHER-414 upstream discovery in-process, passes the resulting locator into AETHER-415, and attempts to archive all HOLD output even if source evidence is unavailable. A hosted run or its artifact has not been observed during this authoring session.

## Governance and next natural bound

All preceding phases AETHER-361–414 remain unchanged. Every result keeps `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

**AETHER-416-RS — Original AETHER-409 Run and Artifact Recheck.** After exact AETHER-411 archive content is obtained, independently re-query the *embedded AETHER-409* run and artifact, verify the embedded report digest against actual received raw bytes and reconcile with original AETHER-409 job metadata. Never use a nested, self-reported digest as independent evidence. If the source run is still unavailable, repair registration/permissions first, with HOLD unchanged.
