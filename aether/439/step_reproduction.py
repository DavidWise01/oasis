#!/usr/bin/env python3
"""AETHER-439: bounded original step evidence and source-pinned unittest replay.

Never attribute a whole GitHub job log to one step without uniquely scoped markers.
No original failed assertion is established from a locally passing historical suite.
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HOLD = {'operational_authority': 'HOLD', 'physical_act_allowed': False,
        'physical_qualification_percent': 0, 'independent_custody_verified': False,
        'trusted_timestamp_verified': False, 'historical_finality_verified': False}
SOURCE_BLOBS = {'prospective_admission.py':'f8a1e8f4ff08d2a4118899988a80a29854a82887',
                'test_prospective_admission.py':'d2ccb05dc2d87198aff7630a264dd0461defa065'}
SOURCE_PHASE = '434'
STEP = 'Execute 13 source-identical local regression tests'
MAX_LOG = 8 * 1024 * 1024
MAX_LOCAL = 1024 * 1024
# Marker protocol for an explicitly instrumented *future* workflow, never presumed
# to exist in historical AETHER-434 job output.
BEGIN = b'AETHER439:BEGIN:EXECUTE_434_TEST_STEP\n'
END = b'AETHER439:END:EXECUTE_434_TEST_STEP\n'
FAIL = re.compile(rb'(?m)^(FAIL|ERROR): (test_[A-Za-z0-9_]+) \(([A-Za-z0-9_.]+)\)\r?$')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def sealed(record):
    return type(record) is dict and all(type(record.get(k)) is type(v) and
             record[k] == v for k, v in HOLD.items())


def isolate(job_log):
    """Accept explicit unique step brackets ONLY. Unmarked legacy logs remain unknown."""
    require(type(job_log) is bytes and 0 < len(job_log) <= MAX_LOG, 'WHOLE_LOG_BOUND')
    require(job_log.count(BEGIN) == 1 and job_log.count(END) == 1,
            'STEP_MARKERS_NOT_UNIQUELY_OBSERVED')
    start = job_log.index(BEGIN) + len(BEGIN)
    finish = job_log.index(END)
    require(start < finish, 'MARKER_ORDER_FORK')
    section = job_log[start:finish]
    require(0 < len(section) <= MAX_LOCAL, 'STEP_OUTPUT_BOUND')
    return section


def failures(raw):
    require(type(raw) is bytes and len(raw) <= MAX_LOCAL, 'FAILURE_OUTPUT_BOUND')
    return sorted(set((kind.decode(), test.decode(), owner.decode())
                      for kind, test, owner in FAIL.findall(raw)))


def replay(root):
    root = Path(root).resolve()
    directory = root / 'aether' / SOURCE_PHASE
    files = [directory / key for key in SOURCE_BLOBS]
    if any(f.is_symlink() or not f.is_file() for f in files):
        return {**HOLD, 'classification':'FROZEN_434_SOURCE_UNAVAILABLE_HOLD'}
    if any(blob(f.read_bytes()) != SOURCE_BLOBS[f.name] for f in files):
        return {**HOLD, 'classification':'FROZEN_434_SOURCE_CHANGED_HOLD'}
    with tempfile.TemporaryFile() as output:
        try:
            completed = subprocess.run([sys.executable, '-m', 'unittest', 'discover',
                     '-s', str(directory), '-p', 'test_*.py', '-v'],
                     stdin=subprocess.DEVNULL, stdout=output,
                     stderr=subprocess.STDOUT, cwd=root, timeout=90, check=False)
        except subprocess.TimeoutExpired:
            return {**HOLD, 'classification':'FROZEN_434_LOCAL_TIMEOUT_HOLD'}
        length = output.tell()
        if not 0 < length <= MAX_LOCAL:
            return {**HOLD,'classification':'FROZEN_434_OUTPUT_BOUND_HOLD',
                    'observed_bytes':length}
        output.seek(0)
        raw = output.read()
    return {**HOLD,'classification':'FROZEN_434_LOCAL_REPLAY_OBSERVED_HOLD',
            'exit_code': completed.returncode, 'output_sha256':sha(raw),
            'output_bytes':len(raw), 'failure_identifiers':failures(raw)}


def assess(direct, log_receipt, whole_log, local):
    if not sealed(direct) or not sealed(log_receipt) or not sealed(local):
        return {**HOLD, 'classification':'SOURCE_AUTHORITY_FORK_HOLD'}
    if direct.get('classification') != 'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD':
        return {**HOLD,'classification':'ORIGINAL_DIRECT_RECHECK_UNOBSERVED_HOLD'}
    if log_receipt.get('classification') != 'ORIGINAL_TEST_STEP_LOG_BYTES_OBSERVED_HOLD':
        return {**HOLD,'classification':'ORIGINAL_TEST_STEP_NOT_FAILED_HOLD'}
    if local.get('classification') != 'FROZEN_434_LOCAL_REPLAY_OBSERVED_HOLD':
        return {**HOLD,'classification':'FROZEN_LOCAL_REPLAY_NOT_OBSERVED_HOLD'}
    if whole_log is None:
        return {**HOLD,'classification':'ORIGINAL_LOG_BYTES_UNOBSERVED_HOLD'}
    try:
        require(type(whole_log) is bytes and 0 < len(whole_log) <= MAX_LOG,
                'ORIGINAL_WHOLE_LOG_BOUND')
        require(log_receipt.get('received_whole_job_log_sha256') == sha(whole_log) and
                log_receipt.get('received_whole_job_log_bytes') == len(whole_log),
                'ORIGINAL_WHOLE_LOG_DIGEST_FORK')
        inner = isolate(whole_log)
        hosted = failures(inner)
        local_cases = local.get('failure_identifiers')
        require(type(local_cases) is list, 'LOCAL_IDENTIFIERS_UNAVAILABLE')
        ids_match = bool(hosted) and hosted == [tuple(x) for x in local_cases]
        result = {**HOLD, 'original_job_log_sha256':sha(whole_log),
                  'isolated_step_sha256':sha(inner),
                  'isolated_step_bytes':len(inner),
                  'isolated_step_markers_verified':True,
                  'hosted_failure_identifiers':hosted,
                  'local_failure_identifiers':local_cases,
                  'same_failed_cases':ids_match,
                  'algorithmic_cause_verified':False,
                  'independent_custody_verified':False}
        if local.get('exit_code') == 0:
            result['classification'] = 'PINNED_LOCAL_TESTS_PASS_NO_FAILURE_REPRODUCED_HOLD'
        elif not ids_match:
            result['classification'] = 'FAILED_CASE_IDENTITIES_DIVERGED_HOLD'
        else:
            result['classification'] = 'FAILED_CASE_IDENTITIES_MATCH_ONLY_HOLD'
        return result
    except (ValueError, TypeError, AttributeError, KeyError) as error:
        return {**HOLD, 'classification':'STEP_ISOLATION_QUARANTINE_HOLD',
                'reason':str(error)[:120]}
