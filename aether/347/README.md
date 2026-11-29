# AETHER-347-RS — Append-Only Retention History and Signed High-Water

AETHER-347 advances the immutable AETHER-346 S3 Object Lock retention snapshot to a bounded, **append-only** sequence of caller-supplied retention observations. A pinned Ed25519 public key signs the resulting high-water head. Previous AETHER-346 and AETHER-345 source files remain unchanged.

The source plan pins the entire AETHER-346 plan and retention capture, an exact canonical SHA-256 of the history, a separately supplied prior high-water hash, a public signing PEM and its raw SHA-256, a controller label, starting sequence and maximum gap policy. Every observation contains the same three selected S3 object role/version pairs as AETHER-346, the SHA-256 of that frozen retention capture, a strictly consecutive sequence, a predecessor hash, a UTC time claim and each object's retention mode, retain-until time and legal hold status.

Observations fail qualification on missing/duplicated versions, changed source hashes, sequence rollback, broken predecessor links, out-of-order or excessive-gap time claims, changed object versions, compliance/hold policy violations and retention decreasing below the previous observation or frozen AETHER-346 baseline. The latest observation must also equal the frozen AETHER-346 snapshot exactly; this models backfilling historical observations up to an already saved final baseline, rather than acquiring subsequent live snapshots. The signed high-water requires an exact history head, source capture hash, prior high-water hash, next sequence and non-backward signed UTC claim.

The verifier re-runs the **frozen AETHER-346 `verify_saved` retention-policy check**. It does **not** re-run the entire AETHER-346 native RSA signed-event `qualify` path. Signed CloudTrail event qualification must therefore remain a separate requirement.

## Important trust boundary

The current history is **offline input**, not independently observed past S3 Object Lock state. A signed historical entry can be created after the fact, and the separate prior high-water SHA-256 may be supplied by the same controller. Hash chains protect consistency with the chosen root; they cannot prove the chosen root preexisted the records, independently authenticated AWS source material or immutable off-operator custody.

**Always HOLD:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `external_custody_independently_verified=false`, `provider_retention_history_authenticated=false`, `trusted_pre_response_timestamp_verified=false`, `independent_administrator_verified=false`, `posthoc_fabrication_excluded=false`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/347 -p 'test_*.py' -v

17 authored synthetic adversarial cases include normal two-epoch append-only ancestry, frozen retention substitution, wrong external pin, missing history entry, rollback, fork, time regression, missing compliance/hold, insufficient retention and altered high-water signature, head, sequence or time. Count authored cases separately from actual execution.

## Read-only qualification

    python3 aether/347/retention_history_highwater.py --plan347 PLAN347.json --plan346 PLAN346.json --plan345 PLAN345.json --plan344 PLAN344.json --readback344 READBACK344.json --bundle312 BUNDLE312.json --plan343 PLAN343.json --capture346 RETENTION346.json --history347 HISTORY347.json --highwater347 SIGNED_HIGHWATER347.json --plan-sha256 PIN347 --external-prior-sha256 EXTERNALLY_HELD_PRIOR_PIN

Do not publish private key material, sensitive object bytes or real-world custodial metadata. This command does not write to AWS, grant authority or elevate claims about physical evidence.

## Next natural bound — AETHER-348-RS

**Independently acquired retention transitions and trusted timestamp pin.** Add live, version-specific S3 readback at multiple acquisition epochs, bind signed CloudTrail Object Lock changes to actual versions, and establish a genuinely independently retained pre-response checkpoint. Test one-operator collusion across all signing keys and repinned hashes. Maintain HOLD until qualified external custody and provider origin are demonstrated.
