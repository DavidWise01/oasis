# AETHER-460-RS — Independent Custodian Evidence Intake

## Hosted predecessor verified

AETHER-459 completed successfully in [GitHub Actions run 46905983965](https://github.com/DavidWise01/oasis/actions/runs/46905983965). The previous workflow ran its tests, reacquired the AETHER-458 receipt, and uploaded artifact `15618042391`, `aether459-challenge-unissued-hold`. Its ZIP SHA-256 is `6d0d29e68e470a6eca9f886713873e524cf01ea1e226165719df6340590d4b52`.

The actual archived `challenge.json` was independently reread by the authoring tool from GitHub, with classification `EXTERNAL_CUSTODIAN_STILL_UNREGISTERED_HOLD` and source commitment `e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d`. All previous HOLD governance is retained.

## New gate

`intake.py` accepts a bounded external evidence submission *only if one is actually supplied*. Its required fields include exact source commitment, custodian identifier, HTTPS anchor locator, pre-pinned anchor-document and public-key fingerprints, challenge nonce, a retention receipt digest and Ed25519 signature.

The supplied anchor document and retention receipt are compared byte-for-byte against their pinned hashes and authenticated for internal consistency. The challenge signature covers the exact source commitment, nonce and retention receipt digest.

The code never elevates a matching set of user-supplied files to proof of independent custody. Its most favorable classification is `EXTERNAL_MATERIAL_SELF_CONSISTENT_INDEPENDENCE_UNVERIFIED_HOLD`, with external endpoint retrieval, independently operated custodian, historical retention, trusted timestamps and challenge freshness all unverified.

AETHER-460 does **not** fetch an actual external endpoint or possess any real external witness materials. The provided test fixtures use example domains and test-only Ed25519 keys, not operational independent custodians. All classifications retain one verified GitHub custody domain and HOLD.

## Hosted qualification

Eleven deterministic tests are authored. The GitHub workflow rereads the exact immutable AETHER-459 source receipt, verifies the original ZIP digest and emits `EXTERNAL_CUSTODIAN_EVIDENCE_NOT_SUBMITTED_HOLD` without fabricating another custody domain. Its final status must be checked in GitHub Actions separately from the commits.

## Next — AETHER-461

Investigate a *real* separately controlled witness endpoint only when its verifiable ownership, externally pinned public key, retained original source commitment, and signed challenge record are available. Otherwise preserve the explicit no-witness result and work on source-side reproducibility without changing the historical HOLD chain.

```yaml
AETHER_459_HOSTED: PASS
AETHER_460_EXTERNAL_SUBMISSION: NOT_PROVIDED
INDEPENDENT_KEY_ANCHOR: UNOBSERVED
FRESH_CHALLENGE: NOT_ISSUED
RETENTION_EVIDENCE: UNVERIFIED
CUSTODY_DOMAINS_VERIFIED: 1
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past holds the exact evidence it retained.

The present requires an actual witness rather than a claimed custodian.

The future inherits no independent authority from self-consistent but unanchored records.
