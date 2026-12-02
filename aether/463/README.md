# AETHER-463-RS — Witness Proposal Quarantine, Accepted Registry Frozen Empty

## Verified predecessor

AETHER-462 hosted workflow [46917694136](https://github.com/DavidWise01/oasis/actions/runs/46917694136) finished **success**. Historical source-manifest verification, regression tests and bounded receipt retention passed. The preserved GitHub artifact is [15624304496](https://github.com/DavidWise01/oasis/actions/runs/46917694136/artifacts/15624304496), SHA-256 `24e75bb4b75c5962994026c9cbb7a080e3421bfc34c651b23524e458b7f63320`.

## New qualification boundary

`aether/463/quarantine.py` consumes the exact canonical AETHER-462 manifest and empty accepted registry. It constructs a versioned append-only chain root tied to both manifest and accepted-registry hashes. Optionally supplied witness proposals receive a sequence number, proposal digest and immutable `QUARANTINED_UNVERIFIED_HOLD` decision. Raw proposal content, untrusted URLs, and unsourced claims are not treated as authorization, never admitted to the accepted witness registry.

The normal hosted run has **no external proposal**, so it creates a verified zero-proposal quarantine with no fake records and an unchanged empty witness registry. Quarantine is a deterministic chain *format*, not an externally secured append-only database: GitHub storage alone cannot prevent a sufficiently privileged rewrite, and independent custody remains unverified.

Twelve deterministic regression test cases cover absent sources, unchanged inputs, tampering, malformed proposals, digest fields, reproducibility and continued HOLD. Hosted success must be confirmed from the real GitHub Actions run after workflow registration.

## Next — AETHER-464

Qualify the immutable quarantine head across separate hosted runs, including exact-byte original receipt readback and concurrent-proposal fork classification. Real independent custody still requires externally authenticated evidence and remains on HOLD.

```yaml
HISTORICAL_SOURCE_DIGESTS: FOUR_PINNED
ACCEPTED_WITNESSES: 0
PROPOSAL_COUNT: 0
EXTERNAL_CUSTODIAN: UNOBSERVED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past carries its immutable source commitments.

The present quarantines proposals without mistaking claims for witnesses.

The future may admit independently verified custody without rewriting the first register.
