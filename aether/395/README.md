# AETHER-395-RS — Public Rekor Observation & TUF Transcript Replay

**Status: HOLD.** A real, publicly accessible Rekor v1 API response was observed through a web retrieval on November 30, 2026, and its **web-extracted JSON representation** was frozen into the repository. This is not a byte-for-byte HTTPS transport recording, independently trusted signing-key verification, historical timestamp, or independently held root.

## New provider evidence

- Source: https://rekor.sigstore.dev/api/v1/log
- Observed active log ID: `1193050959916656506`
- Observed tree size: `4068928388`
- Observed active root: `eeb486ea68ff0c74ee55cb0664ed7caef7c8dd6ba84472215369096a42c31967`
- Two inactive shards were present in the response.
- Evidence: `aether/395/evidence/rekor-v1-observed-20261130.json`
- Mode: **WEB_EXTRACTED_JSON**. The JSON was recreated from the web tool's parsed content; no claim is made that its serialization equals the original server response bytes.

The existing AETHER-387 structural parser checks that the note origin, tree ID, size, and root hash agree with the API fields, including inactive shards. It does not cryptographically authenticate the signed note.

## Unified read-only replay

`aether/395/unified_replay.py` verifies the stored Rekor representation against a supplied SHA-256, then optionally replays a separately existing AETHER-394 six-record metadata/target archive and its manifest. It refuses missing/extra files and symlinks in the archive. It invokes `phase394.verify_archive` for source-root and exact-file SHA-256 consistency, requires an externally supplied manifest SHA-256, and checks the TUF transcript's claimed classification.

**That classification is still a mutable local string.** The replay result is named `REKOR_AND_TUF_TRANSCRIPT_REPLAY_HOLD`, and explicitly reports `live_tuf_run_independently_attested=false` and `signed_checkpoint_verified_with_tuf_key=false`. Accepting a source mode of `DIRECT_HTTPS_CAPTURE` does not constitute independent transport attestation.

## Qualification

```bash
python3 aether/395/unified_replay.py
python3 -m unittest discover -s aether/395 -p 'test_*.py' -v

# After a real AETHER-394 archive exists and its manifest SHA has
# been independently pinned:
python3 aether/395/unified_replay.py \
  --archive ./aether394-archive \
  --manifest-sha256 <independently-held-sha256>
```

15 authored test cases cover provider sample parsing, replay HOLD, altered and repinned checkpoint bytes, misleading source labels, untrusted capture modes, false authority fields, forged transcript status, absent/extra/symlinked archive records, changed outside manifest pin, simulated TLS status and quarantine. The suite uses patching to isolate the 394 archive parser; it does **not** attest a live TUF update or archived historical publication. Source code and tests were committed, but local or hosted PASS must not be claimed without actual execution evidence.

GitHub workflow: `.github/workflows/aether395-unified-replay.yml`. It checks the observed checkpoint fixture and runs the offline adversarial suite; it deliberately does not attempt live TUF or Rekor acquisition.

## What remains unverified

The execution environment's outbound DNS could not reach either Sigstore's public API or the GitHub raw-file host; `python-tuf` was not installed. Accordingly, a live TUF refresh, a raw HTTPS receipt, a current TUF-authenticated Rekor signing key, and a real signature verification have **not** been executed during this phase. An independently held historical bootstrap pin and trusted timestamp are also missing.

Frozen AETHER-361–394 remain unchanged. Every result retains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, and `historical_finality_verified=false`.

## AETHER-396-RS — Next natural bound

Run an actual maintained Sigstore TUF update using a separately established root-of-trust, collect byte-identical HTTPS responses, cryptographically authenticate Rekor's checkpoint against TUF-distributed keys, and retain a verifiable externally witnessed historical receipt. Avoid substituting replay correctness or self-reported timestamps for outside custody.
