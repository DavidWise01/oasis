# AETHER-383-RS — Public Log Identity and Key Provenance Boundary

**Status: HOLD. No independently authenticated public log identity, historical trust root or trusted time was established.**

This offline phase verifies a canonical Ed25519-signed *operator identity assertion* and two separately signed *observer claims* under a SHA-256-pinned trust plan. The trust plan binds a claimed operator ID, claimed domain, a distinct identity key, a distinct log key, a checkpoint SHA-256 and two distinct observer signing keys. Identity and observations must share the same checkpoint and canonical identity digest. Publication and observation times must be parseable UTC instants and claim to predate a challenge event.

## What the verifier proves

Cryptographic consistency against **caller-provided** key pins, schema and event-time inputs. It can detect altered signed statements, key reuse, unexpected records, checkpoint forks, duplicate observer labels, invalid UTC dates, chronology contradiction, and rewritten pinned trust plans. The verifier does not fetch an independently administered external public log, validate beneficial-controller independence, authenticate a public-domain key publication or verify that supplied timestamps were published historically.

Three distinct keys do not establish three distinct administrators. The issuer and observers may be controlled by one adversary. In the adversarial suite, an attacker with control of every key, all assertions and the supplied anchor can construct an alternate, internally consistent history. A genuinely fixed preexisting anchor would detect that rewrite, but its outside custody is not demonstrated by this tool.

## Qualification

```sh
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/383 -p 'test_*.py' -v
```

24 authored adversarial cases exercise valid synthetic HOLD, frozen-trust mutation, key-pin substitution, identity/log or observer key reuse, duplicate/missing observers, signature and checkpoint forgery, operator/domain mismatch, malformed record identity, UTC contradictions, unknown fields, fixed-anchor repinning rejection, controlled replacement of *all* keys and commitments, and quarantine.

GitHub Actions: `.github/workflows/aether383-operator-provenance.yml`. Committed test methods do not imply a tested PASS; check a hosted job before assigning execution status.

## Preserved safety boundary

Earlier AETHER-361–382 phases are unchanged. Every result retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `operator_identity_authenticated=false`, `external_root_authenticated=false`.

## Next natural bound — AETHER-384-RS

Require an independent, already-published operator signing key or public log witness root and obtain actual raw public records through an independently auditable retrieval route. Verify source-key provenance against historical records, record the acquisition chain, and compare signed log checkpoints for consistency. Leave trust-root custody and trusted time unverified until actual external evidence supports them.
