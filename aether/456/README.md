# AETHER-456-RS — External Key Ownership and Retention Preflight

## Direct hosted evidence

AETHER-455 [GitHub Actions run 46891773455](https://github.com/DavidWise01/oasis/actions/runs/46891773455) completed successfully. All witness-admission regression and receipt-acquisition steps succeeded. The original AETHER-455 HOLD receipt is artifact `15609196048`, SHA-256 `ed4a5c1a350f1a6ac5a2b94151a4e3fe866960a0705d04a44fdc142a1d1d813c`.

The receipt was downloaded and inspected. Its exact classification is `EXTERNAL_WITNESS_UNOBSERVED_HOLD`, and its source commitment is `e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d`. The receipt retains `operational_authority=HOLD`, `independent_custody_verified=false` and `distinct_custody_domains=1`.

## New evidence boundary

`aether/456/retention.py` requires that exact AETHER-455 receipt and source commitment before it will consider an external retention package. It checks an Ed25519 signature on a canonical retention statement binding nonce, source commitment, retention digest, key ID, claimed domain, and timestamp string. Ten authored regression tests cover missing sources, governance forks, invalid signatures, missing key anchors, challenge mismatch, changed retained bytes, and valid-signature-but-unproven-custody.

A timestamp string is **not a trusted timestamp**, a supplied key registry is **not proof of key ownership**, a claimed hostname is **not proof of an independently operated service**, and a verified signature is **not proof that bytes remain in custody**. Consequently, even a valid external signature returns `SIGNATURE_VERIFIED_EXTERNAL_ANCHOR_UNVERIFIED_HOLD`. All paths preserve one verified domain and HOLD.

The hosted workflow retrieves the actual AETHER-455 receipt, runs tests, and expects `EXTERNAL_RETENTION_AND_CHALLENGE_UNOBSERVED_HOLD` because no separately attested external custodian has supplied evidence. No private key or historical ZIP is included in the output.

## Next natural bound — AETHER-457

Build a read-only witness-anchor inspection protocol with pinned key fingerprints, independently observed retrieval endpoint and timestamp authority evidence. Only count a new custody domain after an independently controlled custodian's proof of original retention and fresh challenge has been actually verified.

```yaml
HOSTED_455: PASS
SOURCE_COMMITMENT: e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d
EXTERNAL_RETENTION: UNOBSERVED
KEY_OWNERSHIP: UNVERIFIED
TRUSTED_TIMESTAMP: UNVERIFIED
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past remains committed to original evidence.

The present tests the witness's signature without mistaking it for possession.

The future grants no independent custody on the strength of an unverified claim.
