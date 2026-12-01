#!/usr/bin/env python3
"""AETHER-421: correlate actual AETHER-420 matrix jobs with separate artifacts.
GitHub-held observations are not independent custody or historic authority.
"""
import argparse
import hashlib
import io
import json
import os
import re
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

API = 'https://api.github.com/repos/DavidWise01/oasis/actions'
WORKFLOW = '.github/workflows/aether420-matrix.yml'
SHA = 'd34e75e9dc9fa6099790694b3c9f86591d1d96c9'
PHASES = tuple(range(405, 418))
MAX_ARCHIVE = 1024 * 1024
HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def request(url, transport=None, limit=MAX_ARCHIVE):
    require(type(url) is str and url.startswith(API + '/'), 'API_URL_DENIED')
    if transport is not None:
        raw = transport(url)
    else:
        headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'AETHER-421-RS',
                   'X-GitHub-Api-Version': '2022-11-28'}
        if os.getenv('GITHUB_TOKEN'):
            headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']

        class StripBearer(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, hdrs, newurl):
                require(newurl.startswith('https://'), 'REDIRECT_NON_HTTPS')
                new = super().redirect_request(req, fp, code, msg, hdrs, newurl)
                require(new is not None, 'REDIRECT_REJECTED')
                new.remove_header('Authorization')
                new.remove_unredirected_header('Authorization')
                return new

        with urllib.request.build_opener(StripBearer()).open(
                urllib.request.Request(url, headers=headers), timeout=20) as response:
            require(response.status == 200, 'API_HTTP_STATUS')
            raw = response.read(limit + 1)
    require(type(raw) is bytes and 0 < len(raw) <= limit, 'API_RESPONSE_BOUND')
    return raw


def get_json(url, transport=None):
    try:
        value = json.loads(request(url, transport))
    except (ValueError, UnicodeError) as exc:
        raise ValueError('API_JSON_INVALID') from exc
    require(type(value) is dict, 'API_JSON_OBJECT')
    return value


def exact_run(run, run_id=None):
    require(type(run) is dict and type(run.get('id')) is int and run['id'] > 0, 'RUN_ID')
    if run_id is not None:
        require(run['id'] == run_id, 'RUN_ID_MISMATCH')
    path = run.get('path')
    require(run.get('head_sha') == SHA and type(path) is str and
            (path == WORKFLOW or path.startswith(WORKFLOW + '@')) and
            run.get('event') in ('push', 'workflow_dispatch'), 'RUN_PROVENANCE')
    require(type(run.get('run_attempt')) is int and run['run_attempt'] > 0,
            'RUN_ATTEMPT')
    return run


def discover(transport=None):
    url = API + '/workflows/aether420-matrix.yml/runs?head_sha=' + SHA + '&per_page=100'
    obj = get_json(url, transport)
    runs = obj.get('workflow_runs')
    require(type(runs) is list and type(obj.get('total_count')) is int and
            obj['total_count'] == len(runs) and len(runs) <= 100, 'RUNS_NOT_EXHAUSTIVE')
    candidates = [exact_run(run) for run in runs]
    if not candidates:
        return None
    candidates.sort(key=lambda r: (str(r.get('created_at', '')), r['id'], r['run_attempt']))
    return candidates[-1]['id']


def decode_artifact(raw, phase):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_ARCHIVE, 'ZIP_BOUND')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            files = archive.infolist()
            require(len(files) == 1, 'ZIP_MEMBER_COUNT')
            info = files[0]
            require(info.filename in (f'phase-{phase}.json',
                   f'aether420-receipts/phase-{phase}.json'), 'ZIP_MEMBER_NAME')
            require(not info.is_dir() and 0 < info.file_size <= 65536 and
                    ((info.external_attr >> 16) & 0o170000) != 0o120000, 'ZIP_UNSAFE_ENTRY')
            content = archive.read(info)
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise ValueError('ZIP_CORRUPT') from exc
    require(0 < len(content) <= 65536, 'RECEIPT_BOUND')
    try:
        receipt = json.loads(content)
    except (ValueError, UnicodeError) as exc:
        raise ValueError('RECEIPT_JSON') from exc
    require(type(receipt) is dict, 'RECEIPT_OBJECT')
    return receipt, content


def validate_receipt(receipt, phase):
    require(receipt.get('schema') == 'AETHER-420/matrix-phase-v1', 'RECEIPT_SCHEMA')
    for key, expected in HOLD.items():
        require(type(receipt.get(key)) is type(expected) and
                receipt[key] == expected, 'RECEIPT_AUTHORITY_FORK')
    require(type(receipt.get('source_phase')) is int and
            receipt['source_phase'] == phase, 'RECEIPT_PHASE_FORK')
    record = receipt.get('historical_record')
    require(type(record) is dict and type(record.get('phase')) is int and
            record['phase'] == phase, 'RECORD_PHASE_FORK')
    expected_status = record.get('classification')
    require(receipt.get('classification') == expected_status, 'CLASSIFICATION_FORK')
    expected_qualified = expected_status == 'FROZEN_REGRESSION_PASS_HOLD'
    require(type(receipt.get('qualified')) is bool and
            receipt['qualified'] == expected_qualified, 'QUALIFIED_FORK')
    if expected_qualified:
        require(record.get('exit_code') == 0 and type(record.get('combined_output_bytes')) is int
                and 0 < record['combined_output_bytes'] <= 1048576 and
                type(record.get('combined_output_sha256')) is str and
                bool(re.fullmatch(r'[0-9a-f]{64}', record['combined_output_sha256'])) and
                record.get('output_over_limit') is False, 'FALSE_PASS')
    else:
        require(expected_status in ('FROZEN_REGRESSION_FAILURE_HOLD',
                'REGRESSION_TIMEOUT_HOLD', 'FROZEN_SOURCE_MISMATCH_HOLD',
                'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD'), 'UNKNOWN_RESULT')
    return expected_status


def one_phase(phase, job, artifact, archive_transport=None):
    if job is None:
        return {'phase': phase, 'classification': 'JOB_NOT_OBSERVED_HOLD'}
    if job.get('status') != 'completed':
        return {'phase': phase, 'classification': 'JOB_INCOMPLETE_HOLD',
                'job_id': job['id']}
    if artifact is None:
        return {'phase': phase, 'classification': 'ARTIFACT_NOT_OBSERVED_HOLD',
                'job_id': job['id'], 'job_conclusion': job.get('conclusion')}
    if artifact.get('expired') is True:
        return {'phase': phase, 'classification': 'ARTIFACT_EXPIRED_HOLD',
                'job_id': job['id'], 'artifact_id': artifact['id']}
    require(artifact.get('expired') is False, 'ARTIFACT_EXPIRY_UNKNOWN')
    raw = request(API + '/artifacts/' + str(artifact['id']) + '/zip',
                  archive_transport)
    receipt, content = decode_artifact(raw, phase)
    category = validate_receipt(receipt, phase)
    job_conclusion = job.get('conclusion')
    if category == 'FROZEN_REGRESSION_PASS_HOLD':
        require(job_conclusion == 'success', 'PASS_JOB_CONCLUSION_FORK')
        classification = 'HOSTED_PHASE_PASS_CORRELATED_HOLD'
    else:
        require(job_conclusion in ('failure', 'cancelled', 'timed_out', 'skipped'),
                'NONPASS_JOB_CONCLUSION_FORK')
        classification = 'HOSTED_PHASE_NONPASS_CORRELATED_HOLD'
    return {'phase': phase, 'classification': classification,
            'historical_classification': category, 'job_id': job['id'],
            'job_conclusion': job_conclusion, 'artifact_id': artifact['id'],
            'archive_sha256': sha(raw), 'receipt_sha256': sha(content)}


def inspect(run_id, metadata=None, archive=None):
    require(type(run_id) is int and run_id > 0, 'RUN_ID')
    run = exact_run(get_json(API + '/runs/' + str(run_id), metadata), run_id)
    if run.get('status') != 'completed':
        return {**HOLD, 'classification': 'MATRIX_RUN_INCOMPLETE_HOLD', 'run_id': run_id}
    jobs_response = get_json(API + '/runs/' + str(run_id) + '/jobs?per_page=100', metadata)
    artifacts_response = get_json(API + '/runs/' + str(run_id) + '/artifacts?per_page=100', metadata)
    jobs = jobs_response.get('jobs')
    arts = artifacts_response.get('artifacts')
    require(type(jobs) is list and type(jobs_response.get('total_count')) is int and
            len(jobs) == jobs_response['total_count'] <= 100, 'JOBS_PAGE_INCOMPLETE')
    require(type(arts) is list and type(artifacts_response.get('total_count')) is int and
            len(arts) == artifacts_response['total_count'] <= 100, 'ARTIFACTS_PAGE_INCOMPLETE')
    per_job, per_artifact = {}, {}
    for job in jobs:
        require(type(job) is dict, 'JOB_SCHEMA')
        name = job.get('name')
        if type(name) is str:
            match = re.fullmatch(r'historical-matrix \((40[5-9]|41[0-7])\)', name)
            if match:
                phase = int(match.group(1))
                require(phase not in per_job and type(job.get('id')) is int and
                        job['id'] > 0 and job.get('run_id', run_id) == run_id,
                        'DUPLICATE_OR_FOREIGN_JOB')
                per_job[phase] = job
    for art in arts:
        require(type(art) is dict, 'ARTIFACT_SCHEMA')
        name = art.get('name')
        if type(name) is str:
            match = re.fullmatch(r'aether420-phase-(40[5-9]|41[0-7])-hold', name)
            if match:
                phase = int(match.group(1))
                require(phase not in per_artifact and type(art.get('id')) is int and
                        art['id'] > 0 and art.get('workflow_run', {}).get('id', run_id) == run_id,
                        'DUPLICATE_OR_FOREIGN_ARTIFACT')
                per_artifact[phase] = art
    results = []
    for phase in PHASES:
        try:
            results.append(one_phase(phase, per_job.get(phase), per_artifact.get(phase), archive))
        except (ValueError, TypeError, KeyError, AttributeError, OSError, urllib.error.URLError) as exc:
            results.append({'phase': phase, 'classification': 'PHASE_EVIDENCE_QUARANTINE_HOLD',
                            'reason': str(exc)[:120]})
    passed = sum(r['classification'] == 'HOSTED_PHASE_PASS_CORRELATED_HOLD' for r in results)
    return {**HOLD, 'classification': 'MATRIX_PHASES_RECONCILED_HOLD',
            'run_id': run_id, 'run_attempt': run['run_attempt'],
            'phase_count': len(results), 'correlated_passes': passed,
            'all_correlated_pass': passed == 13, 'phases': results,
            'limitations': ['GITHUB_EVIDENCE_ONE_CUSTODY_DOMAIN',
                            'HISTORICAL_ROOT_CUSTODY_AND_TRUSTED_TIME_UNKNOWN']}


def assess(run_id=None, metadata=None, archive=None):
    try:
        if run_id is None:
            run_id = discover(metadata)
        if run_id is None:
            return {**HOLD, 'classification': 'MATRIX_RUN_NOT_OBSERVED_HOLD'}
        return inspect(run_id, metadata, archive)
    except (ValueError, TypeError, KeyError, AttributeError, OSError,
            urllib.error.URLError) as exc:
        return {**HOLD, 'classification': 'MATRIX_EVIDENCE_QUARANTINE_HOLD',
                'reason': str(exc)[:160]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = assess(args.run_id)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    require(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = canonical(result) + b'\n'
    with args.out.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    require(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'],
                      'correlated_passes': result.get('correlated_passes'),
                      'report_sha256': sha(raw)}, sort_keys=True))
    return 0 if result.get('all_correlated_pass') is True else 1


if __name__ == '__main__':
    raise SystemExit(main())
