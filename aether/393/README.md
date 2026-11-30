# AETHER-393-RS — Real Sigstore Root-History Acquisition, Byte Identity and Bootstrap Preflight

**Disposition: HOLD.** A genuine publicly hosted Sigstore root metadata artifact was retrieved by connected GitHub source read and committed without modification as a candidate trust root. This is the first phase to freeze *actual provider TUF root metadata bytes* in this phase series. It is not independent proof of the provider's historical key custody or an authenticated root-signing ceremony.

## Observed source record

- Repository: `sigstore/root-signing`
- Source path: `metadata/root_history/10.root.json`
- Source Git blob SHA-1: `3f18ee74ca6415a3a8dbdc30be69fc1b1703c02f`
- Bytes returned through GitHub contents API: 6,911 UTF-8 characters
- Local frozen candidate path: `aether/393/evidence/sigstore-root-history-10.json`
- Public documentation independently names this file as a valid *bootstrap candidate*: https://docs.sigstore.dev/cosign/system_config/installation/
- Observed upstream: https://github.com/sigstore/root-signing/blob/main/metadata/root_history/10.root.json

The `bootstrap_preflight.py` verifier computes the Git object SHA-1 as `SHA1("blob "+decimal_length+"\\0"+raw_bytes)`, checks a source object ID fixed in code, validates the metadata envelope and declared root role, version 10, root key roster and declared threshold, then emits a SHA-256 of the exact candidate bytes. The source object ID's declared provenance is an observation through GitHub, **not an independently authenticated historic SHA-256 pin**. It is also not a replacement for a Sigstore root-threshold signature verification.

The preflight does **not** check any cryptographic signature on the root metadata and cannot establish that the root's signing-key holders were independent. This file must not be substituted into the AETHER-390 TUF updater as an independently trusted bootstrap without additional verification of its out-of-band provenance. Its fixed byte identity is reproducible, not historically final.

## Qualification

```sh
python3 -m unittest discover -s aether/393 -p 'test_*.py' -v
python3 aether/393/bootstrap_preflight.py
```

16 authored adversarial tests check deterministic Git blob identity and SHA-256 reporting, root version, changed byte rejection, malformed identifier, missing signature array, root-role mismatch, invalid threshold, unknown key, boolean version, source substitution, false capture mode, blob repinning, oversized root, invalid JSON, unknown envelope field, and fail-closed HOLD. Test results are **not asserted as PASS without execution logs**.

The hosted workflow is `.github/workflows/aether393-bootstrap-preflight.yml`; the suite runs entirely offline with no dependency installation.

## Trust boundary

- Exact real source candidate: **acquired** through GitHub connector and frozen in this repository
- Candidate SHA-1 Git object identity: **checked in code by the preflight**
- Full TUF signing / rotation validation: **not executed**
- Live Sigstore TUF update and Rekor checkpoint signature: **not executed**
- Outside historic custody and trusted time: **not verified**
- Authoritative outcome: **HOLD**

AETHER-361–392 remain unchanged. Every result preserves `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## AETHER-394-RS — Next natural bound

Use the exact observed root bytes to run real maintained `tuf.ngclient.Updater` verification with a reproducible acquisition transcript, capturing actual metadata, target, Rekor checkpoint, and signature validation results. Verify root rotation and metadata freshness; do not claim the initial root was independently trusted solely because GitHub hosted a matching file. Preserve HOLD until externally verifiable historic root custody and authenticated timestamp evidence exist.
