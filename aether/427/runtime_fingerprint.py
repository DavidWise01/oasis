#!/usr/bin/env python3
"""AETHER-427: prospective GitHub job runtime fingerprint; never backfill history.

This receipt is job-origin metadata, not independent attestation or trusted time.
"""
import argparse
import hashlib
import json
import os
import platform
import re
from pathlib import Path

HOLD = {
    'operational_authority': 'HOLD', 'physical_act_allowed': False,
    'physical_qualification_percent': 0, 'independent_custody_verified': False,
    'trusted_timestamp_verified': False, 'historical_finality_verified': False,
}
SCHEMA = 'AETHER-427/prospective-job-runtime-v1'
REPOSITORY = 'DavidWise01/oasis'
FIELDS = ('GITHUB_ACTIONS', 'GITHUB_REPOSITORY', 'GITHUB_SHA', 'GITHUB_RUN_ID',
          'GITHUB_RUN_ATTEMPT', 'GITHUB_JOB', 'GITHUB_WORKFLOW_REF', 'GITHUB_EVENT_NAME')
SHA40 = re.compile(r'[0-9a-f]{40}\Z')
JOB = re.compile(r'[A-Za-z0-9_-]{1,100}\Z')
WORKFLOW = re.compile(r'DavidWise01/oasis/\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml@refs/(heads|tags)/[A-Za-z0-9_./-]{1,200}\Z')


def require(value, reason):
    if not value:
        raise ValueError(reason)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def create(context, runtime):
    """Injectable inputs make validation executable without impersonating GitHub."""
    require(type(context) is dict, 'CONTEXT_SCHEMA')
    require(all(type(context.get(k)) is str for k in FIELDS), 'MISSING_CONTEXT')
    require(context['GITHUB_ACTIONS'] == 'true', 'NOT_GITHUB_ACTIONS')
    require(context['GITHUB_REPOSITORY'] == REPOSITORY, 'REPOSITORY_FORK')
    require(bool(SHA40.fullmatch(context['GITHUB_SHA'])), 'COMMIT_ID_INVALID')
    require(context['GITHUB_RUN_ID'].isascii() and context['GITHUB_RUN_ID'].isdecimal() and
            int(context['GITHUB_RUN_ID']) > 0, 'RUN_ID_INVALID')
    require(context['GITHUB_RUN_ATTEMPT'].isascii() and
            context['GITHUB_RUN_ATTEMPT'].isdecimal() and
            int(context['GITHUB_RUN_ATTEMPT']) > 0, 'ATTEMPT_INVALID')
    require(bool(JOB.fullmatch(context['GITHUB_JOB'])), 'JOB_KEY_INVALID')
    require(bool(WORKFLOW.fullmatch(context['GITHUB_WORKFLOW_REF'])), 'WORKFLOW_REF_INVALID')
    require(context['GITHUB_EVENT_NAME'] in ('push', 'workflow_dispatch'), 'EVENT_INVALID')
    require(type(runtime) is dict and set(runtime) == {'python', 'os', 'architecture'}, 'RUNTIME_SCHEMA')
    require(all(type(runtime[k]) is str for k in runtime), 'RUNTIME_TYPE')
    require(bool(re.fullmatch(r'3\.[0-9]{1,2}\.[0-9]{1,2}', runtime['python'])), 'PYTHON_VERSION_INVALID')
    require(runtime['os'] in ('Linux', 'Windows', 'Darwin'), 'OS_INVALID')
    require(runtime['architecture'] in ('x86_64', 'AMD64', 'arm64', 'aarch64'), 'ARCH_INVALID')
    payload = {
        'schema': SCHEMA, 'source': 'prospective_current_job_environment',
        'repository': REPOSITORY, 'source_commit': context['GITHUB_SHA'],
        'run_id': int(context['GITHUB_RUN_ID']),
        'run_attempt': int(context['GITHUB_RUN_ATTEMPT']),
        'job_key': context['GITHUB_JOB'],
        'workflow_ref': context['GITHUB_WORKFLOW_REF'],
        'event': context['GITHUB_EVENT_NAME'], 'runtime': dict(runtime),
        'limitations': ['GITHUB_JOB_IS_NAME_NOT_NUMERIC_JOB_ID',
                        'JOB_SELF_REPORT_NOT_INDEPENDENT_ATTESTATION',
                        'NO_RETROACTIVE_HISTORICAL_ENVIRONMENT'],
        **HOLD,
    }
    return {'payload': payload, 'payload_sha256': sha(encode(payload))}


def verify(receipt, expected=None):
    require(type(receipt) is dict and set(receipt) == {'payload', 'payload_sha256'}, 'RECEIPT_SCHEMA')
    payload = receipt['payload']
    require(type(payload) is dict and payload.get('schema') == SCHEMA, 'PAYLOAD_SCHEMA')
    for k, v in HOLD.items():
        require(type(payload.get(k)) is type(v) and payload[k] == v, 'HOLD_FORK')
    require(type(receipt['payload_sha256']) is str and
            receipt['payload_sha256'] == sha(encode(payload)), 'PAYLOAD_SHA_FORK')
    require(payload.get('source') == 'prospective_current_job_environment', 'SOURCE_FORK')
    require(payload.get('repository') == REPOSITORY, 'REPOSITORY_FORK')
    require(type(payload.get('run_id')) is int and payload['run_id'] > 0 and
            type(payload.get('run_attempt')) is int and payload['run_attempt'] > 0, 'RUN_ID_FORK')
    require(type(payload.get('source_commit')) is str and
            bool(SHA40.fullmatch(payload['source_commit'])), 'COMMIT_FORK')
    require(type(payload.get('job_key')) is str and bool(JOB.fullmatch(payload['job_key'])), 'JOB_FORK')
    require(type(payload.get('workflow_ref')) is str and
            bool(WORKFLOW.fullmatch(payload['workflow_ref'])), 'WORKFLOW_FORK')
    require(type(payload.get('event')) is str and payload['event'] in
            ('push', 'workflow_dispatch'), 'EVENT_FORK')
    require(type(payload.get('limitations')) is list and
            payload['limitations'] == ['GITHUB_JOB_IS_NAME_NOT_NUMERIC_JOB_ID',
                         'JOB_SELF_REPORT_NOT_INDEPENDENT_ATTESTATION',
                         'NO_RETROACTIVE_HISTORICAL_ENVIRONMENT'], 'LIMITATIONS_FORK')
    require(type(payload.get('runtime')) is dict and set(payload['runtime']) ==
            {'python', 'os', 'architecture'}, 'RUNTIME_FORK')
    if expected is not None:
        require(type(expected) is dict and all(k in payload and type(payload[k]) is type(v)
                    and payload[k] == v for k, v in expected.items()), 'EXPECTED_JOB_FORK')
    return {'classification': 'PROSPECTIVE_JOB_FINGERPRINT_VALID_HOLD', **HOLD,
            'payload_sha256': receipt['payload_sha256'],
            'run_id': payload['run_id'], 'run_attempt': payload['run_attempt'],
            'job_key': payload['job_key']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    receipt = create(dict(os.environ), {'python': platform.python_version(),
                     'os': platform.system(), 'architecture': platform.machine()})
    verify(receipt)
    dest = args.out
    require(not dest.is_symlink(), 'OUTPUT_SYMLINK')
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw = encode(receipt) + b'\n'
    with dest.open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    require(dest.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': 'PROSPECTIVE_JOB_FINGERPRINT_VALID_HOLD',
                      'payload_sha256': receipt['payload_sha256']}))


if __name__ == '__main__':
    main()
