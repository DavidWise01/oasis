# AETHER-396-RS — Real Rekor Signature Against Published Sigstore Key

**Result: Real ECDSA P-256/SHA-256 signature mathematically verified against the published Sigstore Rekor v1 key. HOLD remains mandatory.**

## Real evidence, not synthetic signatures

This phase freezes two genuine externally sourced representations:

1. Sigstore's public `sigstore/root-signing/targets/trusted_root.json`, obtained via GitHub connector and copied to `aether/396/evidence/sigstore-trusted-root-observed.json`. The upstream Git object SHA-1 was `effb0a19e6a0b3f69b3f0a2c72b5c2a02a0ddeea`. This is **an observed published target**, not evidence of an authenticated TUF update.
2. AETHER-395's prior public-web-extracted Rekor v1 API response at `aether/395/evidence/rekor-v1-observed-20261130.json`, Git object SHA-1 `a536790f440c772442e40041e0df42be1577b8ab`. This is a parsed and reserialized web observation, **not a raw server HTTP response, historically timestamped witness, or fresh acquisition**.

The signed checkpoint's claimed tree ID `1193050959916656506`, size `4068928388`, and root `eeb486ea68ff0c74ee55cb0664ed7caef7c8dd6ba84472215369096a42c31967` agree with the Rekor API fields. Its ECDSA P-256/SHA-256 signature **was successfully verified in the local Python environment** using the real Rekor key from the published Sigstore target. That computation is a concrete cryptographic verification, not merely a format check.

The new `verify_real_rekor.py` refuses substitution of either frozen Git blob, extracts the unique `https://rekor.sigstore.dev` verification key from the trust target, checks `logId.keyId == SHA256(public SPKI DER)`, checks the first four signature bytes are the key hint, and verifies the note's exact canonical signed message. It also uses the frozen AETHER-387 structural checker to bind the note to all response fields.

No local source-hosting assertion, Git SHA-1, or matching target hash proves that the root-signing target bytes passed a complete TUF metadata chain. Nor does a signed tree head contain an independently authenticated historical publication timestamp. A valid log signature proves that the signed checkpoint bytes correspond to that key **conditional on its trusted identity**.

## Qualification

```sh
python3 -m pip install 'cryptography>=43,<47'
python3 aether/396/verify_real_rekor.py
python3 -m unittest discover -s aether/396 -p 'test_*.py' -v
```

16 committed regression cases cover actual signature validation, source Git-object equality, log ID/key binding, changed public target and checkpoint, altered signature bytes or signature hint, forged tree root, size, origin, log key substitution, missing/duplicate log keys, algorithm downgrade, repinning not granting provenance, and quarantine.

**Execution evidence:** A direct real-data signature verification passed locally using `cryptography`. The new full 16-case suite is authored but its execution is **unverified** pending a separate run. GitHub Actions workflow: `.github/workflows/aether396-real-rekor-signature.yml`; hosted PASS and deployment cannot be claimed solely from source readback.

## HOLD and next boundary

The frozen trust target was copied through GitHub, but its authentication through Sigstore's maintained TUF metadata chain was not executed. No independently held old root, externally witnessed historical checkpoint, or trusted publication time was proven. All outputs preserve `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `tuf_chain_verified=false`, and `independent_key_provenance_verified=false`.

### AETHER-397-RS — Next natural bound

Authenticate this exact published trust target through a real maintained TUF update bootstrapped from an independently retained root, then verify the same signed checkpoint. Separately obtain a historically published outside-held checkpoint and a trusted timestamp. Do not substitute current GitHub publication or successful cryptographic signature validation for those two properties.
