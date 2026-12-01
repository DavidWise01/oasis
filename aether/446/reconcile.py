"""AETHER-446: independently-in-time reread the original AETHER-444 ZIP.

This comparison remains inside GitHub's single custody domain.
"""
import argparse
import hashlib
import io
import json
import os
import sys
import urllib.error
import zipfile
from pathlib import Path

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
PIN_445 = 'e7f0fc8d282d493882e82d5f33af2f86cb04dd8c'
WORKFLOW_445 = '.github/workflows/aether445-diagnostic-receipt.yml'
JOB_445 = 'source-diagnostic-receipt'
ARTIFACT_445 = 'aether445-original444-diagnostic-receipt-hold'
ALLOWED_445 = {'ARCHIVED_444_BLOCKER_REPORTED_HOLD', 'ARCHIVED_444_METADATA_ONLY_REPORTED_HOLD'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def governance(record):
    return type(record) is dict and all(type(record.get(k)) is type(v) and record[k] == v
                                         for k, v in HOLD.items())


def unpack(raw):
    require(type(raw) is bytes and 0 < len(raw) <= 1048576, 'SOURCE_445_ZIP_BOUND')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            require(len(entries) == 1, 'SOURCE_445_ZIP_MEMBERS')
            f = entries[0]
            require(f.filename in ('diagnostic.json', 'aether445-output/diagnostic.json')
                    and not f.is_dir() and 0 < f.file_size <= 65536 and
                    (f.external_attr >> 16) & 0o170000 != 0o120000,
                    'SOURCE_445_ZIP_ENTRY')
            body = archive.read(f)
    except (OSError, RuntimeError, zipfile.BadZipFile) as error:
        raise ValueError('SOURCE_445_ZIP_CORRUPT') from error
    require(0 < len(body) <= 65536, 'SOURCE_445_JSON_BOUND')
    record = json.loads(body)
    require(governance(record), 'SOURCE_445_AUTHORITY_FORK')
    return body, record


def verify(run445, job445, artifact445, zip445, fresh444):
    require(type(run445) is dict and type(run445.get('id')) is int and run445['id'] > 0
            and type(run445.get('run_attempt')) is int and run445['run_attempt'] > 0
            and run445.get('head_sha') == PIN_445 and run445.get('status') == 'completed'
            and run445.get('path') in (WORKFLOW_445, WORKFLOW_445+'@refs/heads/main'),
            'SOURCE_445_RUN_FORK')
    require(type(job445) is dict and type(job445.get('id')) is int and job445['id'] > 0
            and job445.get('run_id') == run445['id']
            and job445.get('run_attempt') == run445['run_attempt']
            and job445.get('name') == JOB_445 and job445.get('status') == 'completed'
            and job445.get('conclusion') in ('success', 'failure'), 'SOURCE_445_JOB_FORK')
    require(type(artifact445) is dict and type(artifact445.get('id')) is int
            and artifact445['id'] > 0 and artifact445.get('name') == ARTIFACT_445
            and artifact445.get('expired') is False
            and type(artifact445.get('workflow_run')) is dict
            and artifact445['workflow_run'].get('id') == run445['id'], 'SOURCE_445_ARTIFACT_FORK')
    body, prior = unpack(zip445)
    require(prior.get('classification') in ALLOWED_445, 'SOURCE_445_NOT_QUALIFIED')
    require(governance(fresh444), 'FRESH_444_AUTHORITY_FORK')
    require(fresh444.get('classification') == prior['classification'],
            'FRESH_444_CLASSIFICATION_DIVERGED')
    for key in ('source_444_run_id', 'source_444_run_attempt', 'source_444_job_id',
                'source_444_artifact_id'):
        require(type(prior.get(key)) is int and prior[key] > 0 and
                type(fresh444.get(key)) is int and prior[key] == fresh444[key],
                'ORIGINAL_444_IDENTITY_DIVERGED')
    for key in ('original_zip_sha256', 'original_json_sha256'):
        require(type(prior.get(key)) is str and len(prior[key]) == 64
                and all(c in '0123456789abcdef' for c in prior[key])
                and prior[key] == fresh444.get(key), 'ORIGINAL_444_BYTES_DIVERGED')
    require(prior.get('inner_classification') == fresh444.get('inner_classification'),
            'ORIGINAL_444_INNER_CLASSIFICATION_DIVERGED')
    return {**HOLD,
            'classification': 'GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD',
            'source_445_run_id': run445['id'], 'source_445_run_attempt': run445['run_attempt'],
            'source_445_job_id': job445['id'], 'source_445_artifact_id': artifact445['id'],
            'original_445_zip_sha256': digest(zip445), 'original_445_member_sha256': digest(body),
            'source_444_run_id': prior['source_444_run_id'],
            'original_444_zip_sha256': prior['original_zip_sha256'],
            'original_444_json_sha256': prior['original_json_sha256'],
            'distinct_custody_domains': 1, 'independent_original_444_custody': False}


def assess(run445=None, job445=None, artifact445=None, zip445=None, fresh444=None):
    if run445 is None:
        return {**HOLD, 'classification': 'SOURCE_445_RUN_UNOBSERVED_HOLD'}
    if any(x is None for x in (job445, artifact445, zip445)):
        return {**HOLD, 'classification': 'SOURCE_445_ARCHIVE_UNOBSERVED_HOLD'}
    if fresh444 is None:
        return {**HOLD, 'classification': 'ORIGINAL_444_FRESH_BYTES_UNOBSERVED_HOLD'}
    try:
        return verify(run445, job445, artifact445, zip445, fresh444)
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        return {**HOLD, 'classification': 'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD',
                'reason': str(error)[:120]}


def live(run_id=None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '445'))
    import diagnostic_receipt as old
    if run_id is None:
        page = old.api('/workflows/aether445-diagnostic-receipt.yml/runs?head_sha='+PIN_445+'&per_page=100')
        rows = page.get('workflow_runs')
        require(type(rows) is list and type(page.get('total_count')) is int and
                page['total_count'] == len(rows) <= 100, '445_RUN_PAGINATION')
        rows = [r for r in rows if type(r) is dict and r.get('head_sha') == PIN_445]
        require(len(rows) == 1 and type(rows[0].get('id')) is int, '445_RUN_NOT_UNIQUE')
        run_id = rows[0]['id']
    require(type(run_id) is int and run_id > 0, 'RUN_ID_INPUT')
    run = old.api('/runs/'+str(run_id))
    attempt = run.get('run_attempt')
    require(type(attempt) is int and attempt > 0, '445_ATTEMPT')
    jobs = old.api('/runs/'+str(run_id)+'/attempts/'+str(attempt)+'/jobs?per_page=100')
    arts = old.api('/runs/'+str(run_id)+'/artifacts?per_page=100')
    require(type(jobs.get('jobs')) is list and type(jobs.get('total_count')) is int and
            jobs['total_count'] == len(jobs['jobs']) <= 100 and
            type(arts.get('artifacts')) is list and type(arts.get('total_count')) is int and
            arts['total_count'] == len(arts['artifacts']) <= 100, '445_API_PAGINATION')
    j = [v for v in jobs['jobs'] if type(v) is dict and v.get('name') == JOB_445]
    a = [v for v in arts['artifacts'] if type(v) is dict and v.get('name') == ARTIFACT_445]
    require(len(j) == len(a) == 1, '445_JOB_ARTIFACT_NOT_UNIQUE')
    zip_bytes = old.fetch('/artifacts/'+str(a[0]['id'])+'/zip')
    _, record = unpack(zip_bytes)
    source_run = record.get('source_444_run_id')
    require(type(source_run) is int and source_run > 0, '444_SOURCE_ID_UNQUALIFIED')
    fresh = old.live(source_run)
    return verify(run, j[0], a[0], zip_bytes, fresh)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-445', type=int)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = live(args.run_445)
    except (ValueError, TypeError, OSError, urllib.error.URLError) as exc:
        result = {**HOLD, 'classification': 'LIVE_ORIGINAL_REACQUISITION_UNAVAILABLE_HOLD',
                  'error_type': type(exc).__name__}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    require(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode()+b'\n'
    with args.out.open('xb') as output:
        output.write(raw); output.flush(); os.fsync(output.fileno())
    require(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'], 'sha256': digest(raw)}))
    return 0 if result['classification'] == 'GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD' else 1

if __name__ == '__main__':
    raise SystemExit(main())
