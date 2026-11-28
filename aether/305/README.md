# AETHER-305-RS — Nonce-Bound Controller Challenge & Witnessed Response

AETHER-305 introduces a new **offline protocol**; no AETHER-304 or earlier freeze is modified. One AETHER-305 challenge binds a randomly supplied challenge nonce (minimum 24 characters), the historical source head, the signed receipt head, and the previous challenge digest. A custodian/controller signs the exact canonical challenge hash with Ed25519. A separate witness signs the exact controller-response hash, same challenge hash and source head. The identity plan fixes the controller key, witness key, declared source/controller/witness ancestry names and subject hashes under one SHA-256 pin.

Validation checks cryptographic signatures, identical challenge and response ancestry, key equality, declared shared ancestry, nonce uniqueness, chain predecessor, and single-plan continuity. A new SQLite WAL journal records only accepted canonical packets, with synchronous=FULL, SHA-256 historical heads and an optional external high-water sequence/hash for read-only recovery. No executable ACT path exists; the output always reports operational authority HOLD and physical qualification 0%.

**Assurance limit:** The public keys, source heads, receipt head, ancestry labels and checkpoint hashes are caller-supplied. Distinct labels or two signing keys do not prove independently operated organizations, independent clocks, externally held high-water, authenticated network acceptance or remote object retention. Never promote physical act from these signatures. GitHub and 0root.ai mirrors remain one owned source ancestry.

## Offline tests

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/305 -p 'test_*.py' -v

21 authored regression cases use ephemeral signing keys. The suite covers replay, challenge predecessor continuity, forged signatures, identity substitution, shared signer, shared ancestry, source-head conflicts, altered SQLite history and removal detection with an externally supplied high-water pin. CI runs offline with no network acquisition.

## Evaluate external signed packet (no signing inside the verification program)

    python3 aether/305/witness_challenge.py append --db /tmp/aether305.sqlite --plan pinned-controller-witness-plan.json --pin SHA256_OF_CANONICAL_PLAN --packet signed-challenge-packet.json

## Recovery audit

    python3 aether/305/witness_challenge.py audit --db /tmp/aether305.sqlite --plan pinned-controller-witness-plan.json --pin SHA256_OF_CANONICAL_PLAN --external-seq 1 --external-head EXTERNALLY_RETAINED_64HEX

**Next natural bound — AETHER-306-RS:** live opt-in collection of signed challenge responses from approved controllers and witnesses, explicit signer-domain provenance, and external high-water retrieval through a separately controlled service. A live independent controller, independent time witness or remote custody remains unverified until actual independent evidence is captured.
