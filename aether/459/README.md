# AETHER-459-RS — Fresh Challenge and Independent Retention Preflight

## Observed predecessor

AETHER-458 GitHub Actions [run 46904427473](https://github.com/DavidWise01/oasis/actions/runs/46904427473) completed success. Its unit tests, exact AETHER-457 receipt reread, and explicit unregistered-custodian HOLD qualification passed. Retained artifact `15618036258` has GitHub ZIP SHA-256 `39d435264ac648bae7b0c7641c40751b1c546f24610530764531c39bca11d21c`.

The actual AETHER-458 classification remains `EXTERNAL_CUSTODIAN_NOT_REGISTERED_HOLD` at source commitment `e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d`.

## Protocol

`aether/459/challenge.py` introduces a non-authoritative challenge transcript that validates source governance, source commitment, challenge nonce format, bounded signed challenge window (maximum ten minutes), Ed25519 public-key fingerprint and signature against the exact challenge payload.

The protocol **does not** issue any actual external challenge; it accepts optional challenge inputs solely for deterministic qualification tests. A valid signature only proves that the signing key signed those payload bytes. It does not establish fresh nonce issuance, independently operated hosting, independent retention, trusted timestamps or key ownership. Even with a signed retention claim, the classification remains `RETENTION_PROOF_REQUIRES_INDEPENDENT_VALIDATION_HOLD`.

Twelve unit tests are authored. The hosted workflow fetches the original AETHER-458 artifact, verifies its pinned ZIP digest, and expects the exact `EXTERNAL_CUSTODIAN_STILL_UNREGISTERED_HOLD` state without generating fake independent evidence. The compact JSON result is retained; raw original ZIPs and secret keys are not uploaded.

## Next — AETHER-460

Establish an independently administered real witness source. Verify externally published key ancestry, cross-domain retention receipts and fresh signed challenge replies against independently observed server evidence. Do not promote a self-provided signature or a fictional witness to independent custody.

```yaml
AETHER_458_HOSTED: PASS
AETHER_459_SOURCE: COMMITTED
EXTERNAL_CUSTODIAN: UNREGISTERED
CHALLENGE_ISSUED: NO
INDEPENDENT_RETENTION: UNVERIFIED
SECOND_CUSTODY_DOMAIN: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past carries the evidence it retained.

The present binds a challenge to exact source bytes without inventing a witness.

The future may trust another keeper only when independently observed evidence proves it.
