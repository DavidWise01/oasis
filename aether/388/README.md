# AETHER-388-RS — Rekor Signed-Note Signature Qualification and TUF Target Pinning

**Disposition: HOLD.** This phase adds actual signature verification against a supplied pinned public key, but neither a complete Sigstore TUF trust-chain verifier nor an independently authenticated historical log checkpoint.

## Technical contract

The verifier imports the AETHER-387 strict Rekor v1 response parser and checks the embedded note's reported tree size, origin and SHA-256 root against the API fields. The new cryptographic step reconstructs the signed-note message and verifies the note's signature using a caller-pinned **ECDSA P-256/SHA-256** or **Ed25519** key. The note signature field contains a four-byte key hint followed by cryptographic signature bytes; the hint is **not** elevated into an independent identity. Nonmatching signatures fail closed.

A bounded, canonical base64 byte capture of a claimed Sigstore `trusted_root.json` TUF target is SHA-256 checked. **Critically, checking the target's digest is NOT TUF verification**. No TUF root bootstrap, timestamp/snapshot/targets threshold signature verification, rollback defense, expiration evaluation, or delegated-target verification is implemented here. The trusted key is still supplied by the caller, and its external custody is not established. `tuf_chain_verified=false` even for valid cryptographic signatures.

The trusted material should ultimately be obtained through an authenticated TUF client rooted in an independently obtained Sigstore root:
- [Sigstore root-signing](https://github.com/sigstore/root-signing)
- [Official TUF repository](https://tuf-repo-cdn.sigstore.dev/)
- [Rekor signed-checkpoint specification](https://github.com/sigstore/architecture-docs/blob/main/rekor-spec.md)

No actual TUF metadata chain or public Rekor checkpoint signature was authenticated in this phase; the fixtures are generated with synthetic local signing keys and tree roots.

## Tests and CI

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/388 -p 'test_*.py' -v
```

16 adversarial test methods are authored. They cover valid ECDSA and Ed25519 signed notes, signature alteration and wrong signing keys, mismatched algorithm, tree-root and size forks, changed key or TUF-target pins, substituted issuer labels, extra response fields, response hash changes, a complete self-repinning counterexample, missing signature, and quarantine.

Workflow: `.github/workflows/aether388-pinned-note.yml`. Do not claim local or hosted PASS without actual execution evidence.

## Immutable HOLD

All outcomes retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `independently_trusted_key_verified=false`, and `tuf_chain_verified=false`.

Earlier AETHER-361–387 are unchanged.

## AETHER-389-RS — Next natural bound

Implement or integrate a complete Sigstore TUF client backed by independently pinned bootstrap `root.json`; verify metadata thresholds, target hashes and freshness, then extract the Rekor log key and verify an exact captured public signed checkpoint. Distinguish successful TUF cryptography from independent historical root custody or RFC3161 time authority. Preserve HOLD until provenance is externally established.
