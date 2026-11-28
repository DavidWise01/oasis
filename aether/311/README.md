# AETHER-311-RS — AWS-Native CloudTrail Digest-Chain Offline Qualification

AETHER-311 switches from AETHER-310's **application-signed provider-log claim** to an offline parser for **AWS CloudTrail log-file integrity digests**. This is a new read-only module; AETHER-310 and historical freezes are untouched.

The verifier consumes caller-supplied, bounded raw `.json.gz` CloudTrail digest and log bytes; CloudTrail public-key DER bytes, expected regional fingerprint, and the latest digest's `x-amz-meta-signature` hex; an explicit account/Region/S3 digest and log location; the exact target S3 object bucket/key/version; and two distinct S3 request IDs. Its local derivation uses the AWS data signing string:

    digestEndTime + "\n" + digestS3Bucket + "/" + digestS3Object +
    "\n" + SHA256(uncompressed_digest_json).hex() +
    "\n" + previousDigestSignature_hex_or_empty

The module verifies this exact string with RSA PKCS#1 v1.5 and SHA-256, requires a fingerprint match and the original S3 digest bucket/object location, hashes the **uncompressed** log-file JSON, and matches the digest's logFiles[].hashValue and logFiles[] S3 location. It requires two S3 GetObject data events with the exact `requestID`, Region, bucket, key, and requested version. Missing S3 data events fail closed; CloudTrail can be configured without S3 data-event coverage, so their absence does not prove a request never occurred. An optional previous-digest check verifies its exact location and uncompressed hash, the current digest's previous signature and a valid RSA signature on the previous signing string. It does **not** claim that an arbitrary caller-supplied previous key is AWS-issued.

Gzip expansion and file counts are bounded. JSON files larger than the cap, altered digest signatures, substituted public keys, changed log bytes, missing data events, wrong object versions and broken previous hashes are rejected. No network/cloud credentials are required or used by the offline verifier. The test fixture uses a **synthetic RSA key** to exercise the CloudTrail signing format; no AWS-issued digest or public key has been acquired during authoring.

## Evidence limitations

CloudTrail's native digest-chain format permits validation of delivered log integrity only after the public key and digest object metadata signature are reliably obtained. AWS states the digest signature is carried by S3 object metadata and the public keys are retrieved from CloudTrail `ListPublicKeys` for the **same Region and relevant time**. This phase does **not** independently authenticate caller-supplied keys, prove that S3 metadata originated from an authorized AWS collection, certify complete CloudTrail data-event capture, or validate who owns remote log-delivery storage. It therefore reports `native_digest_signature_matched` on fixture-supplied bytes but keeps `provider_key_origin_independently_verified=false`, `provider_delivery_custody_verified=false`, `independent_external_custody_verified=false`, and the physical authorization gate at HOLD / 0%.

AWS source references:
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-custom-validation.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-digest-file-structure.html
- https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html

## Offline regression

    python3 -m pip install 'cryptography>=43,<47'
    python3 -m unittest discover -s aether/311 -p 'test_*.py' -v

17 authored regression cases use a synthetic RSA signing key, deterministic gzip JSON and mocked S3 GetObject data events. They do not contact any live AWS account, CloudTrail trail, remote custodian or independent clock.

## Explicit offline validation

    python3 aether/311/cloudtrail_native_integrity.py --plan cloudtrail311-plan.json --digest-gzip digest.json.gz --log-gzip events.json.gz

To include the previous digest:

    python3 aether/311/cloudtrail_native_integrity.py --plan cloudtrail311-plan.json --digest-gzip digest.json.gz --log-gzip events.json.gz --previous-digest-gzip previous.json.gz --previous-key-der-b64 LISTPUBLICKEYS_DER_BASE64

## Next natural bound — AETHER-312-RS

Read-only AWS CloudTrail `ListPublicKeys` identity and validity-period readback; compare region/time/fingerprint with independently observed digest metadata signatures; validate the complete cross-region digest lineage and CloudTrail data-event selectors before treating event coverage as evidence. Never promote physical authority without a separately authenticated custodian and clock.
