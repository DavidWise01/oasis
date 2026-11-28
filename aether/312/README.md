# AETHER-312-RS — CloudTrail Regional Public-Key Validity & Bounded Multi-Digest Chain

AETHER-312 introduces **offline verification against a pinned, caller-supplied CloudTrail `ListPublicKeys`-shaped evidence bundle**, including a Region, complete pagination marker, DER-encoded RSA public keys, fingerprints and validity windows. It leaves AETHER-311 and historical freezes unchanged.

AWS documents that `ListPublicKeys` returns `Value` (DER public key), `Fingerprint`, `ValidityStartTime`, and `ValidityEndTime`, with public keys unique to CloudTrail Regions and potentially overlapping validity periods. The verifier requires a unique matching fingerprint/key for each digest's `digestEndTime` in that Region, refuses malformed, incomplete or ambiguous lists, validates RSA PKCS#1 v1.5/SHA-256 signatures against the exact supplied digest preimage, checks account ID, digest location, previous digest SHA-256 and prior signature links, and requires that time ranges increase across a bounded chain. The final digest must reference a gzip-compressed CloudTrail log file whose **uncompressed SHA-256** matches and whose S3 GetObject data events match both expected distinct request IDs, bucket, key, version and Region.

AETHER-311's frozen code looks for `digestPublicKeyFingerprint`. The AWS digest field-description documentation also lists `publicKeyFingerprint` while AWS examples show `digestPublicKeyFingerprint`. For compatibility, AETHER-312 recognizes either but **rejects a digest containing both with conflicting values**. This is a new phase rather than an unreviewed rewrite of historical evidence.

This phase validates signature integrity against **caller-supplied** RSA keys, not independently established AWS control of those keys. Its `list_public_keys` JSON wrapper is a normalized input representation, *not* itself an authenticated AWS SDK/CLI response or guarantee of completed pagination. The user must externally establish that the list came from the correct CloudTrail AWS endpoint, Region and time interval, that the `x-amz-meta-signature` came from the actual S3 digest response, and that delivery, CloudTrail data-event selectors and external account ownership are independently grounded. No live AWS environment, independent custodian, or authenticated clock was contacted when this phase was authored.

**HOLD invariants:** `operational_authority: HOLD`, `physical_act_allowed: false`, `physical_qualification_percent: 0`, `aws_key_origin_authenticated: false`, `cloudtrail_delivery_authenticated: false`, `independent_external_custody_verified: false`. Signature parity is a cryptographic observation, never authority to act.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/312 -p 'test_*.py' -v

19 authored synthetic regression cases exercise key validity boundaries, key substitution, duplicate/overlapping fingerprints, Region mismatch, incomplete pagination, signature and log tampering, source-account substitution, digest-chain rollback and missing S3 versioned-object data events.

## Explicit offline qualification

    python3 aether/312/cloudtrail_key_provenance.py --bundle cloudtrail312-evidence.json

The bundle contains `schema=AETHER-312/qualification-v1`, `region`, `account_id`, `list_public_keys` with `PublicKeyList` plus `NextToken` and `region`, ordered `digests` entries containing base64 gzip data and metadata signature, `log_plan` and `log_gzip_b64`. No network, credentials, persistence or write operations occur.

## AWS source specifications

- https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_ListPublicKeys.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-custom-validation.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-digest-file-structure.html

## Next natural bound — AETHER-313-RS

Obtain AWS-authenticated, read-only `ListPublicKeys` responses with region and interval pins; capture actual digest S3 metadata signatures, log delivery status and CloudTrail S3 data-event selector evidence. Qualify full digest coverage, key rotation, genuine delivery ancestry and an independently held checkpoint before any claim of external origin or time authority.
