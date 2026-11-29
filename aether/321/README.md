# AETHER-321-RS — Cross-Account STS Identity & Versioned Remote Checkpoint Readback

AETHER-321 introduces **explicit, opt-in, read-only** AWS acquisition with two separately configured boto3 named profiles for two AETHER-320 custodian statements. It verifies account and IAM role identity against each active STS caller response, then retrieves exactly pinned checkpoint bytes from exact S3 bucket/key/`VersionId` using `ExpectedBucketOwner`. It also calls `GetObjectRetention` on the *same* object version and requires COMPLIANCE Object Lock retention through the pinned minimum.

AWS STS commonly returns `arn:aws:sts::ACCOUNT:assumed-role/ROLENAME/SESSION` when the configured trust target is an IAM role ARN `arn:aws:iam::ACCOUNT:role/ROLENAME`. The acquisition enforces account and role-name correspondence rather than requiring these different service ARN forms to be literally identical. Matching a role-name is not proof of independently authorized role trust; the same operator may control multiple configured profiles.

Each capture records the observed STS caller ARN/account, original S3 response request ID, exact raw checkpoint bytes (bounded 64 KiB), original VersionId, SHA-256 and object length, and the S3 retention readback. It neither signs checkpoint records nor changes cloud storage. It uses the AWS SDK's local named profiles; authentication credentials are not serialized into the evidence output.

Offline verification requires the same raw bytes as the signed AETHER-320 checkpoint JSON, SHA-256 and byte length, role/account identity, version and retention minimum. Full qualification **re-runs AETHER-320, AETHER-319 and AETHER-318 source checks** before considering captured readback parity. A saved JSON STS identity response is a claim until acquired and independently observed. Real AWS credential handling, IAM administrator separation, S3 Object Lock enforcement, remote custody, historic selector coverage and trustworthy elapsed time remain **unverified** absent authenticated, independent provider/account evidence.

**Always HOLD:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `authenticated_independent_administration=false`, `provider_account_control_proven=false`, `remote_retention_enforcement_proven=false`, `historical_cloudtrail_coverage_proven=false`, `authenticated_elapsed_time=false`.

## Offline adversarial regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/321 -p 'test_*.py' -v

20 authored tests use separately mocked STS identities and S3 providers. They cover account/role substitution, duplicated local AWS profiles, stale versions, altered checkpoint bytes, missing or weakened retention, altered frozen ancestry and replayed evidence. **No AWS credentials or live services are invoked by the test suite.** Tests must execute successfully before promotion of any new qualification claims.

## Explicit live read-only capture

    python3 aether/321/cross_account_checkpoint_readback.py capture --plan plan321.json --plan-sha256 PIN321 --source320-plan plan320.json --checkpoints320 signed-checkpoints320.json --execute --out capture321.json

AWS named profiles are declared separately in each `plan321.json` capture target and must resolve to the specified custodian account. The new output path is opened in create-only mode.

## Offline frozen ancestry + remote byte parity qualification

    python3 aether/321/cross_account_checkpoint_readback.py qualify --plan plan321.json --plan-sha256 PIN321 --source320-plan plan320.json --source319-plan plan319.json --source318-plan plan318.json --source318-record record318.json --authority319 authority319.json --anchor319 anchor319.json --history319 history319.json --checkpoints320 signed-checkpoints320.json --history320 management320.json --record capture321.json

## Relevant AWS API specifications

- https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html
- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html
- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObjectRetention.html

## Next natural bound — AETHER-322-RS

Authenticate IAM cross-account trust policy and STS AssumeRole evidence separately from saved local profile output; bind each checkpoint to independently retained native S3 version/retention metadata and confirm controller ancestry using externally acquired AWS Organizations or delegated administration records. Reject copied credentials, same-controller ownership and replayed STS session assertions. Stay HOLD pending actual external witness proof.
