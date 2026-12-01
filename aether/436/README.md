# AETHER-436-RS — Original Hosted Diagnostic ZIP Acquisition

**Actual local execution:** 18/18 Python unittest cases PASS. **Exact tested-source Git blob parity:** 2/2. **Original AETHER-435 run and diagnosis ZIP:** UNOBSERVED. **Authority:** HOLD.

## New evidentiary boundary

AETHER-435 distinguishes a registered source workflow from an observed run or failed step, but that diagnosis has not been obtained as an actual hosted ZIP. AETHER-436 adds bounded original diagnosis ZIP acquisition and its exact original run/job/artifact identity.

Source pinned: final original AETHER-435 commit `c04ef6893c7fed8fce77265c6b0875e35122e775`, workflow `.github/workflows/aether435-hosted-diagnostic.yml`, job `first-original-diagnostic`, artifact `aether435-original-run-diagnostic-hold`. Original run, attempt-specific job API listing and run-owned artifact metadata must agree. ZIP archive is bounded to 1 MiB; exactly one permitted `diagnosis.json` is bounded to 64 KiB uncompressed. Hashes cover whole original ZIP bytes and original JSON member bytes. Wrong ownership, extra ZIP entries, invalid diagnosis status or altered HOLD fields are quarantined.

**Successful ZIP acquisition means only `ORIGINAL_435_DIAGNOSTIC_ZIP_OBSERVED_HOLD`.** It does not independently recheck the AETHER-434 claim inside the diagnosis. The fields `source_434_claim_independently_rechecked=false` and `artifact_attempt_independently_bound=false` preserve those distinctions. GitHub artifacts are associated with a run, not independently proven to be from a specific run attempt.

The original AETHER-435 diagnostic classification may itself be registration transport failure, missing run, original job success, or observed failed-step claim. Its status remains intact, never promoted by AETHER-436.

## Executed tests

```sh
python3 -m unittest discover -s aether/436 -p 'test_*.py' -v
```

18 tests executed and passed locally. Tests include a real locally constructed ZIP, unavailable run/job/ZIP, wrong original source commit, incorrect job run, expired artifact, ZIP-member substitution and extras, bogus diagnosis, forged authority, malformed failed-step identity, overbound archive, canonical byte digest identity and no historical finality.

Source git blobs match locally executed files:
- `aether/436/diagnostic_zip.py` : `a40203adc3719689ea55009305f90f3122d4acba`
- `aether/436/test_diagnostic_zip.py` : `c8aae0c8689db1fc4d0241c63bd69858a2a5b42a`

## Hosted workflow and HOLD

The Actions workflow `.github/workflows/aether436-diagnostic-zip.yml` executes the 18 tests, attempts exact AETHER-435 source-run discovery or accepts an explicit run ID, acquires the original ZIP under size limits, and archives only a compact result JSON even on acquisition failure. **No actual GitHub-hosted execution has been confirmed for this phase.**

Frozen phases AETHER-361–435 remain unchanged. All six HOLD governance values remain intact, including independent custody, trusted timestamp, and historical finality verification set false.

## Next natural bound — AETHER-437-RS

Once an actual AETHER-435 diagnosis ZIP exists, independently query the *original AETHER-434* run/attempt/job and the originally failed step, rather than treating an AETHER-435 diagnosis as its own independent witness. If hosted execution remains inaccessible, preserve the access blocker instead of creating a hypothetical failed original test.
