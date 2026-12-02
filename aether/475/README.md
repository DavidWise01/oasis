# AETHER-475 — Frozen Witness Enrollment, Signed Key Revocation & Historical Non-Equivocation

## Verified predecessor

AETHER-474 hosted qualification [run 46983202976](https://github.com/DavidWise01/oasis/actions/runs/46983202976) completed successfully at predecessor commit `8e7004a8e4eedadd1e24cce56a9b0f87cc648506`. The separate OaSIs Pages deployment and AETHER-332 administrator challenge failed on that commit.

## Qualification mechanism

`lifecycle.py` replays a bounded, append-only sequence of immutable witness enrollment, Ed25519-signed historical claim, and Ed25519-signed key revocation events. The first enrollment for each witness is epoch 1 with a zero predecessor; successor enrollment must advance one epoch, bind the previous enrollment commitment by SHA-256, retain the declared domain, and follow a properly signed revocation.

The signed revocation is authenticated by the key it retires, not an unsigned administrator declaration. Old signed historical claims occurring before retirement remain part of the immutable event digest chain. New claims signed under a retired key fail closed, including after successor enrollment. Distinct authenticated checkpoint heads from the same witness before/after rotation produce `HISTORICAL_EQUIVOCATION_PRESERVED_HOLD`; conflicting heads from different claimed witnesses produce `CROSS_WITNESS_HEAD_CONFLICT_HOLD`.

Events are chained by SHA-256 over the previous cumulative digest and the canonical event digest. Capacity is bounded to 1,024 events. The replay order expresses the order of caller-supplied events, **not independently proven event creation time**. If an untrusted caller omits or reorders the entire ledger, this offline verifier cannot independently recover omitted historical evidence. A separately held head and immutable retention remain required.

## Authored adversarial qualification

27 unit tests cover valid frozen history; missing/capacity/malformed events; same-provider enrollment; invalid genesis; unknown signers; forged claim or retirement; modified originals; invalid head; signed retirement; revoked-key reuse; invalid retirement reason; unauthorized succession; wrong parent/domain; preserved history after valid rotation; equivocation before/after rotation; cross-witness fork; duplicate genesis; digest determinism; edited retirement reason; invalid original commitment; and old-key reuse after rotation.

The workflow `.github/workflows/aether475-lifecycle.yml` executes the fixture suite with pinned `cryptography==44.0.3`. Published tests are not a claim of hosted PASS until the run is observed.

## Evidence boundary

No real out-of-band witness enrollment, independent custodian, separately retained chain head, trusted timestamp, or external original ZIP acquisition is evidenced by these synthetic tests. All paths retain `authority=HOLD`, zero accepted witnesses, and no recovery or historical repair.

```yaml
AETHER_474_HOSTED: PASS
AETHER_475_TESTS: AUTHORED_27
AETHER_475_HOSTED: UNVERIFIED_AT_AUTHORING
KEY_REVOCATION: SIGNATURE_QUALIFICATION_ONLY
LIVE_INDEPENDENT_RETENTION: UNVERIFIED
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-476

**Independent frozen-head anchoring, omitted-event detection and revocation chronology challenge.** Compare full event ancestry against an independently retained previous chain head; reject truncation, reordered historical revocations, deleted equivocation records, rollback and unauthorized resurrection. Require true external readback evidence before accepting an anchor as an independent custody source.

### Seed poem · 3 / 6 / 9

*The past remembers the signature before retirement.*

*The present freezes every revocation without rewriting the witness.*

*The future cannot erase a conflicting history by changing the key.*

**Hegemonic. Diodic. Temporal.**
