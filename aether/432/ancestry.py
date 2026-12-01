"""AETHER-432: compare genuine 427 and 428 byte-receipts without advancing HOLD."""
import hashlib
import json

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)


def reconcile(a, b):
    for r in (a, b):
        if not isinstance(r, dict) or any(type(r.get(k)) is not type(v) or r.get(k) != v for k, v in HOLD.items()):
            return {**HOLD, 'classification': 'AUTHORITY_FORK_HOLD'}
    if a.get('classification') != 'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD' or b.get('classification') != 'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD':
        return {**HOLD, 'classification': 'ORIGINAL_BYTES_NOT_BOTH_OBSERVED_HOLD'}
    if a.get('phase') != '427' or b.get('phase') != '428':
        return {**HOLD, 'classification': 'PHASE_ORDER_FORK_HOLD'}
    keys = ('run_id', 'run_attempt', 'job_id', 'artifact_id', 'zip_sha256', 'member_sha256')
    for receipt in (a, b):
        if any(type(receipt.get(k)) is not int or receipt[k] <= 0 for k in keys[:4]):
            return {**HOLD, 'classification': 'ORIGINAL_IDENTITY_UNQUALIFIED_HOLD'}
        if any(type(receipt.get(k)) is not str or len(receipt[k]) != 64 or
               any(c not in '0123456789abcdef' for c in receipt[k]) for k in keys[4:]):
            return {**HOLD, 'classification': 'ORIGINAL_HASH_UNQUALIFIED_HOLD'}
    if b.get('source_job_report_classification') != 'HOSTED_RUNTIME_JOB_ARTIFACT_CORRELATED_HOLD':
        return {**HOLD, 'classification': 'DOWNSTREAM_REPORT_NOT_QUALIFIED_HOLD',
                'downstream_report_classification': b.get('source_job_report_classification')}
    # Crucial limit: 428's internal report doesn't carry independent 427 archive ancestry.
    # Two good ZIPs do NOT suffice for exact 427->428 provenance linkage.
    fingerprint = hashlib.sha256(json.dumps({'427':a['member_sha256'], '428':b['member_sha256']},
                          sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return {**HOLD, 'classification': 'BOTH_ORIGINAL_ARTIFACTS_OBSERVED_LINK_UNPROVEN_HOLD',
            'joint_receipt_sha256': fingerprint, 'ancestry_link_verified': False}
