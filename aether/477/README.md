# AETHER-477 — Cross-Session Frozen-Head Readback & Split-History Challenge

## Verified predecessor

AETHER-476 hosted [qualification 46986475253](https://github.com/DavidWise01/oasis/actions/runs/46986475253) completed successfully against `d1cc46d68a0a823561a2949e4cbc77eaa8638467`; the [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/46986475198) also passed. The separate AETHER-332 administrator challenge failed.

## New bounded persistence and readback

`persistence.py` uses a strictly exclusive create-once local file for a deterministic canonical frozen-head envelope. That envelope binds the original archive artifact ID and SHA-256, historical event count and cumulative head, retired-key digest, conflict-record digest and protocol. The file is flushed and `fsync`ed before reporting a locally created receipt. A second attempt never overwrites an existing receipt, including after a process restart. Partial writes are quarantined rather than repaired.

`readback` recomputes the envelope SHA-256, compares it with the caller's frozen expectation, and separately compares an optional asserted externally retained digest. A match to an **asserted** external hash does not prove someone else retained that hash. `challenge_branches` checks historical identity, rollback before the frozen event count, competing heads at the same height, and substituted original commitments. Comparing heads alone is not proof of complete successor ancestry; AETHER-476 remains responsible for full frozen-prefix replay.

The persistence file is user-writable local storage. Filesystem corruption, disk replacement, local privilege, full rewrite of both supplied expectations and file, or a malicious deletion can defeat claims of independent historical finality. This phase therefore makes no claim of an independent custodian or remote attestation.

## Adversarial qualification

25 authored tests exercise initial creation/readback, subprocess readback from a new Python interpreter, duplicate writes, substituted expectations, missing/malformed/mutated/oversized local receipts, asserted head forks, matching untrusted head assertions, competing same-height branches, original identity substitution, rollback, unchanged branch comparison, full local rewrite of both head and expected data, lack of parent directory, invalid initial commitments and deterministic behavior.

Workflow: `.github/workflows/aether477-persistence.yml`. Hosted outcome should be verified against the exact final published commit.

## Custody boundary

```yaml
AETHER_476_HOSTED: PASS
AETHER_477_SOURCE: COMMITTED
AETHER_477_ADVERSARIAL_TESTS: AUTHORED_25
AETHER_477_HOSTED: UNVERIFIED_AT_AUTHORING
LOCAL_WRITE_ONCE: IMPLEMENTED
CROSS_PROCESS_READBACK: AUTHORED
REAL_EXTERNAL_READBACK: NOT_PERFORMED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-478

**Durable separate-custodian head exchange, key-pinned remote readback and replacement-resistant cross-run finality.** Distinguish a genuinely authenticated out-of-band retained head from a caller-held hash; verify actual remote provenance and separately controlled storage. Preserve HOLD if a second custodian cannot be observed.

### Seed poem · 3 / 6 / 9

*The past remains frozen beyond the first reading.*

*The present confronts each successor with the earlier head.*

*The future cannot inherit authority from a rewritten local memory.*

**Hegemonic. Diodic. Temporal.**
