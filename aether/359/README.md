# AETHER-359-RS — Recipient-Signed Delivery Acknowledgments

AETHER-359 adds a bounded recipient-acknowledgment chain over the frozen AETHER-358 two-witness gossip ledger. All frozen predecessor files are preserved. The new phase is an **offline evidence-consistency checker**, not evidence of real authenticated network delivery or an independently operated recipient.

## Contract and matching

The AETHER-359 plan SHA-256-pins the complete AETHER-358 plan, its gossip batch, its own acknowledgement batch, exact log ID, the inherited two-witness public-key manifest, a claimed acknowledgement cutoff, a 1–3600 second maximum delivery-acknowledgment lag, and one initial previous-acknowledgment hash per recipient. A positive verifier is structurally bounded to 4–256 gossip messages, with exactly one signed acknowledgment corresponding to every gossip message.

Each acknowledgment carries canonical schema, log ID, sender and recipient IDs, exact SHA-256 of the originating signed gossip message, old/new epoch, Merkle tree size and root, recipient-local increasing sequence, the previous signed acknowledgment hash for that recipient, claimed acknowledgement UTC, 32-byte nonce and Ed25519 signature.

The verifier selects the **recipient** public key from the frozen witness manifest and verifies the signature over the full canonical acknowledgement excluding its signature field. It rejects a changed message digest, sender/recipient, epoch, tree root, tree size, wrong log ID, repeated delivery message hash, predecessor fork, sequence rollback, missing/extra acknowledgement, and claimed delivery earlier than the message or beyond a bounded time window. Per-recipient chains are independent but anchored to the previously pinned initial predecessors.

After the acknowledgement gate passes, the full qualification path invokes frozen AETHER-358 `qualify`, including its nested two-witness, append-only Merkle consistency, transparency inclusion, S3 source and native RSA qualification.

## Trust boundaries

An acknowledgment signed with a locally supplied recipient key proves possession of that key—not third-party delivery, historical existence, or independence of beneficial control. The same controller can possess both sender and recipient keys, generate the gossip and acknowledgements, and set every claimed time after the fact. The code makes no external request and does not authenticate domains, HTTPS server certificates, externally registered timestamps, or actual recipient receipt.

All successful structural reports retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `external_delivery_authenticated=false`, `recipient_control_independently_verified=false`, `historical_receipt_custody_verified=false`, `trusted_observation_time_verified=false`.

## Regression suite

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/359 -p 'test_*.py' -v

18 authored synthetic tests cover the full frozen AETHER-358 chain, governance HOLD, forged recipient signatures, missing and duplicated receipt slots, changed message hash, sender, root, tree size or epoch, per-recipient predecessor/sequence replay, boolean sequence substitution, claimed time before transmission or too late, altered witness key, changed frozen gossip and log ID substitution.

A configured GitHub Actions workflow runs the suite offline. **Do not treat authored tests or workflow source readback as test execution evidence.** Live AWS/third-party delivery and independent custody are not part of this phase.

## Offline qualification

    python3 aether/359/recipient_delivery_ack.py --plan359 PLAN359.json --plan358 PLAN358.json --plan357 PLAN357.json --plan356 PLAN356.json --plan355 PLAN355.json --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --oldhead355 OLDHEAD.json --inclusion355 INCLUSION.json --newhead356 NEWHEAD.json --consistency356 CONSISTENCY.json --witnesses357 WITNESSES.json --gossip358 GOSSIP.json --acks359 ACKS.json --plan-sha256 PIN359 --prior354-sha256 PRIOR354 --external-old-root OLD_ROOT --external-new-root NEW_ROOT

The CLI is read-only, retains HOLD and returns nonzero even after successful internal consistency.

## Next natural bound — AETHER-360-RS

**Externally pinned recipient delivery and dual-channel receipt provenance.** Add an independently collected receipt with authenticated endpoint key provenance and externally retained acquisition time; compare the signed acknowledgment to the original message and a third-party historical record. Test coordinated re-signing of message, acknowledgment, witness manifest and all high-water hashes by a common controller. Maintain HOLD until independent reality is demonstrated.
