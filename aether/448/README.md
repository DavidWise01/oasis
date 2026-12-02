# AETHER-448-RS — Pinned AETHER-445 Archive Discovery Diagnostics

AETHER-447 identified actual GitHub run `46774348786`, job `143095801776`, and retained HOLD artifact `15552549934`. The hosted AETHER-446 regression passed 16/16; its original reacquisition step failed with `LIVE_ORIGINAL_REACQUISITION_UNAVAILABLE_HOLD`.

This phase adds `diagnose.py` to classify GitHub API/transport errors, incomplete pagination, missing or duplicate pinned runs, job identity, missing or expired artifacts, and metadata-only success. It deliberately **does not claim ZIP readback**. The workflow executes the diagnostic on GitHub and retains its bounded JSON HOLD receipt.

Evidence source: https://github.com/DavidWise01/oasis/actions/runs/46774348786

## What it does not prove

A passing unit test does not prove that a historical artifact existed. A located artifact record does not prove its ZIP bytes were downloaded. Even a successful same-provider ZIP reread would not establish an independent custody domain, trustworthy historical timestamp or physical authority.

## Next — AETHER-449

Verify the actual AETHER-448 hosted receipt, then pursue exact original 445 ZIP byte acquisition and original 444 ZIP comparison only if the expected identities are present. No authorization upgrade.

```yaml
AUTHORITY: HOLD
INDEPENDENT_CUSTODY: UNVERIFIED
HOSTED_448: PENDING_OBSERVATION
{r8![b8!(g8!)]}^4
```
