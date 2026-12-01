#!/usr/bin/env python3
"""AETHER-441: reconcile genuine AETHER-440 run, receipt ZIP, and original job log.

A job-origin receipt and GitHub API metadata share one custody domain.  This does
not qualify an independently held witness, trustworthy time, or physical action.
"""
import argparse
import hashlib
import io
import json
import os
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '440'))
import instrumented_step as source

HOLD = source.HOLD
API = 'https://api.github.com/repos/DavidWise01/oasis/actions'
PINNED_COMMIT = '28e82cf944367ae3fe99209612f9eb107377b521'
WORKFLOW = '.github/workflows/aether440-instrumented.yml'
JOB_NAME = 'instrumented-replay'
ARTIFACT_NAME = 'aether440-prospective-marked-step-hold'
MAX_ZIP = 1024 * 1024
MAX_JSON = 65536
MAX_LOG = source.MAX_LOG


def require(ok, code):
    if not ok:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_receipt(archive):
    require(type(archive) is bytes and 0 < len(archive) <= MAX_ZIP, 'ARCHIVE_BOUND')
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            entries = z.infolist()
            require(len(entries) == 1, 'ARCHIVE_ENTRY_COUNT')
            member = entries[0]
            require(member.filename in ('step.json', 'aether440-output/step.json'),
                    'ARCHIVE_MEMBER_NAME')
            require(not member.is_dir() and 0 < member.file_size <= MAX_JSON,
                    'ARCHIVE_MEMBER_BOUND')
            require((member.external_attr >> 16) & 0o170000 != 0o120000,
                    'ARCHIVE_SYMLINK')
            raw = z.read(member)
    except (zipfile.BadZipFile, RuntimeError, OSError) as error:
        raise ValueError('ARCHIVE_CORRUPTION') from error
    require(0 < len(raw) <= MAX_JSON, 'RECEIPT_RAW_BOUND')
    try:
        receipt = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise ValueError('RECEIPT_JSON') from error
    require(type(receipt) is dict, 'RECEIPT_OBJECT')
    return raw, receipt


def verify(run, jobs, artifacts, archive, log):
    require(type(run) is dict and type(run.get('id')) is int and run['id'] > 0,
            'RUN_ID')
    require(type(run.get('run_attempt')) is int and run['run_attempt'] > 0,
            'RUN_ATTEMPT')
    require(run.get('head_sha') == PINNED_COMMIT and
            run.get('path') in (WORKFLOW, WORKFLOW + '@refs/heads/main') and
            run.get('status') == 'completed' and
            run.get('event') in ('push', 'workflow_dispatch'), 'RUN_SOURCE_FORK')
    require(type(jobs) is list and len(jobs) == 1, 'JOB_NOT_UNIQUE')
    job = jobs[0]
    require(type(job) is dict and type(job.get('id')) is int and job['id'] > 0 and
            job.get('name') == JOB_NAME and job.get('run_id') == run['id'] and
            job.get('run_attempt') == run['run_attempt'] and
            job.get('status') == 'completed' and
            job.get('conclusion') in ('success', 'failure'), 'JOB_IDENTITY_FORK')
    require(type(artifacts) is list and len(artifacts) == 1, 'ARTIFACT_NOT_UNIQUE')
    artifact = artifacts[0]
    require(type(artifact) is dict and type(artifact.get('id')) is int and
            artifact['id'] > 0 and artifact.get('name') == ARTIFACT_NAME and
            artifact.get('expired') is False and
            type(artifact.get('workflow_run')) is dict and
            artifact['workflow_run'].get('id') == run['id'], 'ARTIFACT_IDENTITY_FORK')
    require(type(log) is bytes and 0 < len(log) <= MAX_LOG, 'JOB_LOG_BOUND')
    receipt_bytes, receipt = read_receipt(archive)
    context = receipt.get('context')
    require(type(context) is dict and
            context.get('run_id') == run['id'] and
            context.get('attempt') == run['run_attempt'] and
            context.get('commit') == PINNED_COMMIT and
            context.get('job') == JOB_NAME, 'RECEIPT_CONTEXT_FORK')
    # The original frozen parser handles exact run-specific BEGIN/END markers,
    # SHA-256 and count of the isolated replay bytes, and exit-code consistency.
    observed = source.isolate(log, receipt)
    require(observed['classification'] == 'PROSPECTIVE_MARKED_STEP_BYTES_CORRELATED_HOLD',
            'MARKER_NOT_ADMITTED')
    return {**HOLD,
            'classification': 'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD',
            'source_run_id': run['id'],
            'source_run_attempt': run['run_attempt'],
            'source_job_id': job['id'],
            'source_artifact_id': artifact['id'],
            'job_conclusion': job['conclusion'],
            'replay_exit_code': observed['exit_code'],
            'original_job_log_sha256': digest(log),
            'original_job_log_bytes': len(log),
            'archive_sha256': digest(archive),
            'receipt_sha256': digest(receipt_bytes),
            'isolated_replay_sha256': observed['output_sha256'],
            'isolated_replay_bytes': observed['output_bytes'],
            'historical_434_step_isolation_verified': False,
            'independent_log_custody_verified': False,
            'artifact_attempt_independently_verified': False}


def assess(run=None, jobs=None, artifacts=None, archive=None, log=None):
    if run is None:
        return {**HOLD, 'classification': 'HOSTED_440_RUN_UNOBSERVED_HOLD'}
    if jobs is None:
        return {**HOLD, 'classification': 'HOSTED_440_JOB_UNOBSERVED_HOLD'}
    if artifacts is None or archive is None:
        return {**HOLD, 'classification': 'HOSTED_440_ARTIFACT_UNOBSERVED_HOLD'}
    if log is None:
        return {**HOLD, 'classification': 'HOSTED_440_JOB_LOG_UNOBSERVED_HOLD'}
    try:
        return verify(run, jobs, artifacts, archive, log)
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        return {**HOLD, 'classification': 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD',
                'reason': str(error)[:120]}


def fetch(path, bound=MAX_ZIP):
    require(type(path) is str and path.startswith('/') and '://' not in path,
            'API_PATH')
    headers = {'Accept': 'application/vnd.github+json',
               'X-GitHub-Api-Version': '2022-11-28',
               'User-Agent': 'AETHER-441-RS'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']

    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            require(newurl.startswith('https://'), 'NONHTTPS_REDIRECT')
            moved = super().redirect_request(req, fp, code, msg, headers, newurl)
            if moved is not None:
                moved.remove_header('Authorization')
                moved.remove_unredirected_header('Authorization')
            return moved

    with urllib.request.build_opener(Redirect()).open(
            urllib.request.Request(API + path, headers=headers), timeout=20) as resp:
        raw = resp.read(bound + 1)
    require(0 < len(raw) <= bound, 'HTTP_RESPONSE_BOUND')
    return raw


def get(path):
    obj = json.loads(fetch(path))
    require(type(obj) is dict, 'API_JSON_OBJECT')
    return obj


def discover():
    path = '/workflows/aether440-instrumented.yml/runs?head_sha=' + PINNED_COMMIT + '&per_page=100'
    page = get(path)
    records = page.get('workflow_runs')
    require(type(records) is list and type(page.get('total_count')) is int and
            page['total_count'] == len(records) <= 100, 'RUN_PAGE_INCOMPLETE')
    matches = [r for r in records if type(r) is dict and
               r.get('head_sha') == PINNED_COMMIT]
    require(len(matches) == 1 and type(matches[0].get('id')) is int and
            matches[0]['id'] > 0, 'RUN_ID_NOT_UNIQUE')
    return matches[0]['id']


def live(run_id):
    require(type(run_id) is int and run_id > 0, 'RUN_ID_INPUT')
    run = get('/runs/' + str(run_id))
    attempt = run.get('run_attempt')
    require(type(attempt) is int and attempt > 0, 'API_ATTEMPT')
    jobpage = get('/runs/' + str(run_id) + '/attempts/' + str(attempt) + '/jobs?per_page=100')
    artpage = get('/runs/' + str(run_id) + '/artifacts?per_page=100')
    require(type(jobpage.get('jobs')) is list and type(jobpage.get('total_count')) is int and
            jobpage['total_count'] == len(jobpage['jobs']) <= 100 and
            type(artpage.get('artifacts')) is list and type(artpage.get('total_count')) is int and
            artpage['total_count'] == len(artpage['artifacts']) <= 100, 'API_PAGE_INCOMPLETE')
    jobs = [j for j in jobpage['jobs'] if type(j) is dict and j.get('name') == JOB_NAME]
    artifacts = [a for a in artpage['artifacts'] if type(a) is dict and
                 a.get('name') == ARTIFACT_NAME]
    require(len(jobs) == len(artifacts) == 1, 'API_EVIDENCE_NOT_UNIQUE')
    archive = fetch('/artifacts/' + str(artifacts[0]['id']) + '/zip', MAX_ZIP)
    log = fetch('/jobs/' + str(jobs[0]['id']) + '/logs', MAX_LOG)
    return verify(run, jobs, artifacts, archive, log)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = live(args.run_id if args.run_id is not None else discover())
    except (ValueError, TypeError, OSError, urllib.error.URLError) as error:
        result = {**HOLD, 'classification': 'LIVE_440_ACQUISITION_UNAVAILABLE_HOLD',
                  'error_type': type(error).__name__}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    require(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    require(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'],
                      'receipt_sha256': digest(raw)}))
    return 0 if result['classification'] == 'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD' else 1


if __name__ == '__main__':
    raise SystemExit(main())
