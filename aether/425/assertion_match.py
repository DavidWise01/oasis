#!/usr/bin/env python3
"""AETHER-425: byte-pinned replay and exact unittest failure-case comparison.

A matching case identity qualifies a *case-level reproduction*, never root cause,
independent custody, historical time or physical action. No raw logs are exported.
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

HOLD = {
    'operational_authority': 'HOLD',
    'physical_act_allowed': False,
    'physical_qualification_percent': 0,
    'independent_custody_verified': False,
    'trusted_timestamp_verified': False,
    'historical_finality_verified': False,
}
MAX_HOSTED = 8 * 1024 * 1024
MAX_LOCAL = 1024 * 1024
SIGNATURE = re.compile(
    rb'(?m)^[^\r\n]{0,120}?(FAIL|ERROR): (test_[A-Za-z0-9_]+) \(([A-Za-z_][A-Za-z0-9_.]{0,180})\)\s*$'
)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob_id(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def signatures(raw):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_HOSTED, 'SIGNATURE_BYTES_BOUND')
    identities = set()
    for a, b, c in SIGNATURE.findall(raw):
        kind, test, owner = a.decode(), b.decode(), c.decode()
        # Python unittest versions may append the test method to the class.
        # Normalize only the *exact same* method suffix, not arbitrary paths.
        if owner.endswith('.' + test):
            owner = owner[:-(len(test) + 1)]
        identities.add((kind, test, owner))
    return sorted(identities)


def check_hold(record):
    need(type(record) is dict and all(type(record.get(k)) is type(v) and
         record[k] == v for k, v in HOLD.items()), 'AUTHORITY_FORK')


def replay_source(checkout, phase, pins, timeout=90):
    """Execute exactly the source-pinned historical unittest command, once."""
    need(type(phase) is int and 405 <= phase <= 417, 'PHASE_RANGE')
    need(type(pins) in (tuple, list) and len(pins) == 2 and
         all(type(s) is str and re.fullmatch(r'[0-9a-f]{40}', s) for s in pins),
         'PINS_FORMAT')
    root = Path(checkout).resolve()
    directory = root / 'aether' / str(phase)
    if not directory.is_dir():
        return {'classification': 'FROZEN_SOURCE_UNAVAILABLE_HOLD'}
    files = sorted(directory.glob('*.py'))
    if len(files) != 2 or len(list(directory.glob('test_*.py'))) != 1:
        return {'classification': 'FROZEN_SOURCE_UNAVAILABLE_HOLD'}
    if any(p.is_symlink() or not p.is_file() for p in files):
        return {'classification': 'FROZEN_SOURCE_MISMATCH_HOLD'}
    actual = [blob_id(p.read_bytes()) for p in files]
    if set(actual) != set(pins):
        return {'classification': 'FROZEN_SOURCE_MISMATCH_HOLD',
                'observed_git_blobs': actual}
    # Temporary files bound memory use even if child writes an unexpectedly long log.
    with tempfile.TemporaryFile() as sink:
        try:
            proc = subprocess.run(
                [sys.executable, '-m', 'unittest', 'discover',
                 '-s', str(directory), '-p', 'test_*.py', '-v'],
                cwd=root, stdin=subprocess.DEVNULL,
                stdout=sink, stderr=subprocess.STDOUT, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return {'classification': 'LOCAL_REPLAY_TIMEOUT_HOLD'}
        count = sink.tell()
        sink.seek(0)
        sha = hashlib.sha256()
        output = bytearray()
        while True:
            chunk = sink.read(65536)
            if not chunk:
                break
            sha.update(chunk)
            if len(output) < MAX_LOCAL:
                output.extend(chunk[:MAX_LOCAL-len(output)])
    if count == 0 or count > MAX_LOCAL:
        return {'classification': 'LOCAL_OUTPUT_UNAVAILABLE_OR_OVERBOUND_HOLD',
                'local_output_bytes': count, 'local_output_sha256': sha.hexdigest()}
    raw = bytes(output)
    return {'classification': ('LOCAL_REGRESSION_FAILED_HOLD' if proc.returncode != 0
                               else 'LOCAL_REGRESSION_PASSED_HOLD'),
            'local_exit_code': proc.returncode, 'local_output_bytes': count,
            'local_output_sha256': sha.hexdigest(),
            'local_signatures': signatures(raw)}


def qualify(receipt, hosted_log, checkout, pins):
    check_hold(receipt)
    if receipt.get('classification') != 'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD':
        return {**HOLD, 'classification': 'HOSTED_FAILURE_NOT_OBSERVED_HOLD',
                'failure_reproduced': False}
    need(receipt.get('failure_reproduced') is False, 'PREEXISTING_REPRODUCTION_CLAIM')
    phase = receipt.get('phase')
    need(type(phase) is int and 405 <= phase <= 417, 'PHASE_INVALID')
    for k in ('source_run_id', 'source_run_attempt', 'source_job_id'):
        need(type(receipt.get(k)) is int and receipt[k] > 0, 'HOSTED_IDENTIFIERS')
    need(receipt.get('first_failed_step') == 'Run original source-pinned historical phase',
         'NONTEST_STEP_CANNOT_REPRODUCE_TEST')
    need(type(hosted_log) is bytes and 0 < len(hosted_log) <= MAX_HOSTED,
         'HOSTED_BYTES_UNAVAILABLE')
    need(receipt.get('complete_received_log_bytes') == len(hosted_log) and
         receipt.get('complete_received_log_sha256') == digest(hosted_log),
         'HOSTED_LOG_DIGEST_MISMATCH')
    original = signatures(hosted_log)
    local = replay_source(checkout, phase, pins)
    result = {**HOLD, 'phase': phase,
              'source_run_id': receipt['source_run_id'],
              'source_run_attempt': receipt['source_run_attempt'],
              'source_job_id': receipt['source_job_id'],
              'hosted_log_sha256': digest(hosted_log),
              'hosted_failure_signatures': original,
              'local_classification': local['classification'],
              'local_exit_code': local.get('local_exit_code'),
              'local_output_bytes': local.get('local_output_bytes'),
              'local_output_sha256': local.get('local_output_sha256'),
              'local_failure_signatures': local.get('local_signatures', []),
              'failure_reproduced': False,
              'algorithmic_cause_verified': False}
    if local['classification'] != 'LOCAL_REGRESSION_FAILED_HOLD':
        return {**result, 'classification': 'LOCAL_ASSERTION_NOT_REPRODUCED_HOLD'}
    if not original or not local['local_signatures']:
        return {**result, 'classification': 'ASSERTION_IDENTITIES_UNAVAILABLE_HOLD'}
    if original != local['local_signatures']:
        return {**result, 'classification': 'ASSERTION_IDENTITIES_DIVERGED_HOLD'}
    return {**result, 'classification': 'SAME_UNITTEST_CASE_FAILURES_REPRODUCED_HOLD',
            'failure_reproduced': True,
            'limitations': ['CASE_IDENTITIES_MATCH_NOT_CAUSAL_ROOT_PROOF',
                            'GITHUB_IS_SINGLE_EVIDENCE_CUSTODY_DOMAIN']}


def assess(receipt, hosted_log, checkout, pins):
    try:
        return qualify(receipt, hosted_log, checkout, pins)
    except (ValueError, OSError, TypeError, AttributeError, KeyError) as exc:
        return {**HOLD, 'classification': 'AETHER425_ASSERTION_QUARANTINE_HOLD',
                'reason': str(exc)[:160], 'failure_reproduced': False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--receipt', type=Path)
    p.add_argument('--hosted-log', type=Path)
    p.add_argument('--checkout', type=Path, default=Path('.'))
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if args.receipt is None or args.hosted_log is None:
        result = {**HOLD, 'classification': 'HOSTED_LOG_NOT_AVAILABLE_HOLD',
                  'failure_reproduced': False}
    else:
        need(not args.receipt.is_symlink() and not args.hosted_log.is_symlink(), 'INPUT_SYMLINK')
        from importlib.util import module_from_spec, spec_from_file_location
        loc = Path(__file__).resolve().parents[1] / '418' / 'historical_regression.py'
        spec = spec_from_file_location('frozen_manifest_418', loc)
        need(spec is not None and spec.loader is not None, 'MANIFEST_UNAVAILABLE')
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        receipt_bytes = args.receipt.read_bytes()
        need(0 < len(receipt_bytes) <= 65536, 'RECEIPT_BOUND')
        receipt = json.loads(receipt_bytes)
        phase = receipt.get('phase')
        need(type(phase) is int and phase in module.PINS, 'UNKNOWN_FROZEN_PHASE')
        result = assess(receipt, args.hosted_log.read_bytes(), args.checkout,
                        module.PINS[phase])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    need(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'],
                      'report_sha256': digest(raw)}, sort_keys=True))
    return 0 if result.get('failure_reproduced') is True else 1

if __name__ == '__main__':
    raise SystemExit(main())
