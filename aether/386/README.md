# AETHER-386-RS — Public Record Reproducibility Without Self-Bootstrapped Trust

**Classification: HOLD.** External historical custody, independently authenticated operator keys, and trusted publication time remain unverified.

## Research and design selection

The public Sigstore Rekor documentation identifies a concrete external transparency-log protocol, including a public Rekor instance and signed checkpoints. Critically, the Rekor specification says its own `/api/v1/log/publicKey` endpoint is **informational, not a source for the trusted log key**. That means merely retrieving a key and a matching checkpoint from the same service is not independent authentication.

Protocol references:
- https://docs.sigstore.dev/logging/overview/
- https://github.com/sigstore/architecture-docs/blob/main/rekor-spec.md
- https://c2sp.org/static-ct-api%40v1.1.0

## Implementation

This phase implements a strictly **offline** exact-byte admission boundary for two captured public-record claims. It accepts bounded canonical base64 raw bytes, an independently supplied SHA-256 **value**, and a frozen plan commitment; then checks identical expected SHA-256 digests, distinct HTTPS source labels, receipt identifiers and calendar-valid claimed chronology.

The source URLs in the plan are metadata, **not retrieved** by this module. HTTPS source labels are not proof that two different controllers retained the record. The separately supplied expected hash is not proof it was historically held by an independent witness. The verifier deliberately sets `signature_verified=false` and `key_independently_trusted=false` even after every byte check passes.

Unlike the earlier synthetic signed-witness phases, AETHER-386 does not claim to authenticate a signature or public log checkpoint that was not actually acquired.

## Regression

```sh
python3 -m unittest discover -s aether/386 -p 'test_*.py' -v
```

**19/19 local tests passed** using the authored verifier and test suite before committing to GitHub. Tests cover fixed-plan changes, missing and duplicate captures, bad bytes/digests/pins, noncanonical encoding, unsafe source metadata, false transport labels, malformed receipt identity, invalid historical chronology, impossible calendar dates, boolean and size bounds, coordinated whole-package repinning, and quarantine.

Hosted CI must be checked independently; GitHub source readback is not a substitute for running Actions. The CI workflow is `.github/workflows/aether386-public-record.yml`.

## Hold boundary

No actual Rekor public checkpoint was acquired; no externally published key was verified; no RFC3161 token or independent timestamp was checked. Claims of public publication, administrative separation, and source provenance must remain unverified. Earlier AETHER-361–385 code is untouched.

Every result retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `external_root_authenticated=false`.

## AETHER-387-RS — Next natural bound

Acquire **actual** canonical public checkpoint bytes from a named transparency-log service, verify the signature against an independently distributed trust key instead of the service's own informational key endpoint, retain a reproducible response receipt, and compare against a preexisting externally timestamped anchor. Keep HOLD until historical timestamp and custody provenance are independently authenticated.
