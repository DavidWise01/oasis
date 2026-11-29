# AETHER-316-RS — Signed External CLI Receipt & Historical Selector Continuity

AETHER-316 adds a **separately signed, optionally retrieved** high-water acknowledgment for AETHER-315's exact `aws cloudtrail validate-logs` observation. It correlates that acknowledgment with a chronological series of claimed CloudTrail event-selector configuration periods without promoting any operator-controlled record into independent custody proof. All AETHER-315 and earlier phases remain frozen.

The AETHER-316 trust plan is SHA-256-pinned and binds: exact AETHER-315 CLI-record digest; source AETHER-314 plan digest; entire historical selector-period manifest digest; expected external sequence/head; a custodian controller ID, Ed25519 public-key PEM and exact key-byte hash; an HTTPS receipt URL; and **declared** source roots for provider, custodian, clock and owned corpus. Distinct root labels are necessary but insufficient evidence of different controllers.

An externally signed receipt must bind the original CLI stdout/stderr SHA-256, AETHER-315 record SHA-256, AETHER-314 plan SHA-256, history manifest SHA-256, receipt nonce, expected sequence and high-water head, plus trust-plan digest. The signature is Ed25519 over canonical JSON, excluding `signature_b64`. Offline verification re-runs AETHER-315's earlier **exact S3 object + CloudTrail cryptographic + native CLI output** qualifications, then validates the receipt and historical-selector periods.

Historical-selector periods must exactly partition the declared CLI validation window without gaps, overlaps, or reversed UTC timestamps. Each period carries a pinned configuration digest, claimed trail logging, claimed S3 GetObject coverage, and provenance label. Missing coverage is preserved as a negative `selector_coverage_complete_as_declared=false` finding rather than mislabeled as cryptographic corruption. These observations are **not** proof that an AWS account's historical selector configuration was complete or correctly captured.

The `--fetch` mode explicitly retrieves canonical receipt bytes using the existing AETHER-264 bounded DNS-pinned HTTPS collector and AETHER-294 raw-body verifier. The `--receipt` mode is fully offline and performs no network operations. Neither mode signs anything, executes AWS CLI validation, modifies remote storage, changes earlier freezes, or grants operational ACT.

**Assurance boundaries:** receipt signature validity proves only control of a caller-pinned key. DNS host separation, distinct labels, or a locally supplied SHA-256 are not evidence of independently operated remote custody, immutable third-party high-water storage, trusted time, or authentically retrieved historical AWS configuration. Signed CLI results do not establish the original process actually ran unless separate execution provenance is available.

All outcomes keep `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `historical_selector_coverage_verified=false`, and `independent_elapsed_time_verified=false`.

## Regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/316 -p 'test_*.py' -v

19 authored adversarial tests use ephemeral signing keys, an in-memory remote HTTP observation fixture and frozen synthetic CloudTrail records. No AWS credentials, native CLI subprocess, or actual remote custodian are needed by this offline workflow.

## Offline signed receipt

    python3 aether/316/external_cli_custody.py --trust trust316.json --trust-sha256 TRUST_SHA256 --plan plan314.json --bundle bundle312.json --evidence acquired313.json --saved314 capture314.json --cli-record cli315.json --history selector-periods316.json --receipt signed-receipt316.json

## Opt-in receipt fetch

    python3 aether/316/external_cli_custody.py --trust trust316.json --trust-sha256 TRUST_SHA256 --plan plan314.json --bundle bundle312.json --evidence acquired313.json --saved314 capture314.json --cli-record cli315.json --history selector-periods316.json --fetch

## Next natural bound — AETHER-317-RS

Acquire independently retained custody checkpoints with independently verified signing-key authorization; reconcile CloudTrail historical trail/selector configuration changes against an actual AWS-authenticated event history, including incomplete or absent event data; and prove that archived CLI validation bytes survive remote deletion/replacement attempts. Keep independent-custody, time, and physical gates HOLD until actual external witnesses are authenticated.
