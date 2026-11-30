# AETHER-380-RS — Signed Transparency Root & Bounded Merkle Inclusion

**HOLD.** This phase verifies a synthetic transparency-checkpoint signature and RFC6962-style domain-separated Merkle audit path, with a separately supplied SHA-256 trust-plan pin. It does not establish historical time, independent operator custody or public log publication.

## Implementation

`signed_inclusion.py` validates an exact trust plan, Ed25519 PEM key and key digest, bounded 1–4096 tree size, declared log ID and SHA-256 historical-root digest. It verifies Ed25519 over canonical unsigned checkpoint fields, then checks an inclusion path for an exact bounded leaf (maximum 65,536 bytes) using `SHA256(0x00 || leaf)` and `SHA256(0x01 || left || right)`. The proof algorithm handles non-perfect binary trees and detects too-short and too-long paths. A successful signature authenticates only the supplied public key, whose outside provenance has not been established. Issuance time remains a format-checked claim.

## Qualification

```bash
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/380 -p 'test_*.py' -v
```

23 authored regression methods cover valid synthetic root and three different leaf positions in a three-leaf tree, swapped leaf/index/siblings, short/long and malformed proofs, invalid index types/bounds, zero-size trees, substituted root and signing key pins, forged signatures, changed log ID, oversized or malformed encoding paths, added checkpoint fields, invalid time claim, frozen-pin rejection, whole-controller key/record repinning counterexample, and permanent HOLD.

GitHub Actions workflow: `.github/workflows/aether380-signed-inclusion.yml`. Hosted pass requires separately observed job results. Earlier AETHER-361–379 remain frozen.

## Non-equivalence

The field `historical_root_sha256` is a caller-supplied expected root; its name is not evidence that it was published historically. If an attacker can replace the checkpoint, key material, the expected root and trust-plan pin, a newly signed alternative tree can pass. A historically fixed root from a separately administered, publicly auditable log remains necessary before any independent history claim.

Every successful result remains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`, `external_root_authenticated=false`.

## AETHER-381-RS — Next natural bound

Collect a genuinely published public log checkpoint and signature-key provenance from an independently operated transparency source; retain retrieval bytes and external timestamp evidence and compare against an externally fixed historical root, then replay the inclusion verifier. Do not treat reproducible local proof as independent historical proof.
