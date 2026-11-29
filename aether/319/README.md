# AETHER-319-RS — Signed Custodian Authority, External High-Water & Historical CloudTrail Correlation

AETHER-319 introduces an offline **three-role authorization-boundary verifier** over frozen AETHER-318 retention and bounded CloudTrail management-event readback evidence. All prior phases remain untouched. This phase **does not** issue authority or perform AWS calls; it is deliberately observation-only and always HOLD.

The SHA-256-pinned AETHER-319 plan fixes the exact AETHER-318 plan and record, AETHER-317 high-water checkpoint, declared custodian AWS account, independently named operator/provider/custodian/anchor/history source roots, three distinct Ed25519 public-key PEMs and exact hashes of their bytes, expected external anchor sequence, anchor version and retention deadline. Role-key reuse and declared shared source roots are rejected, but distinct names are not accepted as proof that unrelated controllers actually hold the keys.

The **custodian-authorization** signature covers its account, controller claim, AETHER-317 head, AETHER-319 plan digest, owning-bucket account and ordered exact bucket/key/VersionId targets. The **remote anchor** signature covers its version, strictly pinned sequence, AETHER-317 high-water, exact AETHER-318 record digest, plan digest, claimed COMPLIANCE retention and retention deadline. The **history attestor** signature covers the exact recent management-event lookup records already retained by AETHER-318: ordered event IDs, event names, event timestamp claims and SHA-256 of raw CloudTrailEvent strings. Unknown selectors remain explicitly `unknown`, and neither absence of events nor a reported enabled state establishes historical continuity.

All signatures are verified as Ed25519 over canonical JSON excluding the `signature_b64` field. AETHER-318's native retention and account-claim checks run again before qualification. Any mismatch, recycled signing key, changed high-water head, substituted source, downgraded retention mode or altered event digest fails closed.

## Assurance boundaries

A signed claim establishes possession of its pinned signing key. It does **not** establish that the provider or a genuinely independent custodian authorized that key, that the remote archive enforces immutability, or that the locally provided historical CloudTrail evidence is complete. AWS STS calling account and separately labelled source roots remain ancestry claims until cross-account delegation and provider-issued authority are verified. The `LookupEvents` window is limited to recent history and is not proof of continuous historical selector coverage.

The output **always** contains:
- `operational_authority=HOLD`
- `physical_act_allowed=false`
- `physical_qualification_percent=0`
- `independent_custodian_authorization_verified=false`
- `external_highwater_independently_authenticated=false`
- `historical_cloudtrail_configuration_authenticated=false`
- `remote_immutability_verified=false`
- `authenticated_elapsed_time_verified=false`

## Regression suite

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/319 -p 'test_*.py' -v

19 authored offline adversarial cases test signature substitution, retained high-water rollback, anchor retention downgrade, stale or altered frozen AWS records, key pin substitution, key reuse, declared shared ancestry, mismatched event digests and missing historical evidence. The suite uses ephemeral Ed25519 test keys and mocked AETHER-318 AWS clients; no real AWS credentials or external custodian is accessed.

## Offline qualification

    python3 aether/319/custodian_authority_highwater.py --plan plan319.json --plan-sha256 PLAN_319_SHA256 --source-plan plan318.json --source-record record318.json --authorization signed-authorization319.json --anchor signed-anchor319.json --history signed-history319.json

The signed input structures are documented by the fields in the implementation and its fixtures. The public GitHub and 0root.ai mirrors are one owned source ancestry, not separate independent witnesses.

## Next natural bound — AETHER-320-RS

Capture authentic *cross-account authorization* and native AWS CloudTrail administrative events with externally pinned controller/key identity and provenance; preserve exact provider response bytes and evidence source ancestry, then compare two independently administered high-water checkpoints through read-only observations. An independently authorized account, third-party signing identity, and remote version/retention readback must be established rather than inferred. Maintain HOLD and the 0% physical gate until those facts are actually proved.
