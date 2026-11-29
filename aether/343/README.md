# AETHER-343-RS — Pinned Provider Precommitment Observation

AETHER-343 adds a read-only, offline comparison of a previously signed AETHER-342 registration against two custodian answers and **three exact version-pinned provider-response observations**. It does not contact AWS or independently authenticate provider time. Earlier source freezes are imported and remain unchanged.

The new plan binds the frozen AETHER-342 plan and signed registration, frozen AETHER-341 answers, the AETHER-342 transport receipt pair, a claimed provider account/region, three distinct S3 bucket/key/VersionId selectors, canonical object bytes and SHA-256, a previously provided provider checkpoint hash and a maximum time-gap policy. The saved capture contains exact object bytes, matching selectors, request IDs and saved provider LastModified *claims*.

The verifier rejects object mutation, swapped bucket or version, missing objects, duplicate selectors, inconsistent account identities, changed historical sources, capture-plan replay, changed prior provider checkpoint, out-of-order timestamps, time gaps above policy, and a registration whose saved provider timestamp does not precede the first signed answer's claimed time. The two saved answer-object timestamps must not precede the corresponding answer's own claimed signing timestamp.

AETHER-343 re-runs frozen AETHER-342 `verify`, which checks the earlier AETHER-341, 340 and 339 offline records. It does not run AETHER-338's full live AWS capture, nor independently authenticate real AWS data-event coverage. No original frozen sources are modified.

## Critical trust boundary

The saved provider-response `last_modified_utc_claim` fields, request IDs, version IDs and caller-supplied prior high-water hash can be generated or replaced by one operator. A perfectly internally consistent record **does not prove** that an independently administered S3 object version or external checkpoint existed before the custodian answer. It is not a no-backdating guarantee, complete provider-origin attestation, or proof of separate beneficial controllers. The module refuses to promote these claims to physical permission.

Always `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `immutable_external_precommitment_verified=false`, `provider_origin_independently_authenticated=false`, `authenticated_event_chronology_verified=false`, `independent_custodian_control_verified=false`, `posthoc_fabrication_excluded=false`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/343 -p 'test_*.py' -v

16 authored synthetic adversarial cases cover exact bytes and source pins, stale object versions, duplicate selectors, changed accounts, pre-response timing conflicts, backwards observations, excessive gaps, forged provider bytes, changed checkpoint hashes and missing observations. These are mocked records, not observed AWS evidence. A pass count must be confirmed by execution.

## Offline verification

    python3 aether/343/provider_precommitment.py --plan343 PLAN343.json --plan-sha256 PIN343 --plan342 PLAN342.json --plan341 PLAN341.json --plan340 PLAN340.json --plan339 PLAN339.json --plan338 PLAN338.json --capture338 CAPTURE338.json --rotation339 ROTATION339.json --prior339 PRIOR339.json --checkpoint339 CHECKPOINT339.json --receipts340 RECEIPTS340.json --external-prior-sha256 PRIOR_PIN --challenge341 CHALLENGE341.json --answers341 ANSWERS341.json --registration342 REGISTRATION342.json --transport342 TRANSPORT342.json --capture343 CAPTURE343.json

This command performs no network or AWS mutations and never authorizes physical activity. Do not commit secrets or signed private custody metadata to GitHub.

## Next natural bound — AETHER-344-RS

**Independent provider readback and anti-backdating root.** Add explicit, opt-in credentialed acquisition of exact versioned registration/answer bytes, validate complete provider event coverage against an independently obtained CloudTrail digest chain, and introduce a genuinely off-operator historical trust anchor. Test wholesale signed-history replacement and same-controller impersonation. Continue HOLD unless independent source and custody are established.
