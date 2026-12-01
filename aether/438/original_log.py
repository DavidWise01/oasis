#!/usr/bin/env python3
"""AETHER-438: bounded acquisition and step-scoped classification of original 434 job logs.

Job logs are not step-isolated API objects. Report step metadata separately from
bounded whole-job bytes; never infer an algorithmic cause from matched log text.
"""
import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

HOLD = {'operational_authority': 'HOLD', 'physical_act_allowed': False,
        'physical_qualification_percent': 0, 'independent_custody_verified': False,
        'trusted_timestamp_verified': False, 'historical_finality_verified': False}
SOURCE_SHA = 'ce2d06a4af321e54cfacdb44cb5a1b2037d0108f'
WORKFLOW = '.github/workflows/aether434-admission.yml'
JOB_NAME = 'prospective-source-admission'
API = 'https://api.github.com/repos/DavidWise01/oasis/actions'
MAX_LOG = 8 * 1024 * 1024
MAX_API = 1024 * 1024
TEST_STEP = 'Execute 13 source-identical local regression tests'
ACQUISITION_STEP = 'Acquire exact AETHER-427 source run and propose future link'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def hash_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def hold_valid(record):
    return type(record) is dict and all(type(record.get(k)) is type(v) and record[k] == v
                                        for k, v in HOLD.items())


def assess(direct, original_run=None, original_job=None, log=None):
    if not hold_valid(direct):
        return {**HOLD, 'classification': 'DIRECT_RECEIPT_AUTHORITY_FORK_HOLD'}
    if direct.get('classification') != 'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD':
        return {**HOLD, 'classification': 'DIRECT_CORROBORATION_NOT_OBSERVED_HOLD'}
    if original_run is None or original_job is None:
        return {**HOLD, 'classification': 'ORIGINAL_434_JOB_METADATA_UNAVAILABLE_HOLD'}
    if log is None:
        return {**HOLD, 'classification': 'ORIGINAL_434_LOG_UNAVAILABLE_HOLD'}
    try:
        require(type(original_run) is dict and type(original_job) is dict, 'API_OBJECTS')
        claimed = direct.get('original_metadata')
        require(type(claimed) is dict and type(claimed.get('run_id')) is int and
                type(claimed.get('run_attempt')) is int and type(claimed.get('job_id')) is int and
                all(claimed[k] > 0 for k in ('run_id', 'run_attempt', 'job_id')), 'DIRECT_IDENTITY')
        require(original_run.get('id') == claimed['run_id'] and
                original_run.get('run_attempt') == claimed['run_attempt'] and
                original_run.get('head_sha') == SOURCE_SHA and
                original_run.get('path') in (WORKFLOW, WORKFLOW + '@refs/heads/main') and
                original_run.get('status') == 'completed', 'RUN_IDENTITY')
        require(original_job.get('id') == claimed['job_id'] and
                original_job.get('run_id') == claimed['run_id'] and
                original_job.get('run_attempt') == claimed['run_attempt'] and
                original_job.get('name') == JOB_NAME and
                original_job.get('status') == 'completed' and
                original_job.get('conclusion') in ('failure', 'cancelled', 'timed_out') and
                original_job.get('conclusion') == claimed.get('job_conclusion'), 'JOB_IDENTITY')
        require(direct.get('diagnostic_classification') == 'ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                'NONFAILURE_DIRECT_RECEIPT')
        steps = original_job.get('steps')
        require(type(steps) is list and 0 < len(steps) <= 100, 'STEPS_UNOBSERVED')
        failures = [x for x in steps if type(x) is dict and
                    x.get('conclusion') in ('failure', 'cancelled', 'timed_out')]
        require(bool(failures), 'FIRST_FAILURE_UNOBSERVED')
        first = failures[0]
        require(type(first.get('number')) is int and first['number'] > 0 and
                type(first.get('name')) is str and 0 < len(first['name']) <= 256,
                'FIRST_STEP_SCHEMA')
        require(type(log) is bytes and 0 < len(log) <= MAX_LOG, 'ORIGINAL_LOG_BOUND')
        if first['name'] == TEST_STEP and first['conclusion'] == 'failure':
            classification = 'ORIGINAL_TEST_STEP_LOG_BYTES_OBSERVED_HOLD'
            domain = 'TEST_STEP_FAILED_NOT_CAUSE_PROVEN'
        elif first['name'] == ACQUISITION_STEP:
            classification = 'ORIGINAL_ACQUISITION_STEP_LOG_BYTES_OBSERVED_HOLD'
            domain = 'SOURCE_ACQUISITION_STEP_NONPASS'
        else:
            classification = 'ORIGINAL_OTHER_STEP_LOG_BYTES_OBSERVED_HOLD'
            domain = 'NONTEST_STEP_OR_INTERRUPTION'
        return {**HOLD, 'classification': classification,
                'source_run_id': claimed['run_id'],
                'source_run_attempt': claimed['run_attempt'],
                'source_job_id': claimed['job_id'],
                'first_nonpassing_step': {'name': first['name'], 'number': first['number'],
                                          'conclusion': first['conclusion']},
                'failure_domain': domain, 'received_whole_job_log_bytes': len(log),
                'received_whole_job_log_sha256': hash_bytes(log),
                'step_isolated_log_bytes_observed': False,
                'algorithmic_failure_cause_verified': False,
                'independent_log_custody_verified': False}
    except (ValueError, TypeError, AttributeError, KeyError) as error:
        return {**HOLD, 'classification': 'ORIGINAL_434_LOG_QUARANTINE_HOLD',
                'reason': str(error)[:120]}


def read_api(relative, cap=MAX_API):
    require(type(relative) is str and relative.startswith('/') and '://' not in relative,
            'API_PATH')
    headers = {'Accept': 'application/vnd.github+json',
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'AETHER-438-RS'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']

    class NoCredentialRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, redirect_headers, new_url):
            require(new_url.startswith('https://'), 'UNSAFE_REDIRECT')
            next_request = super().redirect_request(req, fp, code, msg,
                                                     redirect_headers, new_url)
            if next_request is not None:
                next_request.remove_header('Authorization')
                next_request.remove_unredirected_header('Authorization')
            return next_request

    opener = urllib.request.build_opener(NoCredentialRedirect())
    with opener.open(urllib.request.Request(API + relative, headers=headers),
                     timeout=20) as response:
        raw = response.read(cap + 1)
    require(0 < len(raw) <= cap, 'HTTP_SIZE_BOUND')
    return raw


def live(direct):
    if not hold_valid(direct) or direct.get('classification') != 'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD':
        return assess(direct)
    ids = direct.get('original_metadata') or {}
    run_id, attempt, job_id = (ids.get('run_id'), ids.get('run_attempt'), ids.get('job_id'))
    require(all(type(x) is int and x > 0 for x in (run_id, attempt, job_id)), 'RUN_ATTEMPT_JOB_ID')
    run = json.loads(read_api('/runs/' + str(run_id)))
    jobs = json.loads(read_api('/runs/' + str(run_id) + '/attempts/' + str(attempt) + '/jobs?per_page=100'))
    require(type(jobs) is dict and type(jobs.get('jobs')) is list and
            jobs.get('total_count') == len(jobs['jobs']) <= 100, 'JOB_PAGE_INCOMPLETE')
    selected = [j for j in jobs['jobs'] if j.get('id') == job_id]
    require(len(selected) == 1, 'ORIGINAL_JOB_NOT_UNIQUE')
    log = read_api('/jobs/' + str(job_id) + '/logs', MAX_LOG)
    return assess(direct, run, selected[0], log)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--direct', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.direct is None:
        result = {**HOLD, 'classification': 'DIRECT_CORROBORATION_NOT_OBSERVED_HOLD'}
    else:
        require(not args.direct.is_symlink() and 0 < args.direct.stat().st_size <= 65536,
                'DIRECT_FILE_BOUND')
        record = json.loads(args.direct.read_bytes())
        try:
            result = live(record)
        except (ValueError, OSError, urllib.error.URLError) as error:
            result = {**HOLD, 'classification': 'LIVE_ORIGINAL_LOG_UNAVAILABLE_HOLD',
                      'error_type': type(error).__name__}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    require(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    require(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'],
                      'receipt_sha256': hash_bytes(raw)}))
    return 0 if result['classification'] in (
        'ORIGINAL_TEST_STEP_LOG_BYTES_OBSERVED_HOLD',
        'ORIGINAL_ACQUISITION_STEP_LOG_BYTES_OBSERVED_HOLD',
        'ORIGINAL_OTHER_STEP_LOG_BYTES_OBSERVED_HOLD') else 1


if __name__ == '__main__':
    raise SystemExit(main())
