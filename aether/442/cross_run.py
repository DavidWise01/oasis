"""AETHER-442: classify AETHER-441's original hosted receipt without inventing custody."""
import hashlib
import io
import json
import zipfile

PIN = '63a2b2ded3486751bd21e2a974e065567efd546d'
SOURCE_PIN = '28e82cf944367ae3fe99209612f9eb107377b521'
WORKFLOW = '.github/workflows/aether441-hosted-marker.yml'
JOB = 'marker-acquisition'
ARTIFACT = 'aether441-original-marked-job-hold'
HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def validate(run, job, artifact, raw):
    need(type(run) is dict and type(run.get('id')) is int and run['id'] > 0, 'RUN_ID')
    need(type(run.get('run_attempt')) is int and run['run_attempt'] > 0, 'ATTEMPT')
    need(run.get('head_sha') == PIN and run.get('status') == 'completed' and
         run.get('path') in (WORKFLOW, WORKFLOW+'@refs/heads/main'), 'SOURCE_FORK')
    need(type(job) is dict and type(job.get('id')) is int and job['id'] > 0 and
         job.get('run_id') == run['id'] and job.get('run_attempt') == run['run_attempt'] and
         job.get('name') == JOB and job.get('status') == 'completed', 'JOB_FORK')
    need(type(artifact) is dict and type(artifact.get('id')) is int and artifact['id'] > 0 and
         artifact.get('name') == ARTIFACT and artifact.get('expired') is False and
         type(artifact.get('workflow_run')) is dict and
         artifact['workflow_run'].get('id') == run['id'], 'ARTIFACT_FORK')
    need(type(raw) is bytes and 0 < len(raw) <= 1048576, 'ZIP_BOUND')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries = z.infolist()
            need(len(entries) == 1, 'ZIP_COUNT')
            f = entries[0]
            need(f.filename in ('hosted-marker.json','aether441-output/hosted-marker.json')
                 and 0 < f.file_size <= 65536 and not f.is_dir() and
                 (f.external_attr >> 16) & 0o170000 != 0o120000, 'ZIP_MEMBER')
            original = z.read(f)
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise ValueError('ZIP_CORRUPT') from exc
    need(0 < len(original) <= 65536, 'EXPANDED_BOUND')
    inner = json.loads(original)
    need(type(inner) is dict and all(type(inner.get(k)) is type(v) and inner[k] == v
                                    for k,v in HOLD.items()), 'INNER_AUTHORITY_FORK')
    cls = inner.get('classification')
    need(cls in ('HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD',
                 'LIVE_440_ACQUISITION_UNAVAILABLE_HOLD',
                 'INVALID_ORIGINAL_RUN_ID_HOLD'), 'INNER_CLASS_UNKNOWN')
    if cls == 'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD':
        need(type(inner.get('source_run_id')) is int and inner['source_run_id'] > 0 and
             type(inner.get('source_run_attempt')) is int and inner['source_run_attempt'] > 0 and
             type(inner.get('source_job_id')) is int and inner['source_job_id'] > 0 and
             type(inner.get('source_artifact_id')) is int and inner['source_artifact_id'] > 0,
             'ORIGINAL_440_IDENTITY')
        for key in ('original_job_log_sha256','archive_sha256','receipt_sha256','isolated_replay_sha256'):
            val = inner.get(key)
            need(type(val) is str and len(val) == 64 and all(c in '0123456789abcdef' for c in val),
                 'ORIGINAL_HASH_SCHEMA')
        decision = 'CLAIMED_440_CORRELATION_ARCHIVED_NOT_INDEPENDENTLY_RECHECKED_HOLD'
    else:
        decision = 'ARCHIVED_441_SOURCE_UNAVAILABLE_HOLD'
    return {**HOLD, 'classification':decision, 'source_441_run_id':run['id'],
            'source_441_run_attempt':run['run_attempt'], 'job_id':job['id'],
            'artifact_id':artifact['id'], 'zip_sha256':sha(raw),
            'member_sha256':sha(original), 'inner_classification':cls,
            'original_440_bytes_independently_rechecked':False,
            'distinct_custody_domains':1}


def assess(run=None, job=None, artifact=None, raw=None):
    if run is None:
        return {**HOLD, 'classification':'ORIGINAL_441_RUN_UNOBSERVED_HOLD'}
    if job is None or artifact is None or raw is None:
        return {**HOLD, 'classification':'ORIGINAL_441_ARTIFACT_UNOBSERVED_HOLD'}
    try:
        return validate(run,job,artifact,raw)
    except (ValueError,KeyError,TypeError,AttributeError) as exc:
        return {**HOLD, 'classification':'CROSS_RUN_EVIDENCE_QUARANTINE_HOLD',
                'reason':str(exc)[:110]}
