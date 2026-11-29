# AETHER-331-RS — Organizational Control Paths & Custodian Ancestry

AETHER-331 adds an **opt-in, read-only** AWS STS and Organizations evidence check for the two distinct owner accounts seen in the frozen AETHER-330 retained high-water capture. Its purpose is to reject superficial independence claims where two named profiles or two AWS member accounts resolve to the **same AWS Organization or management account**.

A strictly pinned plan binds the exact AETHER-330 plan/capture SHA-256, the complete set of its two bucket-owner accounts, an expected STS session ARN per account, distinct named profiles, two explicitly pinned AWS Organization IDs, two management-account IDs and the AETHER-330 receipt-capture high-water digest. The acquisition invokes `sts:GetCallerIdentity`, `organizations:DescribeOrganization` and `organizations:DescribeAccount` using two caller-configured AWS profiles. It rejects a changed session/account, changed organization/management account, inactive account, shared Organization, reused management account, duplicated profile, unsupported standalone accounts, and mismatched earlier high-water.

**Technical nuance:** AWS Organizations is a management topology, not a beneficial-ownership registry. Different Organizations with different management accounts can still be administered by one human or company, and saved API responses are not independently issued attestations. If a custodian cannot grant read-only Organizations permissions, capture fails closed; the verifier does not fall back to guessing. The `require_distinct_organizations` policy is a deliberately strict **qualification rule**, not a universal prerequisite for genuinely independent custody.

Saved evidence consists only of observed account/session ARN, Organization/management IDs, ACTIVE member status and request ID claims. Full `qualify` reruns the frozen AETHER-330 signed high-water, Object Lock readback, AETHER-329 signed receipt chain and underlying AETHER-328/327/326 evidence, then checks these organizational claims. Earlier freezes remain untouched.

## Governance

`operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `administrators_independently_verified=false`, `organizational_control_paths_independently_authenticated=false`, `beneficial_controller_independence_verified=false`, `retained_root_custody_independent=false`, `external_utc_time_authenticated=false`.

A pair of different Organization IDs and manager account IDs constitutes **nonoverlapping reported management topology**, not independent custodianship, independent clock evidence, or physical permission.

## Offline adversarial tests

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/331 -p 'test_*.py' -v

16 authored mocked-STS/Organizations cases cover shared management roots, duplicate organizations, reused profiles, wrong sessions/accounts, wrong provider management ID, inactive member account, tampered captured records, changed frozen receipts, and unchanged HOLD.

## Opt-in AWS read-only capture

    python3 aether/331/organizational_control_ancestry.py capture --plan PRIVATE_PLAN331.json --plan-sha256 PLAN331_SHA256 --source330-plan PLAN330.json --capture330 CAPTURE330.json --execute --out PRIVATE_ORGANIZATIONS331.json

No IAM write, AWS AssumeRole call, S3 write or Organizations modification is performed by this phase. Protect account topology and principal details in private evidence storage.

## Full ancestry qualification

    python3 aether/331/organizational_control_ancestry.py qualify --plan PRIVATE_PLAN331.json --plan-sha256 PLAN331_SHA256 --source330-plan PLAN330.json --capture330 CAPTURE330.json --record PRIVATE_ORGANIZATIONS331.json --source329-plan PLAN329.json --root328 ROOT328.json --prior PRIOR329.json --receipts RECEIPTS329.json --external-baseline-sha256 BASELINE_PIN --root328-sha256 ROOT328_PIN --plan327 PLAN327.json --plan325 PLAN325.json --plan326 PLAN326.json --bundles BUNDLES326.json --capture326 CAPTURE326.json --witness327 WITNESS327.json --pub327 PUB327.pem --statements328 STATEMENTS328.json --pubkeys328 PUBLIC_KEY_PATHS328.json

## Documentation

- https://docs.aws.amazon.com/organizations/latest/APIReference/API_DescribeOrganization.html
- https://docs.aws.amazon.com/organizations/latest/APIReference/API_DescribeAccount.html
- https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html

## Next natural bound — AETHER-332-RS

Prove each management-account controller's independent provenance through independently administered read-only challenge receipts, external custody high-water and an authenticated timeline. Test copied credentials and cross-Organization same-beneficial-controller arrangements. Do **not** promote physical authority or independent custody from topology labels alone.
