#!/usr/bin/env python3
"""AETHER-439: compare bounded whole-job unittest signatures with frozen local replay.

Whole-job output does NOT prove step-isolated log custody or algorithmic cause.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
SOURCE_BLOBS = frozenset(('f8a1e8f4ff08d2a4118899988a80a29854a82887',
                          'd2ccb05dc2d87198aff7630a264dd0461defa065'))
MAX_LOG = 8 * 1024 * 1024
MAX_REPLAY = 1024 * 1024
CASE = re.compile(rb'(?m)^(?:\d{4}-\d\d-\d\dT\S+Z )?(?:##\[error\])?(FAIL|ERROR): '
                  rb'(test_[A-Za-z0-9_]+) \(([A-Za-z_][A-Za-z0-9_.]{0,180})\)\r?$')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def signatures(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_LOG, 'LOG_BOUND')
    matches = set()
    for kind, name, owner in CASE.findall(raw):
        k, n, c = kind.decode(), name.decode(), owner.decode()
        if c.endswith('.' + n):
            c = c[:-(len(n)+1)]
        matches.add((k, n, c))
    return sorted(matches)


def replay(root, expected_blobs=SOURCE_BLOBS):
    folder = Path(root).resolve() / 'aether' / '434'
    require(folder.is_dir(), 'FROZEN_SOURCE_UNAVAILABLE')
    files = sorted(folder.glob('*.py'))
    require(len(files) == 2 and len(list(folder.glob('test_*.py'))) == 1,
            'FROZEN_FILE_SET_FORK')
    require(not any(f.is_symlink() for f in files), 'FROZEN_SYMLINK')
    require(frozenset(blob(f.read_bytes()) for f in files) == frozenset(expected_blobs),
            'FROZEN_BLOB_FORK')
    with tempfile.TemporaryFile() as sink:
        try:
            proc = subprocess.run([sys.executable, '-m', 'unittest', 'discover',
                                   '-s', str(folder), '-p', 'test_*.py', '-v'],
                                  cwd=Path(root).resolve(), stdin=subprocess.DEVNULL,
                                  stdout=sink, stderr=subprocess.STDOUT, timeout=90,
                                  check=False)
        except subprocess.TimeoutExpired as error:
            raise ValueError('LOCAL_REPLAY_TIMEOUT') from error
        size = sink.tell()
        require(0 < size <= MAX_REPLAY, 'LOCAL_OUTPUT_BOUND')
        sink.seek(0)
        raw = sink.read()
    return {'exit_code': proc.returncode, 'local_log_sha256': sha(raw),
            'local_log_bytes': len(raw), 'local_cases': signatures(raw)}


def qualify(receipt, original_log, root, runner=replay):
    require(type(receipt) is dict and all(type(receipt.get(k)) is type(v) and
            receipt[k] == v for k, v in HOLD.items()), 'HOLD_FORK')
    if receipt.get('classification') != 'ORIGINAL_TEST_STEP_LOG_BYTES_OBSERVED_HOLD':
        return {**HOLD, 'classification': 'ORIGINAL_TEST_STEP_NOT_OBSERVED_HOLD'}
    require(type(original_log) is bytes and 0 < len(original_log) <= MAX_LOG, 'LOG_BOUND')
    require(receipt.get('received_whole_job_log_bytes') == len(original_log) and
            receipt.get('received_whole_job_log_sha256') == sha(original_log),
            'ORIGINAL_DIGEST_FORK')
    original_cases = signatures(original_log)
    local = runner(root)
    require(type(local) is dict and type(local.get('exit_code')) is int and
            type(local.get('local_cases')) is list, 'REPLAY_SCHEMA')
    result = {**HOLD, 'original_whole_job_log_sha256': sha(original_log),
              'original_candidate_cases': original_cases, 'local_cases': local['local_cases'],
              'local_exit_code': local['exit_code'],
              'local_log_sha256': local.get('local_log_sha256'),
              'step_isolation_verified': False,
              'algorithmic_failure_cause_verified': False,
              'independent_log_custody_verified': False}
    if not original_cases:
        result['classification'] = 'NO_WHOLE_JOB_UNITTEST_SIGNATURE_HOLD'
    elif local['exit_code'] == 0:
        result['classification'] = 'LOCAL_PINNED_SUITE_PASSED_HOLD'
    elif sorted(local['local_cases']) == original_cases:
        result['classification'] = 'CANDIDATE_CASE_MATCH_UNISOLATED_HOLD'
    else:
        result['classification'] = 'LOCAL_AND_ORIGINAL_CASES_DIVERGED_HOLD'
    return result


def assess(receipt=None, original_log=None, root=None, runner=replay):
    if receipt is None or original_log is None:
        return {**HOLD, 'classification': 'ORIGINAL_LOG_BYTES_UNAVAILABLE_HOLD'}
    try:
        return qualify(receipt, original_log, root, runner)
    except (ValueError, TypeError, OSError, KeyError, AttributeError) as error:
        return {**HOLD, 'classification': 'AETHER439_REPLAY_QUARANTINE_HOLD',
                'reason': str(error)[:120]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--receipt', type=Path)
    p.add_argument('--original-log', type=Path)
    p.add_argument('--root', type=Path, default=Path('.'))
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    if a.receipt is None or a.original_log is None:
        result = assess()
    else:
        require(not a.receipt.is_symlink() and not a.original_log.is_symlink(),
                'INPUT_SYMLINK')
        r = a.receipt.read_bytes()
        require(0 < len(r) <= 65536, 'RECEIPT_BOUND')
        size = a.original_log.stat().st_size
        require(0 < size <= MAX_LOG, 'ORIGINAL_LOG_BOUND')
        result = assess(json.loads(r), a.original_log.read_bytes(), a.root)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    require(not a.out.is_symlink(), 'OUTPUT_SYMLINK')
    data = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with a.out.open('xb') as sink:
        sink.write(data)
        sink.flush()
        os.fsync(sink.fileno())
    print(json.dumps({'classification': result['classification'], 'sha256': sha(data)}))
    return 0 if result['classification'] == 'CANDIDATE_CASE_MATCH_UNISOLATED_HOLD' else 1

if __name__ == '__main__':
    raise SystemExit(main())
