# AETHER-324-RS — STS-to-S3 Session Continuity & CloudTrail Delivery Boundary

AETHER-324 adds **offline** correlation of frozen AETHER-323 STS `AssumeRole` evidence and AETHER-321 checkpoint `GetObject` response identifiers against two separately supplied CloudTrail S3 **data-event records**. Earlier phases remain untouched and are requalified in full. No external network requests or AWS calls occur in this phase.

CloudTrail `LookupEvents` is a **management-event-history API**, not an S3 data-event search service. This phase does **not** pretend to find S3 GetObject events through `LookupEvents`; instead, a caller supplies separately archived raw event JSON plus an archive hash and delivery manifest. These are **self-declared, unverified provenance claims** until archived CloudTrail log bytes, native digests and an independent provider/custody source are acquired and validated.

Each pinned target specifies an exact S3 data event ID, claimed archive SHA-256, ancestry identifier, bucket, object key, VersionId and S3 request ID previously observed in AETHER-321. Every raw GetObject event must bind `eventSource=s3.amazonaws.com`, `eventName=GetObject`, `eventID`, `userIdentity.type=AssumedRole`, **the exact AETHER-323 assumed-role session ARN**, timestamp no earlier than the matching STS AssumeRole event and no later than 12 hours after it, exact bucket/key/VersionId, the original S3 `x-amz-request-id`, and the expected receiving account. Failed requests are rejected.

Both source AETHER-323 and AETHER-321 plan/record SHA-256 hashes are pinned, and full `qualify` re-runs AETHER-323, AETHER-322, AETHER-321, AETHER-320, AETHER-319 and AETHER-318 verification before reporting any session/request parity. Source mutation, replayed event IDs, swapped event records, invalid session identity, wrong request ID, bucket, key, VersionId, receiving account, backward time, and delivery manifest substitution fail closed. Actual AWS CloudTrail S3 data-event availability depends on correct historical data-event selectors and log delivery, neither of which is presumed.

**Important scope:** Matching the claimed raw event's SHA-256 is not authenticating its remote log archive. The code does not retrieve the archived full CloudTrail log or validate native digest signing/chain. A pinned delivery SHA-256 is a claim, not AWS-issued attestation. Timestamp ordering is not independent wall-clock proof. Separate AWS accounts/profiles and distinct custodian names do not establish controller independence. The output says `sts_to_s3_session_claims_correlate=true` only for a passing offline synthetic or supplied record and **never** sets `native_cloudtrail_digest_verified`, `independent_delivery_custody_verified`, `independent_controller_ancestry_verified`, or `authenticated_elapsed_time_verified` to true.

## Frozen invariants

`operational_authority=HOLD` · `physical_act_allowed=false` · `physical_qualification_percent=0`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/324 -p 'test_*.py' -v

20 authored adversarial cases construct synthetic event JSON and reuse frozen AETHER-323 tests to cover session, request, data-event, timestamp, immutable object, provenance and delivery claim conflicts. Tests do not call AWS.

## Offline full-chain qualification

    python3 aether/324/sts_s3_delivery_parity.py --plan plan324.json --plan-sha256 PIN324 --source323-plan plan323.json --record323 record323.json --source321-plan plan321.json --record321 record321.json --evidence s3-evidence324.json --source322-plan plan322.json --record322 record322.json --source320-plan plan320.json --source319-plan plan319.json --source318-plan plan318.json --record318 record318.json --authority319 authority319.json --anchor319 anchor319.json --history319 history319.json --checks320 checks320.json --history320 history320.json

Store private CloudTrail event metadata and credentials securely. The source repository and 0root.ai remain owned mirrors, not independent witnesses.

## AWS technical references

- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/logging-data-events-with-cloudtrail.html
- https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html

## Next natural bound — AETHER-325-RS

Acquire **actual versioned CloudTrail log-object gzip bytes**, verify native CloudTrail digest signatures/chaining against AWS regional public keys, and prove that the two S3 GetObject events occur in the signed log payload and are bound to the exact AETHER-324 event hashes. Keep independent delivery custody, administrator ancestry, time and physical authority at HOLD until independently corroborated.
