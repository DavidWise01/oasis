# AETHER-445-RS — Original AETHER-444 Diagnostic Artifact Recovery

**Executed local regression:** 16/16 Python unit tests PASS, not a hosted CI result.
**Exact locally executed source Git blob parity:** 2/2 verified.
**Original AETHER-444 hosted run and artifact bytes:** not observed.
**Authority:** HOLD.

## Scope

The source AETHER-444 final commit is `ef2d92477f4d311b58d0c754538ac65e685d0ae4` with workflow `.github/workflows/aether444-blocker.yml`, job `first-blocker`, artifact `aether444-original-hosted-blocker-hold`. AETHER-445 adds a verifier for that **original GitHub Actions artifact**, not a new claim that it has been acquired.

`diagnostic_receipt.py` requires the exact run source SHA, completed run, attempt-specific completed job, run-owned unexpired artifact, a ZIP of at most 1 MiB, and exactly one eligible `blocker.json` member bounded to 64 KiB. Symlink members, extra entries, substituted run attempts, changed source commits and forged inner authority are rejected. The original ZIP bytes and exact JSON member bytes receive SHA-256 fingerprints.

The inner AETHER-444 diagnosis must retain all six HOLD fields and use one of the known fail-closed classifications from the frozen source. An archived `EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD` diagnosis remains `ARCHIVED_444_METADATA_ONLY_REPORTED_HOLD`; it does not become original AETHER-443 evidence. All other known classifications remain `ARCHIVED_444_BLOCKER_REPORTED_HOLD` without asserting their correctness independently. Every result explicitly retains `inner_443_assertion_independently_verified=false` and `independent_artifact_custody_verified=false`.

## Executed regression

```sh
python3 -m unittest discover -s aether/445 -p 'test_*.py' -v
```

**16/16 tests passed locally** in the actual container. Cases cover a real locally constructed ZIP, metadata-only inner classification, absent source run/archive, actual byte digest, injected ZIP member, substituted source commit/attempt/artifact owner, expiration, forged HOLD, unknown classification, boolean run ID, oversized or corrupt ZIP and permanent historical-finality HOLD.

Exact original executed file hashes matched published GitHub blobs:
- `aether/445/diagnostic_receipt.py`: `65922e88cd616fc2ab1fece7064e617b4b1a6efe`
- `aether/445/test_diagnostic_receipt.py`: `c06451e3a37ce045bf9b5816659c2ba8cb730a2c`

## Hosted execution boundary

The new `.github/workflows/aether445-diagnostic-receipt.yml` runs the 16 committed tests, discovers the exact source run by pinned commit or accepts an explicitly supplied run ID, and attempts original artifact ZIP acquisition through GitHub read-only Actions endpoints. It retains a bounded JSON-only HOLD receipt even when acquisition fails.

**The original hosted AETHER-444 run has not been confirmed here.** GitHub's connected commit-based run lookup is PR-associated and cannot establish whether the push-triggered workflow ran; no full original artifact ZIP was obtained. Publication alone is not hosted execution evidence.

No AETHER-361–444 source was modified. All sovereign HOLD invariants remain unchanged.

## Next natural bound — AETHER-446-RS

Prioritize actual AETHER-445 Actions run discovery and independent-in-time readback of the AETHER-444 original diagnostic ZIP. If GitHub registration or permission is unavailable, capture that blocker as the observation rather than creating further ungrounded historical conclusions.
