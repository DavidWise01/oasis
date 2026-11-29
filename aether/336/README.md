# AETHER-336-RS — CloudTrail Temporal-Evidence Gate

AETHER-336 adds an **offline, fail-closed** temporal-evidence comparison above frozen AETHER-335. The new module checks an exact three-event CloudTrail JSON archive against a pinned SHA-256 plan, supplied RSA qualification **claim**, separately supplied earlier high-water checkpoint, and a signed Ed25519 checkpoint. It rejects absent/duplicate events, wrong S3 PutObject resource identities, changed accounts, nonmonotone eventTime, delays exceeding the policy, prior-sequence rollback, compromised checkpoint signatures, challenge replay, swapped log bytes and source-capture substitution.

**Evidence boundary:** `rsa_proof` is a caller-supplied statement with `rsa_verified=true`, **not** cryptographic verification of an AWS CloudTrail digest within this phase. The frozen AETHER-312 signature/chain qualification and AETHER-335 complete source-capture verification must be independently rerun before any stronger ancestry claim. The Ed25519 checkpoint proves possession of the caller-supplied witness signing key, not independent administration. All CloudTrail eventTime and checkpoint time fields are saved records, not externally authenticated timestamps. This phase **does not** establish that issuance preceded the administrator responses, exclude coordinated post-hoc fabrication, or independently authenticate provider origin.

Unconditionally retained governance: `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `provider_event_origin_independently_authenticated=false`, `checkpoint_independently_custodied=false`, `true_challenge_before_response_verified=false`, `authenticated_elapsed_time_verified=false`.

## Offline tests

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/336 -p 'test_*.py' -v

17 tests cover challenge replay, archive tamper, duplicate/missing event selection, changed S3 bucket/account identity, reversed time, changed predecessor, rollback, fake witness signatures, source AETHER-335 capture rewriting, and the fixed HOLD policy. An initial local implementation passed 17/17. The committed source and test files are subject to the GitHub Actions execution gate; do not infer CI success until a run is observed.

## Offline verifier

    python3 aether/336/provider_chronology_gate.py --plan PRIVATE_PLAN336.json --plan-sha256 PLAN336_SHA256 --source335-plan PLAN335.json --capture335 CAPTURE335.json --archive OBSERVED_LOG336.json --rsa-proof SIGNED_RSA_CLAIM336.json --prior PRIOR336.json --checkpoint SIGNED_CHECKPOINT336.json

This command is observational only: no AWS API or filesystem mutation, and it returns a nonzero status intentionally to avoid signaling operational acceptance.

## Next natural bound — AETHER-337-RS

**RSA-proof material rather than Boolean assertions.** Require the full frozen AETHER-312 digest-chain bundle and verification result, replay exact signed CloudTrail gzip bytes from version-pinned AWS readback, and bind the AETHER-335 source's actual `verify` result. Reject coordinated tampering of the saved provenance claim itself. Independent AWS-origin authentication and custody remain separate required qualifications. HOLD.
