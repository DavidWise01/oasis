# AETHER-323-RS — STS AssumeRole Event Provenance & Session Correlation

AETHER-323 adds an **explicitly invoked, read-only** AWS STS `GetCallerIdentity` and CloudTrail `LookupEvents` acquisition path. It distinguishes a real, logged `sts:AssumeRole` event from AETHER-322's merely compatible IAM trust policy and current assumed-role session identity. It **does not invoke** `sts:AssumeRole`, mint fresh credentials, change IAM trust, modify S3, or authorize physical acts.

For each of the two AETHER-322 custodian roles, the pinned plan fixes an AWS named profile, Region, expected target account, exact IAM role ARN, exact STS session ARN, exact calling principal ARN, single CloudTrail event ID, and an explicit bounded UTC observation window. The capture uses the currently configured profile to call `GetCallerIdentity` and then searches recent CloudTrail Event history with `LookupEvents` and `EventName=AssumeRole`. It caps to ten pages, requires one and only one exact event match, and rejects repeated NextTokens. Event history must be inside AWS's documented recent 90-day period. It never assumes absent events are negative proof of role use.

The raw `CloudTrailEvent` JSON is preserved as text and SHA-256-digested. The verifier binds the event to `eventSource=sts.amazonaws.com`, `eventName=AssumeRole`, expected event ID and Region, in-window eventTime, `requestParameters.roleArn`, `roleSessionName`, `responseElements.assumedRoleUser.arn`, `userIdentity.arn`, and the wrapper event timestamp. Any errorCode or errorMessage prevents use as a successful assumption. Authentication credentials, temporary STS secrets and external IDs **must not be persisted in a public evidence artifact**. The caller identity is checked without storing credentials. The CloudTrail raw event may contain private organizational metadata, so redact and privately retain production captures rather than publishing them to the public repository.

A complete offline qualification re-runs frozen AETHER-322, AETHER-321, AETHER-320, AETHER-319 and AETHER-318 verification, then checks exact event equivalence and the SHA-256 of the two saved event bodies. This is a narrowly scoped evidence validator, not a general CloudTrail policy interpreter.

**Unproven:** A locally retained JSON response cannot independently authenticate AWS origin. A recorded AssumeRole event and distinct account labels do not establish independent administrators or external custody. CloudTrail LookupEvents is recent, regional management history, not proof of all prior administrative events or uninterrupted log delivery. A matching timestamp is not a separately authenticated elapsed-time witness. Provider provenance, controller independence and physical act authority stay HOLD.

## Locked invariants

- `operational_authority=HOLD`
- `physical_act_allowed=false`
- `physical_qualification_percent=0`
- `assumer_independence_verified=false`
- `provider_event_integrity_independently_verified=false`
- `historical_event_coverage_verified=false`
- `authenticated_elapsed_time_verified=false`

## Offline qualification tests

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/323 -p 'test_*.py' -v

20 authored adversarial tests use synthetic CloudTrail AssumeRole events, mocked STS sessions and AETHER-322 fixtures. They check session/role substitutions, wrong caller, failed role assumptions, event time and Region changes, missing or duplicate events, pagination cycles, saved evidence replacement, and frozen ancestry mutation. The offline workflow does not access AWS.

## Explicit read-only AWS capture

    python3 aether/323/sts_assume_role_event.py capture --plan PRIVATE_PLAN323.json --plan-sha256 SHA256_PLAN323 --source322-plan PRIVATE_PLAN322.json --record322 PRIVATE_IAM322.json --execute --out PRIVATE_CAPTURE323.json

Two configured named profiles are required. This mode never calls AssumeRole or writes AWS resources.

## Offline full-ancestry qualification

    python3 aether/323/sts_assume_role_event.py qualify --plan PRIVATE_PLAN323.json --plan-sha256 SHA256_PLAN323 --source322-plan PRIVATE_PLAN322.json --record322 PRIVATE_IAM322.json --record PRIVATE_CAPTURE323.json --source321-plan PRIVATE_PLAN321.json --record321 PRIVATE_CAPTURE321.json --source320-plan PLAN320.json --source319-plan PLAN319.json --source318-plan PLAN318.json --record318 RECORD318.json --authority319 AUTH319.json --anchor319 ANCHOR319.json --history319 HISTORY319.json --checks320 CHECKS320.json --history320 HISTORY320.json

## AWS references

- https://docs.aws.amazon.com/IAM/latest/UserGuide/cloudtrail-integration.html
- https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html
- https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html

## Next natural bound — AETHER-324-RS

Correlate an authenticated provider-origin AssumeRole event with the actual role session used in versioned S3 checkpoint operations; record both CloudTrail STS and S3 access event ancestry with independently pinned delivery information. Require third-party administrator provenance before claiming custodian independence. Keep immutable freezes and HOLD.
