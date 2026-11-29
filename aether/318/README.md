# AETHER-318-RS — Native S3 Retention Readback, Custodian Account Claim and CloudTrail Event History

AETHER-318 is an **opt-in read-only** provider metadata collector and offline audit boundary. It inherits the prior AETHER-317 high-water reference while leaving all earlier phases unchanged.

For each explicitly pinned S3 object version it calls `HeadObject`, `GetObjectRetention`, and `GetObjectLegalHold` with `ExpectedBucketOwner` and the same `VersionId`. It rejects inconsistent or missing version IDs, non-COMPLIANCE Object Lock mode, weakened retain-until dates and legal holds that are not ON. The recording carries only response claims, sanitized request identifiers and SHA-256 source pins, not AWS secrets.

A separately scoped STS caller identity is required to match the plan's stated **custodian AWS account**, distinct from the object-owner account. The AWS SDK's active credential chain is used only when the operator explicitly invokes `capture`. The observed caller identity does not by itself establish independently authorized control, separate organization, owner-account authority or third-party custody.

The historical configuration acquisition uses CloudTrail `LookupEvents` for the allowlisted management event names: `PutEventSelectors`, `UpdateTrail`, `StartLogging`, `StopLogging`, `CreateTrail`, and `DeleteTrail`. The operator must select a time interval **within the recent 89 days** as a conservative guard for AWS's documented 90-day limit. Retrieval is read-only, bounded to 20 pages, checked for pagination cycles, malformed events and duplicate IDs. It preserves management-event JSON digests and event timestamps as claims. A historical absence of recorded changes is **not** proof that S3 data-event selectors covered the entire period.

The **offline qualifier** binds the source AETHER-317 high-water, exact S3 target version, strict COMPLIANCE retention/legal-hold values, custodian calling-account claim, allowlisted event identities, time interval, and a caller-provided high-water checkpoint. It never independently promotes custody or historical coverage. It does not test real remote delete/replacement privileges, because these are unsafe mutation operations and a read-only metadata client does not have the independent custody permissions needed.

**Invariants:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `provider_retention_enforcement_verified=false`, `historical_selector_coverage_verified=false`, `external_highwater_verified=false`, `authenticated_elapsed_time_verified=false`.

## Offline regression

    python3 -m unittest discover -s aether/318 -p 'test_*.py' -v

20 authored adversarial cases run with injected synthetic AWS clients: version/owner mismatch, COMPLIANCE downgrade, weakened retention, legal hold OFF, identity collision, pagination loop, duplicate management events, outdated history windows, and mutation of locally retained metadata. No AWS requests occur in CI.

## Explicit opt-in read-only AWS capture

    python3 aether/318/provider_retention_authorization.py capture --plan plan318.json --out provider318.json

## Offline qualification

    python3 aether/318/provider_retention_authorization.py qualify --plan plan318.json --record provider318.json --external-head HIGHWATER_317_SHA256

## AWS references

- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObjectRetention.html
- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObjectLegalHold.html
- https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html

## Next bound — AETHER-319-RS

Establish custody authorization with an independently held provider-issued principal/key record, verify externally stored high-water independently of the operator-supplied comparison hash, and reconstruct historical CloudTrail selector intervals with verifiable AWS-native configuration events including gaps and missing-source provenance. Preserve immutable freezes and HOLD.
