# AETHER-394-RS — Actual Sigstore Root Candidate and Byte-Exact TUF Acquisition Transcript

**Status: HOLD.** The observed Sigstore version-10 historical root from AETHER-393 is used as the fixed candidate for the maintained `tuf.ngclient.Updater`. This phase records the outcome of an *explicit* online run, if one is actually performed, as a non-overwriting exact-byte archive. **No successful real remote TUF refresh has been observed in this phase.**

## Historical candidate

Reuses unchanged `aether/393/evidence/sigstore-root-history-10.json` retrieved from `sigstore/root-signing/metadata/root_history/10.root.json`, Git source blob SHA-1 `3f18ee74ca6415a3a8dbdc30be69fc1b1703c02f`. The AETHER-393 preflight rechecks exact Git blob identity and metadata structure. The source association is a reproducible GitHub observation, not an independent historical root pin or cryptographic verification of its root threshold signatures.

The documented `tuf.ngclient.Updater(..., bootstrap=raw_root_bytes)` API accepts the candidate independently of its writable update cache. The updater's signature, rotation, rollback, expiry, snapshot, and target checks are delegated to the maintained TUF implementation *only when that real code path executes*.

## Capture

`evidence_transcript.capture(..., online=False)` makes no network calls. With explicit `online=True` the production path uses the maintained client against the fixed URL `https://tuf-repo-cdn.sigstore.dev/`, calls `refresh()`, resolves `trusted_root.json`, verifies its length and SHA-256 and reads back six exact local records:
- candidate bootstrap root,
- downloaded TUF target,
- updater-cached root, timestamp, snapshot, targets metadata.

Each raw record has a SHA-256 and byte-length in a sorted canonical JSON transcript `manifest.json`. The archive must not already exist: record creation uses exclusive `xb` file writes. Replaying the manifest checks all six records, exact hashes and lengths, and the AETHER-393 candidate identity; no requested authority state is accepted from the transcript.

The updater injection available to tests is visibly classified `INJECTED_UPDATER_TRANSCRIPT_HOLD`; no mocked or caller-authored proof is called live. Real execution would be classified `TUF_CLIENT_TRANSCRIPT_HOLD`, but even that cannot certify outside custody, trusted time or the log key's historical publication.

## Reproduce

```bash
python3 -m unittest discover -s aether/394 -p 'test_*.py' -v

# Only when the operator has independently accepted the root source:
python3 -m pip install 'tuf>=5,<7'
python3 aether/394/evidence_transcript.py --online \
  --root-file aether/393/evidence/sigstore-root-history-10.json \
  --work-dir ./aether394-work --archive-dir ./aether394-archive
```

16 regression methods are committed for no-network default, simulated archive replay, no-overwrite, target/metadata tampering, missing metadata, hash and size forks, path escape, invalid JSON and target structure, invalid clock, altered bootstrap bytes, missing archive record, quarantine and authority forgery.

**Execution boundary:** Offline tests are authored; no local or hosted PASS should be claimed without observed output. The CI workflow `.github/workflows/aether394-transcript.yml` runs offline and cannot prove a live acquisition. Python-tuf is not installed in the current local environment, so online execution was not performed.

## Limits / HOLD

This stage does **not** capture raw Rekor checkpoint bytes, verify a real Rekor signature, prove independently held bootstrap custody, or authenticate historical time. Cached metadata bytes are recorded, but the transcript itself is local and mutable after creation; exclusive file creation prevents overwrite *at creation time*, not later filesystem tampering by its administrator. Existing AETHER-361–393 phases remain unchanged.

Every output retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## Next natural bound — AETHER-395-RS

Qualify real TUF execution using an independently pinned Sigstore bootstrap root and retain a transport-independent raw checkpoint capture in the same evidence archive. Check TUF metadata signature freshness and Rekor key binding from actual target bytes, then verify a real checkpoint signature. Authenticate historical publication separately; internal byte consistency alone cannot confer custody or trusted time.
