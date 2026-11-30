# AETHER-377-RS — External Archive Provider Qualification Boundary

**Disposition: HOLD. Independent provider custody, independently fixed historical anchor provenance, and trusted publication time are unverified.**

This phase adds a bounded *offline* verifier for three purportedly separate archive providers. It does not fetch remote URLs, establish provider ownership, authenticate a TLS handshake, verify archive receipt signatures, or consult a timestamp authority.

## Scope and contract

- An independently supplied SHA-256 **value** pins an exact plan, but the verifier cannot demonstrate who controlled that value historically. A mutable attacker-controlled pin cannot anchor history.
- The plan declares three distinct provider IDs, distinct DNS host labels and distinct operator strings. Neither a host nor an operator label establishes beneficial-controller separation.
- A separately SHA-256-pinned challenge fixes a claimed event time, which is compared to claimed archive times. All dates must be parseable real UTC instants; none is a trusted timestamp.
- Exactly three bounded canonical base64 snapshots are decoded; their **exact bytes** must hash to the plan's SHA-256 digest, with maximum 65,536 bytes.
- Declared transport status is metadata only, not TLS attestation. Receipt digest fields receive syntax checking, not a verified historical publication proof.
- An optional caller-provided `externally_authenticated` value is ignored for authority. No caller-controlled flag can promote independent custody.

## Qualification

```bash
python3 -m unittest discover -s aether/377 -p 'test_*.py' -v
```

24 authored tests exercise normal synthetic HOLD, false authentication flags, frozen-anchor rewriting, duplicate sources and hosts, unknown or repeated records, missing captures, provider metadata mismatches, mutated content or digests, malformed/oversized bodies, invalid receipt and transport states, archival-time conflicts, impossible dates, changed challenge, whole-controller repinning when every input is mutable, and quarantine.

Workflow: `.github/workflows/aether377-provider-qualification.yml`. Do not claim GitHub-hosted or local PASS until separately observed.

## Immutable classification

Every outcome retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `provider_identity_authenticated=false`.

Earlier AETHER-361–376 phases are unchanged. The new evidence class `CLAIMED_PROVIDER_AGREEMENT_HOLD` establishes only self-consistency of caller-supplied archive exports. It is not external provenance.

## Next natural bound — AETHER-378-RS

Replace self-reported archive identity with a reproducible external evidence packet containing actual independent public archival identifiers, raw retrieved bytes, authenticated retrieval details, and an externally published, historically dated root. Validate that the trust anchor predates the challenged event *without* relying solely on caller-supplied times; keep HOLD until independently corroborated.
