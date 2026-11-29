# AETHER-344-RS — Versioned Provider Readback and Claimed Historical Anchor

AETHER-344 adds an explicit, opt-in **read-only AWS S3 GetObjectVersion acquisition** for the three exact AETHER-343 registration and answer objects. An STS GetCallerIdentity response must match the source account. Each requested version is bound to the frozen bucket, key, VersionId, ExpectedBucketOwner, byte length and SHA-256. The saved output contains the complete object body as base64, S3 LastModified *claim*, VersionId and request ID. The offline saved-record verifier requires the same source bytes, versions and timestamp claims retained in the frozen AETHER-343 capture.

A separate caller-pinned Ed25519 public key signs a historical-anchor **claim** binding the AETHER-343 plan and capture, the AETHER-342 registration, a previously supplied anchor SHA-256, expected sequence, 32-byte nonce and claimed time preceding the first response. This is a new cryptographic ancestry gate, **not** an authenticated RFC 3161 timestamp, S3 Object Lock retention proof, or independent third-party custodian record. The verifier rejects source mutation, substituted S3 bytes/versions, STS account mismatch, forged anchor signature, sequence rollback, invalid predecessor hash, and chronology-claim inversion.

The module invokes AETHER-343 `validate` for exact frozen source pins and three provider-observation claims. The previous full AETHER-342/341/340/339 chain is **not** re-executed by AETHER-344 itself and must remain a separate qualification gate. Frozen earlier files are untouched.

**All governance remains HOLD:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `aws_origin_independently_authenticated=false`, `anchor_preexistence_independently_verified=false`, `independent_custodian_control_verified=false`, `authenticated_chronology_verified=false`, `posthoc_rewrite_excluded=false`.

The anchor and provider timestamps can both be fabricated by a controller with the signing keys and input records; successful local verification is never proof of independent, pre-response historical existence.

## Regression suite

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/344 -p 'test_*.py' -v

14 authored mocked regression cases cover exact S3 version/owner selectors, rewritten bytes, changed STS account, anchor-signature forgery, prior sequence rollback, backdated/late claimed timestamps, changed saved readback, and mutation of prior frozen captures. These require actual execution for PASS qualification.

## Explicit AWS read-only capture

    python3 aether/344/provider_anchor_readback.py capture --execute --plan344 PLAN344.json --plan343 PLAN343.json --capture343 CAPTURE343.json --plan342 PLAN342.json --registration342 REG342.json --answers341 ANSWERS341.json --transport342 TRANSPORT342.json --anchor344 SIGNED_ANCHOR344.json --plan-sha256 SHA344 --out PRIVATE_CAPTURE344.json

## Offline verification

    python3 aether/344/provider_anchor_readback.py verify --plan344 PLAN344.json --plan343 PLAN343.json --capture343 CAPTURE343.json --plan342 PLAN342.json --registration342 REG342.json --answers341 ANSWERS341.json --transport342 TRANSPORT342.json --anchor344 SIGNED_ANCHOR344.json --plan-sha256 SHA344 --record PRIVATE_CAPTURE344.json

Capture only invokes STS GetCallerIdentity and three exact S3 GetObject calls; it uses a create-only output file. Keep custody records and credentials private.

## Next natural bound — AETHER-345-RS

**Native CloudTrail data-event coverage and anti-backdating corroboration.** Re-run exact signed CloudTrail digest verification for GetObjectVersion and the three corresponding PutObject versions, compare separately retained Object Lock/version history, and check a truly independently issued pre-response timestamp or checkpoint. Do not infer independent custody from an additional account, signature or GitHub mirror alone. HOLD.
