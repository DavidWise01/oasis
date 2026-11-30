# AETHER-373-RS — Separately Pinned Trust Anchor and Two Signed Mirror Claims

**Disposition: HOLD. Independent historical custody, external timestamps and beneficial-control separation have not been verified.**

This offline read-only phase introduces a separately supplied trust-root hash distinct from a historical receipt and two mirror observation packages. Three Ed25519 public keys (anchor and two mirrors) must be distinct and individually SHA-256 pinned in a trust plan. A signed historical receipt binds a checkpoint SHA-256, log public-key SHA-256, monotonic sequence floor, claimed UTC publication time and nonce. Two distinct, signed mirror statements must bind the *same* receipt digest and checkpoint.

## Fixed-pin adversary model

The caller supplies the trust plan and the expected SHA-256 of that plan as separate arguments. If the hash is truly retained outside the adversary's control, coordinated rewriting of a receipt, plan and mirror statements cannot match that frozen hash. If the adversary can also replace the supplied trust-root hash, an entirely replacement-signed package passes. Both cases are explicitly tested.

A cryptographically valid witness signature proves control over a signing key, not independence, provenance, custody or time. Distinct PEM keys and witness names do **not** establish separate beneficial control. The claimed publication and observation UTC fields are only format-checked; they are not trusted timestamps. No network retrieval, log inclusion, or externally fixed historical key was performed here.

## Test execution

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/373 -p 'test_*.py' -v
```

21 local adversarial cases passed before GitHub publication: good synthetic chain, altered trust pin, substituted key, key reuse, repeated mirror labels, wrong checkpoint, signed receipt/mirror tampering, missing/duplicate mirrors, changed receipt linkage, bad nonce/time, boolean/rollback sequence, forged mirror signature, extra field, immutable external pin versus coordinated local repin, *controlled* external pin counterexample, and quarantine HOLD. The committed test suite was copied from that version; hosted CI execution still requires independent confirmation.

GitHub Actions: `.github/workflows/aether373-historical-anchor.yml`. Frozen AETHER-361–372 source files remain unchanged.

## Non-negotiable outcome

The verifier always returns `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `outside_anchor_provenance_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

Success means *the supplied signatures and hash commitments are internally consistent against the supplied fixed pin*, **not** that the pin was historically published or independently held.

## Next natural bound — AETHER-374-RS

Actual independent root-custody qualification: collect a historically published checkpoint and issuer public key from a genuinely external administrator; retain raw response bytes and verifiable publication timestamp, compare cross-channel acquisition, and prove the root was fixed before any disputed event. Maintain HOLD until independently reproducible.
