# AETHER-457-RS — Independent Witness Anchor Inspection

## AETHER-456 hosted qualification verified

[GitHub run 46894688054](https://github.com/DavidWise01/oasis/actions/runs/46894688054) completed successfully; regression tests, source reread and preserved HOLD receipt succeeded. The original AETHER-456 artifact is `15610283394`, named `aether456-retention-unobserved-hold`, SHA-256 `6fb2f04dbc1c9dc19d6c708474b1a0f50bbf84fe369c51826fd366d0d5db943e`.

The actual `retention.json` was inspected. It retains `EXTERNAL_RETENTION_AND_CHALLENGE_UNOBSERVED_HOLD`, source commitment `e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d`, and historical single-provider HOLD governance.

## New qualification boundary

`anchor.py` implements a bounded, deterministic read-only admission preflight. It requires exact predecessor classification, immutable governance and source commitment, rejects unqualified locator schemes and GitHub-as-external anchor, checks a supplied Ed25519 key's SHA-256 fingerprint, verifies an exact signed source/digest/challenge statement, and explicitly refuses to conflate cryptography with custody.

It **does not access a user-supplied external anchor endpoint**: a URL field alone cannot demonstrate independently observed retrieval or control. It does not claim trusted timestamping, freshness, key ownership, or independent retention. Even a valid signature is classified `SIGNATURE_VALID_ANCHOR_CUSTODY_UNVERIFIED_HOLD`.

Ten authored tests cover missing source, missing anchor, governance and commitment forks, invalid schemes, GitHub domain rejection, fingerprint mismatch, challenge mismatch, invalid signature and valid-signature-without-custody. The hosted job rereads the actual AETHER-456 receipt and expects `INDEPENDENT_ANCHOR_UNOBSERVED_HOLD`.

## Next — AETHER-458

Introduce a specific, independently operated external custodian and verifiable reference document (published key, commitment, timestamp receipt and independent retention evidence). Independently fetch and hash those materials and challenge key possession before considering a second custody domain. Never manufacture a witness endpoint, nonce or signed retention record.

```yaml
AETHER_456_HOSTED: PASS
AETHER_457_SOURCE: COMMITTED
EXTERNAL_ANCHOR: UNOBSERVED
CRYPTOGRAPHIC_WITNESS: UNOBSERVED
INDEPENDENT_RETENTION: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past preserves the authenticated source.

The present verifies a signature without inventing the keeper.

The future may recognize a second custody only after its independent existence is established.
