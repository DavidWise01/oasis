# AETHER-372-RS — Trust-Root Provenance and Claimed Transport Attestation

**Classification: HOLD. No trusted historical root, independent transport attestation or independent custody proven.**

This phase validates a proposed log public key and a distinct provenance public key, each SHA-256 pinned to canonical caller-supplied inputs. The provenance key signs (a) an assertion binding log key and captured-content digest and (b) a transport claim binding source hostname, capture digest, and declared TLS validation state. The assertion is compared against an additional caller-supplied historical hash. Every record is checked using strict schema and Ed25519 signatures. Earlier AETHER-361–371 files are not modified.

## What this does and does not prove

An Ed25519 signature demonstrates possession of a corresponding private key for the given signed bytes, **not** independently authenticated service identity. The transport claim is a signed statement by that same locally declared provenance issuer; it is **not** a TLS handshake transcript, a browser/network attestation, a certificate-chain verification result, or independent corroboration. The field `SYSTEM_CA_VALIDATED` is a claim and has no privileged effect on historical authority.

The verifier requires two distinct public key bytes, but two keys do not establish distinct beneficial control. An attacker able to replace the caller-supplied plan, all keys, signed assertions, transport claim, and external anchor can generate another internally consistent package. The fully coordinated repin counterexample is included in the regression suite.

## Test and workflow

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/372 -p 'test_*.py' -v
```

21 authored test methods include valid synthetic HOLD, altered external anchor and plan pin, key substitution, duplicate keys, forged signatures, changed log/capture/host commitments, false transport status, claimed UTC format, malformed schema, missing fields, and full controller-repinning. GitHub Actions configuration: `.github/workflows/aether372-provenance.yml`. Source commit/readback is separate from confirmed test execution.

## Permanent authority state

`operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `independent_custody_verified=false`, `transport_attestation_authenticated=false`, `independent_key_provenance_authenticated=false`.

No live external retrieval, verified attestation service or independent timestamp has been established.

## AETHER-373-RS — Next natural bound

Actual external key-provenance evidence acquisition and reproducible historical pin comparison. Require independently authenticated root identity, verifiable publication timestamp and retrieval from a genuinely separate custodian before accepting outside custody. Retain HOLD even after cryptographic consistency until those independent gates are met.
