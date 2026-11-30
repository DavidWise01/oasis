# AETHER-385-RS — External Historical Root Admission and Signed Consistency

**Status: HOLD.** This phase adds a bounded offline candidate-archive admission layer to AETHER-384's signed RFC6962 consistency verifier. It is not proof that a genuinely independent third party had the old root before the challenge.

## Contract

The caller supplies a canonical UTF-8 JSON archival record as bounded base64 bytes, its SHA-256, and a **separate expected SHA-256 argument**. The archived record declares a log ID, prior signed checkpoint digest, log public-key digest, public record ID, and claimed publication UTC. The verifier requires exact byte equality, canonical encoding, valid calendar times and claimed publication before the challenge. It then binds the archive's old-checkpoint digest and log key digest to AETHER-384's signed old root, validates the pinned old trust-plan, both checkpoint signatures, and the RFC6962 append-only consistency path to the new root.

The archive capture also includes an HTTPS source URL, a claimed capture timestamp and a method label. **Those are metadata, not authenticated DNS/TLS retrieval, archived publication time, or independent custody.** No live fetch is performed by this module. Source URL checking is a metadata schema check and must never be substituted for hardened SSRF protection.

## Tests

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/385 -p 'test_*.py' -v
```

21 authored adversarial cases cover nominal synthetic consistency, malformed record schema, altered expected anchor pin, changed capture bytes/hash, URL and credential denial, record identity conflicts, false transport labels, post-event publication, observation before publication, invalid UTC calendars, log-key and checkpoint forks, forged consistency proof and signature, changed signed trust pin, preserved external pin resisting full rewrite, all caller-controlled pins replaced together, direct authority-state injection, and quarantine.

**Execution evidence:** The source was committed through GitHub's contents API. GitHub-hosted suite execution requires a separately verified Actions run and job log. A local fetch of the committed files was blocked by DNS resolution failure in the execution environment; no local test PASS is claimed.

## Governance

All results retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `external_root_authenticated=false`.

A matching separately supplied digest only proves bytes agree with that digest. To establish genuine external historical custody, the root/hash must be evidenced as publicly fixed before the challenged event by a party outside the controller's ability to rewrite it. Earlier AETHER-361–384 remain unchanged.

## AETHER-386-RS — Next natural bound

Obtain an actual archived public transparency checkpoint and independently documented signing-key provenance, retain original response bytes and external publication evidence, and check the historical time and beneficial-custody chain without relying on caller-authored labels. Integrate the 385 gate only after real independent evidence is reproducibly available.
