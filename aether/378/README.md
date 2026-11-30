# AETHER-378-RS — Reproducible External Evidence Packet Boundary

**Disposition: HOLD — independent provenance and trusted publication time unverified.**

This offline phase adds an exact-byte archival evidence packet format. Three supplied packets carry original URL strings, claimed public archive record IDs, canonical base64 bytes, SHA-256 digests, claimed archived and retrieved UTC dates, transport method labels, and distinct receipt hash strings. They are reconciled with an independently supplied expected SHA-256 of a plan and an event challenge.

## Validation contract

The verifier demands the same SHA-256 of captured bytes for each packet, bounded to 65,536 bytes, exactly three distinct source IDs, and distinct receipt digests. It rejects changed source IDs, malformed encodings, contradictory content, invalid calendar dates and impossible claimed archival ordering. A frozen plan hash detects coherent input replacement *only when the hash genuinely remains beyond the adversary's control*.

Neither a declared `original_url`, a public archive record ID, a purported transport policy, nor an archive timestamp is independently authenticated by this offline verifier. Distinct receipt digests and archive labels do not imply different administrations or operators. No third-party archive was retrieved during this phase, and no timestamp authority or externally authenticated key was contacted. The URL field is metadata only, not a safe live URL fetch policy.

## Tests

```bash
python3 -m unittest discover -s aether/378 -p 'test_*.py' -v
```

23 authored cases cover valid synthetic packet HOLD, frozen anchor changes, tampered bytes and hashes, duplicate/missing/unknown sources, short record IDs, URL metadata rejection, repeated or malformed receipt hashes, chronological contradictions, impossible calendar dates, challenge alteration, invalid base64, capacity and boolean bounds, false transport claims, unchanged pin resisting repinning, full-controller repinning when the pin is replaceable, and quarantine.

GitHub Actions workflow: `.github/workflows/aether378-evidence-packets.yml`. The exact hosted test execution is not confirmed until an Actions run is checked; file creation and readback alone are not sufficient.

## Preserved authority and provenance boundary

Frozen phases AETHER-361–377 remain unchanged. Every output retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## AETHER-379-RS — Next natural bound

Replace the caller-provided archive packet assertions with verifiably retrieved, public historical archive records. Separate raw retrieval from cryptographic verification and independently time-stamped root custody. Reject authority elevation until public source provenance, trust-root control separation, and historical timestamp validation can be independently reproduced.
