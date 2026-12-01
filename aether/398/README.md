# AETHER-398-RS — Unified Captured TUF Metadata and Real Rekor Signature Qualification

**Disposition: HOLD.** This phase unifies the AETHER-397 published Sigstore TUF signature-chain checks with the AETHER-396 real Rekor checkpoint ECDSA signature check, bound to identical trusted-root target bytes and a fixed checkpoint identity.

## Concrete sources and joined checks

- Initial captured root v10: `aether/393/evidence/sigstore-root-history-10.json`
- Root rotation v11–v16, role metadata, signed targets and target bytes: `aether/397/evidence/`
- Independently copied target representation: `aether/396/evidence/sigstore-trusted-root-observed.json`
- Web-extracted signed Rekor v1 checkpoint: `aether/395/evidence/rekor-v1-observed-20261130.json`

The unified verifier enforces byte-for-byte equality of the two committed `trusted_root.json` copies and checks the bootstrap's recorded Git object identity. It invokes AETHER-397's root rotation, top-level metadata signature and target digest verification, requiring v10–v16 and the exact target SHA-256. It then invokes AETHER-396's real Rekor signature verification, requiring the same target digest, fixed checkpoint SHA-256, tree ID `1193050959916656506` and tree size `4068928388`.

The resulting report records evidence digests, Merkle root, verification assumptions and the immutable HOLD flags. The report writer uses exclusive creation (`xb`), flush and fsync followed by exact readback; this prevents overwriting a preexisting report at creation time, **not later modification by a local administrator**. Injected verifier callbacks are deliberately classified `SIMULATED_UNIFIED_QUALIFICATION_HOLD`, never as live success.

## Tests and execution

```sh
python3 -m pip install 'cryptography>=43,<47'
python3 aether/397/verify_published_tuf.py
python3 aether/396/verify_real_rekor.py
python3 -m unittest discover -s aether/397 -p 'test_*.py' -v
python3 -m unittest discover -s aether/396 -p 'test_*.py' -v
python3 -m unittest discover -s aether/398 -p 'test_*.py' -v
python3 aether/398/unified_qualification.py --out aether398-results/unified-report.json
```

**20/20 AETHER-398 orchestration tests passed locally** against an equivalent development implementation with simulated lower-level verifier responses. The committed suite is authored and source readback must be verified separately; execution against the complete captured Sigstore and Rekor evidence remains **unverified** until the hosted workflow job and logs confirm it.

The GitHub workflow `.github/workflows/aether398-unified-qualification.yml` runs the real captured-data verifiers (phases 397 and 396) before the injected orchestration tests. It only writes and uploads the qualified report if those independent process steps exit successfully. Any failed root signature, metadata reference, checkpoint signature, test or evidence hash must block report creation.

## Boundaries

This is **offline cryptographic verification of captured published artifacts**, NOT a live maintained `tuf.ngclient.Updater` refresh. The initial v10 bootstrap root was retrieved as current public GitHub source, not pinned by a demonstrably independent earlier custodian. The source blob and signed record have no independently authenticated historical publication timestamp. The observation clock is a verifier input, not a trusted time service.

Even if the complete captured chain and Rekor note validate, that does not establish `independent_custody_verified`, `trusted_timestamp_verified`, or `historical_finality_verified`. Every outcome retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, and `initial_tuf_root_independently_authenticated=false`.

All phases AETHER-361–397 remain unchanged.

## AETHER-399-RS — Next natural bound

Review the actual AETHER-398 hosted job logs, repair any real captured-chain failure with a new append-only qualification phase, and obtain an independently archived bootstrap-root pin and external timestamped checkpoint record. Only independently reproducible, custodian-separated historical evidence can justify reevaluating the custody and temporal gates.
