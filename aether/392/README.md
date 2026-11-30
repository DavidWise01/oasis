# AETHER-392-RS — Same-Process TUF-to-Rekor Execution and Receipt Non-Authority

**Disposition: HOLD.** This phase connects the maintained TUF acquisition path (390), the exact Rekor checkpoint fetcher (387), and the signed-note verification path (391) within a single function invocation rather than trusting a serialized success receipt supplied by a caller. It does **not** authenticate an independently held bootstrap root or historical publication time.

## Implementation

`live_chain.run(..., online=False)` performs no network access and returns `NOT_ATTEMPTED_HOLD`. With explicit `online=True`, the production path invokes AETHER-390's `tuf.ngclient.Updater`, reads the downloaded `trusted_root.json` target back from the local target directory, checks its SHA-256 and length against the acquisition result, invokes AETHER-387's fixed Rekor HTTPS fetcher, and passes the captured bytes and target into AETHER-391's Rekor verification.

An optional injected updater factory and injected Rekor response are available only for isolated tests. When either is supplied, both must be supplied. The final classification is **`SIMULATED_SAME_PROCESS_CHAIN_HOLD` regardless of the mock's reported success**, preventing a mocked updater or a fabricated receipt from being labeled live acquisition. The test-only path synthesizes the receipt classification solely for exercising the existing AETHER-391 signature-verification function and never promotes it to external provenance.

The live classification `SAME_PROCESS_TUF_REKOR_CHAIN_HOLD` requires cryptographic success against the actual target bytes returned by the maintained updater and a signed checkpoint returned from the Rekor endpoint. Even then, the externally supplied bootstrap-root SHA-256 could be attacker-controlled and the local clock is not a trusted timestamp authority.

## Regression evidence

```bash
python3 -m pip install 'cryptography>=43,<47' 'tuf>=5,<7'
python3 -m unittest discover -s aether/392 -p 'test_*.py' -v
```

**12/12 orchestration tests passed locally with minimal imported dependency shims.** The shims replaced only the imported 387/390/391 entry points, and the tests patched their acquisition and verification methods. This verifies orchestration and HOLD behavior, **not the production dependencies nor the live endpoint**. Tests cover network opt-out, injected classification, missing paired hooks, digest/length forks, rejected signature results, fake acquisition classifications, invalid and timezone-naïve clock values, mock pretending to report live TUF, quarantine, and untrusted observation time.

The committed workflow `.github/workflows/aether392-live-chain.yml` runs the same tests against actual AETHER-387/390/391 modules in a GitHub checkout. CI is intentionally offline. Hosted execution still requires a separately observed Actions run.

### Deployment and evidence boundary

No real TUF update, Rekor checkpoint acquisition, GitHub Pages deployment, or independent historical witness was executed or confirmed for this phase. All outputs preserve `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`. Frozen AETHER-361–391 files are unchanged.

## AETHER-393-RS — Next natural bound

Qualify the production Updater bootstrap API and an **actual** independently anchored Sigstore root; run the same-process path against real public TUF metadata and Rekor response, retain exact raw acquisition artifacts, and establish separately verifiable historical timestamp/custody evidence. Preserve HOLD unless the external anchor is independently proved.
