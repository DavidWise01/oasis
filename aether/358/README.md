# AETHER-358-RS — Cross-Witness Signed Gossip and Split-View Detection

AETHER-358 extends frozen AETHER-357 with a bounded read-only **gossip ledger** comparing signed observations from two nominal witness endpoints across historical and current Merkle tree heads. Earlier phase files are unchanged.

## Evidence contract

The plan pins the complete AETHER-357 plan, exact canonical SHA-256 of a gossip batch, log identity, maximum count and claimed UTC cutoff. The complete two-witness public-key manifest must equal AETHER-357's frozen manifest; silently replacing signing keys or controller labels is rejected.

The batch provides two initial predecessor hashes per epoch, plus at least four and at most 256 signed gossip messages. A message contains the sender, recipient, log, epoch, exact signed tree-head SHA-256, tree size/root, monotonically increasing per-witness sequence, the predecessor message hash, claimed UTC observation time, 32-byte nonce and Ed25519 signature. Sender/recipient identities must be the opposite members of the frozen witness pair.

After checking a valid signature, the verifier treats a conflicting signed root or tree size as explicit `SIGNED_SPLIT_VIEW` evidence. It rejects missing ancestry, wrong log, sender/recipient substitution, stale or non-integer sequences, duplicate/replayed messages, predecessor-chain forks and UTC claims beyond the declared cutoff. Both witnesses must contribute at least one message to each epoch. The positive qualification route then calls frozen AETHER-357, which replays frozen 356, 355, 354 and the AETHER-312 native RSA qualification gate.

## Important evidence boundary

This is an **offline supplied-record validator**, not a live HTTPS or independent-transparency service acquisition tool. Distinct witness names, public keys, endpoint URLs and claimed observation times do not establish independent beneficial control, authenticated remote transport, genuine historical publication, or globally excluded equivocation.

The current gossip schema provides chained messages for each witness and epoch but **does not authenticate message delivery or recipient acknowledgments**; a self-issued signed message can be submitted by the same controller. An external genuine observer receipt, pinned issuer trust chain and independent timestamp remain required for a meaningful custody upgrade. All positive structural results retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `real_external_endpoints_contacted=false`, `transport_identity_authenticated=false`, `observer_control_independently_verified=false`, `historical_existence_independently_verified=false`, and `independent_external_custody_verified=false`.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/358 -p 'test_*.py' -v

18 authored synthetic adversarial cases cover full frozen AETHER-357 ancestry and governance HOLD, signed old/new split-view records, tampered signatures, frozen observation replay, wrong predecessor, source head substitution, unknown sender, wrong recipient/log, noninteger sequence, claimed future timestamps, missing messages, repeated signed message, witness-key replacement, frozen plan mutation and empty batch.

Configured GitHub Actions runs this suite on relevant pushes. **Authored cases, configured CI and GitHub source readback do not establish passing execution.**

## Offline qualification

    python3 aether/358/cross_witness_gossip.py --plan358 PLAN358.json --plan357 PLAN357.json --plan356 PLAN356.json --plan355 PLAN355.json --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --oldhead355 OLD_HEAD.json --inclusion355 INCLUSION.json --newhead356 NEW_HEAD.json --consistency356 CONSISTENCY.json --witnesses357 WITNESSES.json --gossip358 GOSSIP.json --plan-sha256 PIN358 --prior354-sha256 PRIOR354_PIN --external-old-root OLD_ROOT --external-new-root NEW_ROOT

All input is read-only and the process returns a nonzero HOLD outcome even after structural success.

## Next natural bound — AETHER-359-RS

**Genuine witness transport and acknowledged delivery receipts.** Require independently retrieved signed observations from authenticated third-party endpoints and receipt acknowledgments tying message content, sending identity, receiving identity and observed time to a historically pinned external log. Test an adversary that controls both declared witnesses and attempts to resubmit a manufactured gossip history. Preserve HOLD until external custody and timestamp evidence are independently confirmed.
