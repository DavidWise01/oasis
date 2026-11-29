# AETHER-328-RS — Coordinated Witness Compromise vs Out-of-Band Root

AETHER-328 adds a forward-only, offline **precommitted root** boundary above frozen AETHER-327 and AETHER-326. It tests the stronger threat where an attacker can simultaneously replace the original CloudTrail RSA keys, digest/log chain, original Ed25519 witness and locally repinned plans. The verifier will not accept a replacement that conflicts with a separately supplied **preexisting SHA-256 of the root record**.

The root record fixes the AETHER-327 plan SHA-256, original witness public-key PEM SHA-256, full two-bundle public-key root manifest SHA-256, sequence and high-water head, plus two *different* custodian witness public-key fingerprints and controller labels. The caller MUST supply the root's SHA-256 from outside the mutable artifact being inspected. Both witness statements must have valid Ed25519 signatures from these pinned keys, exact root/plan/key-root/hash/sequence/head/controller references and distinct nonces. All three public-key roles are distinct by precommitted hashes only; this still **does not prove separate administrative control**.

After the root and both signatures pass, AETHER-328 re-runs AETHER-327 `verify`: it checks the original key-source witness signature, the saved AETHER-326 versioned digest/public key evidence against the frozen AETHER-325 source, and the native AETHER-312 RSA digest chains. A signature match over attacker-controlled artifacts is not independent evidence of custody. A precommitted root hash may itself have been planted by the attacker or replaced along with local history.

The new adversarial suite includes simultaneous key/witness replacement, source plan rewriting, high-water rollback, duplicate administrator labels, reused custodian keys, substituted witness public keys, forged signatures, replayed nonces, modified frozen digest captures, and assurance HOLD. This phase is **offline only**, never calls AWS and never mutates remote storage.

## Frozen assurance boundary

- `operational_authority=HOLD`
- `physical_act_allowed=false`
- `physical_qualification_percent=0`
- `root_independently_custodied=false`
- `custodians_independently_administered=false`
- `aws_key_origin_independently_authenticated=false`
- `authenticated_elapsed_time_verified=false`

The values `two_signatures_match_precommitted_root=true` and `root_consistent_with_327=true` mean **consistency with the supplied root**, not independent control. GitHub and 0root.ai are same-owner mirrors.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/328 -p 'test_*.py' -v

15 authored tests use synthetic Ed25519 custodians and prior synthetic RSA fixtures; no real cloud credentials or independently administered keys are required.

## Offline qualification

    python3 aether/328/out_of_band_root.py --root PRECOMMITTED_ROOT328.json --root-sha256 OUT_OF_BAND_PIN --plan327 PLAN327.json --plan325 PLAN325.json --plan326 PLAN326.json --bundles BUNDLES326.json --capture326 CAPTURE326.json --witness327 SIGNED327.json --public327 PUB327.pem --statements SIGNED_CUSTODIANS328.json --custodian-keys PUBLIC_KEY_PATHS328.json

The `custodian-keys` input is a JSON array of two local public-key PEM *file paths*; it is never used to sign evidence.

## Next natural bound — AETHER-329-RS

Prove an external root was independently administered **before** the local history under audit existed. Demand external append-only custody and externally held time/high-water evidence with a separately authenticated key-control transcript, and reject rollback of both root and local history when a supposedly independent witness repeats operator-supplied data. Never claim independence without externally obtained facts. Remain HOLD.
