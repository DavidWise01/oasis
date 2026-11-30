# AETHER-369-RS — Provenance Evidence Classification & Coordinated Repinning

**Disposition: HOLD. Historical custody is not authenticated.**

This phase adds a read-only, standard-library Python evidence-classification gate for the frozen historical-checkpoint program. Frozen phases AETHER-361–368 remain unchanged. It **does not** claim to retrieve live publication data, authenticate an external log, or establish independent operators.

## Explicit evidence states

Every record has one of four statuses: `PRESENT`, `MISSING`, `REMOTE_UNAVAILABLE`, or `INVALID`. A claimed present record must match the manifest-pinned checkpoint and log public-key hashes, include a structurally valid receipt hash and claimed retrieval timestamp, and declare an operator. A non-present status must have null payload fields to avoid silently conflating errors with missing records.

The manifest is pinned by caller-supplied canonical SHA-256; exactly three distinct source labels are required. Partial or absent records remain explicit, bounded, and fail-closed. Matching exports produce `SELF_REPORTED_MATCH_HOLD`, **not** independent custody.

The classifier intentionally does not trust declared source names, operator claims, UTC fields, or the self-supplied manifest pin. A coordinated attacker may repin the whole input set and obtain a coherent synthetic result. The adversarial test suite preserves this counterexample.

## Verification

```sh
python3 -m unittest discover -s aether/369 -p 'test_*.py' -v
```

19 authored regression tests cover matched exports, absent/unavailable/invalid classifications, changed checkpoint or key commitments, substituted historical pins, repeated and unknown sources, invalid statuses, non-present payload leakage, malformed hashes and times, duplicate roster entries, full-controller repinning, and permanent authority HOLD.

GitHub Actions is configured in `.github/workflows/aether369-provenance.yml`. Source readback and committed workflow configuration are separate from hosted test execution; do not report hosted PASS without actual run evidence.

## Authority and provenance boundary

No code path elevates custody, historical time or physical authority. All results retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

This implementation is a **classifier for caller-supplied artifacts**, not a network retrieval or signature-verification substitute for the older cryptographic modules.

## Next natural bound — AETHER-370-RS

Create a reproducible evidence-acquisition adapter that captures HTTP response bytes, source URL, retrieval details, content SHA-256, error classification, and an externally configured trust-root pin. Keep provenance and historical time as separate gates. Missing or contradictory evidence must remain on HOLD.
