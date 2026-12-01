#!/usr/bin/env python3
"""AETHER-429: prospective Actions registration and exact-run admission probe.

A successful source commit is NOT workflow registration or a hosted run.
Every observed fact is limited to one GitHub custody domain. Prior phases remain frozen.
"""
import argparse
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

REPO = 'DavidWise01/oasis'
API = 'https://api.github.com/repos/' + REPO + '/actions'
TARGETS = {
    '427': {'filename': 'aether427-runtime.yml',
            'source_commit': '32c095cbede3daa6da5f7592a6497f1fba48f764'},
    '428': {'filename': 'aether428-runtime-reconcile.yml',
            'source_commit': '9687310bd398127463648b8f5d1cab1aa6f5aced'},
}
HOLD = {'operational_authority': 'HOLD', 'physical_act_allowed': False,
        'physical_qualification_percent': 0, 'independent_custody_verified': False,
        'trusted_timestamp_verified': False, 'historical_finality_verified': False}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def get_json(path, loader=None):
    need(type(path) is str and path.startswith('/'), 'PATH_INVALID')
    url = API + path
    if loader is None:
        headers = {'Accept': 'application/vnd.github+json',
                   'User-Agent': 'AETHER-429-RS', 'X-GitHub-Api-Version': '2022-11-28'}
        if os.environ.get('GITHUB_TOKEN'):
            headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as response:
            need(response.status == 200, 'HTTP_STATUS_' + str(response.status))
            raw = response.read(1048577)
    else:
        raw = loader(url)
    need(type(raw) is bytes and 0 < len(raw) <= 1048576, 'API_RESPONSE_BOUND')
    result = json.loads(raw)
    need(type(result) is dict, 'API_JSON_OBJECT')
    return result


def audit_one(phase, loader=None):
    need(phase in TARGETS, 'UNKNOWN_TARGET')
    wanted = TARGETS[phase]
    expected_path = '.github/workflows/' + wanted['filename']
    try:
        workflow = get_json('/workflows/' + wanted['filename'], loader)
    except urllib.error.HTTPError as exc:
        # Never infer registration status from a 404: access controls can obscure it.
        return {'phase': phase, 'classification': 'REGISTRATION_HTTP_UNKNOWN_HOLD',
                'http_code': exc.code}
    need(type(workflow.get('id')) is int and workflow['id'] > 0, 'WORKFLOW_ID')
    need(workflow.get('path') == expected_path, 'WORKFLOW_PATH_FORK')
    need(workflow.get('state') in ('active', 'disabled_manually',
         'disabled_inactivity', 'disabled_fork'), 'WORKFLOW_STATE_UNEXPECTED')
    result = {'phase': phase, 'workflow_id': workflow['id'],
              'workflow_state': workflow['state'],
              'classification': 'WORKFLOW_REGISTERED_NO_RUN_OBSERVED_HOLD'}
    # Even a disabled workflow can have earlier runs: query its exact numeric ID.
    runs = get_json('/workflows/' + str(workflow['id']) + '/runs?per_page=100', loader)
    entries = runs.get('workflow_runs')
    need(type(entries) is list and type(runs.get('total_count')) is int and
         0 <= runs['total_count'] == len(entries) <= 100, 'RUN_PAGE_NOT_EXHAUSTIVE')
    matched = []
    for r in entries:
        need(type(r) is dict, 'RUN_SCHEMA')
        if r.get('head_sha') != wanted['source_commit']:
            continue
        need(type(r.get('id')) is int and r['id'] > 0 and
             type(r.get('run_attempt')) is int and r['run_attempt'] > 0,
             'EXACT_RUN_IDENTITY')
        need(r.get('workflow_id') == workflow['id'] and
             r.get('event') in ('push', 'workflow_dispatch'), 'EXACT_RUN_PROVENANCE')
        need(r.get('path') in (expected_path, expected_path + '@refs/heads/main'),
             'EXACT_RUN_WORKFLOW_PATH')
        matched.append(r)
    if not matched:
        return result
    need(len(matched) == 1, 'MULTIPLE_EXACT_COMMIT_RUNS_REQUIRE_DISAMBIGUATION')
    run = matched[0]
    result.update({'run_id': run['id'], 'run_attempt': run['run_attempt'],
                   'run_status': run.get('status'), 'run_conclusion': run.get('conclusion'),
                   'classification': 'EXACT_COMMIT_RUN_OBSERVED_HOLD'})
    return result


def assess(phase, loader=None):
    try:
        return {**HOLD, **audit_one(phase, loader)}
    except urllib.error.HTTPError as exc:
        return {**HOLD, 'phase': phase, 'classification': 'ACTIONS_API_HTTP_UNKNOWN_HOLD',
                'http_code': exc.code}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {**HOLD, 'phase': phase, 'classification': 'ACTIONS_API_UNREACHABLE_HOLD',
                'error_type': type(exc).__name__}
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return {**HOLD, 'phase': phase, 'classification': 'REGISTRATION_EVIDENCE_QUARANTINE_HOLD',
                'reason': str(exc)[:120]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    observations = [assess(phase) for phase in sorted(TARGETS)]
    result = {**HOLD, 'schema': 'AETHER-429/registration-v1',
              'targets': observations, 'actual_run_observed': any(
                  x.get('classification') == 'EXACT_COMMIT_RUN_OBSERVED_HOLD'
                  for x in observations)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    need(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    need(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': [x['classification'] for x in observations],
                      'receipt_sha256': hashlib.sha256(raw).hexdigest()}))
    return 0 if result['actual_run_observed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
