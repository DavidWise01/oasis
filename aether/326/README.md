# AETHER-326-RS — Read-only CloudTrail Public-Key and Versioned Digest Provenance

AETHER-326 adds an **explicit, opt-in read-only** `CloudTrail ListPublicKeys`, `S3 GetObject` and `STS GetCallerIdentity` evidence acquisition boundary for the two frozen AETHER-325 log/digest bundles. All earlier phases are unchanged. Only source hashes and digest SHA-256 identities are imported from AETHER-325; AETHER-326 **does not by itself rerun AETHER-325's full STS-to-S3 ancestry and event inclusion chain**. Full qualification must therefore retain the separate frozen AETHER-325 evidence.

Each SHA-256-pinned plan fixes the AETHER-325 source plan hash, both native AETHER-312 bundle hashes, two distinct profile/Region targets, account ownership, a complete expected `ListPublicKeys` response hash, and the exact bucket/key/`VersionId`, gzip-byte SHA-256/length and `x-amz-meta-signature` for *every* referenced CloudTrail digest object. The live acquisition checks an STS caller account, requests public keys covering the signed digest times, rejects incomplete key pagination, then fetches each S3 digest version with `ExpectedBucketOwner`. It never calls AssumeRole or any AWS write API and never writes secrets to GitHub.

The saved evidence qualifier rechecks original key-list bytes/validity windows, selected key fingerprints, every versioned S3 digest's exact compressed bytes and signature metadata, and delegates RSA PKCS#1 v1.5/SHA-256 verification, link consistency and decompressed CloudTrail log content hashing to frozen AETHER-312. A changed public key, mismatched digest fingerprint, invalid RSA signature, stale VersionId, altered gzip bytes, substituted signature metadata or broken digest chain fails closed.

**Evidence limitation:** This verifies consistency between supplied S3/CloudTrail response records and the frozen bundles. It does **not** independently authenticate that the API responses originated at AWS, that the signing keys were independently obtained, that S3 delivery is immutable, or that the two named profiles are independently administered. Synthetic RSA fixtures can pass. Current ListPublicKeys response and signed digest bytes are not exhaustive historical selector coverage, authenticated elapsed time or physical-act authority.

**Always HOLD:** `operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `aws_key_origin_independently_authenticated=false`; `independent_digest_delivery_verified=false`; `independent_custodian_ancestry_verified=false`; `authenticated_elapsed_time_verified=false`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/326 -p 'test_*.py' -v

16 authored adversarial tests use two independently generated *synthetic* RSA keypairs and CloudTrail digest chains. AWS clients are injected mocks. The suite verifies byte and signature matching, time-scoped key-list calls, owner/version scoping, pagination rejection and tamper detection. It does not access real AWS accounts or external custodians.

## Explicit read-only capture

    python3 aether/326/aws_key_digest_provenance.py capture --plan PRIVATE_PLAN326.json --plan-sha256 PLAN326_SHA256 --source325-plan PLAN325.json --bundles BUNDLES325.json --execute --out PRIVATE_CAPTURE326.json

## Offline qualification

    python3 aether/326/aws_key_digest_provenance.py verify --plan PRIVATE_PLAN326.json --plan-sha256 PLAN326_SHA256 --source325-plan PLAN325.json --bundles BUNDLES325.json --record PRIVATE_CAPTURE326.json

Production identity and trail evidence should remain private; GitHub and 0root.ai mirrors are the same owned source ancestry, not independent witnesses.

## AWS references

- https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_ListPublicKeys.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-digest-file-structure.html
- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html

## Next natural bound — AETHER-327-RS

Prove native AWS key and digest acquisition has independent **provider and custodian ancestry**. Bind authenticated public key list observations to separately retained digest-object version and original metadata across two controllers, and explicitly test a coordinated same-key substitution that passes offline RSA yet fails an independently pinned external key source. Maintain HOLD absent such evidence.
