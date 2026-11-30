# AETHER-391-RS — TUF-Target Rekor Key Extraction and Signed Checkpoint Binding

**Status: HOLD.** Implements cryptographic Rekor checkpoint-signature verification using a key extracted from the bytes of a claimed TUF-verified Sigstore `trusted_root.json` target. No actual live TUF refresh, independent bootstrap root, timestamp authority, or historical custody has been established by this phase.

## Integration

The verification input is a full AETHER-390 acquisition result, raw `trusted_root.json` bytes, a full raw Rekor v1 API checkpoint response, and a claimed observation time. The result must have the exact AETHER-390 success schema and `classification=TUF_CLIENT_VERIFIED_HOLD`, `tuf_client_executed=true`, and the expected target name, SHA-256, and length. Injected/mock updater classifications are rejected. **The acquisition result is an ordinary caller-supplied JSON receipt, not cryptographically attested evidence that a TUF client actually ran.** Its authenticity must be established through a separate chain of custody.

The target parser selects an entry from `tlogs` whose `baseUrl` equals `https://rekor.sigstore.dev`, decodes its SPKI DER `publicKey.rawBytes`, checks its `logId.keyId` equals SHA-256 of those key bytes, enforces its declared key validity interval at a caller-claimed observation time, and accepts only a unique ECDSA P-256/SHA-256 or Ed25519 key.

The checkpoint parser reuses frozen AETHER-387 to bind the signed note's origin, tree ID, tree size, and root hash to the surrounding Rekor API response fields. The new signature verifier reconstructs the signed note's exact message bytes and verifies the note signature using the selected trust-bundle key. The four-byte signature key hint is never treated as its own trust root.

Successful key selection and cryptographic signature verification **do not establish that the trusted-root bytes were themselves independently authenticated** or prove historical publication time. No remote log or TUF repository is contacted by this module, and no live checkpoint signature has been verified by a real TUF chain in this phase.

## Tests

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/391 -p 'test_*.py' -v
```

18 authored adversarial methods test ECDSA and Ed25519 signature validity on synthetic Rekor responses, false TUF receipt classifications and execution flags, substituted target bytes/hash, corrupted Rekor key ID, missing and duplicate log entries, expired keys, changed signing keys and signature bytes, forged log origin, algorithm mismatch, invalid calendar dates, whole-controller key repinning and quarantine.

The tests are synthetic; no claim of local or hosted test success is made without observed execution. GitHub Actions workflow: `.github/workflows/aether391-tuf-rekor.yml`.

## Boundary and next phase

A forged `TUF_CLIENT_VERIFIED_HOLD` receipt can still be constructed by an attacker. Thus the result is `TUF_RECEIPT_BOUND_REKOR_SIGNATURE_HOLD`, not independent public-key custody or historical timestamp qualification. All results retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `historical_root_custody_verified=false`. AETHER-361–390 remain unchanged.

## AETHER-392-RS — Next natural bound

Persist verifiable evidence that a maintained TUF client authenticated an actual Sigstore target from an independently bootstrapped root, retain raw metadata/target/checkpoint bytes and provenance, and verify that the selected Rekor key's identity and signature match the real signed checkpoint. Do not elevate outside-custody or trusted-time claims without an independently retained historical root and authenticated timestamp.
