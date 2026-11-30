# AETHER-362-RS — Three-Witness Custody and Coordinated Repinning

**Disposition: HOLD.** This phase is an offline, synthetic custody stress test and does not assert actual external historical retrieval or authenticated independence. Frozen AETHER-361 and its predecessors are unchanged.

## Contract

A canonical SHA-256-pinned roster contains exactly three unique Ed25519 public keys with distinct claimed witness identities, each key pinned by raw PEM SHA-256. At one nonnegative epoch, signed receipts commit to a 64-character SHA-256 history digest and explicitly *claimed* UTC observation time. Signatures are checked against the frozen roster. The receipt batch is bounded to twelve items.

The classifier requires at least two distinct, matching, valid witnesses, and **also rejects** any conflicting signed digest, any equivocation by an individual witness, or any malformed/invalid receipt. It never infers independent custody from different keys or labels. Claimed UTC fields have format validation only, not trusted timestamping.

A fixed-roster challenge compares original history against a rewritten digest without moving its witness set or signatures. Rewriting historical commitments is detected when the original quorum exists and the rewritten one cannot obtain the same fixed quorum. A controller who can replace the keys, roster commitment and receipts can forge an equally coherent alternative; such self-controlled evidence is not a historical finality proof.

## Verification

```sh
python3 -m pip install 'cryptography>=43,<47'
python3 -m unittest discover -s aether/362 -p 'test_*.py' -v
```

17 authored adversarial cases cover three/ two/ one/zero witnesses, unknown and malformed signers, signature tampering, signed disagreement, same-signer equivocation, reused keys and labels, roster repinning, epoch mismatch, coordinated history rewrite, full-controller replacement counterexample, invalid digest, batch exhaustion, and permanent operational HOLD.

GitHub Actions: `.github/workflows/aether362-three-witness.yml`. Existence of a committed workflow is not evidence that it ran successfully.

## Non-negotiable limits

- No live externally maintained receipt was retrieved or timestamp verified.
- Separate keypairs and claims do not establish separate beneficial controllers.
- 2-of-3 is a **simulation policy**, not external adjudication or consensus.
- `independent_custody_verified=false`, `historical_finality_verified=false`, `operational_authority=HOLD`, `physical_act_allowed=false`.
- Historical observations are append-only in concept; this evaluator returns verdicts and does not mutate or supersede frozen phases.

## Next natural bound — AETHER-363-RS

Retrieve an actual previously published and independently retained digest from two separately authenticated channels. Verify certificate/key provenance, immutable publication sequence and objectively checkable issuance before claiming external custody; keep HOLD for any missing evidence.
