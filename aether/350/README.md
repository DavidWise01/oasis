# AETHER-350-RS — Provenance-Aware Object Lock Fixture and Anti-Repinning Witness

AETHER-350 begins qualification of redacted **AWS CloudTrail Object Lock event fixtures** and separately supplied witness high-water records. It deliberately **does not** claim to have acquired genuine AWS events, an independent historical timestamp, or externally controlled custody.

## AWS reference boundary

AWS documents that S3 `PutObjectRetention` is reported as the CloudTrail data event `PutObjectLockRetention`, with resulting retention state in `additionalEventData.objectRetentionInfo`. AWS's description does not guarantee that every nested field spelling is invariant across event versions and situations. Accordingly, the fixture carries a **pinned explicit field map** instead of guessing undocumented key names. Actual redacted events must be acquired and independently compared before that mapping can be considered provider-qualified.

Sources:
- https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-event-reference-record-contents.html

## Frozen evidence and offline qualification

The SHA-256-pinned AETHER-350 plan binds an exact event-fixture SHA-256, an earlier witness-object SHA-256, a witness Ed25519 public PEM and raw-byte hash, declared controller, AWS account and region, three distinct bucket/key/version selectors and event IDs, observed retention field-map, and expected receipt sequence.

The fixture's provenance must be explicitly either `synthetic` or `caller-supplied-redacted`. Neither label is automatically promoted to a verified AWS origin. Three separate `PutObjectLockRetention` events must match their exact selectors, source account/region and the declared retention mode/date fields. The policy for this fixture requires COMPLIANCE mode. The fixture and redaction-manifest hashes are source pins, **not proof that a signed AWS log or a faithful redaction has been authenticated**.

A separate Ed25519 witness receipt binds the exact fixture SHA-256, caller-supplied earlier witness hash, expected sequence, nonce and non-backward UTC claim. Unknown field-map spellings, source mutation, malformed dates, replayed event IDs, wrong versions/accounts, signature failures and prior-pin replacement are rejected. Any wholly re-signed and re-pinned history may still pass if a common controller holds all keys.

The implementation **does not** invoke the frozen AETHER-349 or AETHER-312 native RSA qualification in this isolated gate. That is a separate required qualification path; `native_cloudtrail_source_requalified=false` remains explicit. No historical files are changed.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/350 -p 'test_*.py' -v

18 authored tests cover the fixture shape, provenance distinction, policy downgrade, wrong AWS account, changed version, key spelling, source and prior-high-water substitutions, forged witness signature, rollback and timestamps, and event deletion/replay. **Tests have not been confirmed as executed in GitHub Actions.** A local attempt to fetch GitHub raw sources for execution was blocked by DNS in the development environment; therefore no pass is claimed.

## Verification entry point

    python3 aether/350/event_fixture_provenance.py --plan350 PLAN350.json --fixture350 REDACTED_OR_SYNTHETIC_FIXTURE.json --prior349 PREVIOUS_WITNESS.json --witness350 SIGNED_WITNESS350.json --plan-sha256 PIN350 --external-prior-sha256 EXTERNALLY_CUSTODIED_PIN

This is offline and read-only. Its output always retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `actual_aws_event_fixture_verified=false`, `independent_historical_witness_verified=false`, `independent_provider_origin_verified=false`, `trusted_elapsed_time_verified=false`.

## Next natural bound — AETHER-351-RS

**Provider-observed fixture acquisition, independently verified redaction map, and externally registered pre-response checkpoint.** Require actual CloudTrail log bytes with independently authenticated RSA key provenance, redaction transformation audit and independently retained timestamp verification. Test full-chain coordinated repinning under a single controller. Remain HOLD until genuinely independent evidence exists.
