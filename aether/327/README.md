# AETHER-327-RS — Coordinated RSA Forgery Rejection Against a Pinned Key-Source Witness

AETHER-327 adds a forward-only, **offline** cryptographic key-ancestry boundary above frozen AETHER-326 and AETHER-325. It does not modify earlier phases or call AWS.

## Threat model

An attacker who controls both a CloudTrail digest bundle and the corresponding RSA signing key can produce an internally consistent *fake digest, fake chain, fake log and matching public key*. RSA validation against that supplied key may pass. AETHER-327 compares each public key's DER SHA-256, fingerprint, validity window, account, region and complete key-list SHA-256 against a separately pinned Ed25519-signed key-source witness. A coordinated substitution is rejected unless the attacker can also change that external witness and its out-of-band public-key pin.

The verifier requires an exact SHA-256 plan pin, source AETHER-326 plan and AETHER-312 bundle digests, two deterministic key-root manifests, a pinned Ed25519 public witness-key hash, a monotonically declared high-water sequence and an exact high-water head. It verifies the witness signature over canonical JSON, excluding the signature field. Signature match and key-root agreement are **not** external source independence: the witness key, plan, GitHub and 0root.ai may be controlled by one operator.

AETHER-327 additionally re-runs actual frozen AETHER-326 `verify_saved` against the given AETHER-325 source plan, both native AETHER-312 bundles and the saved digest readback, then runs frozen AETHER-312 RSA digest-chain verification. The forward-only `forgery_probe` intentionally feeds a newly generated, internally valid replacement RSA chain and demonstrates that the pinned original key roots reject it. No forged AWS-origin authenticity is claimed.

## Locked qualifications

`operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `aws_key_origin_independently_authenticated=false`; `independent_custody_verified=false`; `external_highwater_verified=false`; `historical_selector_coverage_verified=false`; `authenticated_elapsed_time_verified=false`.

An externally administered and authenticated key-source pin and independent custody must be separately witnessed before those fields can be considered for promotion. These offline tests do not prove AWS identity, signed digest delivery, independent elapsed time or continuous historical selector coverage.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/327 -p 'test_*.py' -v

14 authored adversarial cases cover a coordinated *new private key + newly signed digest* that remains locally RSA-valid, an original external key-root pin rejecting the replacement, changed witness keys, substituted key windows, high-water rollback, swapped public-key bundle, and altered frozen AETHER-326 digest-object version/readback.

## Complete saved-source qualification

    python3 aether/327/independent_key_anchor.py verify --plan plan327.json --plan-sha256 PIN327 --source325-plan plan325.json --source326-plan plan326.json --bundles bundles326.json --capture326 capture326.json --witness signed-witness327.json --witness-key pinned-public327.pem

## Coordinated forgery probe

    python3 aether/327/independent_key_anchor.py probe --original original-bundles.json --substituted signed-replacements.json --anchor original-pinned-key-roots.json

The probe's `independent_pin_rejects_coordinated_key_substitution` result means *rejection against a separately supplied fixed pin*. It does not mean that the pin was independently sourced from AWS.

## Next natural bound — AETHER-328-RS

Authenticate key-source and witness provenance through two separately administered provider contexts, retain exact AWS API response hashes out-of-band and test correlated operator compromise of the anchor itself. Do not count same-owner mirrors, reused credentials or replicated signed attestations as independent witnesses. Preserve immutable freezes and HOLD.
