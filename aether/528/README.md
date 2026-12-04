# AETHER-528 — Caller-Root PKI Certificate Path, Signed Source Acquisition & Durable Retention HOLD

## Verified predecessor

AETHER-527's [43-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47364257836) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47364257931) passed on exact commit `cb513ecf8e11cf77c3fe6bafff4dd0d17a0188aa`. The initial 42/43 test-setup failure and correction are retained in AETHER-527's report. The unrelated AETHER-332 administrator challenge has separately failed.

## Implementation

`aether/528/pki528.py` advances from byte comparisons to **actual X.509 certificate path/hostname/time checking**, using `cryptography==44.0.3` and `PolicyBuilder` with `Store`. The root certificate is deliberately an **explicit caller-supplied local trust root**. Validation of a leaf under that root is a cryptographic qualification within the fixture only, **not evidence that the remote server's identity or external administrative independence has been established**. The server hostname is bound to an HTTPS endpoint claim and the observed timestamp, and malformed certificates, expired leaves, absent roots, incorrect names or substituted chains fail closed.

Two enrolled AETHER-527 operators sign exact acquisition claims binding a unique nonce, per-operator monotone epoch, previous AETHER-528 journal digest, complete AETHER-527 history SHA-256/count/tip/disputes, candidate acquisition payload SHA-256/length, validated leaf and root certificate SHA-256, purported external high-water SHA-256, original AETHER-444 ZIP identity claim and frozen archive hash. Both signed predecessor histories are independently replayed with the exact original AETHER-527 signature/ancestry checker before accepting a journal record.

A local certificate chain valid under the caller root and matching candidate source bytes is retained as a **`MIRROR`**, returning `CALLER_TRUSTED_PKI_MIRROR_NO_EXTERNAL_CUSTODY_HOLD`. Differing signed acquired bytes or high-water claims yield an immutable `DISPUTE`, retained across restart and later matching responses. Canonical JSONL records preserve full signed payloads, SHA-256 ancestry, exact record indices and consumed nonces. Capacity is 512 records, each at most 16 KiB; AETHER-527 history is capped at 8 MiB and candidate payload at 2 MiB. Local process locking and fsync serialize cooperating writers; a race test ensures one signed challenge can be consumed by at most one process.

## Evidence and safety boundary

**No external network connection is performed by this implementation.** No DNS or TLS session was acquired; the test suite constructs its own self-signed CA and leaf certificate, and explicitly passes those along with all source bytes. Successful path verification means only that the leaf can be validated *under the fixture's own CA*. It is not an independently trusted peer certificate chain. It does not attest the archive host's independent operator, actual content origin, remote retention or the original AETHER-444 ZIP. The source and archive are still under one local administration. No evidence of remotely anchored cross-machine durability or independent prior historical checkpoint was acquired.

All five historical provenance gaps remain unresolved; accepted independent witnesses remain zero; no restoration or historical repair is authorized. Every output remains `authority: HOLD`. The PKI checks do not include OCSP/CRL revocation, CT log checks or live DNS/HTTPS validation.

## Initial hosted failure and corrective reconciliation

The first [AETHER-528 hosted qualification 47388248223](https://github.com/DavidWise01/oasis/actions/runs/47388248223) ran all 44 cases but **41 errored during certificate fixture initialization**. The X.509 path verifier correctly identified a leaf missing a required extension, but the exception handler used the wrong Python import (`x509.VerificationError` rather than `cryptography.x509.verification.VerificationError`), so a failed fixture certificate raised `AttributeError` before the actual adversarial cases could run. The exception handler was corrected in commit `80b2c74d3e756a9fe173e5683c20ed7b93b68d77`. The test fixture root received a Subject Key Identifier, and the leaf received an Authority Key Identifier and Subject Key Identifier in commit `1231f68aa9e77cb359f77052c187d48a23fc7dee`. These extensions were independently exercised in a local cryptography path verifier. The original failed hosted execution remains visible; the final-commit hosted rerun must pass before this phase can be called qualified.

The corrected [AETHER-528 hosted rerun 47388464979](https://github.com/DavidWise01/oasis/actions/runs/47388464979) passed **39/44** cases with five errors in the test *builder* for invalid leaf, missing certificate, expired certificate, untrusted alternate root and endpoint mismatch. Those tests attempted to calculate cryptographic claims by first calling `cert.verify()` on intentionally invalid evidence, so the fixture failed before exercising the submission gate. Commit `4c4606b75179a7f78d0a08975cfd8d23fda38278` supplies the invalid certificate evidence alongside previously valid signed claims, allowing the real fail-closed verifier to reject it. This 39/44 execution is retained as FAIL. The final hosted run must independently qualify all 44 cases.

## Regression coverage

44 authored adversarial cases cover locally generated valid leaf/root path under a supplied trust anchor (without custody upgrade), deterministic restart, single-use nonce and monotone epoch, aliases, invalid signatures, substituted original/frozen pins, stale tip, signed source SHA/count/tip/dispute and candidate payload byte substitution, leaf/root SHA substitution, mismatched hostname, missing/invalid/expired leaf, wrong local root, competing valid signed payloads and claimed high-water tips retained across restart and later mirror, invalid/truncated source history, missing evidence copy, corrupt or truncated local journal, hash tamper, nonrepair, storage errors and a two-process one-use challenge race.

Workflow `.github/workflows/aether528-pki.yml` runs 44 cases with pinned `cryptography==44.0.3` and a separate custody-HOLD invariant. Hosted PASS and Pages PASS require independent observation on the **exact final commit**.

```yaml
AETHER_527_HOSTED: PASS
AETHER_527_PAGES: PASS

AETHER_528_SOURCE: COMMITTED
AETHER_528_TEST_CASES: AUTHORED_44
AETHER_528_HOSTED: UNVERIFIED_AT_AUTHORING

CERTIFICATE_PATH_VERIFICATION: CALLER_ROOT_ONLY
DNS_HOSTNAME_CERT_MATCH: VERIFIED_OFFLINE
X509_TIME_CHECK: VERIFIED_OFFLINE
SIGNED_527_SOURCE_ANCESTRY: VERIFIED_OFFLINE
LOCAL_NONCE_FINALITY: TEST_AUTHORED

LIVE_TLS_ACQUISITIONS: 0
EXTERNALLY_TRUSTED_CERTIFICATES: 0
INDEPENDENT_RETENTION_CHECKPOINTS: 0
ORIGINAL_AETHER_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-529

**Real TLS Source-Channel Capture, Independently Pinned Trust-Anchor Verification & Remote Retention Challenge Consumption.** Distinguish an actual observed HTTPS session from locally generated PKI material. Authenticate the original archive and independent high-water through a different custody administrator before any external witness may be admitted.

### Seed poem · 3 / 6 / 9

*Three witnesses question the certificate beneath each archive name.*

*Six boundaries consume the challenge without surrendering its frozen ancestry.*

*Nine commitments preserve the source but grant no authority to a locally planted root.*

**Hegemonic. Diodic. Temporal.**
