"""AETHER-444: exact original AETHER-443 Actions registration and first-blocker receipt."""
import hashlib
import json
import urllib.error
import urllib.request

PIN = 'f88478d8f89f9315877a2bf92cbc8e9d4807d8c0'
WORKFLOW = '.github/workflows/aether443-reacquire.yml'
JOB = 'reacquisition'
ARTIFACT = 'aether443-original-440-reacquisition-hold'
API = 'https://api.github.com/repos/DavidWise01/oasis/actions'
HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)


def classify(fetch):
    """fetch is a read-only function accepting Actions API-relative paths."""
    def read(path, phase):
        try:
            return fetch(path), None
        except urllib.error.HTTPError as exc:
            return None, {**HOLD, 'classification': phase + '_HTTP_UNAVAILABLE_HOLD', 'status_code': exc.code}
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            return None, {**HOLD, 'classification': phase + '_TRANSPORT_UNAVAILABLE_HOLD', 'error_type': type(exc).__name__}
    workflow, failure = read('/workflows/aether443-reacquire.yml', 'REGISTRATION')
    if failure: return failure
    if type(workflow) is not dict or type(workflow.get('id')) is not int or workflow['id'] <= 0 or workflow.get('path') != WORKFLOW:
        return {**HOLD, 'classification': 'REGISTRATION_IDENTITY_FORK_HOLD'}
    core = {**HOLD, 'workflow_id': workflow['id'], 'workflow_state': workflow.get('state')}
    if workflow.get('state') != 'active':
        return {**core, 'classification': 'WORKFLOW_NOT_ACTIVE_HOLD'}
    path = '/workflows/' + str(workflow['id']) + '/runs?head_sha=' + PIN + '&per_page=100'
    page, failure = read(path, 'RUN_LIST')
    if failure: return {**core, **failure}
    if type(page) is not dict or type(page.get('workflow_runs')) is not list or type(page.get('total_count')) is not int or page['total_count'] != len(page['workflow_runs']) or len(page['workflow_runs']) > 100:
        return {**core, 'classification': 'RUN_PAGE_INCOMPLETE_HOLD'}
    runs = [r for r in page['workflow_runs'] if type(r) is dict and r.get('head_sha') == PIN]
    if not runs:
        return {**core, 'classification': 'EXACT_PINNED_RUN_NOT_OBSERVED_HOLD'}
    if len(runs) != 1:
        return {**core, 'classification': 'MULTIPLE_PINNED_RUNS_HOLD', 'count':len(runs)}
    run = runs[0]
    if (type(run.get('id')) is not int or run['id'] <= 0 or type(run.get('run_attempt')) is not int or run['run_attempt'] <= 0 or
        run.get('workflow_id') != workflow['id'] or run.get('path') not in (WORKFLOW, WORKFLOW+'@refs/heads/main')):
        return {**core, 'classification':'RUN_IDENTITY_FORK_HOLD'}
    core.update(run_id=run['id'],run_attempt=run['run_attempt'],run_status=run.get('status'),run_conclusion=run.get('conclusion'))
    if run.get('status') != 'completed':
        return {**core, 'classification':'PINNED_RUN_NOT_COMPLETED_HOLD'}
    jobs, failure = read('/runs/'+str(run['id'])+'/attempts/'+str(run['run_attempt'])+'/jobs?per_page=100','JOB_LIST')
    if failure: return {**core, **failure}
    if type(jobs) is not dict or type(jobs.get('jobs')) is not list or type(jobs.get('total_count')) is not int or jobs['total_count']!=len(jobs['jobs']) or len(jobs['jobs'])>100:
        return {**core,'classification':'JOB_PAGE_INCOMPLETE_HOLD'}
    matches=[j for j in jobs['jobs'] if type(j) is dict and j.get('name')==JOB]
    if len(matches)!=1:
        return {**core,'classification':'EXACT_JOB_NOT_UNIQUE_HOLD'}
    job=matches[0]
    if (type(job.get('id')) is not int or job['id']<=0 or job.get('run_id')!=run['id'] or job.get('run_attempt')!=run['run_attempt']):
        return {**core,'classification':'JOB_IDENTITY_FORK_HOLD'}
    core.update(job_id=job['id'],job_conclusion=job.get('conclusion'))
    if job.get('status')!='completed':
        return {**core,'classification':'PINNED_JOB_NOT_COMPLETED_HOLD'}
    if job.get('conclusion')!='success':
        steps=job.get('steps')
        if type(steps) is not list or len(steps)>100:
            return {**core,'classification':'FAILED_JOB_STEPS_NOT_OBSERVED_HOLD'}
        failed=[s for s in steps if type(s) is dict and s.get('conclusion') in ('failure','cancelled','timed_out')]
        if not failed or type(failed[0].get('number')) is not int or type(failed[0].get('name')) is not str:
            return {**core,'classification':'FAILED_JOB_FIRST_STEP_UNQUALIFIED_HOLD'}
        return {**core,'classification':'ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD',
                'first_step':{'name':failed[0]['name'],'number':failed[0]['number'],'conclusion':failed[0]['conclusion']},
                'log_bytes_observed':False}
    arts, failure=read('/runs/'+str(run['id'])+'/artifacts?per_page=100','ARTIFACT_LIST')
    if failure: return {**core, **failure}
    if type(arts) is not dict or type(arts.get('artifacts')) is not list or type(arts.get('total_count')) is not int or arts['total_count']!=len(arts['artifacts']) or len(arts['artifacts'])>100:
        return {**core,'classification':'ARTIFACT_PAGE_INCOMPLETE_HOLD'}
    matched=[a for a in arts['artifacts'] if type(a) is dict and a.get('name')==ARTIFACT]
    if len(matched)!=1:
        return {**core,'classification':'ORIGINAL_ARTIFACT_NOT_UNIQUE_HOLD'}
    artifact=matched[0]
    if type(artifact.get('id')) is not int or artifact['id']<=0 or artifact.get('expired') is not False or type(artifact.get('workflow_run')) is not dict or artifact['workflow_run'].get('id')!=run['id']:
        return {**core,'classification':'ARTIFACT_IDENTITY_FORK_HOLD'}
    return {**core,'classification':'EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD',
            'artifact_id':artifact['id'],'artifact_bytes_observed':False}


def read_api(path):
    if not path.startswith('/') or '://' in path: raise ValueError('API_PATH')
    import os
    headers={'Accept':'application/vnd.github+json','User-Agent':'AETHER-444-RS','X-GitHub-Api-Version':'2022-11-28'}
    if os.getenv('GITHUB_TOKEN'): headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    with urllib.request.urlopen(urllib.request.Request(API+path,headers=headers),timeout=20) as response:
        raw=response.read(1048577)
    if len(raw)>1048576: raise ValueError('API_RESPONSE_BOUND')
    return json.loads(raw)


def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    try: result=classify(read_api)
    except Exception as exc: result={**HOLD,'classification':'DIAGNOSTIC_READBACK_UNAVAILABLE_HOLD','error_type':type(exc).__name__}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.is_symlink():raise ValueError('OUTPUT_SYMLINK')
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n'
    with a.out.open('xb') as f:f.write(raw)
    print(json.dumps({'classification':result['classification'],'sha256':hashlib.sha256(raw).hexdigest()}))
    return 0 if result['classification'] in ('ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD','EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD') else 1

if __name__=='__main__':raise SystemExit(main())
