# AETHER-313-RS — Opt-In AWS CloudTrail Key, Delivery & Digest Metadata Readback

AETHER-313 introduces credentialed **read-only AWS client acquisition** of CloudTrail `ListPublicKeys`, `GetTrailStatus`, `GetEventSelectors`, STS `GetCallerIdentity` and S3 `HeadObject` for each frozen digest file. It preserves frozen AETHER-311/312 source and the authority HOLD invariant.

The explicit caller passes a prepared AETHER-312 source bundle, CloudTrail trail identifier/ARN, AWS Region, expected 12-digit account and create-only output path. The runtime uses the standard AWS credential provider chain through `boto3`; it **does not** embed or serialize AWS credentials. `ListPublicKeys` is requested with explicit `StartTime` and `EndTime` derived from the digest end-time interval; the module rejects an incomplete `NextToken` and normalizes the service's binary DER key bytes and UTC validity times into AETHER-312's offline key representation.

The acquisition refuses wrong STS calling accounts, inactive trail logging, nonempty latest-digest delivery errors, stale `LatestDigestDeliveryTime` relative to the last expected digest, and event-selector configurations that cannot conservatively demonstrate S3 object data-event **read** coverage for the target object. It requires matching `x-amz-meta-signature` (represented by `HeadObject.Metadata.signature`) for every source digest and sends S3 `ExpectedBucketOwner` for each metadata read. The offline reconciliation re-runs AETHER-312's RSA signature, fingerprint/validity and digest-chain checks using acquired key bytes rather than caller-preloaded keys, after matching source bundle SHA, account, Region, delivery claims and original digest metadata signatures.

## Verification limits

AWS-sourced information can be authenticated by the SDK over TLS using IAM credentials **when capture actually executes**. A saved JSON representation by itself is forgeable; it is not proof of an independently administered AWS account or immutable external key custody. STS caller identity is not the S3 bucket owner's identity. `GetEventSelectors` reports current configuration, not definitive historical coverage. `LatestDigestDeliveryTime` is a reported service field, not an independent clock witness; digest delivery status does not certify every log was delivered. Object metadata signature is not proof of independently controlled storage. AETHER-313 does not perform `ValidateLogs`, external receipt custody, or authenticated provider-side object immutability audit.

All results preserve `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `aws_origin_independently_authenticated=false`, `complete_data_event_coverage_verified=false`, and `independent_custodian_verified=false`. Prior frozen phases remain untouched.

## Offline regression suite

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/313 -p 'test_*.py' -v

19 authored offline cases use injected mock AWS clients, synthetic CloudTrail RSA keys and fixture digests. They test region/account substitution, stale delivery, disabled logging, delivery errors, selector exclusion, incomplete pagination, missing/altered S3 signature metadata, key substitution, signed digest mismatch, source-bundle pin mismatch, and fail-closed HOLD behavior. No live AWS credential or service is used in CI.

## Explicit opt-in AWS capture

    python3 aether/313/aws_cloudtrail_readback.py capture --bundle chain312.json --trail arn:aws:cloudtrail:us-east-1:123456789012:trail/example --region us-east-1 --expected-owner 123456789012 --out acquired313.json

Credentials are supplied solely through the AWS SDK credential chain. The output path uses create-only mode.

## Offline reconciliation

    python3 aether/313/aws_cloudtrail_readback.py reconcile --bundle chain312.json --evidence acquired313.json

## AWS API references

- https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_ListPublicKeys.html
- https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_GetTrailStatus.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/filtering-data-events.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-custom-validation.html

## Next natural bound — AETHER-314-RS

Acquire actual versioned S3 digest and log objects and original HTTP response/request IDs, qualify CloudTrail `ValidateLogs` or equivalent AWS-native validation alongside local RSA chain parity, and contrast delivered data-event selectors with historical trail configuration. External account ownership, independent custody and elapsed-time witness remain HOLD without independent source ancestry.
