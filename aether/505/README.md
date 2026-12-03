# AETHER-505 — Dual-Signed Certificate Readback, Cross-Session Replay & Provenance HOLD

## Verified predecessor

AETHER-504 passed the 30-case [hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47153968428) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47153968507) on exact final commit `6c38572b7a88d170e381f9bf431d6e4ea6a41141`. The separate AETHER-332 administrator challenge failed.

## Bound and implementation

The module `aether/505/readback.py` implements a local, append-only two-source archive-certificate readback journal. Each nominally distinct custodian signs an Ed25519 receipt for the exact SHA-256 and byte length of a supplied AETHER-504 absence-certificate archive, its reconstructed historical certificate tip and record count, original ZIP SHA-256, frozen historical SHA-256, a session ID and nonce, and its declared custody identity/domain/key ID.

Before admitting a readback event, the verifier separately replays each exact supplied certificate byte sequence through AETHER-504's own `historical_scan`. It rejects malformed, unsigned or truncated certificate streams; forged signatures; incorrect byte counts or SHA-256; inconsistent certificate ancestry; renamed or duplicated custodian identities; source enrollment substitutions; and consumed session challenges across process restarts.

The two signed readbacks must agree on certificate byte SHA-256, length, canonical historical tip and record count to classify `SYNTHETIC_CERTIFICATE_PARITY_CUSTODY_UNPROVEN_HOLD`. When two signed, locally valid histories disagree, the source records an immutable `FORK` event rather than converting disagreement into continuity. Reopening the file preserves that fork classification after later matching observations.

A bounded, canonical JSONL ledger records signed claims with hash-linked index and preceding event digest. Its cooperating writers use advisory file locks; each new record is written using `os.write` and `os.fsync`. A missing expected head, corruption, truncated history, forged signature, stale challenge, unsupported source or historical ancestry fork fails closed. The stored history is never repaired or rewritten automatically.

## Essential evidence boundary

**Neither input source is a proven independently controlled remote archive endpoint.** The two readback byte streams and Ed25519 keys in regression tests are generated or held by the same Python test process. Even exact matching signatures and valid AETHER-504 certificate ancestry cannot demonstrate independently administered custody, original AETHER-444 ZIP retention, external historical finality, or authentic live TLS source acquisition. The signed readback journal itself is locally mutable by its filesystem owner; rollback protection still depends on an authentic, independently held prior tip.

The 27 regression cases are offline simulations. No live network fetch or external socket, real archival ZIP acquisition or organizationally independent keeper is observed. Every verdict retains the five prior evidence gaps, **zero accepted witnesses, no recovery and AUTHORITY: HOLD**.

## Adversarial qualification

27 tests cover two matching certificate byte streams, durable restart, challenge succession, repeated sessions and nonces, competing valid signed certificates, persistent signed forks through restart and matching follow-up, incorrect byte length/hash/tip/record count, forged readback signatures, substituted original ZIP or frozen commitments, cloned custodian, missing and corrupted source certificate bytes, invalid enrollment, stale historical journal tip, truncated/corrupted local record, no automatic history repair, wrong historical digest and unavailable storage.

Hosted workflow: `.github/workflows/aether505-readback.yml`. Qualification PASS must be checked on the exact final commit; source publication does not imply hosted execution success. The source logs only digest commitments and signed metadata, not copied certificate ZIP bytes.

```yaml
AETHER_504_HOSTED: PASS
AETHER_504_PAGES: PASS
AETHER_505_SOURCE: COMMITTED
AETHER_505_ADVERSARIAL_CASES: AUTHORED_27
AETHER_505_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_CERTIFICATE_BYTE_READBACK: IMPLEMENTED_OFFLINE
HISTORICAL_SOURCE_REPLAY: IMPLEMENTED
CONSUMED_SESSION_NONCE: PERSISTENT
SIGNED_SOURCE_FORKS: RETAINED
EXTERNAL_NETWORK_READBACKS: 0
AETHER_444_ORIGINAL_ZIP_ACQUIRED: FALSE
INDEPENDENT_ENDPOINT_CUSTODY: UNVERIFIED
UNRESOLVED_EVIDENCE_GAPS: 5
ACCEPTED_WITNESSES: 0
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-506

**Separately Anchored Certificate Readback Inventory, Cross-Run Provenance Succession & Anti-Rollback Witness Challenge.** Preserve signed acquisition lineages across restarts and compare a truly externally retained historic tip against the locally replayed certificate evidence. Do not infer independent custody from domain strings, keys generated in one process, or mirrored byte copies. Absent actual independent retention, preserve HOLD.

### Seed poem · 3 / 6 / 9

*The past retains the certificate bytes and each independent claim to their custody.*

*The present separates matching signatures from a witness that truly controls its own history.*

*The future earns no finality from a mirror that only repeats the origin's voice.*

**Hegemonic. Diodic. Temporal.**
