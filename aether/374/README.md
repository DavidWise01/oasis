# AETHER-374-RS — Historical Publication Ordering and Custody Claims

**Disposition: HOLD. No independent external publication date or custody has been established.**

This bounded offline phase checks a three-source *claimed* historical custody package against a frozen plan SHA-256 and a challenge/event commitment. It is a chronological **consistency** test, not proof that timestamps originate from a trusted clock.

## Structural contract

The plan specifies a checkpoint SHA-256, log-key SHA-256, SHA-256 of a separately supplied challenge statement, an earliest acceptable UTC claim, and three distinct source labels. A checkpoint export must match the log and checkpoint digests and carry a valid-format content digest and claimed publication date. Exactly three receipts must agree on the checkpoint, log key and content digest, with individual receipt hash strings, distinct source IDs and custodian labels.

All claimed dates are parsed as actual UTC calendar instants rather than merely regex-checked: `floor <= publication < challenged_event` and `publication <= observation < challenged_event`. Equal-to-event timestamps are rejected. This imposes a chronology on supplied claims; it does not prove those claims historically true.

## Qualification

```bash
python3 -m unittest discover -s aether/374 -p 'test_*.py' -v
```

21 authored adversarial tests cover nominal synthetic claims, plan tampering, wrong key/checkpoint/body digest, publication before floor or on/after challenged event, observations before publication or on/after event, duplicate/unknown/missing sources, malformed receipt hash, altered challenge commitment, impossible calendar dates, duplicate roster, coordinated repinning with a mutable anchor, the same rewrite against an unchanged anchor, and quarantine HOLD.

CI: `.github/workflows/aether374-chronology.yml`. No network or external witness API is used, and no trusted timestamp authority is consulted. Source labels are not proof of different beneficial controllers. All caller-controlled artifacts can be repinned together to form a coherent alternative. The supplied pin is only independent if someone outside the attacker’s authority historically retained it—a fact **not established by this phase**.

## Immutable boundary

AETHER-361–373 remain unchanged. `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_custody_verified=false`, `trusted_timestamp_verified=false`, `historical_finality_verified=false`.

## AETHER-375-RS — Next natural bound

Attach actual historical checkpoint bytes and separately captured archive provenance to the chronological evaluator, with a verifiable timestamp service or public transparency record. Independently verify source and time before deriving any historical pre-event conclusion. Retain HOLD while provenance remains unverified.
