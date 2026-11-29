# AETHER-322-RS — IAM Trust Policy, Cross-Account Role Boundaries & Controller Independence

AETHER-322 adds explicit, opt-in, **read-only** `iam:GetRole` and `sts:GetCallerIdentity` acquisition for the two custodians in frozen AETHER-321. It requires separately configured AWS profiles, provider-returned IAM role ARN and unique immutable `RoleId` claims, bound STS assumed-role session account/ARN, and a narrowly allowlisted trust policy.

Trust-policy qualification is **intentionally stricter than AWS's full IAM policy language**. It accepts only one Allow statement, exactly `sts:AssumeRole`, a **single explicitly pinned role/user AWS principal ARN** from another account, and exactly `StringEquals: { "sts:ExternalId": "<pinned secret>" }`. Wildcard principals, account-root delegates, extra statements, unknown conditions/actions, shared role IDs, repeated trusted principals and repeated external IDs are rejected. A more complex, valid IAM trust policy is rejected as unsupported rather than accepted through an incomplete IAM policy interpreter. External IDs in plan and source are secrets in some deployments: **do not commit real external IDs or IAM session secrets to a public repository**. Use private offline evidence and scrub publishable artifacts.

The capture records only bounded noncredential metadata: the returned `RoleId`, role ARN, trust policy JSON and its canonical SHA-256, STS caller account/session ARN and UserId claim. It performs no AssumeRole, IAM modification or S3 write. AWS IAM GetRole returns the trust policy and RoleId, and STS GetCallerIdentity identifies the active session. Neither alone proves when, why, or by whom the role was assumed, nor that separate named AWS profiles are managed independently.

Offline qualification re-runs the entire frozen AETHER-321 -> AETHER-320 -> AETHER-319 -> AETHER-318 readback and signature chain before checking the two IAM policy records. All source and readback digests are pinned. Actual live execution, third-party principal ownership, IAM administrator control, CloudTrail origin, independent elapsed time, and historical selector coverage are **unverified** until separately observed.

## Invariants

`operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `independent_administration_verified=false`; `provider_issued_role_authorization_verified=false`; `historical_cloudtrail_coverage_verified=false`; `authenticated_elapsed_time_verified=false`. Distinct signing keys, AWS accounts, role IDs and policies are not by themselves three independent witnesses.

## Offline adversarial regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/322 -p 'test_*.py' -v

20 authored tests use synthetic IAM role descriptions and mocked STS sessions; no live AWS credentials are used by CI. They cover wildcard/root principal trust, missing/changed ExternalId, unsupported actions, additional statements, forged role IDs and ARNs, source-chain tampering, replayed records and the strict HOLD boundary.

## Explicit opt-in IAM/STS acquisition

    python3 aether/322/iam_role_trust_boundary.py capture --plan PRIVATE_PLAN322.json --plan-sha256 PIN322 --source321-plan PRIVATE_PLAN321.json --record321 PRIVATE_CAPTURE321.json --execute --out PRIVATE_IAM322.json

Store the captured trust-policy and external-ID-containing records securely; do not upload raw IAM policy data to public GitHub.

## Offline qualification

    python3 aether/322/iam_role_trust_boundary.py qualify --plan PRIVATE_PLAN322.json --plan-sha256 PIN322 --source321-plan PRIVATE_PLAN321.json --record321 PRIVATE_CAPTURE321.json --record PRIVATE_IAM322.json --source320-plan PLAN320.json --source319-plan PLAN319.json --source318-plan PLAN318.json --record318 RECORD318.json --authority319 AUTH319.json --anchor319 ANCHOR319.json --history319 HISTORY319.json --checks320 CHECKS320.json --history320 HISTORY320.json

## AWS documentation

- https://docs.aws.amazon.com/IAM/latest/APIReference/API_GetRole.html
- https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html
- https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html
- https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_elements_principal.html

## Next natural bound — AETHER-323-RS

Distinguish an actual third-party STS AssumeRole session and CloudTrail event lineage from merely compatible trust policies. Bind source-account permission, target role trust, observed STS session and provider-origin event bytes. Authenticate independently retained high-water records across two real custodians, with independent administrator provenance and clock boundaries. Maintain HOLD until those source-control facts are independently witnessed.
