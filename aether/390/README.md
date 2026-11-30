# AETHER-390-RS — Maintained TUF Updater and Explicit Bootstrap Admission

**Disposition: HOLD.** The code now delegates actual TUF metadata authentication, rollback/expiry checks, root rotation and target download to the maintained `tuf.ngclient.Updater` rather than relying on the limited AETHER-389 verification prototype. **No real Sigstore TUF refresh has been executed or authenticated during this phase.**

## Official client workflow

The current python-tuf API supports an initial trusted `root.json` supplied as explicit `bootstrap` bytes, separate from the mutable metadata cache. This phase enforces a caller-supplied exact SHA-256 pin for those bytes and refuses to acquire the target when the supplied pin differs. The configured repository is fixed to `https://tuf-repo-cdn.sigstore.dev/` and the only target is `trusted_root.json`.

The operator must independently provision and authenticate the bootstrap root. **Downloading `root.json` and its claimed hash from the same mutable endpoint at runtime does not qualify as independent trust.**

CLI example (only after obtaining an authenticated root and its historical pin by an independent route):

```bash
python3 -m pip install 'tuf>=5,<7'
python3 aether/390/tuf_acquisition.py \
  --bootstrap-root /read-only/trust/sigstore-root.json \
  --root-sha256 <independently-recorded-64-hex-sha256> \
  --work-dir ./local-tuf-work \
  --online
```

Without `--online`, the CLI returns `NOT_ATTEMPTED_HOLD` without opening the root path or accessing the network. With opt-in, `Updater.refresh()` verifies the metadata chain; `get_targetinfo()` locates the target and `download_target()` validates the downloaded target. The wrapper rechecks exact SHA-256 and length, limits target size to 131,072 bytes, parses JSON and emits only hashes and outcome metadata (not private key material).

The bootstrap pin's independent custody is **not** established by local cryptographic checks. In an injected/mock updater path, the result is always `INJECTED_TUF_CLIENT_HOLD` with `tuf_client_executed=false`. A real client outcome may report `TUF_CLIENT_VERIFIED_HOLD`, not authenticated history.

## Qualification

```bash
python3 -m unittest discover -s aether/390 -p 'test_*.py' -v
```

15 authored offline tests cover bootstrap pin mutation, malformed root, missing target, substituted digest, wrong length, target path escape, invalid target JSON, fixed repository endpoint, all-input repinning and fail-closed quarantine. These regression cases use a deterministic injected updater; they cannot attest the maintained client's live cryptographic behavior.

**Execution:** A local direct read of the committed GitHub source was blocked by DNS resolution failure. No local PASS or hosted Actions outcome is asserted. CI is configured at `.github/workflows/aether390-tuf-acquisition.yml`.

## Explicit limitations

This phase does not extract a Rekor signing key from `trusted_root.json`, verify a public Rekor checkpoint against that key, acquire a TUF bootstrap independently, establish timestamp authority or prove external root custody. TUF verification depends on the real maintained updater being invoked and its root bootstrap genuinely trusted. Earlier AETHER-361–389 remain untouched.

All results retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## AETHER-391-RS — Next natural bound

Extract Rekor verification keys from a real, TUF-verified `trusted_root.json`; bind each log ID and key to the acquired target, then verify actual saved signed-checkpoint bytes with the appropriate algorithm. Keep a separate historical publication and custody gate, since present-day TUF authentication alone does not timestamp a past checkpoint.

References: https://theupdateframework.readthedocs.io/en/stable/INSTALLATION.html · https://theupdateframework.readthedocs.io/en/stable/api/tuf.ngclient.updater.html · https://github.com/sigstore/root-signing
