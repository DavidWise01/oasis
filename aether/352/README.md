# AETHER-352-RS — CloudTrail Public-Key Readback & Historical Checkpoint

AETHER-352 adds a read-only acquisition of AWS CloudTrail `ListPublicKeys` evidence, a strict offline comparison against frozen AETHER-312 RSA public-key material, and a separately signed custody checkpoint. This is a **consistency and provenance-acquisition phase**, not proof of an independently administered AWS trust root.

The exact SHA-256-pinned plan binds the AETHER-351 plan, the entire AETHER-312 native bundle, AWS account, region, named read-only profile, Ed25519 checkpoint public PEM and its raw-byte hash, a declared checkpoint-controller identity, a caller-supplied prior checkpoint SHA-256 and the next checkpoint sequence. The capture helper accepts explicit STS and CloudTrail clients, rejects an STS account mismatch, paginates `ListPublicKeys` (maximum 16 pages / 64 keys), and saves returned RSA key bytes, fingerprints and validity windows. No credentials or API calls are embedded in the offline verifier. The capture function is **defined for authorized callers**, not automatically invoked by the CLI.

The offline verifier requires exact byte-for-byte equality of the current captured DER public keys, fingerprints and validity windows against the frozen AETHER-312 `list_public_keys` evidence. It independently invokes frozen AETHER-312's `key_index` to validate RSA public-key size, key validity windows and regional shape. It also verifies an Ed25519 signature over a checkpoint bound to the capture's canonical SHA-256, the prior checkpoint pin, controller claim, expected sequence and non-backward UTC **claim**.

The `verify` path invokes frozen AETHER-351 `verify`: its authentic full execution path checks frozen AETHER-350 fixture/witness evidence, deterministic redaction replay and AETHER-312 native RSA signed-digest chain qualification. AETHER-351 files are unchanged.

## Threat boundary

AWS `ListPublicKeys` readback and signed-checkpoint evidence are supplied offline, so the verifier cannot prove the acquisition was truly performed against AWS or that the captured response preexisted the event history. STS and CloudTrail calls use one AWS credential context, not separate beneficial custodians. The checkpoint signer may be the same operator who controls the AWS account and all history. An identical key list returned from two locally controlled records does not make the public keys AWS-authenticated. No assertion of independent AWS origin, complete log delivery, true elapsed time, external checkpoint custody, or operational authority follows.

**Always:** `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `aws_api_origin_independently_authenticated=false`, `cloudtrail_delivery_independently_verified=false`, `checkpoint_historical_preexistence_verified=false`, `controller_separation_verified=false`, `third_party_custody_verified=false`.

## Tests

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/352 -p 'test_*.py' -v

16 authored synthetic tests cover readback matching, mocked read-only `ListPublicKeys`, wrong STS account, altered DER key bytes, altered validity windows, duplicate fingerprints, repinned source bundles, replaced prior checkpoint, forged signatures, rollback, source substitution, wrong time claims and failed upstream gate. These isolate the new verifier by mocking the return from frozen AETHER-351; their success alone **does not prove** the complete native RSA-to-redaction integration chain.

## Offline CLI

    python3 aether/352/cloudtrail_key_custody.py --plan352 PLAN352.json --plan351 PLAN351.json --plan350 PLAN350.json --fixture350 FIXTURE350.json --prior349 PRIOR349.json --witness350 WITNESS350.json --bundle312 BUNDLE312.json --manifest351 MANIFEST351.json --capture352 CLOUDTRAIL_KEYS352.json --checkpoint352 CHECKPOINT352.json --plan-sha256 SHA352 --external-prior-sha256 PRIOR349_SHA256 --external-bundle-sha256 BUNDLE_SHA256 --external-checkpoint-sha256 EXTERNAL_CHECKPOINT_SHA256

All filesystem inputs are read-only. Run the `capture` helper with explicitly created, appropriately authorized boto3 STS/CloudTrail clients in a private environment; commit neither credentials nor production key-custody records.

## Next natural bound — AETHER-353-RS

**Full offline native RSA fixture execution, pagination invariants and independently registered checkpoint retrieval.** Test a complete verified signing chain and end-to-end redact replay against known-answer fixtures. Then require a truly external pre-response checkpoint, authenticated outside the operator's AWS account, and investigate same-controller key replacement and time-of-check/time-of-use failures. Maintain HOLD.
