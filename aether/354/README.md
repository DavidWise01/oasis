# AETHER-354-RS — Exact-Version AWS CloudTrail Source Ingress

AETHER-354 introduces **read-only acquisition of the exact S3 versions** for two native RSA-signed CloudTrail digest objects and their referenced compressed log object. It builds on frozen AETHER-312 and AETHER-353 but does not modify the earlier phase source.

## Exact-version evidence contract

The source plan pins the entire native AETHER-312 qualification bundle and specifies the AWS account, region, named profile, and three selectors: digest-0, digest-1, log. Each selector must exactly match the bucket/key and raw compressed bytes SHA-256 and length extracted from the frozen bundle. All selectors must contain non-null, unique S3 VersionIds. The max size is 4 MiB per object.

The explicit acquisition helper `read_only_capture(plan,pin,bundle,external_prior,sts,s3)` uses only STS `GetCallerIdentity` and S3 `GetObject` on the **three pinned versions** with `ExpectedBucketOwner`. It refuses account mismatch, delete markers, swapped VersionId, byte/ContentLength substitution, missing timezone-aware LastModified, or any response differing from the frozen blob. The emitted capture includes three exact base64 source bodies, saved provider request IDs and LastModified claims. This helper is **not automatically called by the offline CLI**; callers must separately supply authorized AWS clients.

The offline verifier checks that each saved source byte sequence equals the corresponding native bundle object. It independently re-runs frozen AETHER-312 native RSA signature/digest-chain/log hash qualification against that bundle. A separate Ed25519 checkpoint signature must bind the capture SHA-256, plan SHA-256, claimed issuing controller, caller-supplied previous external high-water SHA-256, expected sequence and non-backward UTC claim.

## Safety and epistemic boundary

The offline record is caller-supplied unless a real acquisition is performed; it cannot authenticate its own AWS origin. Even exact S3 GetObject bytes and RSA signatures verified under caller-supplied CloudTrail keys do not prove independent CloudTrail `ListPublicKeys` provenance, off-operator log delivery, historic checkpoint preexistence, or trusted elapsed time. A signed local checkpoint and third-party-sounding controller label are not evidence of independent custody.

All outputs remain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `aws_source_independently_authenticated=false`, `historical_preexistence_verified=false`, `external_custody_independently_verified=false`, `provider_timestamp_verified=false`, `s3_log_delivery_independently_verified=false`.

## Regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/354 -p 'test_*.py' -v

16 authored synthetic adversarial regression tests use the unmocked AETHER-353 native RSA signing-chain fixture and an injected mock S3/STS client. They cover exact selectors and account, swapped objects/versions, changed compressed bytes, missing provider request IDs, unpinned versions, omitted selectors, forged checkpoint signatures, rollback, historical prior-pin substitution and backward time claims. **No live AWS S3 or independent external custodian evidence is present.** Source publication is not proof that CI has passed.

## Offline qualification

    python3 aether/354/versioned_cloudtrail_ingress.py --plan354 PLAN354.json --bundle312 BUNDLE312.json --capture354 CAPTURE354.json --checkpoint354 CHECKPOINT354.json --plan-sha256 PIN354 --external-prior-sha256 EXTERNAL_PRIOR_PIN

The capture helper is read-only and must be invoked by an explicitly authorized operator with supplied boto3 STS/S3 clients. Never commit private AWS credentials or sensitive real-world source bodies. This phase does **not** re-run AETHER-350–353 redaction/witness verification; those remain separate qualification requirements.

## Next natural bound — AETHER-355-RS

**External historical checkpoint retrieval and object-version provenance.** Check that an independently controlled transparency log or timestamp service demonstrably retained the exact source-capture root before the deadline, verify its signatures under a truly external trust anchor and compare against read-only object version history. Attempt same-controller regeneration of all local signed bundles and high-water records; preserve HOLD unless the externally anchored historic bytes and independent issuer provenance are qualified.
