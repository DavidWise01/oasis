# AETHER-337-RS — Native RSA Proof Material and Exact Signed CloudTrail Archive

AETHER-337 replaces the caller-authored `rsa_verified=true` assertion consumed by frozen AETHER-336 with evidence **reconstructed by the frozen AETHER-312 verifier**. The new phase imports earlier modules; it does not modify any AETHER-312, 335 or 336 freeze.

### Cryptographic boundary

The qualifying input includes an AETHER-312 bundle with `list_public_keys`, region, account, a chain of gzip-compressed signed CloudTrail digests, signed metadata signatures, a log plan, and the exact compressed log. `qualify312(bundle)` checks RSA PKCS#1 v1.5 SHA-256 signatures with supplied public keys, fingerprint/validity windows, adjacent digest hash/signature/path and increasing digest times, plus S3 GetObject request IDs and the digest's signed log SHA-256. It does **not** independently authenticate that `list_public_keys` came from AWS.

AETHER-337 decompresses the signed log and requires its **exact uncompressed bytes**, not merely parsed events, to equal the source AETHER-336 selected CloudTrail archive. It derives AETHER-336's five-field RSA claim deterministically: `archive_sha256`, `rsa_verified`, `digest_chain_head_sha256`, and `bundle_pin_sha256`, with the frozen schema. This derived record must match the frozen AETHER-336 plan's existing `rsa_proof_sha256`. It cannot be replaced with a Boolean user assertion unless the actual cryptographic source passes native verification.

The phase also runs AETHER-335 `verify` with the original 334/333/332 source and captured S3 version chronology, followed by AETHER-336 `verify` with the reconstructed RSA claim, prior checkpoint and witness signature. **This fully replays the specific frozen 335 and 336 checks**, not the entire ancestral 334-to-326 qualification graph.

### CloudTrail record inclusion nuance

The signed CloudTrail log used in integration tests contains five events: two `GetObject` data events required by frozen AETHER-312 and three `PutObject` events selected by AETHER-336. The AETHER-336 archive retains those exact five original log records but selects and checks three PutObject event IDs and their byte-identical record fields. A cryptographically signed log hash can cover both event categories. Selecting three entries is **not** proof that all expected events were delivered.

### Unchanged assurance HOLD

`operational_authority=HOLD`; `physical_act_allowed=false`; `physical_qualification_percent=0`; `rsa_signature_verified_against_supplied_key` is not AWS-origin authentication; `aws_public_key_origin_independently_verified=false`; `external_delivery_custody_verified=false`; `authenticated_provider_time_verified=false`; `posthoc_fabrication_excluded=false`.

A local adversary who substitutes both the RSA public key list and digest signatures can fabricate a self-consistent chain. This phase reduces an unjustified Boolean claim to reproducible cryptographic computation, **not** to independently witnessed real-world custody, chronology or complete AWS provenance.

### Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/337 -p 'test_*.py' -v

16 authored synthetic regression cases, including full native RSA qualification, exact gzip/log cross-binding, signature tamper, key substitution, log tamper, replaced RSA claim, prior checkpoint signature tamper, frozen 335 capture replay and incorrect AETHER-336 event selectors. This suite regenerates real RSA signatures in fixtures; no production private keys or AWS credentials are accessed. The number of passing tests must be established from actual execution, not inferred from source.

### Offline qualification

    python3 aether/337/native_rsa_material.py --plan337 PRIVATE_PLAN337.json --plan-sha256 PIN337 --source335-plan PLAN335.json --capture335 CAPTURE335.json --rsa-bundle312 BUNDLE312.json --archive336 ARCHIVE336.json --source336-plan PLAN336.json --prior336 PRIOR336.json --checkpoint336 CHECKPOINT336.json --source334-plan PLAN334.json --source333-plan PLAN333.json --issue333 ISSUE333.json --source332-plan PLAN332.json --responses332 RESPONSES332.json --capture330 CAPTURE330.json --prior333 PRIOR333.json --registration334 REG334.json --transport334 TRANSPORT334.json

All files remain private until reviewed for sensitive identity and credential contents.

### Next natural bound — AETHER-338-RS

**Independently authenticated AWS key source and S3 delivery evidence.** Acquire AWS ListPublicKeys from an authenticated region/account context, demand exact source response and versioned digest/log readback byte parity, detect pagination and key-rotation omissions, and check that the independent custodian's prior high-water pin was retained before the challenge. Distinct profiles or same-owner mirrors must not count as independent witnesses. Maintain HOLD.
