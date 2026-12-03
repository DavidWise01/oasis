# AETHER-492 — Exact Original ZIP Readback, Signed Receipt Parity & Cross-Session Challenge

## Verified predecessor

AETHER-491 [hosted qualification 47032471299](https://github.com/DavidWise01/oasis/actions/runs/47032471299) concluded SUCCESS against `c339f6ffda28dd1563631b66dad0135bb8329cbe`. Its [Pages workflow 47032471237](https://github.com/DavidWise01/oasis/actions/runs/47032471237) also passed. The unrelated AETHER-332 administrator-challenge workflow failed.

## New bounded verifier

`acquire.py` defines an **injected ZIP acquisition callback** for three claimed, separately pinned keepers and two fresh challenged sessions per keeper. Each response must supply actual `bytes` containing a structurally valid ZIP archive of at most 2 MiB, plus a canonical Ed25519-signed acquisition receipt. Archive bytes are compared using SHA-256 against the provided original ZIP fingerprint before signed metadata is trusted. The ZIP is not extracted or executed.

Every signed receipt must bind original artifact ID, original ZIP SHA-256 and byte length, frozen prefix SHA-256, revocation SHA-256, ballot SHA-256, keeper identity and key ID, and exact challenged session and nonce. The verifier rejects a replaced archive even if its signed metadata would otherwise be correct, malformed/truncated or oversized ZIP bytes, stale challenges, absent or forged signatures, changed original archive commitments, and conflicting historical anchors. Nonmatching frozen-ancestry signatures are retained as explicit `FROZEN_ANCESTRY_FORK` conflicts.

Distinct nominal keeper keys and domains are enforced, but **distinct public keys are not proof of independent physical or administrative custody**. The acquisition callback is provided by the test runner and is not connected to any real remote custodian. A passing callback response proves the tested byte comparisons and signatures only. Actual external acquisition, independently held original ZIP custody and recovery authorization remain unverified.

## Adversarial qualification

24 authored unit tests cover six matching ZIP/readback fixtures, custody HOLD, missing or cloned keepers, duplicate domains, invalid enrollment, absent sessions or reused nonce, missing/failing transport, substituted/truncated/oversized ZIP, invalid response, forged signature, stale nonce, altered ZIP commitment/byte length/artifact ID, competing signed frozen revocation/ballot/prefix commitments, invalid original challenge and deterministic output.

The GitHub Actions workflow `.github/workflows/aether492-zip-readback.yml` runs the synthetic Ed25519 suite on the committed files. Hosted execution must be checked against the final commit before claiming PASS. ZIP test bytes are freshly constructed within the fixture and are **not** the historical AETHER-444 original archive.

## Evidence and authority

```yaml
AETHER_491_HOSTED: PASS
AETHER_492_SOURCE: COMMITTED
AETHER_492_TEST_CASES: AUTHORED_24
AETHER_492_HOSTED: UNVERIFIED_AT_AUTHORING

ZIP_BYTES_VERIFIED: SYNTHETIC_FIXTURE_ONLY
SIMULATED_SIGNED_READBACKS: 6
ACTUAL_EXTERNAL_ZIP_READBACKS: 0
ORIGINAL_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-493

**Independently Retained Original ZIP Acquisition, Double-Read Byte Parity & Interrupted Transport Quarantine.** Qualify two real acquisitions from distinctly held external archives, pin the exact historical bytes, reject interrupted transfers and substituted responses, and independently verify archive provenance. If the external holders are not actually available, retain the unverified boundary and refuse recovery.

### Seed poem · 3 / 6 / 9

*The past preserves its original archive, not merely the name of a file.*

*The present confronts every signed witness with the same immutable bytes.*

*The future admits no custody where the archive was never independently obtained.*

**Hegemonic. Diodic. Temporal.**
