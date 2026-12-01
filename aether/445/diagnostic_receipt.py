"""AETHER-445-RS: bounded original 444 diagnostic receipt acquisition; HOLD only."""
import hashlib
import io
import json
import os
import urllib.error
import urllib.request
import zipfile

SOURCE_COMMIT = 'ef2d92477f4d311b58d0c754538ac65e685d0ae4'
WORKFLOW = '.github/workflows/aether444-blocker.yml'
JOB = 'first-blocker'
ARTIFACT = 'aether444-original-hosted-blocker-hold'
API = 'https://api.github.com/repos/DavidWise01/oasis/actions'
HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
KNOWN = {'REGISTRATION_HTTP_UNAVAILABLE_HOLD', 'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD',
         'REGISTRATION_IDENTITY_FORK_HOLD', 'WORKFLOW_NOT_ACTIVE_HOLD',
         'RUN_LIST_HTTP_UNAVAILABLE_HOLD', 'RUN_LIST_TRANSPORT_UNAVAILABLE_HOLD',
         'RUN_PAGE_INCOMPLETE_HOLD', 'EXACT_PINNED_RUN_NOT_OBSERVED_HOLD',
         'MULTIPLE_PINNED_RUNS_HOLD', 'RUN_IDENTITY_FORK_HOLD',
         'PINNED_RUN_NOT_COMPLETED_HOLD', 'JOB_LIST_HTTP_UNAVAILABLE_HOLD',
         'JOB_LIST_TRANSPORT_UNAVAILABLE_HOLD', 'JOB_PAGE_INCOMPLETE_HOLD',
         'EXACT_JOB_NOT_UNIQUE_HOLD', 'JOB_IDENTITY_FORK_HOLD',
         'PINNED_JOB_NOT_COMPLETED_HOLD', 'FAILED_JOB_STEPS_NOT_OBSERVED_HOLD',
         'FAILED_JOB_FIRST_STEP_UNQUALIFIED_HOLD',
         'ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD',
         'ARTIFACT_LIST_HTTP_UNAVAILABLE_HOLD',
         'ARTIFACT_LIST_TRANSPORT_UNAVAILABLE_HOLD',
         'ARTIFACT_PAGE_INCOMPLETE_HOLD', 'ORIGINAL_ARTIFACT_NOT_UNIQUE_HOLD',
         'ARTIFACT_IDENTITY_FORK_HOLD',
         'EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD',
         'DIAGNOSTIC_READBACK_UNAVAILABLE_HOLD'}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode_zip(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 1048576, 'ZIP_SIZE')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries = z.infolist()
            need(len(entries) == 1, 'ZIP_MEMBERS')
            entry = entries[0]
            need(entry.filename in ('blocker.json', 'aether444-output/blocker.json') and
                 not entry.is_dir() and 0 < entry.file_size <= 65536, 'ZIP_MEMBER_IDENTITY')
            need((entry.external_attr >> 16) & 0o170000 != 0o120000, 'ZIP_SYMLINK')
            body = z.read(entry)
    except (zipfile.BadZipFile, RuntimeError, OSError) as e:
        raise ValueError('BAD_ZIP') from e
    need(0 < len(body) <= 65536, 'JSON_SIZE')
    record = json.loads(body)
    need(type(record) is dict, 'JSON_TYPE')
    return body, record


def verify(run, job, artifact, raw):
    need(type(run) is dict and type(run.get('id')) is int and run['id'] > 0 and
         type(run.get('run_attempt')) is int and run['run_attempt'] > 0 and
         run.get('head_sha') == SOURCE_COMMIT and run.get('status') == 'completed' and
         run.get('path') in (WORKFLOW, WORKFLOW + '@refs/heads/main'), 'SOURCE_RUN_FORK')
    need(type(job) is dict and type(job.get('id')) is int and job['id'] > 0 and
         job.get('run_id') == run['id'] and job.get('run_attempt') == run['run_attempt'] and
         job.get('name') == JOB and job.get('status') == 'completed' and
         job.get('conclusion') in ('success', 'failure'), 'SOURCE_JOB_FORK')
    need(type(artifact) is dict and type(artifact.get('id')) is int and artifact['id'] > 0 and
         artifact.get('name') == ARTIFACT and artifact.get('expired') is False and
         type(artifact.get('workflow_run')) is dict and
         artifact['workflow_run'].get('id') == run['id'], 'SOURCE_ARTIFACT_FORK')
    body, record = decode_zip(raw)
    need(record.get('classification') in KNOWN and
         all(type(record.get(k)) is type(v) and record[k] == v for k, v in HOLD.items()),
         'INNER_DIAGNOSTIC_FORK')
    classification = ('ARCHIVED_444_BLOCKER_REPORTED_HOLD' if
                      record['classification'] != 'EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD'
                      else 'ARCHIVED_444_METADATA_ONLY_REPORTED_HOLD')
    return {**HOLD, 'classification': classification,
            'source_444_run_id':run['id'], 'source_444_run_attempt':run['run_attempt'],
            'source_444_job_id':job['id'], 'source_444_artifact_id':artifact['id'],
            'source_job_conclusion':job['conclusion'],
            'original_zip_sha256':sha(raw), 'original_json_sha256':sha(body),
            'inner_classification':record['classification'],
            'inner_443_assertion_independently_verified':False,
            'independent_artifact_custody_verified':False}


def assess(run=None, job=None, artifact=None, raw=None):
    if run is None:
        return {**HOLD, 'classification':'ORIGINAL_444_RUN_UNOBSERVED_HOLD'}
    if job is None or artifact is None or raw is None:
        return {**HOLD, 'classification':'ORIGINAL_444_ARTIFACT_BYTES_UNOBSERVED_HOLD'}
    try:
        return verify(run, job, artifact, raw)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return {**HOLD, 'classification':'AETHER445_ARCHIVE_QUARANTINE_HOLD',
                'reason':str(exc)[:110]}


def fetch(path, cap=1048576):
    need(path.startswith('/') and '://' not in path, 'API_PATH')
    headers={'Accept':'application/vnd.github+json', 'User-Agent':'AETHER-445-RS',
             'X-GitHub-Api-Version':'2022-11-28'}
    if os.getenv('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    class NoCredentialRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, redirect_headers, newurl):
            need(newurl.startswith('https://'), 'REDIRECT_NOT_HTTPS')
            target=super().redirect_request(req, fp, code, msg, redirect_headers, newurl)
            if target is not None:
                target.remove_header('Authorization')
                target.remove_unredirected_header('Authorization')
            return target
    with urllib.request.build_opener(NoCredentialRedirect()).open(
            urllib.request.Request(API+path, headers=headers), timeout=20) as response:
        raw=response.read(cap+1)
    need(0<len(raw)<=cap,'API_RESPONSE_BOUND')
    return raw


def api(path):
    data=json.loads(fetch(path))
    need(type(data) is dict,'API_OBJECT')
    return data


def live(run_id):
    need(type(run_id) is int and run_id>0,'RUN_INPUT')
    run=api('/runs/'+str(run_id))
    attempt=run.get('run_attempt')
    need(type(attempt) is int and attempt>0,'API_ATTEMPT')
    jobs=api('/runs/'+str(run_id)+'/attempts/'+str(attempt)+'/jobs?per_page=100')
    arts=api('/runs/'+str(run_id)+'/artifacts?per_page=100')
    need(type(jobs.get('jobs')) is list and type(jobs.get('total_count')) is int and
         jobs['total_count']==len(jobs['jobs'])<=100 and
         type(arts.get('artifacts')) is list and type(arts.get('total_count')) is int and
         arts['total_count']==len(arts['artifacts'])<=100, 'API_PAGINATION')
    matched_jobs=[j for j in jobs['jobs'] if type(j) is dict and j.get('name')==JOB]
    matched_arts=[a for a in arts['artifacts'] if type(a) is dict and a.get('name')==ARTIFACT]
    need(len(matched_jobs)==len(matched_arts)==1,'SOURCE_NOT_UNIQUE')
    original=fetch('/artifacts/'+str(matched_arts[0]['id'])+'/zip')
    return verify(run,matched_jobs[0],matched_arts[0],original)


def discover():
    page=api('/workflows/aether444-blocker.yml/runs?head_sha='+SOURCE_COMMIT+'&per_page=100')
    rows=page.get('workflow_runs')
    need(type(rows) is list and type(page.get('total_count')) is int and
         page['total_count']==len(rows)<=100, 'RUN_PAGE')
    matches=[r for r in rows if type(r) is dict and r.get('head_sha')==SOURCE_COMMIT]
    need(len(matches)==1 and type(matches[0].get('id')) is int and matches[0]['id']>0,
         'RUN_NOT_UNIQUE')
    return matches[0]['id']


def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('--run-id',type=int)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    try:
        result=live(args.run_id if args.run_id is not None else discover())
    except (ValueError,TypeError,OSError,urllib.error.URLError) as exc:
        result={**HOLD,'classification':'LIVE_444_ACQUISITION_UNAVAILABLE_HOLD',
                'error_type':type(exc).__name__}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    need(not args.out.is_symlink(),'OUTPUT_SYMLINK')
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n'
    with args.out.open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    need(args.out.read_bytes()==raw,'OUTPUT_READBACK')
    print(json.dumps({'classification':result['classification'],'sha256':sha(raw)}))
    return 0 if result['classification'] in ('ARCHIVED_444_BLOCKER_REPORTED_HOLD','ARCHIVED_444_METADATA_ONLY_REPORTED_HOLD') else 1

if __name__=='__main__':
    raise SystemExit(main())
