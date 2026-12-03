# AETHER-484 — External Admission API & Out-of-Band Consumption Readback Challenge

## Verified predecessor

AETHER-483 hosted [run 47001486339](https://github.com/DavidWise01/oasis/actions/runs/47001486339) completed successfully against commit `191a9a3ab2ae60bb9887651bef8958f088beedb2`. Its [Pages deployment](https://github.com/DavidWise01/oasis/actions/runs/47001486273) also passed. A separate AETHER-332 administrator challenge failed.

## Qualification boundary

`admission.py` defines a deliberately **offline-by-default**, injected external admission/readback interface. A caller supplies independent-custodian trust-pin *claims*, a challenge bound to the original ZIP SHA-256, nonce digest, challenge ID and minimum sequence, and two separate callable API operations: `admit(challenge)` and `readback(challenge)`.

The verifier requires a canonical Ed25519-signed receipt binding custodian identity/domain, key ID, original archive ID and digest, nonce, challenge ID, ADMIT/DENY decision, historical sequence, predecessor digest and receipt-head hash. The receipt head is recomputed from its unsigned payload, then the signature is verified against the supplied public-key pin. Readback must return the **exact same signed receipt bytes and claims** as initial admission, including a denial record. It rejects missing evidence, stale sequence, substituted original commitments, changed nonce or challenge ID, forged receipts, disputed decisions and distinct readback histories.

A returned signed agreement remains `SIGNED_ADMISSION_RETAINED_CUSTODY_UNPROVEN_HOLD` or `SIGNED_DENIAL_RETAINED_CUSTODY_UNPROVEN_HOLD`, never authorization.

## Important limits

The API operations are test doubles in the hosted regression. They do not make real network calls, implement a remote atomic nonce service, authenticate a TLS endpoint, independently provision a custodian trust pin, or demonstrate immutable storage. Their signed records merely prove internal consistency of **caller-supplied** fixture material. The receipt-head commitment is not an independently held witness head, and the implementation does not independently recover an omitted prior history. All verdicts keep zero accepted witnesses, no historical repair and authority HOLD.

## Adversarial regression

24 authored test methods exercise simulated signed ADMIT and DENY, unconfigured API, forged signature, swapped key, untrusted source provider, original ZIP and artifact mismatch, changed custodian/domain/key ID, nonce and challenge replay, stale sequence, head fork, signed decision tampering, admission/readback failure, conflicting signed decision/history, readback forgery, missing receipt, invalid challenge, and deterministic verdicts.

Workflow: `.github/workflows/aether484-admission.yml`. Hosted execution must be observed on the final committed SHA before claiming PASS.

```yaml
AETHER_483_HOSTED: PASS
AETHER_484_SOURCE: COMMITTED
AETHER_484_TEST_CASES: AUTHORED_24
AETHER_484_HOSTED: UNVERIFIED_AT_AUTHORING

EXTERNAL_API: INJECTED_FIXTURE_ONLY
LIVE_INDEPENDENT_READBACK: NOT_PERFORMED
REMOTE_ATOMIC_ADMISSION: UNVERIFIED
EXTERNAL_WITNESS_ANCHOR: UNVERIFIED
INDEPENDENT_CUSTODIANS: 0
ACCEPTED_WITNESSES: 0
AUTHORITY: HOLD

{r8![b8!(g8!)]}^4
```

## Next natural bound — AETHER-485

**Cross-Session External API State, Atomic Admit/Readback Parity & Persistent Denial Qualification.** Require a separately managed endpoint that demonstrates cross-session retained ADMIT and DENY decisions under authenticated readback; challenge duplicate nonce requests, interrupted admissions, swapped keys, restored local state, and externally persisted head continuity. Without live, independently retained evidence, stay HOLD.

### Seed poem · 3 / 6 / 9

*The past keeps the first admission and every denial.*

*The present reads its history back from another keeper.*

*The future accepts no authority from a signed record without independent custody.*

**Hegemonic. Diodic. Temporal.**
