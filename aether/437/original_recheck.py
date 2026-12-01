#!/usr/bin/env python3
"""AETHER-437: independently compare the AETHER-435 claim with original 434 job data."""
import json
import hashlib
from pathlib import Path

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
ORIGINAL_SHA = 'ce2d06a4af321e54cfacdb44cb5a1b2037d0108f'
ORIGINAL_PATH = '.github/workflows/aether434-admission.yml'
ORIGINAL_JOB = 'prospective-source-admission'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def compare(diagnosis, original_run, original_job):
    """These are independently acquired API records, not copies of the 435 report."""
    if not (type(diagnosis) is dict and all(type(diagnosis.get(k)) is type(v) and
            diagnosis.get(k) == v for k,v in HOLD.items())):
        return {**HOLD, 'classification': 'DIAGNOSIS_AUTHORITY_FORK_HOLD'}
    cls = diagnosis.get('classification')
    if cls not in ('ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                   'EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD'):
        return {**HOLD, 'classification': 'ORIGINAL_CLAIM_NOT_POSITIVE_HOLD',
                'diagnostic_classification': cls}
    if original_run is None or original_job is None:
        return {**HOLD, 'classification': 'DIRECT_ORIGINAL_API_NOT_OBSERVED_HOLD'}
    try:
        require(type(original_run) is dict and type(original_job) is dict, 'ORIGINAL_TYPES')
        run_id = diagnosis.get('run_id')
        attempt = diagnosis.get('run_attempt')
        job_id = diagnosis.get('job_id')
        require(all(type(v) is int and v > 0 for v in (run_id,attempt,job_id)), 'DIAGNOSIS_IDS')
        require(original_run.get('id') == run_id and
                original_run.get('run_attempt') == attempt and
                original_run.get('head_sha') == ORIGINAL_SHA and
                original_run.get('path') in (ORIGINAL_PATH,ORIGINAL_PATH+'@refs/heads/main') and
                original_run.get('status') == 'completed', 'RUN_FORK')
        require(original_job.get('id') == job_id and
                original_job.get('run_id') == run_id and
                original_job.get('run_attempt') == attempt and
                original_job.get('name') == ORIGINAL_JOB and
                original_job.get('status') == 'completed', 'JOB_FORK')
        if cls == 'EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD':
            require(original_job.get('conclusion') == 'success', 'SUCCESS_FORK')
        else:
            require(original_job.get('conclusion') in ('failure','cancelled','timed_out'), 'FAILURE_FORK')
            steps = original_job.get('steps')
            require(type(steps) is list and 0 < len(steps) <= 100, 'STEPS_UNAVAILABLE')
            bad = [s for s in steps if type(s) is dict and
                   s.get('conclusion') in ('failure','cancelled','timed_out')]
            require(bool(bad), 'NO_NONPASS_STEP')
            first = bad[0]
            observed = diagnosis.get('first_nonpassing_step')
            require(type(observed) is dict and all(observed.get(k) == first.get(k)
                    for k in ('name','number','conclusion')) and
                    type(first.get('number')) is int and first['number'] > 0 and
                    type(first.get('name')) is str, 'FIRST_STEP_FORK')
        proof = {'run_id':run_id,'run_attempt':attempt,'job_id':job_id,
                 'job_conclusion':original_job['conclusion']}
        return {**HOLD, 'classification':'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD',
                'original_metadata':proof,
                'diagnostic_classification':cls,
                'original_api_readback_sha256':hashlib.sha256(json.dumps(
                    {'run':original_run,'job':original_job}, sort_keys=True,
                    separators=(',',':')).encode()).hexdigest(),
                'original_log_bytes_observed':False,
                'independent_custody_verified':False}
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        return {**HOLD,'classification':'ORIGINAL_434_METADATA_QUARANTINE_HOLD',
                'reason':str(exc)[:120]}


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--diagnosis',type=Path)
    parser.add_argument('--original-run',type=Path)
    parser.add_argument('--original-job',type=Path)
    parser.add_argument('--out',required=True,type=Path)
    a=parser.parse_args()
    if not (a.diagnosis and a.original_run and a.original_job):
        result={**HOLD,'classification':'DIRECT_ORIGINAL_API_NOT_OBSERVED_HOLD'}
    else:
        paths=[a.diagnosis,a.original_run,a.original_job]
        require(all(not p.is_symlink() and 0 < p.stat().st_size <= 1048576 for p in paths), 'INPUT_BOUND')
        data=[json.loads(p.read_bytes()) for p in paths]
        result=compare(*data)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    require(not a.out.is_symlink(),'OUTPUT_SYMLINK')
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n'
    with a.out.open('xb') as f:f.write(raw)
    print(json.dumps({'classification':result['classification'],
                      'receipt_sha256':hashlib.sha256(raw).hexdigest()}))
    return 0 if result['classification']=='ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD' else 1
if __name__=='__main__':raise SystemExit(main())
