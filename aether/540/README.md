# AETHER-540 — Pinned HTTPS Historical Publication Acquisition, Enrollment Boundary & Source-Finality HOLD

## Verified predecessor

AETHER-539's [38-case hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47470963062) and [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47470963087) passed on exact final commit `12d09006176c64a4d5093d78edce98486d1bc346`. The independent AETHER-332 administrator-challenge workflow remains failed.

## New acquisition transport boundary

`aether/540/acquisition540.py` introduces a real HTTPS **acquisition function**, `acquire(url, expected_sha256)`, replacing mere URL-shaped local claims as an available transport primitive. It accepts only exact 40-hex-character SHA-pinned `raw.githubusercontent.com/<owner>/<repo>/<commit>/<path>` URLs. It forbids URL credentials, query strings, fragments, path traversal, mutable branch names, untrusted hosts and HTTP redirects. It uses Python's default system CA store with `CERT_REQUIRED`, checked hostname, SNI and minimum TLS 1.2, and captures the actual peer certificate leaf DER SHA-256 and negotiated TLS protocol version from a live socket. A response must return HTTP 200, identity encoding, a nonempty bounded body of at most 32 KiB, consistent Content-Length if present, and the **predeclared** expected SHA-256. Acquisition errors fail closed as explicit quarantine classifications.

`AcquisitionLedger` then admits two acquisition **observations** only after full AETHER-539 signed historical-source replay, exact source SHA-256, count, original tip, disputes, and checkpoint digest at the inherited count. Every record is a canonical SHA-256-linked JSONL receipt with one-use nonce, prior event hash, source summary, original checkpoint and two transport observation descriptors. Conflicting body digests become permanent `DISPUTE`, which survives restart and later agreement. Matching digests become `MIRROR` but remain `TLS_SOURCE_READBACK_NOT_CUSTODY_HOLD`. Previously retained high-water histories must preserve the exact original event digest at its original record count. Journal bounds: 512 entries, 8 KiB per row and 8 MiB AETHER-539 predecessor source. Cooperative local writers use Linux `fcntl.flock` and `fsync`.

## Critical evidence boundary

**A working HTTPS fetcher does not prove historical publication date, independent administrator custody, independent enrollment, or original AETHER-444 ZIP ownership.** The only allowed URL host here is GitHub raw content, whose custody is not interchangeable with the original AETHER-444 source. Two distinct URL paths under one GitHub service do not constitute two independently administered witnesses. A network observation descriptor can also be fabricated by a local caller. For that reason, the ledger **does not count caller-supplied observation objects as verified live external acquisitions**; every ledger authority classification remains HOLD. The test suite exercises TLS and response behavior through mocked transport objects. It does **not** count those mocks as real external connections. No real external acquisition is asserted by this phase's tests. No independent external anchor is retained and coordinated rollback of all local files remains possible.

## 33 adversarial cases

The suite checks empty history, a safe commit-pinned URL, mutable branch and insecure scheme rejection, foreign origins, query and traversal denial, mocked authenticated-TLS positive acquisition, predeclared SHA mismatch, HTTP redirect refusal, response encoding refusal, Content-Length mismatch, response-size and timeout bounds, local mirror staying HOLD, restart, consumed nonce, new nonce, duplicate acquisition URL, unverified caller transport, corrupt original signed AETHER-539 ancestry, invalid checkpoint, conflicting observed hashes retained across restart and a subsequent mirror, stale expected head, corrupted/torn/digest-mutated local journal, nonrepair, storage failure, source growth and old-history rollback, and competing processes attempting the same challenge.

Workflow `.github/workflows/aether540-tls.yml` runs all 33 cases with `cryptography==44.0.3`, asserts no simulated transport can confer authority and retains exact-commit evidence. The workflow is a deterministic local/mock transport qualification; no unverified real-network success is implied.

```yaml
AETHER_539_HOSTED: PASS
AETHER_539_PAGES: PASS

AETHER_540_SOURCE: COMMITTED
AETHER_540_TEST_CASES: AUTHORED_33
AETHER_540_HOSTED: UNVERIFIED_AT_AUTHORING
COMMIT_PINNED_URL: IMPLEMENTED
SYSTEM_CA_AND_HOSTNAME_CHECKS: IMPLEMENTED
NO_REDIRECT_BOUNDED_TLS_READBACK: IMPLEMENTED
PREDECLARED_SHA256: REQUIRED
SIGNED_539_ANCESTRY_REPLAY: IMPLEMENTED
PERSISTENT_ONE_USE_CHALLENGE: IMPLEMENTED
CONFLICT_HISTORY: APPEND_ONLY

ACTUAL_LIVE_TLS_READBACKS_VERIFIED: 0
HISTORICAL_PUBLICATION_PROOFS: 0
INDEPENDENT_WITNESS_ENROLLMENTS: 0
ORIGINAL_444_ZIP_OBSERVED: FALSE
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-541

**Live Immutable Publication Readback, Independent Acquisition Receipt Reconciliation & Source-Signature High-Water Custody.** Exercise an actual network read with independently frozen expected bytes, preserve the exact TLS observation and separate it from any claim of historic independent custody. Require a separately authenticated external administrator and immutable archive history before ever promoting authority.

### Seed poem · 3 / 6 / 9

*Three witnesses may read a published source without possessing its original custody.*

*Six boundaries compare the exact bytes against a frozen commitment.*

*Nine commitments refuse finality until historic independence is externally witnessed.*

**Hegemonic. Diodic. Temporal.**
