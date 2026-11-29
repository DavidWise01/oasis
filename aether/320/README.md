# AETHER-320-RS — Two Custodian Checkpoints & Cross-Account Source Ancestry

AETHER-320 introduces an **offline, signature-first evidence gate** over frozen AETHER-319 and AETHER-318. The gate requires two separately signed external checkpoint statements tied to the exact same AETHER-317 high-water head, source AETHER-318 record, immutable plan digest and sequence number. It preserves earlier freezes unchanged. The gate does not perform any AWS calls, mutate a cloud account or grant physical authority.

The pinned plan declares an AWS provider account, two *different* custodian account numbers, two role/session principal ARN claims, three distinct Ed25519 signing keys (custodian A, custodian B, management-history attestor), and five distinct ancestry labels for operator/provider/custodians/clock. The verifier rejects account collisions, key reuse, mismatched key fingerprints, malformed principal-ARN account references and shared declared ancestry labels. These restrictions are **necessary but insufficient**: neither a differently formatted ARN nor a signature by a caller-supplied key independently authenticates the operator controlling that AWS account.

Each custodian statement must sign the same high-water SHA-256, source-record SHA-256, plan SHA-256 and ordered checkpoint sequence, and independently supplies its account/principal claim, retention mode/deadline, version claim and unique nonce. The verifier rejects forged signatures, rollback, wrong account, non-COMPLIANCE retention, insufficient retention deadline, replayed nonce and substituted source hash.

The historical-management statement binds exact event IDs, event names, SHA-256 digests and event times from the frozen AETHER-318 source. Unknown historical selector coverage stays **unknown**. The module first re-runs the full AETHER-319 signed custodian authorization, high-water and history qualifications, which themselves re-run the AETHER-318 native-retention checks, before considering the new checkpoints.

**Evidence boundary:** The signed checkpoint bodies and AWS role/principal ARNs are *claims*. They do not establish independent AWS-issued authorization, remote receipt retrieval, provider-enforced immutable custody, cross-account role assumption, CloudTrail-origin event provenance or externally certified time. The same source ancestry cannot count as multiple independent witnesses simply because it has different accounts/keys in a JSON fixture.

All output remains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custodian_authorization_verified=false`, `separate_controller_ownership_verified=false`, `provider_event_origin_verified=false`, `remote_checkpoint_immutability_verified=false` and `independent_elapsed_time_verified=false`.

## Regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/320 -p 'test_*.py' -v

20 authored offline adversarial tests use synthetic Ed25519 keys and frozen AETHER-319/318 mock fixtures. This suite is not an AWS-authenticated provider or independent-custodian test.

## Offline qualification

    python3 aether/320/two_custodian_authorization.py --plan plan320.json --plan-sha256 SHA256_PLAN320 --source319-plan plan319.json --source318-plan plan318.json --source318-record record318.json --authorization authority319.json --anchor anchor319.json --source-history history319.json --checkpoints checkpoints320.json --history management320.json

## Next natural bound — AETHER-321-RS

Obtain *actual* independently administered cross-account STS role assumption evidence, AWS Organizations/account-control provenance and two separately authenticated, version-pinned remote checkpoint readbacks. Compare provider-signed source event digests to the historical CloudTrail event bytes without inferring continuous configuration coverage. Retain HOLD until independently observed provider and custody authorization exists.
