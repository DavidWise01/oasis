# AETHER-338-RS — Version-Pinned CloudTrail Key Origin and Digest Delivery

AETHER-338 extends frozen AETHER-337 with an explicit, opt-in, **read-only** AWS SDK capture of the exact CloudTrail `ListPublicKeys` response for the digest time window and S3 `GetObject` readback of every signed digest and the referenced log, using each specific `VersionId` and `ExpectedBucketOwner`.

The frozen SHA-256 plan binds the AETHER-337 plan, AETHER-312 bundle, AETHER-336 selected archive, AWS account and region, private profile name, exact supplied `ListPublicKeys` manifest, digest metadata signatures, compressed digest/log SHA-256 and lengths, and object version selectors. Key response normalization preserves fingerprints, DER public-key bytes and UTC validity windows. Capture fails on `NextToken` rather than silently omitting another page, on mismatched key rotations within the captured interval, changed accounts, object versions, gzip bytes, lengths, metadata signature headers or duplicate S3 selectors.

Offline `verify` compares saved AWS response claims byte-for-byte against the pinned bundle and repeats native RSA digest signature, chained digest hashes, referenced CloudTrail log content hash, and selected GetObject events using frozen AETHER-312 via AETHER-337 `native_proof`. This phase checks the native signed material and AETHER-337 pinned results, but **does not itself rerun the complete AETHER-337 full ancestry qualification**; that gate must run separately.

## Evidence and trust boundary

A successful AWS SDK request under a named account context does **not** independently authenticate the source or administrative controller of the response once it has been saved locally. A key list can be replaced along with signed digest evidence if an adversary controls both the JSON capture and all externally supplied hashes. ListPublicKeys for a selected digest window does **not** prove complete historical rotation or CloudTrail coverage outside that window. Digest/object S3 VersionId and `ExpectedBucketOwner` are strong selectors, but saved response claims are not independently issued audit attestations. GitHub and 0root.ai share owner lineage and do not constitute independent witnesses.

**Always HOLD:** `operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `aws_public_key_origin_independently_authenticated=false`; `s3_delivery_independently_authenticated=false`; `complete_historical_key_coverage_verified=false`; `independent_external_custody_verified=false`; `authenticated_elapsed_time_verified=false`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/338 -p 'test_*.py' -v

18 authored synthetic cases reuse native RSA-signed AETHER-312 digest fixtures with mocked STS, CloudTrail and S3. Cases cover exact three-object version matches, incomplete pagination, fingerprint/key substitution, account mismatch, object version rollback, gzip and signed-metadata substitution, altered saved records, wrong ancestral head and immutable source tampering. Mock PASS does not authenticate AWS in production.

## Explicit live read-only acquisition

    python3 aether/338/versioned_key_delivery.py capture --execute --plan338 PLAN338.json --plan-sha256 SHA256_PLAN338 --source337-plan PLAN337.json --bundle312 BUNDLE312.json --archive336 ARCHIVE336.json --out PRIVATE_CAPTURE338.json

Capture only calls `sts:GetCallerIdentity`, `cloudtrail:ListPublicKeys` and `s3:GetObject` with exact `VersionId`, not S3 or IAM writes. Output is create-only; keep potentially sensitive object and principal evidence private.

## Offline readback qualification

    python3 aether/338/versioned_key_delivery.py verify --plan338 PLAN338.json --plan-sha256 SHA256_PLAN338 --source337-plan PLAN337.json --bundle312 BUNDLE312.json --archive336 ARCHIVE336.json --record PRIVATE_CAPTURE338.json

`verify` produces internal consistency and native cryptographic result flags but no physical authority.

## Next natural bound — AETHER-339-RS

**Externally anchored key rotation and provider custody chain.** Verify independently retained AWS key-response provenance against authenticated STS role controls and full historical key-pagination windows, then compare separately versioned S3 readbacks to an externally frozen high-water captured before any local challenge. Explicitly test two-account same-controller collusion and AWS response substitution. Do not promote independence from self-signed or same-owner evidence.
