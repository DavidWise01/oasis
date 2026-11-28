# AETHER-314-RS — Versioned CloudTrail Object Retrieval and AWS CLI Validation Boundary

AETHER-314 adds explicit, read-only S3 `GetObject` retrieval for the digest and log objects already frozen into AETHER-312/313. Each object has its **own exact non-null S3 VersionId**, bucket/key, uncompressed-source provenance, raw compressed-content SHA-256 and byte-length pin. The API request uses `ExpectedBucketOwner`; the returned version, bytes, size and original digest `x-amz-meta-signature` must match. The verifier compares the acquired raw gzip bytes against the original AETHER-312 bundle, verifies the account, source and AETHER-313 metadata pins, and re-runs the AETHER-313/312 RSA digest and CloudTrail GetObject event checks.

The AWS CLI command `aws cloudtrail validate-logs` is **not an AWS CloudTrail API operation**. AETHER-314's `native-command` mode outputs the command argv for a pinned trail ARN and start/end interval but never executes it. AWS validation requires the original S3 objects to remain in their original locations, accessible via authorized S3 reads. Downloaded objects alone cannot be submitted to `validate-logs` as an offline substitute. Actual CLI execution and complete native-validation results therefore remain **unverified**, not PASS.

CloudTrail log-file integrity verification depends on digest chaining and data-event configuration. AWS notes that current event selectors do not establish historical selectors, and some event types may not have been collected. No external clock, separate AWS custodian, immutable delivery provenance or remote high-water storage has been authenticated. Earlier phases remain untouched; no ACT path exists.

## Invariants

- `operational_authority=HOLD`
- `physical_act_allowed=false`
- `physical_qualification_percent=0`
- `external_custody_verified=false`
- `authenticated_elapsed_time_verified=false`
- `historical_selector_coverage_verified=false`
- `aws_cli_native_validation_executed=false`

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/314 -p 'test_*.py' -v

19 authored mocked-S3 tests check owner and version pins, exact response bytes, digest signature metadata, content length and compression, altered frozen history, reversed validation windows, and nonexecution of native CLI. Tests use synthetic RSA signatures and mock AWS clients, not live provider evidence.

## Opt-in versioned S3 capture

    python3 aether/314/versioned_cloudtrail_objects.py capture --plan plan314.json --bundle bundle312.json --evidence acquired313.json --out capture314.json

## Offline readback and chain verification

    python3 aether/314/versioned_cloudtrail_objects.py verify --plan plan314.json --bundle bundle312.json --evidence acquired313.json --capture capture314.json

## Print (do not run) the native AWS validation command

    python3 aether/314/versioned_cloudtrail_objects.py native-command --plan plan314.json --bundle bundle312.json --evidence acquired313.json

## AWS documentation

- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-cli.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-custom-validation.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-digest-file-structure.html

## Next bound — AETHER-315-RS

Take an explicit, permission-limited AWS CLI `validate-logs --verbose` run and capture its exact exit code, stdout/stderr digests, validated log/digest counts, missing coverage and actual request ancestry; compare CLI results to AETHER-314 local cryptographic results and externally retained high-water without conflating identical source ancestry. Keep HOLD until independent custody and elapsed-time evidence exist.
