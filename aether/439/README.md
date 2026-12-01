# AETHER-439-RS — Bounded Step Isolation and Source-Pinned Replay

**Actual local execution:** 16/16 tests PASS for the committed AETHER-439 suite. A separate pre-existing candidate suite also passed 18/18 in the same local run, but it is not part of this phase's committed source.

**Exact tested-source parity:** 2/2 Git blob matches. **Live original AETHER-434 failed-job log:** not observed. **Actual GitHub Actions execution:** unverified. **Authority:** HOLD.

## Qualification advance

AETHER-438 classifies the first nonpassing AETHER-434 Actions step by GitHub job metadata and fingerprints the full received job log. That receipt explicitly does **not** prove the bytes of the step have been isolated. AETHER-439 addresses that distinction.

The verifier `step_reproduction.py` permits step isolation only with **exact, unique, ordered marker bytes** `AETHER439:BEGIN:EXECUTE_434_TEST_STEP` and `AETHER439:END:EXECUTE_434_TEST_STEP`. This marker protocol can be introduced prospectively, but the historical AETHER-434 workflow is frozen and was **not instrumented with these markers**. Therefore a historical full-job log cannot be retroactively labeled as isolated step bytes merely because it contains a unittest failure string. If markers are missing, repeated, out of order, or the isolated region exceeds 1 MiB, the verifier quarantines the comparison.

The original complete job log must be at most 8 MiB and match the exact byte length and SHA-256 from an AETHER-438 original test-step receipt. The original AETHER-437 direct corroboration receipt and local replay must retain all six immutable HOLD fields. A valid local replay runs the original AETHER-434 `unittest discover` subprocess only after checking the two frozen source file Git blob SHA-1s:
- `prospective_admission.py`: `f8a1e8f4ff08d2a4118899988a80a29854a82887`
- `test_prospective_admission.py`: `d2ccb05dc2d87198aff7630a264dd0461defa065`

The replay uses a non-shell subprocess, a 90-second ceiling and 1 MiB output ceiling. The strongest **fixture-qualified** result, `FAILED_CASE_IDENTITIES_MATCH_ONLY_HOLD`, means only that the identities of named unittest failures match. It never establishes equal assertion details, a common algorithmic cause, independent custody, trusted timestamp or physical authority.

## Executed local tests

```sh
python3 -m unittest discover -s aether/439 -p 'test_step_reproduction.py' -v
```

16/16 tests passed in local execution. Cases cover a controlled exact marker pair, unmarked legacy logs, absent original log, locally passing source tests, divergent case identity, digest fork, reversed and duplicated markers, forged authority, wrong first-step type, unavailable local replay, missing or modified pinned source files, oversized original log, deterministic hash and missing original corroboration.

The locally executed Python bytes were compared against GitHub after upload:
- `aether/439/step_reproduction.py` — Git blob `93ff7133d5ba613b12e52852891d10ac113229db`
- `aether/439/test_step_reproduction.py` — Git blob `cae041d8d210577f163643e6d9bd8399d5e325df`

## Hosted workflow and limitations

`.github/workflows/aether439-step-reproduction.yml` executes the committed 16-case test suite and attempts the frozen AETHER-434 source-pinned local replay. It archives only a bounded report with the original hosted step explicitly classified as `ORIGINAL_STEP_MARKERS_UNOBSERVED_HOLD`. The workflow does not claim actual source-hosted step observation, and it does not acquire raw hosted job logs.

The actual workflow registration, hosted job conclusion and original AETHER-434 log remain unverified. Earlier AETHER-361–438 sources remain unchanged. Every classification retains operational authority HOLD; physical act forbidden; independent custody, trusted timestamp and historical finality not verified.

## Next natural bound — AETHER-440-RS

**Prospective Instrumented Step Boundaries & Real Hosted Test Qualification.** Instrument a newly issued, nonhistorical job with unique bounded begin/end markers and a run-bound receipt. Verify that the real GitHub-hosted output matches the exact committed test source, rather than assuming the original frozen AETHER-434 job had markers it did not emit.
