# AETHER-329-RS — Retained Root High-Water & Coordinated Rollback Resistance

AETHER-329 extends AETHER-328's separately pinned original root with a **signed, append-only receipt chain**. Every retained receipt covers its exact sequence number, SHA-256 of its immediate predecessor, source AETHER-328 root hash, observed new high-water root claim, controller name, nonce and a claimed UTC timestamp. A caller-supplied pinned *earlier* receipt is checked before later receipts can advance. A missing receipt, sequence gap, replay, divergent predecessor, changed controller label, changed source root, altered signature, backward time claim or insufficient final high-water fails closed.

The plan itself is SHA-256 pinned and binds the frozen AETHER-328 root, baseline receipt hash, an Ed25519 public key and its SHA-256, a declared controller, minimum final sequence, and expected new high-water hash. The user MUST acquire the baseline receipt SHA-256 from outside the mutable files being inspected. If both the earlier receipt and its external reference can be rewritten, this protocol cannot detect their coordinated compromise. Likewise, a **signed timestamp is not authenticated time**.

AETHER-329 reruns the full AETHER-328 frozen root and both signed custodian claims before reporting qualification. That path also checks AETHER-327's RSA key-source witness and AETHER-326's saved CloudTrail digest-object readback. All previous phase files remain unchanged. This phase is offline-only and does not access or mutate AWS, GitHub Pages or other third-party custody providers.

## Always HOLD

- `operational_authority=HOLD`
- `physical_act_allowed=false`
- `physical_qualification_percent=0`
- `independent_root_custody_verified=false`
- `independent_administrator_verified=false`
- `externally_authenticated_time_verified=false`
- `provider_origin_verified=false`
- `historical_completeness_verified=false`

Distinct signatures, labels and an out-of-band pin are **not sufficient proof** that the custodian is independently administered. The `signed_receipt_chain_consistent` success field only establishes internal consistency with the supplied fixed baseline.

## Offline adversarial regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/329 -p 'test_*.py' -v

16 authored synthetic cases cover monotonically linked receipts, baseline and root rewriting, signer substitution, high-water gap/rollback, forks, nonces, backward clock claims, and the frozen AETHER-328 ancestry chain. The regression suite does not call AWS or an independent custodian.

## Offline qualification

    python3 aether/329/retained_root_highwater.py --plan plan329.json --plan-sha256 PLAN329_SHA256 --root328 root328.json --root328-sha256 ROOT328_SHA256 --prior prior-signed-receipt.json --receipts signed-receipts329.json --external-baseline-sha256 BASELINE_PIN --plan327 plan327.json --plan325 plan325.json --plan326 plan326.json --bundles bundles326.json --capture326 capture326.json --witness327 witness327.json --pub327 pub327.pem --statements328 signed-custodians328.json --pubkeys328 custodian-public-key-paths.json

The `pubkeys328` JSON file is a two-item list of local PEM paths. Original private keys and credential-bearing AWS records must not be committed to public GitHub. GitHub and 0root.ai are same-owner mirrors, not independently authenticated third-party evidence.

## Next natural bound — AETHER-330-RS

Add actual **provider-retained, version-pinned receipt retrieval**, verify Object Lock retention and access principals, and compare against independently retained prior high-water without silently treating duplicated accounts or shared credentials as external witnesses. Demand an authenticated source/control ledger before certifying independence, and retain HOLD until externally proven.
