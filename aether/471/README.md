# AETHER-471 — Independent Checkpoint Acquisition & Original-Byte Retention Boundary

## Predecessor

AETHER-470 hosted [run 46970012491](https://github.com/DavidWise01/oasis/actions/runs/46970012491) completed with conclusion **success** at commit `74aefbcac6bc4c130391d67451420668a1807f08`. The contemporaneous GitHub Pages workflow failed; the unrelated AETHER-332 administrator challenge also failed. The successful AETHER-470 unit verification is not a claim that external custody exists.

## AETHER-471 purpose

The read-only `acquisition.py` verifier accepts a **caller-supplied** original ZIP byte stream and an externally asserted signed retention record. It checks SHA-256 of exact supplied ZIP bytes against the pinned original artifact SHA-256 and checks the signed external record's retained ZIP SHA-256. The record binds artifact ID, original and retained digests, claimed custody domain, custodian ID, record ID, timestamp string, key ID, and protocol label `AETHER-471-v1`. Signature verification uses an Ed25519 public key separately provided as a trust anchor. No code manufactures a replacement archive, updates original history, fetches external material, or changes authority.

This is an **acquisition evidence gate**, not an independent live acquisition client. A caller can lie about source provenance, the custody domain, and the observation time. A valid signature proves possession of a corresponding private key, not physical retention, reliable timestamps, trust-anchor provenance, or independent custodian ownership. Even the synthetic passing record is `SIGNED_EXTERNAL_BYTES_PARITY_CUSTODY_UNPROVEN_HOLD` and never accepts a witness.

## Adversarial qualification

21 authored unit tests cover correctly signed fixture parity, missing records/bytes/pins, corrupted ZIPs, mismatched archive identity and digest, same-provider masquerade, changed custodian/domain/key IDs, malformed timestamps and hash, forged signatures, timestamp and record-ID tampering, substituted and malformed signing keys, invalid original commitments, and replay-determinism.

The tests use **synthetic ZIP fixture bytes** and ephemeral test keys. They do not access or claim to copy the genuine AETHER-465/466/467 original archives. The hosted GitHub Actions workflow is `.github/workflows/aether471-acquisition.yml`; verify its execution separately.

## Observed evidence / unverified evidence

- AETHER-470 GitHub-hosted test suite: **PASS**.
- AETHER-471 source, tests, workflow: **committed**.
- AETHER-471 actual independent external archive acquisition: **not performed**.
- AETHER-471 external custody authentication, retention proof, trusted timestamp, and third-party witness: **unverified**.
- Authority: **HOLD**, accepted witnesses: **0**.

## Next natural bound — AETHER-472

Independently authenticated acquisition provenance and separately retained original ZIP evidence. Require a real external custodian endpoint, an out-of-band independently established trust pin, strict TLS/channel provenance, immutable versioned acquisition receipts, verified exact original archive digest, and a separate independently trusted time source before considering any external custody qualification. All claims remain HOLD until actual, non-simulated evidence is observed.

```yaml
AETHER_470_HOSTED: PASS
AETHER_471_TEST_CASES: AUTHORED_21
EXTERNAL_ACQUISITION: NOT_PERFORMED
INDEPENDENT_RETENTION: UNVERIFIED
TRUSTED_TIMESTAMP: UNVERIFIED
EXTERNAL_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

### Seed poem · 3 / 6 / 9

*The past retains exact original bytes.*

*The present refuses unproven custody behind a valid signature.*

*The future requires another keeper before history gains an independent witness.*

**Hegemonic. Diodic. Temporal.**
