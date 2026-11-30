# AETHER-371-RS — Signed Capture Binding and Trust-Root Separation

**Disposition: HOLD.** This phase combines AETHER-370's exact response-byte validation with an Ed25519-signed JSON checkpoint. Frozen phases 361–370 remain untouched.

## Contract

A SHA-256-pinned acquisition plan specifies HTTPS destination and expected response-body bytes. A captured response must be present and have internally consistent exact bytes. The supplied capture's `transport_tls_policy` must be `SYSTEM_CA_HTTPS`, but that field is **self-reported**, not a verifiable TLS transcript or authenticated transport attestation; the verifier never infers remote source identity from it.

The checkpoint must be canonical UTF-8 JSON, with an exact schema, pinned log ID and public key, signed history digest, non-boolean integer sequence floor, and strictly formatted claimed issuance UTC. The SHA-256 of the complete canonical signed checkpoint is checked against the caller-supplied frozen trust plan. The Ed25519 signature is verified over the canonical unsigned checkpoint fields. The acquisition plan's source key commitment is merely carried metadata, not linked to the signature key unless the caller independently arranges and verifies such binding.

**Critical counterexample:** An attacker controlling both plans, public key, signature, expected captured bytes and all supplied pins can replace the record and produce a coherent new history. A valid signature and byte hash against caller-controlled pins do **not** authenticate historical publication, beneficial control or trusted time.

## Regression suite

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/371 -p 'test_*.py' -v
```

20 authored tests include valid synthetic binding, changed capture bytes, unauthenticated transport metadata, missing captures, plan and key-pin substitution, forged signatures, log-ID mismatch, history rewrite, sequence rollback/boolean coercion, claimed time-format tampering, noncanonical JSON, injected fields, coordinated all-input repinning, and persistent HOLD.

**Execution boundary:** The exact committed integration suite has not yet been confirmed as passed locally or by GitHub Actions. The workflow is configured in `.github/workflows/aether371-signed-capture.yml`; verify its logs before qualifying a pass.

## Immutable safety boundary

No live historical receipt acquisition has been carried out in this phase. Outputs retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `remote_source_identity_authenticated=false`.

## AETHER-372-RS — Next natural bound

Implement an authenticated transport-attestation boundary and a locally verifiable, independently fixed log-key provenance record. Bind the acquisition channel to independently verifiable publication identities, and keep external historical timestamp and beneficial-control proofs as separate, fail-closed gates.
