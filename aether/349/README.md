# AETHER-349-RS — Documented CloudTrail Retention Shape & Third Witness

AETHER-349 adds a **separate qualification route** for the AWS-documented CloudTrail `PutObjectLockRetention` event and a third, independently keyed (but **not independently authenticated**) witness over AETHER-348's second retention epoch.

## Verified external specification

AWS S3 documentation distinguishes the API `PutObjectRetention` from the CloudTrail event `PutObjectLockRetention`. The event includes `additionalEventData.objectRetentionInfo` with the resulting retention mode and retain-until information. AWS also notes CloudTrail S3 data events are disabled by default and must be configured. Source: https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html

Frozen AETHER-348 selected `PutObjectRetention` events, so it should **not** be regarded as qualified against actual AWS event naming. AETHER-349 does not alter that frozen file; it introduces a corrected documented-event selector while re-running its other frozen plan, second-epoch retention and signed timestamp checks.

The new selector requires exactly one `PutObjectLockRetention` event for each expected request ID and exact account, region, bucket, key and version. It checks distinct event IDs and compares `additionalEventData.objectRetentionInfo` against all three frozen second-epoch retention-mode and retain-until values. Because the AWS documentation provides the container but not a stable machine-readable spelling for every nested field, this phase explicitly supports `retentionMode` or `mode` paired with `retainUntilDate`, and rejects unknown or ambiguous shapes. These nested names must still be qualified against actual logs.

The digest bytes and log events undergo frozen AETHER-312 native RSA signature and chain checks. The frozen AETHER-347 source-history gate, AETHER-348 plan pin and second snapshot are requalified; the AETHER-348 signed timestamp is checked against the corrected event IDs via its frozen `timestamp_receipt` verifier. The frozen AETHER-348 full `verify` method is **not called**, because its now-known event-name mismatch would reject documented records.

A third Ed25519 signature signs a receipt binding the AETHER-348 time claim, exact second-epoch hash, corrected transition event IDs and separately supplied prior witness high-water hash. The new observer's public key and controller label must not equal AETHER-347 or AETHER-348 signers. This is useful for validating signed ancestry against pinned keys, **not** evidence that the keys were genuinely controlled by separate owners.

## Exact trust boundary

A signed witness may be issued after the fact by the same controller that holds all earlier signing keys. The earlier high-water pin, public-key manifest and saved AWS responses are caller-supplied. Without a genuinely off-operator historical checkpoint and authenticated AWS origin, a perfectly coherent cryptographic history can be fabricated. The new gate does not establish completeness of CloudTrail data-event logging, trusted event time, live AWS readback, third-party custody or independently authenticated real-world ordering.

All results: `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `provider_keys_independently_authenticated=false`, `historical_checkpoint_independently_custodied=false`, `trusted_provider_timestamp_verified=false`, `beneficial_controller_independence_verified=false`, `complete_event_inventory_verified=false`.

## Isolated adversarial regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/349 -p 'test_*.py' -v

18 authored synthetic tests cover documented event-name matching, missing/duplicate events, replayed event IDs, wrong account/bucket/version, retention-mode or timestamp substitutions, absent/ambiguous retention payload, invalid witness signature, prior-pin substitution, source replacement, time regression and signing-key reuse. The isolated suite does **not** claim to execute the full AETHER-312-to-348 integration chain. A genuine AWS sample and CI execution are required before making runtime assertions.

## Read-only full qualification

    python3 aether/349/documented_retention_witness.py --plan349 PLAN349.json --plan-sha256 PIN349 --plan348 PLAN348.json --plan347 PLAN347.json --plan346 PLAN346.json --plan345 PLAN345.json --plan344 PLAN344.json --readback344 READBACK344.json --bundle312 BUNDLE312.json --plan343 PLAN343.json --capture346 CAPTURE346.json --history347 HISTORY347.json --highwater347 HIGHWATER347.json --external-prior-sha256 PRIOR347_SHA256 --second348 SECOND348.json --time348 TIME348.json --witness349 WITNESS349.json --external-witness-sha256 PREVIOUS_WITNESS_SHA256

The command only reads local evidence files. Keep production signing private keys, AWS credentials and sensitive custody information outside public GitHub.

## Next natural bound — AETHER-350-RS

**Real AWS event-shape fixture qualification, provenance-anchored witness retrieval, and anti-repinning.** Acquire real redacted CloudTrail Object Lock events, compare exact nested `objectRetentionInfo` shapes and separately supplied S3 Object Lock readbacks, then prove a prior checkpoint was held by a genuinely independent custodian *before* new evidence existed. Treat two distinct self-issued signatures as zero independent witnesses until independently established. HOLD.
