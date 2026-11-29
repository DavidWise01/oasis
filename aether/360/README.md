# AETHER-360-RS — Dual-Channel Custody for Recipient Acknowledgments

AETHER-360 introduces an **offline, read-only dual-channel signed custody gate** for the frozen AETHER-359 recipient acknowledgment ledger. The phase preserves earlier source freezes.

## Contract

The pinned AETHER-360 plan binds the canonical SHA-256 of AETHER-359's plan and receipt batch, two distinct declared custody channels, the external prior-custody SHA-256, a maximum claimed UTC time, and a minimum positive custody sequence.

Each channel has a declared endpoint, controller, ID, and Ed25519 public PEM with its exact byte hash. Two different labels and keys are mandatory; these checks **do not demonstrate independent beneficial control**.

Each channel signs a receipt binding the exact AETHER-359 plan SHA-256, acknowledgment-batch SHA-256, ordered SHA-256 list of every signed recipient acknowledgment, a prior external-custody hash, sender channel identity, controller and endpoint claims, sequence, 32-byte nonce, and claimed observed UTC time. Both signed records must commit to identical acknowledgment data. The claimed custody timestamp must be no earlier than any acknowledgment and no later than the pinned cutoff. The second channel's claimed time must not precede the first's.

The verifier rejects forged Ed25519 signatures, receipt substitutions, mismatched acknowledgment hashes, tampered channel identities, missing records, duplicate declared keys/controllers/endpoints, historical prior-pin changes, sequence rollback, and impossible chronology claims. The full qualification route calls frozen AETHER-359 qualification, which in turn checks frozen gossip, split-view, Merkle consistency, source versions, and synthetic RSA evidence through previous phases.

## Limits and governance

A caller can provide two valid signatures made with keys under the same person's control. Two nominal custody channels, different endpoint strings, identical receipt lists, and signed UTC fields **are not evidence of actual independent historical retention**. The gate does not contact an external service, independently verify domain/control ownership, authenticate the external prior anchor, or prove timestamps.

Therefore every positive structural outcome maintains `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `external_receipt_retrieval_authenticated=false`, `external_time_authenticated=false`, `independent_operator_control_verified=false`, `historical_custody_verified=false`, and `coordinated_repinning_excluded=false`.

## Test suite

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/360 -p 'test_*.py' -v

18 authored synthetic cases exercise two signed custodians, full frozen AETHER-359 verification, physical HOLD, forged signatures, historical pin mutation, receipt-set tampering, controller or endpoint substitution, sequence rollback/boolean misuse, claimed time before acknowledgment/after cutoff/reversed channel order, duplicated signing key/controller, missing channel, and changed frozen acknowledgment batch.

The workflow is configured to execute these cases. **Authored regression cases and GitHub source publication are not equivalent to a passing CI run.**

## Offline invocation

    python3 aether/360/dual_custody_receipts.py --plan360 PLAN360.json --plan359 PLAN359.json --plan358 PLAN358.json --plan357 PLAN357.json --plan356 PLAN356.json --plan355 PLAN355.json --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --oldhead355 OLDHEAD.json --inclusion355 INCLUSION.json --newhead356 NEWHEAD.json --consistency356 CONSISTENCY.json --witnesses357 WITNESSES.json --gossip358 GOSSIP.json --acks359 ACKS.json --custody360 CUSTODY.json --plan-sha256 PLAN360_SHA256 --prior354-sha256 PRIOR354_PIN --prior-custody-sha256 PRIOR_CUSTODY_PIN --external-old-root OLD_ROOT --external-new-root NEW_ROOT

This verifier is read-only and returns nonzero with HOLD even when its offline cryptographic consistency checks succeed.

## Next bound — AETHER-361-RS

**Independent acquisition evidence, durable timestamp witness and common-controller re-signing stress test.** Require a real external signing-key provenance record, an independently fetched immutable historical receipt and verification of timestamp ordering against a source independent of the signing operator. Exercise coordinated rewriting of the sender, recipient, custody records, root pins and timestamps. Until independently sourced evidence is confirmed, remain HOLD.
