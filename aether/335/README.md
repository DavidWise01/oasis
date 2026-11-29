# AETHER-335-RS — Version-Pinned Challenge Chronology (Observation Only)

AETHER-335 adds opt-in **read-only** S3 GetObject retrieval for the frozen AETHER-334 signed challenge registration and two transport receipts. It requires exact bucket/key/VersionId, expected bucket-owner account, original canonical JSON bytes, SHA-256 and bounded length. The response's provider-reported `LastModified` is preserved with the original S3 request ID as a **saved claim**. The S3 owner account is checked against STS GetCallerIdentity.

Three object selectors must be unique; registration and transport roles must occur in exact order, the capture must involve at least two different stated AWS owner accounts, and timestamps must be strictly increasing with adjacent gaps no greater than the pinned maximum. The registration's S3 LastModified claim must lie inside the issuer's claimed issuance/expiration window and the final transport claim may not exceed that expiration. A mismatching canonical source byte, version, account, replayed plan, changed source, reversed time or excessive delay fails closed.

The new verifier calls AETHER-334's **offline** `check` to requalify signature and hash links, source AETHER-333 signed issuer claims and frozen AETHER-332 source pins. It **does not rerun the full AETHER-332-to-326 ancestry**, which remains an independent required gate. Earlier source files remain unchanged.

## Epistemic boundary

This phase can establish **consistency of captured provider-response fields with the pinned local history**, not independently authenticated time. A saved `LastModified` value can be fabricated, replayed or replaced together with the captured response and a newly pinned plan. Different AWS accounts and profiles may belong to the same operator. In particular, AETHER-333's signed issuer record already includes administrator response hashes; AETHER-334/335 **cannot prove the registration existed before any administrator response** solely by observing later S3 object metadata. Real temporal exclusion requires independently acquired provider-origin audit records, authenticated timestamps, trusted out-of-band prior high-water, and a no-backdating assurance.

Always HOLD:
`operational_authority=HOLD`;
`physical_act_allowed=false`;
`physical_qualification_percent=0`;
`authenticated_provider_time_verified=false`;
`independent_provider_origin_verified=false`;
`external_custody_verified=false`;
`posthoc_fabrication_excluded=false`.

## Offline qualification

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/335 -p 'test_*.py' -v

18 authored test cases use mocked STS and S3 clients; they do **not** require credentials, access production data or authenticate AWS-origin evidence.

## Explicit read-only capture

    python3 aether/335/versioned_chronology.py capture --execute --plan plan335.json --plan-sha256 PIN335 --source334-plan plan334.json --source333-plan plan333.json --issue333 signed333.json --source332-plan plan332.json --responses332 responses332.json --capture330 saved330.json --prior333 prior333.json --registration334 registration334.json --transport334 transport334.json --out private-capture335.json

## Offline verification

    python3 aether/335/versioned_chronology.py verify --plan plan335.json --plan-sha256 PIN335 --source334-plan plan334.json --source333-plan plan333.json --issue333 signed333.json --source332-plan plan332.json --responses332 responses332.json --capture330 saved330.json --prior333 prior333.json --registration334 registration334.json --transport334 transport334.json --observations private-capture335.json

Never place production AWS credentials, identities or captured custody records in public GitHub. The existing GitHub and 0root.ai mirror is not a distinct witness. The read-only AWS API requests require only `s3:GetObjectVersion` access for the selected versions and `sts:GetCallerIdentity`; no write operations are called.

## Next natural bound — AETHER-336-RS

**Authentic provider-origin chronology and response-first forgery exclusion.** Obtain an externally held CloudTrail/Object Lock chronology with independently authenticated signing-key origins and a separately captured challenge envelope that genuinely predates its responses. Test post-hoc backdating and correlated provider-response substitution against an independently timestamped high-water. Continue HOLD.
