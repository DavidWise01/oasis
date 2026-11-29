# AETHER-325-RS — Versioned CloudTrail Gzip Log Inclusion & Native RSA Digest Chain

AETHER-325 performs explicit, read-only S3 versioned log download and a strict offline full ancestry check over frozen AETHER-324, AETHER-323, AETHER-322, AETHER-321, AETHER-320, AETHER-319 and AETHER-318. Earlier source is imported, never rewritten.

For two independently enumerated CloudTrail log objects, the plan pins source AETHER-324 plan and evidence SHA-256, source AETHER-312 RSA validation bundle SHA-256, AWS profile, Region, owner account, exact bucket/key/VersionId, gzip byte SHA-256 and byte length, and S3 event ID. The **opt-in** `capture --execute` performs only `s3:GetObject` with `ExpectedBucketOwner` and exact `VersionId`; it bounds each gzip download to 4 MiB and records exact original gzip bytes, their SHA-256 and a request identifier. Capture does not run implicitly during CI.

Offline qualification first re-runs AETHER-324 STS-to-S3 session and request correlation with all its frozen ancestors. It checks the saved S3 captures byte-for-byte against the original 312 source bundles, then runs AETHER-312 `qualify` separately for each log. That verifier checks RSA PKCS#1 v1.5 / SHA-256 signatures on the digest entries using caller-supplied time-scoped Region-specific CloudTrail public keys, original S3 digest metadata signatures, the preceding digest's SHA-256 and signature links, and each referenced log's **decompressed** content SHA-256.

Finally, the verifier decompresses the log with the frozen 311 bounded gzip handler, parses the `Records` array and demands exactly one structurally identical S3 event for each AETHER-324 pinned original raw event. The compressed source bytes are checked separately; differences in JSON whitespace serialization are not enough to claim two different events. Missing or duplicated events, damaged chains, incorrect public keys, inconsistent archived gzip bytes, stale S3 versions and wrong account/Region fail closed.

**Critical AWS format boundary:** CloudTrail digest `logFiles.hashValue` signs the **decompressed JSON bytes**, not the gzip transport's SHA-256. A correctly signed digest can still have unproven AWS public-key source ancestry if the key was supplied by the same operator. The AETHER-312 bundle itself can be assembled from test keys; the new offline proof is therefore **cryptographic consistency with supplied keys**, not independent AWS authority. This phase does not prove historical data-event selector continuity, complete digest delivery, independent external custody or authenticated elapsed time.

## Locked governance

`operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `aws_key_origin_independently_authenticated=false`; `independent_delivery_custody_verified=false`; `complete_historical_selector_coverage_verified=false`; `authenticated_elapsed_time_verified=false`.

## Offline synthetic RSA tests

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/325 -p 'test_*.py' -v

20 authored test cases build two complete synthetic AETHER-312 RSA digest chains containing the AETHER-324 pinned S3 GetObject events, with **two request IDs each** as required by the frozen AETHER-312 log-plan constraint. They exercise the native signature verifier, historical chain integrity, unique event inclusion, owner/version and gzip byte retention. Test credentials are ephemeral; tests perform no AWS requests.

## Opt-in read-only AWS log capture

    python3 aether/325/native_log_event_inclusion.py capture --plan plan325.json --plan-sha256 PIN325 --source324-plan plan324.json --evidence324 evidence324.json --bundles native312-bundles325.json --execute --out capture325.json

## Offline qualification

    python3 aether/325/native_log_event_inclusion.py qualify --plan plan325.json --plan-sha256 PIN325 --source324-plan plan324.json --evidence324 evidence324.json --bundles native312-bundles325.json --captured capture325.json --source323-plan plan323.json --record323 record323.json --source321-plan plan321.json --record321 record321.json --source322-plan plan322.json --record322 record322.json --source320-plan plan320.json --source319-plan plan319.json --source318-plan plan318.json --record318 record318.json --authority319 authority319.json --anchor319 anchor319.json --history319 history319.json --checks320 checks320.json --history320 history320.json

Production CloudTrail archive bytes and identity records can be sensitive: keep raw evidence private and publish only scrubbed summaries. GitHub and 0root.ai represent one owned ancestry.

## Official AWS references

- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-digest-file-structure.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-custom-validation.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html

## Next natural bound — AETHER-326-RS

Authenticate AWS `ListPublicKeys` evidence and native digest-object metadata against independently observed version-pinned provider requests, then link those observations to a distinct custodian's retained high-water without conflating same-account mirrors as separate witnesses. Expand cryptographic exclusion tests for same-key forgery, missing key validity history, and cross-Region digest substitution. Until independent source control and delivery provenance are verified: HOLD.
