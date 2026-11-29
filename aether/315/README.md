# AETHER-315-RS — AWS Native CLI Validation Evidence & Coverage Reconciliation

AETHER-315 adds a **strict, opt-in** AWS CLI `cloudtrail validate-logs --verbose` process runner, a bounded exact-byte capture of stdout/stderr and exit code, and an offline parser that reconciles reported digest/log results against AETHER-314's independently computed frozen-byte verification.

## Intended native run

The `capture` subcommand requires **`--execute`**. Only then does it call the real AWS CLI through a fixed argv array (never a shell) taken from AETHER-314's strictly scoped trail ARN, Region and UTC start/end period. It captures bounded raw stdout/stderr, their SHA-256 digests, exit code and the exact command argv into a create-only JSON file. It terminates execution after 120 seconds and does not treat a timeout, truncated output or subprocess failure as success. AWS credentials come from the installed CLI's normal configuration; they are not serialized by the module.

The `qualify` subcommand performs no AWS requests. It checks the frozen AETHER-314 S3 object versions and exact gzip bytes, digest metadata, AETHER-313 key readback claims, CloudTrail digest RSA chain and expected two S3 GetObject data-event IDs. Only after these local checks does it compare the saved CLI stdout with AWS's documented *verbose* per-file results. It requires each expected **non-backfill** digest and log S3 location to appear exactly once with status `valid`, rejects any `INVALID` line, nonzero exit, unknown invalid/missing line, duplicate expected location, or absent expected object. Summary counts alone never qualify any file. It retains a negative result for missing coverage instead of converting absence into corruption.

**Critical evidence boundary:** A saved command/output record can be forged or replayed. The offline verifier therefore reports `cli_execution_claim_present=true` while keeping `aws_cli_validation_executed=false`. Even a real successful `validate-logs` execution only validates files referenced by the available CloudTrail digest chain and does not prove historical S3 event-selector coverage, independent custodian ownership, independently authenticated elapsed time, or permission to act. This phase does not treat GitHub, 0root.ai and the same operator's mirrors as independent witnesses.

## AWS prerequisites and limits

AWS documents that `validate-logs` requires live AWS connectivity, S3 read/list permissions and the original digest/log objects in their original S3 locations. Validation is Region-specific; backfill digests have a separate chain. Raw downloaded files alone cannot be passed to the CLI as its validation source. The AWS CLI may report `INVALID: not found`, `INVALID: hash value doesn't match`, signature failure or missing key. This phase preserves the raw output and reports these errors without claiming the requests never occurred.

- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-cli.html
- https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/validate-logs.html

## Offline qualification regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/315 -p 'test_*.py' -v

The **20 authored tests** inject fake subprocess results and reuse synthetic AETHER-314 fixtures. The CI job does not run real `aws cloudtrail validate-logs`, does not require AWS credentials and cannot attest actual provider-hosted object integrity. Execute the tests before any production deployment.

## Explicit live capture (only in a permission-limited AWS environment)

    python3 aether/315/native_cli_validation.py capture --plan plan314.json --bundle chain312.json --evidence acquired313.json --out cli315.json --execute

## Offline correlation

    python3 aether/315/native_cli_validation.py qualify --plan plan314.json --bundle chain312.json --evidence acquired313.json --saved314 capture314.json --cli-record cli315.json

The qualified report always retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0` and all independent-custody and time flags false.

## Next natural bound — AETHER-316-RS

Add independently retained, hashed validation output under a separately authenticated custodian identity; corroborate the full historic CloudTrail data-event selector and trail configuration timeline, native digest-delivery status, and account-level AWS CloudTrail log validation, with independent key custody and clock controls. Retain the HOLD gate.
