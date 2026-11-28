# AETHER-308-RS — Version-Pinned High-Water Object and AWS Caller Identity

AETHER-308 is a narrowly scoped **read-only S3 GetObject version readback qualifier**. It retains all earlier AETHER-296/297/307 freezes and imports their validated target and scope rules instead of silently changing their methods.

The explicit AETHER-307 scope pins AWS region, bucket, key, exact non-null object version, 12-digit expected bucket-owner account, historical source head, high-water witness head, raw high-water SHA-256 and minimum UTC retention. An additional AETHER-308 configuration pins the exact object SHA-256, byte length (1..65536), minimum acceptable retention deadline, version ID, expected owner, **expected STS calling account**, and SHA-256 of an AETHER-296 STS identity evidence record.

At runtime an operator explicitly supplies AWS credentials via environment variables. The module verifies the pinned STS evidence's source, request digest, returned account and exact raw-body digest, then uses the existing AETHER-297 SigV4 signer and bounded TLS/IP-pinned GET transport with `x-amz-expected-bucket-owner` and an exact `versionId` query. It rejects any non-200 response, unexpected object version, compressed or truncated body, content-length mismatch, changed raw SHA-256/size, missing Object Lock headers or retention below the pinned minimum. Credentials and authorization headers are never serialized in the emitted readback artifact; the local file is **create-only**. The separate offline comparator accepts two such readback snapshots and rejects any mismatch in version, bytes, Object Lock mode, retention date, source head or expected owner.

**Important identity boundary:** STS GetCallerIdentity reports the **calling principal's AWS account**; it does not prove who owns the S3 bucket. The expected-owner request header gives an S3 request rejection condition, not independent control of an external account. TLS readback/metadata is not a provider-signed receipt or immutable object-proof. Two identical GETs prove no independent elapsed interval, and an operator-held config pin may be rolled back with the artifacts. A real independent custodian, permission-scoped AWS sandbox and independent clock source were **not** contacted during authoring.

**Authority gates remain fixed:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`.

## Offline regression

    python3 -m unittest discover -s aether/308 -p 'test_*.py' -v

The 17 authored tests use mock S3 transport and synthetic STS evidence. They test account substitution, version replay, changed raw bytes, content-length mismatch, compression, weakened retention, loss of lock metadata, changed source pins and explicit read-only GET semantics. Do not substitute these for a real AWS test.

## Explicit opt-in capture

    export AWS_ACCESS_KEY_ID=...
    export AWS_SECRET_ACCESS_KEY=...
    export AWS_SESSION_TOKEN=...    # if temporary credentials
    python3 aether/308/provider_version_readback.py capture --scope scope307.json --config config308.json --identity sts296.json --out readback-first308.json

Repeat only with the intended independently witnessed observation event; not as a clock proof.

## Offline comparison

    python3 aether/308/provider_version_readback.py compare --scope scope307.json --config config308.json --identity sts296.json --first readback-first308.json --second readback-second308.json

## Next natural bound — AETHER-309-RS

Bind the verified, exact S3 object digest and provider-request IDs to independently held, append-only remote receipt evidence and compare credential ancestry across the provider, custody service and clock source. Seek provider-native auditability or immutable retention proof without treating owned GitHub and 0root.ai mirrors as independent witnesses. Remain HOLD.
