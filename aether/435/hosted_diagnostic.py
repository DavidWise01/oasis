#!/usr/bin/env python3
"""AETHER-435: classify exact Actions registration/run/job evidence, fail closed."""
import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

REPO = 'DavidWise01/oasis'
SHA = 'ce2d06a4af321e54cfacdb44cb5a1b2037d0108f'
WORKFLOW = 'aether434-admission.yml'
PATH = '.github/workflows/' + WORKFLOW
JOB = 'prospective-source-admission'
BASE = 'https://api.github.com/repos/' + REPO + '/actions'
HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def observe(get):
    """get(relative_path) -> JSON object; errors retain HTTP/transport identity."""
    try:
        wf = get('/workflows/' + WORKFLOW)
    except urllib.error.HTTPError as ex:
        return {**HOLD, 'classification': 'REGISTRATION_HTTP_UNKNOWN_HOLD', 'http_status': ex.code}
    except (urllib.error.URLError, OSError, TimeoutError) as ex:
        return {**HOLD, 'classification': 'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD', 'error_type': type(ex).__name__}
    try:
        require(type(wf) is dict and type(wf.get('id')) is int and wf['id'] > 0, 'WORKFLOW_IDENTITY')
        require(wf.get('path') == PATH, 'WORKFLOW_PATH_FORK')
        require(wf.get('state') in ('active','disabled_manually','disabled_inactivity','disabled_fork'), 'WORKFLOW_STATE_UNKNOWN')
        evidence = {**HOLD, 'workflow_id': wf['id'], 'workflow_state': wf['state']}
        try:
            page = get('/workflows/' + str(wf['id']) + '/runs?head_sha=' + SHA + '&per_page=100')
        except urllib.error.HTTPError as ex:
            return {**evidence, 'classification':'RUN_LIST_HTTP_UNKNOWN_HOLD', 'http_status':ex.code}
        except (urllib.error.URLError, OSError, TimeoutError) as ex:
            return {**evidence, 'classification':'RUN_LIST_TRANSPORT_UNAVAILABLE_HOLD', 'error_type':type(ex).__name__}
        require(type(page) is dict and type(page.get('total_count')) is int and
                type(page.get('workflow_runs')) is list and page['total_count'] == len(page['workflow_runs']) and
                len(page['workflow_runs']) <= 100, 'INCOMPLETE_RUN_PAGE')
        matches = [r for r in page['workflow_runs'] if type(r) is dict and r.get('head_sha') == SHA]
        if not matches:
            return {**evidence, 'classification':'REGISTERED_EXACT_RUN_UNOBSERVED_HOLD'}
        if len(matches) != 1:
            return {**evidence, 'classification':'MULTIPLE_SOURCE_RUNS_DISAMBIGUATION_HOLD',
                    'matching_run_count':len(matches)}
        run = matches[0]
        require(type(run.get('id')) is int and run['id'] > 0 and
                type(run.get('run_attempt')) is int and run['run_attempt'] > 0 and
                run.get('workflow_id') == wf['id'] and
                run.get('path') in (PATH, PATH + '@refs/heads/main') and
                run.get('event') in ('push','workflow_dispatch'), 'RUN_IDENTITY_FORK')
        evidence.update(run_id=run['id'], run_attempt=run['run_attempt'],
                        run_status=run.get('status'), run_conclusion=run.get('conclusion'))
        try:
            jobs = get('/runs/' + str(run['id']) + '/jobs?per_page=100')
        except urllib.error.HTTPError as ex:
            return {**evidence,'classification':'JOB_LIST_HTTP_UNKNOWN_HOLD','http_status':ex.code}
        except (urllib.error.URLError, OSError, TimeoutError) as ex:
            return {**evidence,'classification':'JOB_LIST_TRANSPORT_UNAVAILABLE_HOLD','error_type':type(ex).__name__}
        require(type(jobs) is dict and type(jobs.get('total_count')) is int and
                type(jobs.get('jobs')) is list and jobs['total_count']==len(jobs['jobs']) and
                len(jobs['jobs']) <= 100,'INCOMPLETE_JOB_PAGE')
        relevant = [j for j in jobs['jobs'] if type(j) is dict and j.get('name') == JOB]
        if len(relevant) != 1:
            return {**evidence,'classification':'EXACT_JOB_NOT_UNIQUELY_OBSERVED_HOLD','matching_jobs':len(relevant)}
        job = relevant[0]
        require(type(job.get('id')) is int and job['id'] > 0 and job.get('run_id') == run['id'] and
                job.get('run_attempt', run['run_attempt']) == run['run_attempt'], 'JOB_IDENTITY_FORK')
        evidence.update(job_id=job['id'],job_status=job.get('status'),job_conclusion=job.get('conclusion'))
        if job.get('status') != 'completed':
            return {**evidence,'classification':'EXACT_JOB_NOT_COMPLETED_HOLD'}
        if job.get('conclusion') != 'success':
            steps = job.get('steps')
            require(type(steps) is list and len(steps) <= 100,'JOB_STEPS_UNAVAILABLE')
            bad = [s for s in steps if type(s) is dict and s.get('conclusion') in ('failure','cancelled','timed_out')]
            if not bad:
                return {**evidence,'classification':'NONPASS_WITHOUT_FAILED_STEP_HOLD'}
            first = bad[0]
            require(type(first.get('number')) is int and type(first.get('name')) is str,'STEP_SCHEMA')
            return {**evidence,'classification':'ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                    'first_nonpassing_step':{'number':first['number'],'name':first['name'],
                                             'conclusion':first.get('conclusion')}}
        return {**evidence,'classification':'EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD',
                'artifact_bytes_verified':False}
    except (ValueError, TypeError, AttributeError, KeyError) as ex:
        return {**HOLD,'classification':'HOSTED_DIAGNOSTIC_QUARANTINE_HOLD','reason':str(ex)[:140]}


def live_get(relative):
    require(relative.startswith('/') and '://' not in relative, 'API_PATH')
    headers={'Accept':'application/vnd.github+json', 'User-Agent':'AETHER-435-RS',
             'X-GitHub-Api-Version':'2022-11-28'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    request=urllib.request.Request(BASE+relative,headers=headers)
    with urllib.request.urlopen(request,timeout=20) as response:
        raw=response.read(1048577)
    require(0 < len(raw) <= 1048576,'API_RESPONSE_BOUND')
    data=json.loads(raw)
    require(type(data) is dict,'API_JSON_OBJECT')
    return data


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=observe(live_get)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    require(not args.output.is_symlink(),'OUTPUT_SYMLINK')
    raw=json.dumps(report,sort_keys=True,separators=(',',':')).encode()+b'\n'
    with args.output.open('xb') as file:
        file.write(raw);file.flush();os.fsync(file.fileno())
    require(args.output.read_bytes()==raw,'OUTPUT_READBACK')
    print(json.dumps({'classification':report['classification'],'sha256':hashlib.sha256(raw).hexdigest()}))
    return 0 if report['classification'] in ('EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD', 'ORIGINAL_FAILED_STEP_OBSERVED_HOLD') else 1

if __name__=='__main__':raise SystemExit(main())
