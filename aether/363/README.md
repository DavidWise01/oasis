# AETHER-363-RS — Signed Publication Export & Dual-Capture Consistency

**Status: HOLD — No independently retrieved timestamp or receipt proven.**

This phase extends the frozen synthetic three-witness qualification of AETHER-362 without changing earlier files. The bounded read-only validator compares a SHA-256-pinned publication plan, a canonical Ed25519-signed publication record, and two separately labeled exported capture records. It checks exact schemas, signed history digest, source ancestry digest format, sequence lower bound, fixed service key, canonical byte equality and claimed capture source separation.

The key distinction is between **export consistency** and **independent custody**. Different channel labels are not proof of separate operators; a signed UTC string is not a trusted timestamp. Full controller repinning of the service key, signed publication, publication digest, and both exported captures produces a coherent alternative. That counterexample is intentionally included and therefore no finality, permission or physical authority is granted.

## Offline qualification

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/363 -p 'test_*.py' -v
```

17 adversarial cases: valid export retained on HOLD, publication tampering, capture byte mismatch, channel mismatch, source reuse, wrong history digest, plan repinning, service key substitution, signature forgery, sequence rollback, bool-as-sequence, whole-controller replacement, malformed base64, capture SHA mismatch, impossible claimed timestamp format, authority invariance and malformed plan quarantine.

Python implementation: `aether/363/external_publication.py`; tests `aether/363/test_external_publication.py`; workflow `.github/workflows/aether363-publication.yml`. The test suite was locally exercised before committing; hosted Actions requires separate verification.

## Evidence still missing

1. Actual TLS-authenticated retrieval from a published independent service, with verifiable public key provenance.
2. Publicly reproducible append-only publication inclusion/consistency proof or trusted timestamp from an independent authority.
3. Evidence of beneficial controller separation for the publication service and the second retrieval channel.

**Immutable boundary:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `live_retrieval_verified=false`, `historical_finality_verified=false`.

## AETHER-364-RS — Next natural bound

Frozen independent publication inclusion proofs, cross-observer consistency, verified authority identity and reproducible historical timestamp evidence. Reject coherent whole-controller repinning against a genuinely outside trust root. Preserve HOLD absent independently verifiable custody.
