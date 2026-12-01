#!/usr/bin/env python3
"""AETHER-428: tie prospective source-job runtime artifact to GitHub job identity.
Fixtures test logic; only actual GitHub API responses can prove a hosted observation.
"""
import hashlib, io, json, re, zipfile

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
SOURCE_COMMIT = '32c095cbede3daa6da5f7592a6497f1fba48f764'
WORKFLOW = '.github/workflows/aether427-runtime.yml'
ARTIFACT = 'aether427-prospective-runtime-hold'
MAX_ZIP = 1024 * 1024


def need(condition, code):
    if not condition:
        raise ValueError(code)


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def unpack(data):
    need(type(data) is bytes and 0 < len(data) <= MAX_ZIP, 'ZIP_BOUND')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            members = z.infolist()
            need(len(members) == 1, 'ZIP_MEMBER_COUNT')
            member = members[0]
            need(member.filename in ('runtime.json', 'aether427-output/runtime.json'), 'ZIP_MEMBER_NAME')
            need(not member.is_dir() and 0 < member.file_size <= 65536, 'ZIP_MEMBER_BOUND')
            need((member.external_attr >> 16) & 0o170000 != 0o120000, 'ZIP_SYMLINK')
            raw = z.read(member)
    except (zipfile.BadZipFile, OSError, RuntimeError) as error:
        raise ValueError('ZIP_INVALID') from error
    need(0 < len(raw) <= 65536, 'RAW_BOUND')
    try:
        receipt = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise ValueError('JSON_INVALID') from error
    return receipt, raw


def validate(run, jobs, artifacts, archive):
    need(type(run) is dict and type(run.get('id')) is int and run['id'] > 0, 'RUN_ID')
    need(run.get('head_sha') == SOURCE_COMMIT and run.get('status') == 'completed', 'RUN_OR_COMMIT_FORK')
    need(run.get('path') in (WORKFLOW, WORKFLOW+'@refs/heads/main'), 'WORKFLOW_PATH')
    need(type(run.get('run_attempt')) is int and run['run_attempt'] > 0, 'RUN_ATTEMPT')
    need(run.get('event') in ('push', 'workflow_dispatch'), 'RUN_EVENT')
    need(type(jobs) is list and len(jobs) == 1 and type(artifacts) is list and len(artifacts) == 1,
         'NONEXHAUSTIVE_OR_DUPLICATE_EVIDENCE')
    job, artifact = jobs[0], artifacts[0]
    need(type(job) is dict and job.get('run_id') == run['id'] and
         type(job.get('id')) is int and job['id'] > 0 and
         job.get('run_attempt', run['run_attempt']) == run['run_attempt'] and
         job.get('name') == 'runtime-fingerprint' and
         job.get('status') == 'completed' and job.get('conclusion') == 'success', 'JOB_FORK')
    need(type(artifact) is dict and artifact.get('name') == ARTIFACT and
         type(artifact.get('id')) is int and artifact['id'] > 0 and
         artifact.get('expired') is False and
         artifact.get('workflow_run', {}).get('id') == run['id'], 'ARTIFACT_FORK')
    receipt, original = unpack(archive)
    need(type(receipt) is dict and set(receipt) == {'payload', 'payload_sha256'}, 'RECEIPT_SHAPE')
    payload = receipt['payload']
    need(type(payload) is dict and payload.get('schema') == 'AETHER-427/prospective-job-runtime-v1', 'PAYLOAD_SCHEMA')
    need(receipt['payload_sha256'] == hashlib.sha256(canon(payload)).hexdigest(), 'PAYLOAD_DIGEST')
    for key, value in HOLD.items():
        need(type(payload.get(key)) is type(value) and payload[key] == value, 'HOLD_FORK')
    need(payload.get('repository') == 'DavidWise01/oasis' and
         payload.get('source_commit') == run['head_sha'] and
         payload.get('run_id') == run['id'] and
         payload.get('run_attempt') == run['run_attempt'] and
         payload.get('job_key') == 'runtime-fingerprint' and
         payload.get('event') == run['event'], 'RUNTIME_IDENTITY_FORK')
    need(type(payload.get('workflow_ref')) is str and payload['workflow_ref'].startswith(
        'DavidWise01/oasis/'+WORKFLOW+'@refs/heads/'), 'WORKFLOW_REF_FORK')
    runtime = payload.get('runtime')
    need(type(runtime) is dict and set(runtime) == {'python', 'os', 'architecture'} and
         all(type(v) is str for v in runtime.values()), 'RUNTIME_SCHEMA')
    need(bool(re.fullmatch(r'3\.[0-9]+\.[0-9]+', runtime['python'])) and
         runtime['os'] in ('Linux', 'Windows', 'Darwin') and
         runtime['architecture'] in ('x86_64', 'AMD64', 'arm64', 'aarch64'), 'RUNTIME_UNRECOGNIZED')
    return {**HOLD, 'classification':'HOSTED_RUNTIME_JOB_ARTIFACT_CORRELATED_HOLD',
            'run_id':run['id'], 'run_attempt':run['run_attempt'], 'job_id':job['id'],
            'artifact_id':artifact['id'], 'archive_sha256':hashlib.sha256(archive).hexdigest(),
            'raw_sha256':hashlib.sha256(original).hexdigest(),
            'runtime':runtime, 'historical_source_job_attested':False}


def assess(run=None, jobs=None, artifacts=None, archive=None):
    if run is None:
        return {**HOLD, 'classification':'SOURCE_RUN_NOT_OBSERVED_HOLD'}
    if jobs is None:
        return {**HOLD, 'classification':'JOBS_NOT_OBSERVED_HOLD'}
    if artifacts is None or archive is None:
        return {**HOLD, 'classification':'ARTIFACT_BYTES_NOT_OBSERVED_HOLD'}
    try:
        return validate(run, jobs, artifacts, archive)
    except (ValueError, TypeError, AttributeError, KeyError) as error:
        return {**HOLD, 'classification':'RUNTIME_RECONCILIATION_QUARANTINE_HOLD',
                'reason':str(error)[:120]}
