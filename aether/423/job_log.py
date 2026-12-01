#!/usr/bin/env python3
"""AETHER-423: bind complete bounded job log to a source-pinned first-failure receipt.
No regex-only log observation can grant an algorithmic or historical PASS.
"""
import argparse
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

API = 'https://api.github.com/repos/DavidWise01/oasis/actions'
MAX_LOG = 8 * 1024 * 1024
HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
ALLOWED_STEPS = {'Run original source-pinned historical phase',
                 'Preserve this exact phase result regardless of PASS or HOLD',
                 'Preserve custody and physical HOLD',
                 'Set up job', 'Complete job', 'Run actions/checkout@v4'}

def require(value, code):
    if not value:
        raise ValueError(code)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def ensure_hold(value):
    require(type(value) is dict and all(type(value.get(key)) is type(expected)
            and value.get(key) == expected for key, expected in HOLD.items()),
            'AUTHORITY_FORK')

def fetch(url, loader=None):
    require(type(url) is str and url.startswith(API + '/'), 'API_URL_NOT_ALLOWED')
    if loader is not None:
        raw = loader(url)
    else:
        headers = {'Accept':'application/vnd.github+json', 'User-Agent':'AETHER-423-RS',
                   'X-GitHub-Api-Version':'2022-11-28'}
        if os.getenv('GITHUB_TOKEN'):
            headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
        class SafeRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                require(newurl.startswith('https://'), 'REDIRECT_NOT_HTTPS')
                redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
                require(redirected is not None, 'REDIRECT_BLOCKED')
                redirected.remove_header('Authorization')
                redirected.remove_unredirected_header('Authorization')
                return redirected
        opener = urllib.request.build_opener(SafeRedirect())
        with opener.open(urllib.request.Request(url, headers=headers), timeout=20) as response:
            require(response.status == 200, 'HTTP_STATUS')
            raw = response.read(MAX_LOG + 1)
    require(type(raw) is bytes and 0 < len(raw) <= MAX_LOG, 'LOG_BYTES_BOUND')
    return raw

def json_api(url, loader=None):
    raw = fetch(url, loader)
    require(len(raw) <= 1048576, 'JSON_RESPONSE_BOUND')
    try:
        result = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise ValueError('API_INVALID_JSON') from exc
    require(type(result) is dict, 'API_JSON_OBJECT')
    return result

def classify(receipt, job, raw):
    ensure_hold(receipt)
    require(receipt.get('classification') == 'FIRST_UNRESOLVED_JOB_TRIAGED_HOLD',
            'SOURCE_NOT_JOB_TRIAGED')
    require(receipt.get('diagnosis') == 'OBSERVED_FAILING_STEP_REQUIRES_LOG_REPLAY',
            'FAILURE_NOT_OBSERVED')
    phase = receipt.get('phase')
    run_id = receipt.get('source_run_id')
    attempt = receipt.get('source_run_attempt')
    job_id = receipt.get('job_id')
    require(type(phase) is int and 405 <= phase <= 417 and
            all(type(x) is int and x > 0 for x in (run_id, attempt, job_id)),
            'SOURCE_IDENTIFIERS')
    require(type(job) is dict and job.get('id') == job_id and
            job.get('run_id') == run_id and
            job.get('run_attempt') == attempt and
            job.get('name') == f'historical-matrix ({phase})' and
            job.get('status') == 'completed' and
            job.get('conclusion') in ('failure','cancelled','timed_out'), 'JOB_IDENTITY_FORK')
    steps = job.get('steps')
    require(type(steps) is list and 0 < len(steps) <= 50, 'STEPS_UNAVAILABLE')
    failures = [step for step in steps if type(step) is dict and
                step.get('conclusion') in ('failure', 'cancelled')]
    require(bool(failures), 'NO_FAILED_STEP')
    first = failures[0]
    asserted = receipt.get('first_nonpassing_step')
    require(type(asserted) is dict and asserted.get('name') == first.get('name') and
            asserted.get('number') == first.get('number') and
            asserted.get('conclusion') == first.get('conclusion'), 'FAILED_STEP_FORK')
    require(type(raw) is bytes and 0 < len(raw) <= MAX_LOG, 'LOG_BYTES_BOUND')
    # No log snippet or inferred substring decides cryptographic root cause.
    return {**HOLD, 'classification':'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD',
            'phase':phase,'source_run_id':run_id,'source_run_attempt':attempt,
            'source_job_id':job_id, 'first_failed_step':first['name'],
            'first_failed_step_number':first['number'],
            'first_failed_step_conclusion':first['conclusion'],
            'complete_received_log_bytes':len(raw),'complete_received_log_sha256':digest(raw),
            'failure_reproduced':False,
            'limitations':['RECEIVED_JOB_LOG_NOT_PROOF_OF_CRYPTOGRAPHIC_ROOT_CAUSE',
                           'GITHUB_CUSTODY_NOT_INDEPENDENT_HISTORICAL_EVIDENCE']}

def assess(receipt, job_loader=None, log_loader=None):
    try:
        ensure_hold(receipt)
        if receipt.get('classification') != 'FIRST_UNRESOLVED_JOB_TRIAGED_HOLD':
            return {**HOLD, 'classification':'SOURCE_JOB_NOT_OBSERVED_HOLD'}
        job_id = receipt.get('job_id')
        require(type(job_id) is int and job_id > 0, 'JOB_ID')
        job = json_api(API+'/jobs/'+str(job_id), job_loader)
        log = fetch(API+'/jobs/'+str(job_id)+'/logs',log_loader)
        return classify(receipt, job, log)
    except (ValueError, TypeError, AttributeError, KeyError, OSError,
            urllib.error.URLError) as exc:
        return {**HOLD, 'classification':'AETHER423_LOG_QUARANTINE_HOLD',
                'reason':str(exc)[:160]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--triage', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.triage is None:
        result = {**HOLD, 'classification':'TRIAGE_RECEIPT_NOT_OBSERVED_HOLD'}
    else:
        source = args.triage.read_bytes()
        require(0 < len(source) <= 65536, 'SOURCE_BOUND')
        result = assess(json.loads(source))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    require(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    content = json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n'
    with args.out.open('xb') as output:
        output.write(content)
        output.flush()
        os.fsync(output.fileno())
    require(args.out.read_bytes() == content,'OUTPUT_READBACK')
    print(json.dumps({'classification':result['classification'],
                      'receipt_sha256':digest(content)}))
    return 0 if result['classification'] == 'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD' else 1

if __name__ == '__main__':
    raise SystemExit(main())
