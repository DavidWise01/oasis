# AETHER-346-RS — Versioned S3 Object Lock Retention and Signed Event Custody

AETHER-346 builds on frozen AETHER-345 with **read-only, exact-version S3 Object Lock retention and legal-hold observations**. The source plans, saved AETHER-344 versioned readback and RSA-signed CloudTrail bundle are hash-pinned. No earlier phase is modified.

The acquisition path uses STS `GetCallerIdentity` and, for each of three frozen registration/answer objects, S3 `GetObjectRetention` and `GetObjectLegalHold` with `Bucket`, `Key`, `VersionId` and `ExpectedBucketOwner`. It retains a saved retention mode, retain-until UTC time claim, legal-hold status and separate provider request-ID claims for each selected version. The stricter default policy requires `COMPLIANCE` mode and `ON` legal hold, with a pinned minimum future retain-until time. These are **configurable test policy assertions**, not statements that every S3 object should use COMPLIANCE mode or legal hold.

The offline `verify_saved` rejects changed SHA-256 ancestry, wrong accounts, missing or substituted versions, insufficient retention, missing legal hold or compliance, missing request IDs and malformed evidence. `qualify` also runs the frozen AETHER-345 signed-CloudTrail event verifier, which replays AETHER-312 native RSA signatures over a caller-provided digest chain and checks six selected S3 data events against AETHER-344 readback.

## Trust and limitations

Object Lock retention at the time of a readback is **not** independently authenticated history of when the object was created, when the retention was applied, or whether replication or account control affected previous versions. Signed CloudTrail events are checked against **caller-supplied** AWS public-key material. Neither a saved S3 response nor a declared retention mode proves an independently retained pre-response anchor, a complete CloudTrail data-event inventory or independent administration. The module does not confirm bucket-level Object Lock enablement, independent logging delivery, legal-hold history or immutable third-party custody.

All successful results retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_aws_origin_verified=false`, `retention_history_independently_authenticated=false`, `external_time_attestation_verified=false`, `independent_custody_verified=false`, `posthoc_fabrication_excluded=false`.

## Regression suite

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/346 -p 'test_*.py' -v

13 synthetic adversarial cases reuse the AETHER-345 signed-log fixture and mocked STS/S3 Object Lock responses. Cases cover wrong account and version, source-plan substitution, governance lock, insufficient retention, missing legal hold and missing request IDs. Test execution must be observed, not inferred from these authored tests.

## Explicit, read-only capture

    python3 aether/346/object_lock_custody.py capture --execute --plan346 PLAN346.json --plan345 PLAN345.json --plan344 PLAN344.json --plan343 PLAN343.json --capture343 CAPTURE343.json --plan342 PLAN342.json --registration342 REG342.json --answers341 ANSWERS341.json --transport342 TRANSPORT342.json --anchor344 ANCHOR344.json --readback344 READBACK344.json --bundle312 NATIVE_BUNDLE312.json --plan-sha256 PIN346 --out PRIVATE_RETENTION_CAPTURE346.json

Capture requires S3 Object Lock APIs and only reads selected versions. Output is create-only.

## Offline signed-event and retention qualification

    python3 aether/346/object_lock_custody.py verify --plan346 PLAN346.json --plan345 PLAN345.json --plan344 PLAN344.json --plan343 PLAN343.json --capture343 CAPTURE343.json --plan342 PLAN342.json --registration342 REG342.json --answers341 ANSWERS341.json --transport342 TRANSPORT342.json --anchor344 ANCHOR344.json --readback344 READBACK344.json --bundle312 NATIVE_BUNDLE312.json --plan-sha256 PIN346 --record PRIVATE_RETENTION_CAPTURE346.json

All private AWS credentials, sensitive object bodies and real-world custody records remain outside public GitHub.

## Next natural bound — AETHER-347-RS

**Historical retention provenance and externally registered pre-response high-water.** Bind independent AWS CloudTrail source authentication, observed Object Lock retention transitions, S3 inventory/version history, and an off-operator trusted timestamp. Test coordinated replacement of all saved key, log and object-retention fields against an independently held historical checkpoint. Maintain HOLD.
