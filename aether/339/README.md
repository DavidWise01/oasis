# AETHER-339-RS — Rotation-Window Continuity & Externally Supplied High-Water Pin

AETHER-339 extends AETHER-338 with an **offline, fail-closed** consistency gate over a bounded AWS CloudTrail public-key rotation manifest and an earlier caller-supplied high-water checkpoint.

The SHA-256-pinned plan binds the AETHER-338 source plan and captured AWS response, exact public-key rotation manifest, previous checkpoint, AWS account/region, pinned Ed25519 witness public key and controller label, and a minimum sequence number. The previous checkpoint hash is checked against a **separately provided external SHA-256 argument**; if that argument is also controlled by the attacker, it provides no independent rollback protection.

The rotation manifest requires between 2 and 32 public-key windows. Each one must match exactly one captured `ListPublicKeys` fingerprint, DER-byte SHA-256 and numeric validity bounds. This phase imposes an intentionally strict, phase-specific *gapless, nonoverlapping* key-rotation policy. A digest time must be covered by exactly one key window; a time lying exactly on the shared rotation boundary is treated as ambiguous and rejected. This policy is deliberately narrower than AWS's full possible key-rotation behavior; it must not be interpreted as a statement that AWS never has overlapping validity windows.

The Ed25519-signed high-water checkpoint binds the prior checkpoint hash, current rotation manifest, source AETHER-338 capture, account/region/controller claim, strictly consecutive sequence, nonce and a nondecreasing UTC **time claim**. A fully pinned prior and valid signature validate local evidence consistency, **not** proof of distinct account administration, an external authenticated clock, a genuine third-party copy, or independent AWS key origin.

## Requalifying the frozen source

The command invokes AETHER-338 `verify_saved` with an AETHER-312 bundle and AETHER-336 archive before evaluating the new rotation and high-water gate. AETHER-338 repeats native RSA material checks against its captured key list. It does not automatically rerun the entire earlier AETHER-337-to-326 qualification graph; this remains a separate required step.

## Governance

`operational_authority=HOLD`
`physical_act_allowed=false`
`physical_qualification_percent=0`
`independent_custody_verified=false`
`aws_key_origin_independently_authenticated=false`
`independent_administrator_verified=false`
`authenticated_elapsed_time_verified=false`

## Offline regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/339 -p 'test_*.py' -v

18 locally executed isolated unit tests passed on the development source. Tests cover bounded gap/overlap handling, ambiguous boundary time, omitted or duplicated keys, DER substitution, incomplete pagination, wrong STS account, changed frozen source, external prior pin replacement, signature alteration and high-water rollback. The complete AETHER-338 integration path has not yet been executed in these isolated tests; GitHub Actions must establish its own result.

## Offline AETHER-338 + AETHER-339 qualification

    python3 aether/339/rotated_key_custody.py --plan PLAN339.json --plan-sha256 PIN339 --source338-plan PLAN338.json --capture338 CAPTURE338.json --rotation-manifest ROTATION339.json --prior PRIOR339.json --checkpoint SIGNED339.json --external-prior-sha256 INDEPENDENTLY_HELD_PRIOR_SHA256 --bundle312 BUNDLE312.json --archive336 ARCHIVE336.json --source337-plan PLAN337.json

Never commit production keys, IAM credentials or private custodial metadata to public GitHub. The checkpoint signing key must be separately controlled and its actual custody demonstrated outside the local repository before asserting independence. GitHub and 0root.ai are same-owner mirrors, not independent witnesses.

## Next natural bound — AETHER-340-RS

Obtain **independently retained custody of the prior high-water pin and AWS key-response origin** with trusted observer signatures, authenticated source metadata and immutable version history. Test coordinated re-pinning, shared controller keys and historical rotation-window manipulation against an earlier trusted anchor. Remain HOLD until independently authenticated external records exist.
