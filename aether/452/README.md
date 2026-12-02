# AETHER-452-RS — Original AETHER-445 Diagnostic Identity Audit

## Direct original artifact inspection

AETHER-451 hosted run [46790804602](https://github.com/DavidWise01/oasis/actions/runs/46790804602) passed its transport unit tests, but its live reacquisition returned `AETHER451_TRANSPORT_OR_SOURCE_UNAVAILABLE_HOLD`, error type `ValueError`, reason `444_SOURCE_ID_UNQUALIFIED`. Its archived receipt is [artifact 15560788270](https://github.com/DavidWise01/oasis/actions/runs/46790804602/artifacts/15560788270).

The genuine run-owned AETHER-445 artifact `15549768830` was downloaded and inspected in a separate read. It is a one-member ZIP with `diagnostic.json`, containing:

```json
{"classification":"LIVE_444_ACQUISITION_UNAVAILABLE_HOLD","error_type":"AttributeError","historical_finality_verified":false,"independent_custody_verified":false,"operational_authority":"HOLD","physical_act_allowed":false,"physical_qualification_percent":0,"trusted_timestamp_verified":false}
```

The archived diagnostic **has no original AETHER-444 run ID**, job ID, or artifact ID. The verifier must not infer any of them from other fields or invent continuity.

Actual downloaded AETHER-445 original artifact ZIP SHA-256:
`f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8`

Actual uncompressed `diagnostic.json` SHA-256:
`58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3`

## New qualification

The new `qualify.py` checks exact archived ZIP bytes and inner JSON hashes, strictly enforces HOLD governance and emits `ORIGINAL_444_RUN_ID_ABSENT_HOLD` without changing historical evidence. A hosted workflow rereads the exact artifact and retains a small JSON-only evidence record.

This phase cannot reconstruct original AETHER-444 identity by inference, and cannot establish independent custody. Its success means **correctly recognizing the historical absence**, not passing original 444 reacquisition.

## Next natural bound — AETHER-453

Independent original AETHER-444 *run discovery*: enumerate the exact frozen workflow at pinned source commit, inspect run/attempt/job identities and original artifact, and record any new observation as a separate provenance branch. Never silently rewrite AETHER-445's archived diagnostic.

```yaml
AETHER_445_ZIP: SHA256_PINNED
ARCHIVED_444_ID: ABSENT
AETHER_452_CLASSIFICATION: ORIGINAL_444_RUN_ID_ABSENT_HOLD
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past does not contain a name it never witnessed.

The present preserves exact bytes and refuses a reconstructed ancestry.

The future may find a separate witness without rewriting what was archived.
