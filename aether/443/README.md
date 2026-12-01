# AETHER-443-RS — Original AETHER-440 Byte Reacquisition

**Executed local test result:** 16/16 PASS.
**Tested-source Git parity:** 2/2 exact blob matches.
**Original hosted Actions run/ZIP/log:** UNOBSERVED.
**Authority:** HOLD.

## Material change

AETHER-442 retained the original AETHER-441 archived cross-run claim within GitHub's evidence domain. AETHER-443 verifies whether **freshly reacquired original AETHER-440 source bytes** agree with the AETHER-441 archived record, after first comparing AETHER-442's outer archive digests with the actual original AETHER-441 archive and uncompressed member.

The new `reacquire.py` takes three distinct observations: AETHER-442's outer classification; the original AETHER-441 claimed correlation loaded from the archived JSON; and a *new* run of the unchanged frozen AETHER-441 original AETHER-440 ZIP/log acquisition verifier. It requires exact original run ID, attempt, job ID, artifact ID, job log SHA-256, artifact ZIP SHA-256, JSON receipt SHA-256, isolated replay SHA-256, and original/log isolated byte counts. All six HOLD governance fields must be unchanged.

A complete match yields `GITHUB_ORIGINAL_440_BYTES_REACQUIRED_AND_MATCHED_HOLD`. This means a GitHub-domain re-query agrees with an earlier GitHub-held claim. The result expressly retains `distinct_custody_domains=1`, `independent_custody_verified=false`, and `independent_historical_attestation=false`. An unavailable or mismatched source yields explicit HOLD or quarantine. It does **not** turn repeated GitHub records into independent witnesses or prove historical AETHER-434 step execution.

## Executed local regression

```bash
python3 -m unittest discover -s aether/443 -p 'test_*.py' -v
```

**16/16 PASS.** The tests cover matched historical claim fixtures, absent each of the three sources, changed original job log, changed artifact digest, changed run ID, malformed digest, mismatched byte counts, boolean identifier substitution, forged authority, custody-domain overcount, and immutable historical HOLD.

Exact tested bytes and GitHub blob IDs:
- `aether/443/reacquire.py`: `3af6f4512a557d598f2ba703e32493497b65240c`
- `aether/443/test_reacquire.py`: `8f26f0a8de355866d81425d9732d445a347278e3`

## GitHub-hosted acquisition

`.github/workflows/aether443-reacquire.yml` runs the committed 16-test suite, then attempts to find the exact pinned AETHER-442 run (or accepts an explicit run ID). It downloads the original 442 ZIP and its inner cross-run JSON, follows that receipt to the AETHER-441 run-owned original ZIP, verifies the original 441 archive and member digests against 442, and invokes the **frozen AETHER-441** verifier to reacquire the AETHER-440 source run, job log and original artifact. The final 443 comparator checks the independent-in-time GitHub API requery against the earlier 441 claim, and archives only bounded metadata and digests, never original log or ZIP bytes.

**No live hosted AETHER-440, 441, 442 or 443 run was confirmed in this turn.** The connected GitHub PR-associated run lookup is incomplete for push workflows. A source commit and empty PR-run list are not execution evidence.

## Constitution and next bound

No AETHER-361–442 files were modified. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

**Next natural bound — AETHER-444-RS:** Prioritize observing a genuine AETHER-443 hosted run and, if the reacquisition succeeds, preserve independent witness/custody separation. If original runs remain unobservable, diagnose workflow registration, permissions and the first actual Actions blocker instead of introducing more unobserved replay layers.
