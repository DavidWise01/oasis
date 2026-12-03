# AETHER-515 — Signed External-Acquisition Envelope & High-Water Inheritance

## Verified predecessor

AETHER-514's [35-test hosted qualification](https://github.com/DavidWise01/oasis/actions/runs/47215665749) passed on final commit `aaf284fb4eec509df85178f1c805f972288d9b08`. Its [GitHub Pages run](https://github.com/DavidWise01/oasis/actions/runs/47215665416) **failed**, with the deploy action unable to find a `github-pages` artifact although its upload step had reported success. The separate AETHER-332 administrator-challenge workflow also failed. No failed result has been reclassified.

## New acquisition envelope

`aether/515/envelope.py` creates a **locally signed**, append-only, challenge-bound acquisition envelope over the exact bytes of AETHER-514's signed manifest history. Each keeper signs its identity and claimed source domain, endpoint label, session, nonce, monotonically increasing epoch, complete source SHA-256, byte count, historical event count, source head, inherited dispute count, keeper-specific original AETHER-514 nonce high-water, and immutable original ZIP/frozen historical SHA-256 pins.

The verifier replays each supplied AETHER-514 journal with the predecessor's signature/ancestry scanner and reconciles the exact bytes, source head, count, retained disputes and high-water to its matching keeper-signed envelope. Distinct signatures and endpoint labels are mandatory, but **they are not independent administrative proof**. The previous locally retained high-water and consumed session/nonces survive restarts and reject replayed or decreasing challenges. Later matching histories cannot remove the original historical SHA-256 prefix at the prior exact record position.

Two valid but inconsistent signed source readbacks are appended as a durable `DISPUTE`. The journal never converts an earlier dispute into false historical parity, even after later matching readbacks. Corrupt or truncated history is quarantined, never silently repaired. Canonical JSONL uses bounded 512-event retention, a SHA-256 ancestry chain and local flock/fsync for cooperating writers. No cross-machine transaction, independent rollback resistance or real endpoint acquisition has been established.

## Trust boundary

**All test identities and source copies are caller-owned fixtures.** The acquisition envelope is a cryptographic statement about *supplied* bytes, not evidence that an endpoint independently retained them. There are zero observed real network readbacks, zero authenticated independently governed operators, zero independently accepted witnesses, and no observed original AETHER-444 ZIP. Even a matching pair of Ed25519-signed envelopes cannot authorize recovery or historical reconstruction. The five unresolved evidence gaps continue. Every result is `authority: HOLD`.

## Hosted regression reconciliation

The original [AETHER-515 hosted run 47216963898](https://github.com/DavidWise01/oasis/actions/runs/47216963898) executed all 34 cases and failed one assertion in `test_09_replayed_old_source_population`. The stale source was correctly rejected by inherited high-water enforcement before reaching the weaker source-population rollback check. The test incorrectly expected `SOURCE_HISTORY_ROLLBACK_HOLD` instead of `ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD`. Corrective commit `68b8130d4e23049196d28687234dcfcf86607461` updated that expected classification without changing the verifier. The earlier hosted failure remains intact.

## Qualification

34 authored adversarial cases cover initial signed envelopes, restarts, genuine high-water growth, epoch and nonce replay, session reuse after restart, lower claimed high-water, old-source rollback, historical prefix substitution, cloned identities, mirrored endpoint labels, signature forgeries, original/frozen archive substitutions, wrong source hash/byte length/tip/dispute count, two competing signed histories and persistent dispute across restart and subsequent matching evidence, missing/corrupt/truncated source copies, missing/stale caller-held tip, truncated/malformed/tampered local journal, immutable failure, unavailable storage, cloned keeper enrollment and deterministic replay.

The workflow `.github/workflows/aether515-envelope.yml` must pass on the exact final commit. The Pages workflow status is a separate publication question.

```yaml
AETHER_514_HOSTED: PASS
AETHER_514_PAGES: FAIL
AETHER_515_SOURCE: COMMITTED
AETHER_515_ADVERSARIAL_CASES: AUTHORED_34
AETHER_515_HOSTED: UNVERIFIED_AT_AUTHORING

SIGNED_ACQUISITION_ENVELOPE: IMPLEMENTED_OFFLINE
INHERITED_NONCE_HIGHWATER: IMPLEMENTED
SOURCE_PREFIX_REPLAY: IMPLEMENTED
DISPUTED_SIGNED_SOURCE: APPEND_ONLY_QUARANTINE

EXTERNAL_ACQUISITIONS_OBSERVED: 0
ORIGINAL_AETHER_444_ZIP_ACQUIRED: FALSE
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
UNRESOLVED_EVIDENCE_GAPS: 5
RECOVERY_AUTHORIZED: FALSE
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-516

**Operator-Bound Acquisition Attestation, Off-Host Evidence Inventory & Historical Prefix Challenge.** Require externally verifiable custody administration and actual original ZIP bytes before admitting an independent witness. Detect caller-provided replay or mirror substitutions and retain HOLD when external provenance cannot be proved.

### Seed poem · 3 / 6 / 9

*Three witnesses remember the source before the new acquisition claim.*

*Six boundaries preserve each inherited nonce beyond a locally mirrored history.*

*Nine commitments refuse to grant authority to an unsigned or unowned past.*

**Hegemonic. Diodic. Temporal.**
