# AETHER-348-RS — Second-Epoch Retention & Signed Timestamp Claims

AETHER-348 extends frozen AETHER-347 with a **separately acquired second S3 Object Lock retention snapshot**, three exact signed CloudTrail `PutObjectRetention` transition-event claims, and an Ed25519-signed timestamp receipt. All new functionality is read-only and fail-closed. Earlier frozen phases remain untouched.

The AETHER-348 plan binds the canonical SHA-256 of the AETHER-347 source plan, its complete retention-history ledger, the signed high-water record, the frozen AETHER-346 retention snapshot, and a native AETHER-312 RSA bundle. It includes the expected AWS account, a read-only named profile, three unique transition request IDs, an exact witness public key, a declared witness controller, a prior timestamp hash, and bounded epoch-gap policy.

The capture interface accepts a live STS and S3 client, reads three specific Object Lock retention and legal-hold records with `Bucket`, `Key`, `VersionId` and `ExpectedBucketOwner`, and emits a **new** second-epoch record. The offline verifier compares every role/version against the original AETHER-346 snapshot and rejects lost COMPLIANCE mode, lost legal hold, missing request IDs, decreased retention, and any of the three expected retention extensions being absent.

The signed-CloudTrail transition gate invokes AETHER-312 `qualify` to verify native RSA signatures, chained digest links and the selected log content hash. It then matches three distinct `PutObjectRetention` events against pinned request IDs, account and exact bucket/key/version selectors. This event-shape policy is specific to this phase and must be tested against genuine AWS CloudTrail logs: recording/version details can vary by event or configuration. A caller-signed timestamp receipt binds the full second-epoch SHA-256 and transition event IDs, preserving sequence-relative time claims.

The `verify` function replays frozen AETHER-347 history and snapshot qualification, but **does not** re-run every older cloud-chain gate; any claim of full ancestral qualification needs a separate end-to-end execution. Synthetic unit tests mock the transition selector for the happy path; a separate test checks missing transitions against the real AETHER-312 fixture. No physical or independent provider qualification is claimed from those mocks.

## Trust boundary

Two saved retention snapshots and a signed receipt do not prove two historically independent acquisition epochs. A caller can regenerate the timestamp receipt and both snapshots; an attacker holding the same AWS or signing credentials can coordinate re-pinning. The prior timestamp hash is supplied by the caller. CloudTrail keys and log delivery are still not independently authenticated by the qualified material.

Always `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_timestamp_verified=false`, `independent_retention_history_verified=false`, `aws_key_origin_independently_verified=false`, `data_event_coverage_complete=false`, `separate_beneficial_custody_verified=false`, `physical_chronology_authenticated=false`.

## Offline tests

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/348 -p 'test_*.py' -v

17 authored adversarial cases include valid second-epoch extension claims, false-independence/HOLD, history mutation, tampered high-water, stale object versions, retention rollback, missing extension, legal-hold or compliance downgrade, forged timestamps, wrong prior pin, witness-key/controller reuse, backward epoch and missing CloudTrail transition. Test execution and live AWS evidence require separate qualification.

## API use

`capture(plan,pin,p347,c346,history,highwater,bundle,p343,sts,s3)` takes **explicitly constructed** read-only AWS clients; no credentials are stored in the repo. It returns a serializable snapshot that can be written to a private file by the caller. The offline qualification entry point accepts `--plan348`, `--plan347`, `--plan346`, `--plan345`, `--plan344`, `--readback344`, `--bundle312`, `--plan343`, `--capture346`, `--history347`, `--highwater347`, `--second348`, `--time348`, `--plan-sha256`, and `--external-prior-sha256`.

No AWS connection or external timestamp was executed or verified merely by committing this implementation.

## Next natural bound — AETHER-349-RS

**Independent retention-epoch witness delivery and real CloudTrail transition shape qualification.** Compare genuinely acquired AWS Object Lock snapshots, actual CloudTrail `PutObjectRetention` data-event fields, and off-operator timestamp checkpoint readback. Test whether one controller can regenerate every signed history and saved AWS response against a prior third-party immutable anchor. HOLD until separately authenticated custody and source evidence exist.
