# AETHER-435-RS — Original AETHER-434 Run / First Failed Step Recovery

**Executed local tests:** 16/16 PASS (Python 3.13.5).  
**Original AETHER-434 run and job:** UNOBSERVED.  
**Authority:** HOLD.

## Why this phase exists

The original AETHER-434 source is committed under `ce2d06a4af321e54cfacdb44cb5a1b2037d0108f`, but the connected GitHub commit-status and PR-associated run lookups returned no records. Direct public workflow and API lookups could not be retrieved in this environment. This is insufficient to claim a hosted CI PASS, hosted CI FAIL, workflow registration failure or actual missing artifact.

AETHER-435's `hosted_diagnostic.py` requests the original `aether434-admission.yml` workflow registration and its server-assigned ID. It reads the source-commit-scoped Actions runs under that ID, checks exact workflow path, event, attempt and SHA, then checks the original `prospective-source-admission` job and first nonpassing step. The diagnostic differentiates 403/404 registration ambiguity, DNS and transport failures, empty exact-run results, missing/duplicate jobs, incomplete execution and a concrete failed step.

**The strongest possible label is `ORIGINAL_FAILED_STEP_OBSERVED_HOLD` or `EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD`.** Neither means original AETHER-427 ZIP bytes were obtained, and successful original job execution does not imply independent custody or trusted historical time.

## Executed local tests

```sh
python3 -m unittest discover -s aether/435 -p 'test_*.py' -v
```

16 tests passed using controlled metadata fixtures: original failure, original success without artifact-byte promotion, absent run, disabled registration, HTTP 403/404, DNS/transport failure, incomplete pagination, substituted commit/run/job identity, failed step absence, wrong workflow, incomplete job, and unchanged HOLD.

Source publishing does not constitute hosted execution. The new workflow repeats the tests inside GitHub Actions and archives an explicit HOLD result, including failure to acquire original registration.

## Bounds

All earlier phases AETHER-361–434 remain untouched. The verifier keeps operational authority HOLD, physical action disabled, independent custody unverified, trusted timestamps unverified, and historical finality unverified. An unobserved original run is not an observed original failure.

**Next — AETHER-436-RS:** Obtain an actual AETHER-435 Actions run artifact and classify its original AETHER-434 result. If a real failed step exists, retrieve its exact bounded log; otherwise focus on registration and access, not a hypothetical source failure.
