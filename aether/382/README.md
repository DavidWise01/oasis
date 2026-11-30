# AETHER-382-RS — Unified Signed Checkpoint Capture and Inclusion

**Classification: HOLD. No independent historical custody, externally authenticated signing key, or trusted publication time established.**

This phase composes the actual frozen AETHER-380 and AETHER-381 Python verifiers. The 381 verifier checks an opt-in captured checkpoint byte stream against a pinned acquisition plan and a supplied publication-claim hash. The 380 verifier validates an Ed25519-signed checkpoint and domain-separated Merkle inclusion proof against a supplied log-key trust plan.

**New cross-phase invariant:** the *exact* raw bytes retained by 381 must equal the canonical UTF-8 JSON encoding of the signed checkpoint object verified by 380. Object equality without identical byte serialization is insufficient. This rejects forged, extra-field, whitespace-rewritten or noncanonical captures even when the acquisition hash and publication pins are coherently rewritten.

## Test execution

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/382 -p 'test_*.py' -v
```

20 authored integration regression methods cover valid synthetic one-leaf inclusion, malformed bundle, forged signing key and signature, wrong inclusion leaf or index, changed capture bytes, digest or authority flags, altered claimed publication hash, missing capture, direct checkpoint JSON disagreement, noncanonical byte rewriting, frozen trust commitment replacement, full replacement of all caller-controlled pins and signing key, invalid publication chronology, and quarantine HOLD.

**Execution status:** GitHub source commits and readback do not imply these tests were run. Confirm a GitHub Actions job and test log before declaring PASS. CI: `.github/workflows/aether382-unified-evidence.yml`.

## Limits

A valid byte binding and signature proves only internal consistency against caller-supplied key and hash commitments. The publication claim's URL, record ID, custodian name and time are not authenticated public archival evidence. No actual third-party historical checkpoint, signed publication timestamp or externally pinned root was acquired in this phase. The capture transport label can be supplied in a record and is not a TLS attestation.

Earlier AETHER-361–381 phases are unchanged. Every result retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, and `external_root_authenticated=false`.

## AETHER-383-RS — Next natural bound

Authenticate public checkpoint provenance through a genuine independently administered transparency service, with provider public-key provenance checked against published materials, reproducible captured bytes, and verifiable historical time. Keep transport, signature, log inclusion, consistency, timestamp and beneficial control as separate gates. Do not elevate HOLD from local consistency alone.
