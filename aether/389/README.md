# AETHER-389-RS — Bounded Offline TUF Top-Level Metadata Qualification

**Disposition: HOLD.** No independently authenticated Sigstore bootstrap root, live Sigstore TUF chain, Rekor key provenance, or trusted historical timestamp has been established.

## Scope

AETHER-389 introduces a **bounded offline TUF-like top-level verification prototype** using Ed25519 signature verification available in Python's `cryptography` library. It consumes caller-supplied canonical metadata evidence for `root`, `timestamp`, `snapshot`, `targets` and the exact bytes of `trusted_root.json`.

It checks a separately supplied SHA-256 of bootstrap `root` metadata, role signature thresholds, expiry at a supplied time, supplied minimum role versions, the snapshot digest/length and version in `timestamp`, the targets digest/length and version in `snapshot`, and the target digest/length in `targets`.

**This is not a full TUF client.** In particular: no root rotations or root-version chain, no delegation traversal, no consistent-snapshot URL resolution, no secure metadata downloading or cache persistence, no key rotation or cross-version freeze detection beyond supplied version floors, no canonicalization interoperability test against the real Sigstore metadata schema, and no live independent bootstrap-root acquisition. Do not use this standalone verifier as a production TUF client. For real Sigstore root acquisition prefer a maintained TUF client with a verified bootstrap root.

## Qualification

```bash
python3 -m unittest discover -s aether/389 -p 'test_*.py' -v
```

**16/16 local regression tests PASS** against the implementation published in this phase. They cover nominal offline synthetic metadata, fixed-bootstrap pin mutation, target substitution, malformed metadata, expiration, rollback floors, altered snapshot hashes and lengths, threshold mismatch, wrong role signing key, impossible date, boolean version, missing target, an all-input controller repinning counterexample, and quarantine. Two test fixture mistakes were repaired before the successful local run.

The workflow is `.github/workflows/aether389-tuf-chain.yml`; hosted GitHub Actions execution and status must be verified independently.

## Provenance and governance boundary

The initial root hash is a *supplied* pinned value. If that value has not been distributed or retained independently of the controller, the controller can replace all four signing roles and all associated metadata while maintaining a mathematically consistent TUF package. The test suite demonstrates this attack. Even successful local signatures cannot establish historical publication time or actual outside custody.

All outcomes retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `independently_trusted_key_verified=false`.

Frozen AETHER-361–388 phases remain unchanged.

## References

- [Sigstore root-signing repository](https://github.com/sigstore/root-signing)
- [Official Sigstore TUF repository](https://tuf-repo-cdn.sigstore.dev/)
- [python-tuf metadata API](https://theupdateframework.readthedocs.io/en/latest/api/tuf.api.metadata.metadata.html)

## AETHER-390-RS — Next natural bound

Use a maintained TUF client with an independently obtained, explicitly pinned Sigstore bootstrap root. Fetch real root metadata with rotation, timestamp, snapshot, and targets; authenticate exact `trusted_root.json` bytes and extract the appropriate Rekor public key. Then re-run AETHER-388 signed-note verification on independently captured Rekor bytes. Retain HOLD until timestamp authority and historic root custody are independently established.
