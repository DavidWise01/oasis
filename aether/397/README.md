# AETHER-397-RS — Published Sigstore Root Rotation, Top-Level Metadata & Target Authentication

**Disposition: HOLD, pending observed execution and independent root custody.**

## Real upstream data captured

AETHER-397 freezes 11 additional *published Sigstore repository artifacts*: historical roots `11.root.json`–`16.root.json`, current `root.json`, current `timestamp.json`, `snapshot.json`, `targets.json`, and `trusted_root.json`. The initial `10.root.json` was preserved unchanged by AETHER-393.

Upstream source: `sigstore/root-signing` on GitHub. All files came from the connected GitHub contents API, **not** a live TUF Updater or raw HTTPS evidence collector.

Observed current metadata: initial root **v10** (expired February 19, 2025); root **v16** (expires April 22, 2027), timestamp **v848** (expires December 7, 2026), snapshot **v166**, targets **v14**. The current targets metadata declares `trusted_root.json` length **6,787 bytes**, SHA-256 `6494e21ea73fa7ee769f85f57d5a3e6a08725eae1e38c755fc3517c9e6bc0b66`. These are observed source declarations; their cryptographic checks are qualified by the implementation and CI workflow.

## Implemented evidence gates

`verify_published_tuf.py` validates the initial v10 root metadata's signature threshold against its own declared keys. For each v11–v16 update, it verifies the successor root's signature threshold **under both the preceding root keys and its new root keys** and enforces exactly sequential versions. It then checks exact current `root.json` byte equality with root v16 and validates current expiry using a caller-supplied UTC time.

It authenticates the captured timestamp, snapshot and targets metadata under the current root's role signing keys and declared thresholds, checks version/digest/length references where supplied, and compares the final trusted-root target's exact bytes against the signed targets metadata.

The implementation supports Sigstore's observed ECDSA P-256 root and role keys, and additionally contains Ed25519 and RSA-PSS paths. It is an **offline verification subset**, not the full maintained TUF client. It does not model safe mirror URL resolution, consistent snapshots, cache security, cross-run rollback floors, root rotation's full operational sequence, or external trusted current time. The separate AETHER-390 maintained TUF updater is still the production acquisition path.

## Regression and qualification

```sh
python3 -m pip install 'cryptography>=43,<47'
python3 aether/397/verify_published_tuf.py
python3 -m unittest discover -s aether/397 -p 'test_*.py' -v
```

18 authored regression tests cover real published-chain verification, target hash comparison, root-signature corruption, nonsequential roots, current-root conflicts, expiration, timestamp/snapshot/targets signature forgery, version downgrade, trust-target substitution, missing root/target evidence, bootstrap replacement, malformed clock input, and immutable HOLD on success and quarantine.

No local or GitHub-hosted test PASS is asserted until execution is actually observed. The GitHub workflow is `.github/workflows/aether397-published-tuf.yml`.

## Authentication limits

Even if the entire signed metadata chain verifies from v10 to v16, its authenticity remains **conditional on a historically authentic independently pinned v10 bootstrap**. Merely downloading old root files now from the same publisher does not establish independent custody or historically authenticated publication time. Current metadata expiry checks against a caller-supplied time do not certify the time. A valid Rekor signature under the authenticated target still needs a separate independent historical witness.

All results preserve `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `bootstrap_independently_trusted=false`.

## AETHER-398-RS — Next natural bound

Execute the real captured Sigstore TUF verification and AETHER-396 Rekor signature check together, with one immutable manifest and evidence digests. Obtain independent historical bootstrap pin or a notarized checkpoint time from a source not controlled by the log operator before considering any change to custody and temporal HOLD. Treat any CI failure as a blocker and repair it without rewriting earlier freezes.
