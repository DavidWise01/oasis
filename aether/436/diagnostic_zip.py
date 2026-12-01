#!/usr/bin/env python3
"""AETHER-436: original AETHER-435 run-bound diagnostic ZIP acquisition.

Observed diagnostic bytes are NOT independently verified AETHER-434 evidence.
"""
import argparse
import hashlib
import io
import json
import os
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
SOURCE_SHA = 'c04ef6893c7fed8fce77265c6b0875e35122e775'
WORKFLOW = '.github/workflows/aether435-hosted-diagnostic.yml'
JOB = 'first-original-diagnostic'
ARTIFACT = 'aether435-original-run-diagnostic-hold'
API = 'https://api.github.com/repos/DavidWise01/oasis/actions'
MAX_ZIP = 1024 * 1024
MAX_MEMBER = 65536
CLASSIFICATIONS = {
    'REGISTRATION_HTTP_UNKNOWN_HOLD', 'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD',
    'RUN_LIST_HTTP_UNKNOWN_HOLD', 'RUN_LIST_TRANSPORT_UNAVAILABLE_HOLD',
    'REGISTERED_EXACT_RUN_UNOBSERVED_HOLD', 'MULTIPLE_SOURCE_RUNS_DISAMBIGUATION_HOLD',
    'JOB_LIST_HTTP_UNKNOWN_HOLD', 'JOB_LIST_TRANSPORT_UNAVAILABLE_HOLD',
    'EXACT_JOB_NOT_UNIQUELY_OBSERVED_HOLD', 'EXACT_JOB_NOT_COMPLETED_HOLD',
    'NONPASS_WITHOUT_FAILED_STEP_HOLD', 'ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
    'EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD', 'HOSTED_DIAGNOSTIC_QUARANTINE_HOLD',
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack(archive):
    require(type(archive) is bytes and 0 < len(archive) <= MAX_ZIP, 'ARCHIVE_BOUND')
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            members = bundle.infolist()
            require(len(members) == 1, 'MEMBER_COUNT')
            info = members[0]
            require(info.filename in ('diagnosis.json', 'aether435-output/diagnosis.json'), 'MEMBER_NAME')
            require(not info.is_dir() and 0 < info.file_size <= MAX_MEMBER, 'MEMBER_BOUND')
            require((info.external_attr >> 16) & 0o170000 != 0o120000, 'SYMLINK_MEMBER')
            data = bundle.read(info)
    except (zipfile.BadZipFile, RuntimeError, OSError) as error:
        raise ValueError('INVALID_ZIP') from error
    require(0 < len(data) <= MAX_MEMBER, 'EXPANDED_SIZE')
    try:
        record = json.loads(data)
    except (ValueError, UnicodeError) as error:
        raise ValueError('INVALID_JSON') from error
    return data, record


def verify(run, jobs, artifacts, archive):
    require(type(run) is dict and type(run.get('id')) is int and run['id'] > 0, 'RUN_ID')
    require(type(run.get('run_attempt')) is int and run['run_attempt'] > 0, 'RUN_ATTEMPT')
    require(run.get('head_sha') == SOURCE_SHA and run.get('status') == 'completed', 'RUN_COMMIT')
    require(run.get('path') in (WORKFLOW, WORKFLOW + '@refs/heads/main'), 'WORKFLOW_PATH')
    require(type(jobs) is list and len(jobs) == 1, 'JOB_UNIQUE')
    job = jobs[0]
    require(type(job) is dict and type(job.get('id')) is int and job['id'] > 0, 'JOB_ID')
    require(job.get('name') == JOB and job.get('run_id') == run['id'] and
            job.get('status') == 'completed' and
            job.get('conclusion') in ('success', 'failure', 'cancelled', 'timed_out'), 'JOB_FORK')
    require(type(artifacts) is list and len(artifacts) == 1, 'ARTIFACT_UNIQUE')
    artifact = artifacts[0]
    require(type(artifact) is dict and type(artifact.get('id')) is int and
            artifact['id'] > 0, 'ARTIFACT_ID')
    require(artifact.get('name') == ARTIFACT and artifact.get('expired') is False and
            type(artifact.get('workflow_run')) is dict and
            artifact['workflow_run'].get('id') == run['id'], 'ARTIFACT_FORK')
    raw, diagnosis = unpack(archive)
    require(type(diagnosis) is dict and diagnosis.get('classification') in CLASSIFICATIONS,
            'DIAGNOSIS_CLASS')
    require(all(type(diagnosis.get(k)) is type(v) and diagnosis.get(k) == v
                for k, v in HOLD.items()), 'DIAGNOSIS_AUTHORITY_FORK')
    if diagnosis['classification'] in ('ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                                       'EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD'):
        require(type(diagnosis.get('run_id')) is int and diagnosis['run_id'] > 0 and
                type(diagnosis.get('job_id')) is int and diagnosis['job_id'] > 0,
                'INNER_SOURCE_IDS')
        require(type(diagnosis.get('run_attempt')) is int and
                diagnosis['run_attempt'] > 0, 'INNER_SOURCE_ATTEMPT')
        if diagnosis['classification'] == 'ORIGINAL_FAILED_STEP_OBSERVED_HOLD':
            step = diagnosis.get('first_nonpassing_step')
            require(type(step) is dict and type(step.get('number')) is int and
                    step['number'] > 0 and type(step.get('name')) is str and
                    step.get('conclusion') in ('failure', 'cancelled', 'timed_out'),
                    'INNER_STEP_FORK')
    return {**HOLD, 'classification': 'ORIGINAL_435_DIAGNOSTIC_ZIP_OBSERVED_HOLD',
            'source_run_id': run['id'], 'source_run_attempt': run['run_attempt'],
            'source_job_id': job['id'], 'source_artifact_id': artifact['id'],
            'original_zip_sha256': digest(archive), 'original_zip_bytes': len(archive),
            'diagnosis_sha256': digest(raw), 'diagnosis_bytes': len(raw),
            'inner_diagnostic_classification': diagnosis['classification'],
            'diagnostic_bytes_verified': True, 'source_434_claim_independently_rechecked': False,
            'artifact_attempt_independently_bound': False}


def assess(run=None, jobs=None, artifacts=None, archive=None):
    if run is None:
        return {**HOLD, 'classification': 'SOURCE_435_RUN_UNOBSERVED_HOLD'}
    if jobs is None:
        return {**HOLD, 'classification': 'SOURCE_435_JOB_UNOBSERVED_HOLD'}
    if artifacts is None or archive is None:
        return {**HOLD, 'classification': 'SOURCE_435_ARTIFACT_BYTES_UNOBSERVED_HOLD'}
    try:
        return verify(run, jobs, artifacts, archive)
    except (ValueError, TypeError, AttributeError, KeyError) as error:
        return {**HOLD, 'classification': 'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD',
                'reason': str(error)[:120]}


def request_bytes(path, cap=MAX_ZIP):
    require(path.startswith('/') and '://' not in path, 'API_PATH')
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'AETHER-436-RS',
               'X-GitHub-Api-Version': '2022-11-28'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    class StripAuth(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, redirect_headers, newurl):
            require(newurl.startswith('https://'), 'UNSAFE_REDIRECT')
            next_req = super().redirect_request(req, fp, code, msg, redirect_headers, newurl)
            if next_req is not None:
                next_req.remove_header('Authorization')
                next_req.remove_unredirected_header('Authorization')
            return next_req
    opener = urllib.request.build_opener(StripAuth())
    with opener.open(urllib.request.Request(API + path, headers=headers), timeout=20) as response:
        data = response.read(cap + 1)
    require(0 < len(data) <= cap, 'RESPONSE_BOUND')
    return data


def live(run_id):
    require(type(run_id) is int and run_id > 0, 'LIVE_RUN_ID')
    def api(path):
        value = json.loads(request_bytes(path))
        require(type(value) is dict, 'API_JSON_OBJECT')
        return value
    run = api('/runs/' + str(run_id))
    attempt = run.get('run_attempt')
    require(type(attempt) is int and attempt > 0, 'LIVE_RUN_ATTEMPT')
    jobs = api('/runs/' + str(run_id) + '/attempts/' + str(attempt) + '/jobs?per_page=100')
    arts = api('/runs/' + str(run_id) + '/artifacts?per_page=100')
    require(jobs.get('total_count') == len(jobs.get('jobs', [])) and
            arts.get('total_count') == len(arts.get('artifacts', [])), 'PAGE_INCOMPLETE')
    match_jobs = [j for j in jobs['jobs'] if j.get('name') == JOB]
    match_artifacts = [a for a in arts['artifacts'] if a.get('name') == ARTIFACT]
    require(len(match_jobs) == 1 and len(match_artifacts) == 1, 'MATCH_NOT_UNIQUE')
    archive = request_bytes('/artifacts/' + str(match_artifacts[0]['id']) + '/zip')
    return verify(run, match_jobs, match_artifacts, archive)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.run_id is None:
        result = assess()
    else:
        try:
            result = live(args.run_id)
        except (ValueError, OSError, urllib.error.URLError) as error:
            result = {**HOLD, 'classification': 'LIVE_435_ACQUISITION_UNAVAILABLE_HOLD',
                      'error_type': type(error).__name__}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    require(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    require(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'], 'sha256': digest(raw)}))
    return 0 if result['classification'] == 'ORIGINAL_435_DIAGNOSTIC_ZIP_OBSERVED_HOLD' else 1

if __name__ == '__main__':
    raise SystemExit(main())
