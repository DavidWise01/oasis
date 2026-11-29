# AETHER-330-RS — Version-Pinned Signed Receipts, S3 Object Lock & Root Retention

AETHER-330 extends the frozen AETHER-329 monotone signed root-receipt chain with **explicit, read-only, version-pinned S3 retrieval** and per-object Object Lock retention readback. A receipt stored on S3 is only a remote custody *claim* unless the account, administrator, AWS response and external prior high-water are independently authenticated.

The SHA-256-pinned plan names the AETHER-329 signed chain, AETHER-328 root, earlier externally supplied receipt pin, **every** stored signed receipt (baseline plus descendants), S3 bucket/key/VersionId, expected AWS bucket-owner account, named AWS profile, Region, canonical byte SHA-256/length and minimum COMPLIANCE retention end. Targets must be unique per version. Captures are bounded to 64 KiB per receipt.

AETHER-330 `capture --execute` is intentionally opt-in and read-only: each profile calls `sts:GetCallerIdentity`, `s3:GetObject` with exact `VersionId` and `ExpectedBucketOwner`, then `s3:GetObjectRetention` on the **same** version. The retrieved bytes must be exactly the frozen AETHER-329 canonical signed-receipt JSON, including its signature. The retention response must say COMPLIANCE through the plan's required date. The command saves exact bytes, request IDs, the observed account/session ARN and retention readback to a create-only local JSON artifact.

Offline `qualify` first compares the signed AETHER-329 baseline and all subsequent receipts for sequence, predecessor digest, controller-claim, nonce and nondecreasing timestamp-claim consistency, then validates each saved S3 receipt against the frozen source bytes and retention. It also reruns AETHER-329's full forward frozen-chain verification through AETHER-328, -327 and -326. Source code of earlier phases is preserved unchanged.

**Trust limitation:** An AWS GetObject or GetObjectRetention SDK response is not an independently issued third-party attestation when saved by the same operator. S3 COMPLIANCE Object Lock readback alone does not establish that the object was originally retained by a *separate* administrator or that an independently held original exists. Distinct named profiles and account IDs are not proofs of independent legal/administrative control. The signed timestamp is not an externally authenticated clock. There is no AWS account-control evidence beyond caller-account agreement, and no provider-issued custody certificate.

## Frozen governance boundary

`operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `independent_custody_verified=false`; `provider_response_origin_verified=false`; `administrator_independence_verified=false`; `authenticated_elapsed_time_verified=false`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/330 -p 'test_*.py' -v

16 authored adversarial tests use mocked STS/S3 clients. They cover the baseline and two follow-on signed receipts, owner/version scope, incorrect bytes, degraded Object Lock, expired/missing retention, duplicated object version, modified prior baseline, saved capture replay and full frozen ancestry. No AWS credentials or live services are needed in CI.

## Explicit read-only S3 capture

    python3 aether/330/versioned_receipt_custody.py capture --plan PRIVATE_PLAN330.json --plan-sha256 SHA256_PLAN330 --source329-plan PLAN329.json --root328 ROOT328.json --prior PRIOR329.json --receipts RECEIPTS329.json --external-baseline-sha256 EXTERNAL_BASELINE_PIN --execute --out PRIVATE_CAPTURE330.json

## Offline full-chain qualification

    python3 aether/330/versioned_receipt_custody.py qualify --plan PRIVATE_PLAN330.json --plan-sha256 SHA256_PLAN330 --source329-plan PLAN329.json --root328 ROOT328.json --prior PRIOR329.json --receipts RECEIPTS329.json --external-baseline-sha256 EXTERNAL_BASELINE_PIN --root328-sha256 ROOT328_PIN --saved PRIVATE_CAPTURE330.json --plan327 PLAN327.json --plan325 PLAN325.json --plan326 PLAN326.json --bundles BUNDLES326.json --capture326 CAPTURE326.json --witness327 SIGNED327.json --pub327 PUBLIC327.pem --statements328 SIGNED_CUSTODIANS328.json --pubkeys328 PUBKEY_PATHS328.json

Protect IAM account metadata and retained signed receipts. GitHub and 0root.ai are shared-owner mirrors rather than external independent witnesses.

## AWS documentation

- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html
- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObjectRetention.html
- https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html

## Next natural bound — AETHER-331-RS

**Account-control and custody ancestry proof.** Obtain separately authenticated AWS account/Organizations administrator evidence, independent role trust/STS session ancestry, and two externally retained root checkpoints with independent version history. Challenge same-controller account substitution, copied credential profiles, and re-signed remote receipt rollback, preserving HOLD until external custodianship is actually verified.
