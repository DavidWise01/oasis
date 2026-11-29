# AETHER-345-RS — Native RSA-Signed CloudTrail Event Coverage

AETHER-345 adds an offline, fail-closed comparison between frozen AETHER-344 S3 version readback and six selected events in an RSA-signed CloudTrail log. No earlier phase is modified.

The source AETHER-344 plan and saved readback and native AETHER-312 bundle are hash-pinned in a new plan. Its three PutObject event IDs and request IDs must refer to the exact registration/answer object bucket, key and version. Three GetObject request IDs must equal the saved S3 readback request IDs for those same versions. PutObject version IDs are taken from `responseElements["x-amz-version-id"]` and GetObject version selectors from `requestParameters["versionId"]` **as a deliberately strict event-shape policy**; real AWS CloudTrail event payloads may expose versioning fields differently, so this mapping requires qualification against actual provider logs before production use.

The engine invokes frozen AETHER-344 `verify_saved` for the signed historical anchor, original object bodies and saved provider timestamp claims. It separately invokes frozen AETHER-312 `qualify` to verify RSA PKCS#1 v1.5/SHA-256 signatures over digest files, adjacent digest hashes and metadata signatures, and the digest-selected gzip log SHA-256. The exact six events are selected from that decompressed signed log. Each expected event must occur exactly once with the correct request ID, region, account, object identity and version. A unique event ID is required; each PutObject time claim must precede the corresponding GetObject time claim by at most the pinned maximum delay.

**Crucial boundary:** Six matching events within a caller-provided RSA-signed log do not prove complete AWS CloudTrail data-event coverage, external source authentication, absence of other events, immutable Object Lock retention, or pre-response real-world creation. The captured AWS public-key manifest can be controlled by the same actor who holds signing keys. Further, the saved S3 request IDs must be sourced from real responses and the data events must actually have been enabled. Neither a digest chain nor a timestamp value independently proves anti-backdating or two-custodian control.

Always `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_aws_origin_verified=false`, `independent_log_delivery_verified=false`, `independent_anti_backdating_verified=false`, `event_coverage_complete=false`, `externally_authenticated_time_verified=false`.

## Offline tests

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/345 -p 'test_*.py' -v

16 authored adversarial tests regenerate an RSA-signed synthetic CloudTrail digest bundle containing two AETHER-312 qualification GetObject requests plus three PutObject/GetObject version pairs. Cases cover missing, duplicated, substituted or replayed events, wrong versions, wrong account, tampered RSA signature, reversed time, excessive delay, frozen AETHER-344 capture mutation and anchor tamper. Execution and CI success remain separate qualification gates.

## Offline verification

    python3 aether/345/signed_event_coverage.py --plan345 PLAN345.json --plan-sha256 PIN345 --plan344 PLAN344.json --plan343 PLAN343.json --capture343 CAPTURE343.json --plan342 PLAN342.json --registration342 REG342.json --answers341 ANSWERS341.json --transport342 TRANSPORT342.json --anchor344 ANCHOR344.json --readback344 READBACK344.json --bundle312 NATIVE_RSA_BUNDLE312.json

This read-only command intentionally exits with HOLD/nonzero status. Keep actual AWS credentials, identities and private custody records out of public GitHub.

## Next natural bound — AETHER-346-RS

**Provider-signed source acquisition and Object Lock retention qualification.** Require independently authenticated CloudTrail public-key provenance and versioned CloudTrail digest/log delivery; inspect retention mode, legal holds, and an external timestamp that demonstrably predates administrator responses. Test omitted data-event coverage and a common-controller fabricated history. Maintain HOLD until qualified independent evidence is present.
