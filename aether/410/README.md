# AETHER-410-RS — Evidence-Specific Remediation, No Speculative Cryptographic Patch

**Disposition: HOLD.** The available GitHub connector for AETHER-409 returned neither commit status entries nor PR-associated workflow runs. Those queries are not exhaustive for push-triggered runs. No actual AETHER-409 Actions artifact or independently observed CI outcome was available for consumption in this session.

## Concrete new result

`triage_acquisition.py` classifies a **real AETHER-409 receipt**, when supplied, into the specific next appropriate investigation domain. It is not another API acquisition wrapper, and it never asserts that GitHub Actions ran based on static repository code or mock tests.

- Registration API failure -> access and authorization diagnosis.
- Explicitly inactive workflow -> workflow state/registration diagnosis.
- Registered workflow without matching run -> run filters, event and dispatch diagnosis, **not** cryptographic failure.
- Located run but missing/incomplete job log -> exact run/attempt log acquisition and job identity diagnosis.
- Available log but missing/contradictory diagnostic -> re-acquire and compare original evidence.
- Three-way correlated success -> no failure-specific patch supported.
- Three-way correlated failure with one of the six exact frozen-check names -> inspect full original job log and locally reproduce the specific failure **before any code change**.
- Fixture-injected correlation -> `SIMULATED_EVIDENCE_NO_REMEDIATION_HOLD`; no live execution claim.

Inputs are capped at 64 KiB, checked for symlinks and for invariant HOLD flags. The report includes a deterministic SHA-256 fingerprint of the source receipt's canonical JSON representation and is written exclusively (`xb`), fsynced and checked by readback. This protects creation-time provenance within the process, not against an attacker who controls local storage.

`aether/410/test_triage_acquisition.py` contains 22 authored adversarial test methods for all major failure domains, each of the six named cryptographic categories, outcome contradictions, forged authority, unqualified evidence, deterministic fingerprints and immutable report creation. **Test execution is not claimed** in this phase.

The dedicated `.github/workflows/aether410-triage.yml` runs the fixture test suite and, when no actual AETHER-409 receipt is provided, explicitly emits `SOURCE_ACQUISITION_NOT_OBSERVED_HOLD`. This workflow does not fabricate a GitHub receipt or infer cryptographic failure from missing upstream artifact. A separately obtained actual receipt can be evaluated with:

```bash
python3 -m unittest discover -s aether/410 -p 'test_*.py' -v
python3 aether/410/triage_acquisition.py \
  --source path/to/aether409-acquisition.json \
  --output aether410-results/triage.json
```

## Verification limits

GitHub source readback validates committed bytes but not hosted execution. A GitHub-controlled run and job remain one custody domain. No historical bootstrap pin, independent Sigstore key custody or authenticated checkpoint timestamp has been established. Every result retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`. All AETHER-361–409 files remain unchanged.

## AETHER-411-RS — Next natural bound

Obtain the **actual** AETHER-409 acquisition receipt through Actions with verified run identity and pass it through AETHER-410's classification. If the blocker is workflow registration or access, correct that first. If a complete matched job log establishes a specific failing frozen check, reproduce it locally and append a narrow correction rather than rewriting past phases or claiming an unsupported PASS.
