"""AETHER-443: compare fresh original-440 bytes to archived 441/442 receipts.

One GitHub custody domain. A reread is not an independent witness.
"""
import hashlib
import re

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
HEX = re.compile(r'[0-9a-f]{64}\Z')


def has_hold(obj):
    return type(obj) is dict and all(type(obj.get(k)) is type(v) and obj[k] == v
                                    for k, v in HOLD.items())


def verify(outer442, archived441, fresh440):
    """Each argument is separately obtained, not synthesized from its neighbor."""
    if not all(has_hold(x) for x in (outer442, archived441, fresh440)):
        return {**HOLD, 'classification': 'AUTHORITY_FORK_HOLD'}
    if outer442.get('classification') != 'CLAIMED_440_CORRELATION_ARCHIVED_NOT_INDEPENDENTLY_RECHECKED_HOLD':
        return {**HOLD, 'classification': 'ARCHIVED_441_CLAIM_UNAVAILABLE_HOLD'}
    if archived441.get('classification') != 'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD':
        return {**HOLD, 'classification': 'ORIGINAL_441_CORRELATION_UNAVAILABLE_HOLD'}
    if fresh440.get('classification') != 'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD':
        return {**HOLD, 'classification': 'FRESH_440_BYTES_NOT_OBSERVED_HOLD'}
    fields = ('source_run_id', 'source_run_attempt', 'source_job_id', 'source_artifact_id')
    digests = ('original_job_log_sha256', 'archive_sha256', 'receipt_sha256', 'isolated_replay_sha256')
    try:
        for x in (archived441, fresh440):
            if not all(type(x.get(k)) is int and x[k] > 0 for k in fields):
                raise ValueError('RUN_JOB_ARTIFACT_IDENTITY')
            if not all(type(x.get(k)) is str and HEX.fullmatch(x[k]) for k in digests):
                raise ValueError('DIGEST_FORMAT')
        if not all(archived441[k] == fresh440[k] for k in fields + digests):
            raise ValueError('ORIGINAL_440_EVIDENCE_DIVERGED')
        if not (outer442.get('inner_classification') == archived441['classification'] and
                outer442.get('distinct_custody_domains') == 1 and
                outer442.get('original_440_bytes_independently_rechecked') is False):
            raise ValueError('ARCHIVED_OUTER_CLAIM_FORK')
        if not all(type(x.get(k)) is int and x[k] > 0
                   for x in (archived441, fresh440)
                   for k in ('original_job_log_bytes', 'isolated_replay_bytes')):
            raise ValueError('ORIGINAL_BYTE_COUNTS')
        if not all(archived441[k] == fresh440[k]
                   for k in ('original_job_log_bytes', 'isolated_replay_bytes')):
            raise ValueError('ORIGINAL_BYTE_COUNTS_DIVERGED')
        return {**HOLD,
                'classification': 'GITHUB_ORIGINAL_440_BYTES_REACQUIRED_AND_MATCHED_HOLD',
                'run_id': fresh440['source_run_id'],
                'run_attempt': fresh440['source_run_attempt'],
                'original_job_log_sha256': fresh440['original_job_log_sha256'],
                'original_zip_sha256': fresh440['archive_sha256'],
                'reacquisition_matches_archived_claim': True,
                'independent_custody_verified': False, 'distinct_custody_domains': 1,
                'independent_historical_attestation': False}
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return {**HOLD, 'classification': 'REACQUISITION_CONTRADICTION_HOLD',
                'reason': str(exc)[:100]}


def assess(outer442=None, archived441=None, fresh440=None):
    if outer442 is None or archived441 is None or fresh440 is None:
        return {**HOLD, 'classification': 'THREE_SOURCE_OBSERVATIONS_INCOMPLETE_HOLD'}
    return verify(outer442, archived441, fresh440)
