# AETHER-351-RS — Native Signed-Source Redaction Replay

AETHER-351 extends frozen AETHER-350 with a deterministic **remove-only** transformation audit from original CloudTrail log bytes to the three published retention-event fixture records. Earlier frozen files are unchanged. The local gate invokes frozen AETHER-312 native RSA digest/log qualification, then checks exact event IDs, source-event canonical SHA-256, permitted redactions, and output-event equality. AWS key origin, source delivery custody, independently retained history and actual trusted UTC remain unproven.

## Evidence contract

The pinned plan binds source AETHER-350 plan, fixture and witness, native AETHER-312 bundle, redaction manifest and an externally **supplied** exact bundle SHA-256. Every manifest record binds an expected event ID, source-event canonical SHA-256, redacted-event canonical SHA-256 and sorted, unique paths in a strictly limited remove-only allowlist. Current permissible removals are `sourceIPAddress`, `userAgent`, `userIdentity`, `requestParameters.x-amz-acl`, and `additionalEventData.callerIdentity`. No changed protected field, fabricated field or missing removal path is allowed.

To avoid a circular hash dependency, the manifest pins the source bundle, source log and source event IDs but **not the fixture hash**. The AETHER-350 fixture's `redaction_manifest_sha256` pins the entire immutable manifest, and its `source_digest_sha256` must equal the exact SHA-256 of decompressed original signed-log bytes. The AETHER-351 plan separately pins both the manifest and fixture. The same log bytes are supplied to AETHER-312's frozen RSA verification, which verifies caller-supplied digest signatures, prior links and selected referenced log hash.

The source log must contain each of the three expected event IDs exactly once. For each one, all declared private fields are removed from a deep copy and the resulting object must match the published fixture exactly, along with its SHA-256. Neither redaction nor witness signing may authorize a physical act.

## Important scope boundaries

- **Native RSA verification is integrated in the new implementation but not yet executed against real AWS input.** The unit tests mock the AETHER-312 qualification return for isolated redaction replay and explicitly test its negative gate; therefore passing unit tests alone would not prove native RSA interoperability.
- A signed digest checked against **caller-supplied public keys** is not independent AWS key-origin authentication.
- Three matching log events do not prove complete CloudTrail S3 data-event coverage, source delivery integrity, or independent beneficial ownership.
- The external bundle hash and prior witness hash are supplied by the same caller unless separately registered with an independently administered service.
- The prior AETHER-350 fixture may be synthetic, and this phase does not establish an AWS-originated or professionally audited redaction.

All output remains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `aws_key_origin_independently_authenticated=false`, `independent_redaction_audit_verified=false`, `third_party_historical_checkpoint_verified=false`, `source_log_delivery_independently_verified=false`, `complete_data_event_coverage_verified=false`.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/351 -p 'test_*.py' -v

16 authored cases cover exact deterministic replay, missing or duplicate signed-source events, forged transformations and hash commitments, forbidden and unsorted removal paths, signed-source mutation, fake native RSA acceptance, prior witness replacement and false external-independence promotion. The fixture is synthetic; test execution requires a separate confirmed run.

## CLI

    python3 aether/351/signed_redaction_proof.py --plan351 PLAN351.json --plan350 PLAN350.json --fixture350 FIXTURE350.json --prior349 PRIOR349.json --witness350 WITNESS350.json --bundle312 BUNDLE312.json --manifest351 MANIFEST351.json --plan-sha256 PIN351 --external-prior-sha256 PRIOR349_PIN --external-bundle-sha256 BUNDLE_PIN

This CLI is offline and read-only; it intentionally exits nonzero on HOLD. Keep private key material, AWS secrets, and sensitive raw source event files out of public GitHub.

## Next natural bound — AETHER-352-RS

**Authenticated key provenance, real AWS shape regression, and third-party custody receipt.** Add a reproducible end-to-end native RSA test fixture (without private production credentials), independently fetched CloudTrail public-key evidence, a formally enumerated redaction policy across genuine event samples, and an externally archived high-water reference whose independent custody can be verified. Test coherent post-hoc repinning of the bundle, fixture, manifest and witness. Maintain HOLD until those outside-source gates are genuinely proven.
