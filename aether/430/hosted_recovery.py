#!/usr/bin/env python3
"""AETHER-430: interpret AETHER-429 registration receipts and hosted job evidence.

Registration, run observation, job execution, and artifact custody are separate.
Never interpret an unavailable observation as a failed test.
"""
import json
import hashlib
from pathlib import Path

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
TARGETS = {'427': ('aether427-runtime.yml', 'runtime-fingerprint',
                   'aether427-prospective-runtime-hold'),
           '428': ('aether428-runtime-reconcile.yml', 'reconcile-runtime',
                   'aether428-runtime-job-reconciliation-hold')}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def hold_verified(obj):
    require(type(obj) is dict and all(type(obj.get(k)) is type(v) and obj.get(k) == v
                                       for k, v in HOLD.items()), 'HOLD_FORK')


def audit(registration, jobsets=None, artifactsets=None):
    hold_verified(registration)
    require(registration.get('schema') == 'AETHER-429/registration-v1', 'SCHEMA')
    rows = registration.get('targets')
    require(type(rows) is list and len(rows) == 2 and [r.get('phase') for r in rows
            if type(r) is dict] == ['427', '428'], 'TARGET_SEQUENCE')
    expected = any(r.get('classification') == 'EXACT_COMMIT_RUN_OBSERVED_HOLD' for r in rows)
    require(registration.get('actual_run_observed') is expected, 'RUN_SUMMARY_FORK')
    outputs = []
    for row in rows:
        phase = row['phase']
        cls = row.get('classification')
        require(cls in ('EXACT_COMMIT_RUN_OBSERVED_HOLD',
                        'WORKFLOW_REGISTERED_NO_RUN_OBSERVED_HOLD',
                        'REGISTRATION_HTTP_UNKNOWN_HOLD', 'ACTIONS_API_HTTP_UNKNOWN_HOLD',
                        'ACTIONS_API_UNREACHABLE_HOLD',
                        'REGISTRATION_EVIDENCE_QUARANTINE_HOLD'), 'REGISTRATION_CLASS')
        r = {'phase': phase, 'registration_classification': cls,
             'classification': 'SOURCE_RUN_UNOBSERVED_HOLD'}
        if cls == 'EXACT_COMMIT_RUN_OBSERVED_HOLD':
            run = row.get('run_id')
            attempt = row.get('run_attempt')
            require(type(run) is int and run > 0 and type(attempt) is int and attempt > 0,
                    'RUN_IDENTITY')
            r['run_id'] = run
            r['run_attempt'] = attempt
            if jobsets is None or phase not in jobsets:
                r['classification'] = 'JOB_LIST_UNOBSERVED_HOLD'
            else:
                jobs = jobsets[phase]
                require(type(jobs) is list and len(jobs) <= 100, 'JOBS_BOUND')
                matches = [j for j in jobs if type(j) is dict and
                           j.get('name') == TARGETS[phase][1]]
                require(len(matches) <= 1, 'DUPLICATE_JOB')
                if not matches:
                    r['classification'] = 'SOURCE_JOB_UNOBSERVED_HOLD'
                else:
                    j = matches[0]
                    require(type(j.get('id')) is int and j['id'] > 0 and
                            j.get('run_id') == run and
                            j.get('run_attempt', attempt) == attempt, 'JOB_IDENTITY_FORK')
                    r['job_id'] = j['id']
                    r['job_status'] = j.get('status')
                    r['job_conclusion'] = j.get('conclusion')
                    if j.get('status') != 'completed':
                        r['classification'] = 'JOB_INCOMPLETE_HOLD'
                    elif artifactsets is None or phase not in artifactsets:
                        r['classification'] = 'ARTIFACT_LIST_UNOBSERVED_HOLD'
                    else:
                        arts = artifactsets[phase]
                        require(type(arts) is list and len(arts) <= 100, 'ARTIFACTS_BOUND')
                        matches = [a for a in arts if type(a) is dict and
                                   a.get('name') == TARGETS[phase][2]]
                        require(len(matches) <= 1, 'DUPLICATE_ARTIFACT')
                        if not matches:
                            r['classification'] = 'SOURCE_ARTIFACT_UNOBSERVED_HOLD'
                        else:
                            a = matches[0]
                            require(type(a.get('id')) is int and a['id'] > 0 and
                                    a.get('workflow_run', {}).get('id') == run,
                                    'ARTIFACT_IDENTITY_FORK')
                            r['artifact_id'] = a['id']
                            r['classification'] = ('ARTIFACT_EXPIRED_HOLD' if a.get('expired') is True
                                else 'JOB_AND_ARTIFACT_METADATA_OBSERVED_HOLD' if a.get('expired') is False
                                else 'ARTIFACT_EXPIRY_UNKNOWN_HOLD')
        outputs.append(r)
    return {**HOLD, 'classification': 'REGISTRATION_AND_JOB_METADATA_AUDITED_HOLD',
            'schema': 'AETHER-430/hosted-recovery-v1', 'targets': outputs,
            'hosted_artifact_bytes_verified': False}


def assess(registration, jobsets=None, artifactsets=None):
    try:
        return audit(registration, jobsets, artifactsets)
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        return {**HOLD, 'classification': 'AETHER430_EVIDENCE_QUARANTINE_HOLD',
                'reason': str(error)[:140]}


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--registration', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.registration is None:
        result = {**HOLD, 'classification': 'REGISTRATION_RECEIPT_UNAVAILABLE_HOLD'}
    else:
        raw = args.registration.read_bytes()
        require(0 < len(raw) <= 65536, 'SOURCE_SIZE')
        result = assess(json.loads(raw))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as out:
        out.write(raw)
    print(json.dumps({'classification': result['classification'],
                      'sha256': hashlib.sha256(raw).hexdigest()}))
    return 0 if result['classification'] == 'REGISTRATION_AND_JOB_METADATA_AUDITED_HOLD' else 1


if __name__ == '__main__':
    raise SystemExit(main())
