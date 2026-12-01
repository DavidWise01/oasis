#!/usr/bin/env python3
"""AETHER-424: source-pinned local replay with anchored job-log failure comparison.
Never treat a SHA of unavailable log bytes as a replay witness.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HOLD = {
    'operational_authority': 'HOLD',
    'physical_act_allowed': False,
    'physical_qualification_percent': 0,
    'independent_custody_verified': False,
    'trusted_timestamp_verified': False,
    'historical_finality_verified': False,
}
MAX_LOG = 8 * 1024 * 1024
SIG = re.compile(rb'(?m)^\s*(?:\d{4}-\d\d-\d\dT[^\s]+\s+)?(FAIL|ERROR): (test_[a-zA-Z_0-9]+) \(([^\r\n]{1,200})\)\s*$')


def require(value, why):
    if not value:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_hold(receipt):
    require(type(receipt) is dict and all(type(receipt.get(k)) is type(v)
            and receipt.get(k) == v for k, v in HOLD.items()), 'RECEIPT_HOLD_FORK')


def signatures(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_LOG, 'LOG_SIZE_BOUND')
    # Compare exact unittest case/class identifiers, not a generic word like ERROR.
    return sorted(set((m.group(1).decode(), m.group(2).decode(),
                       m.group(3).decode()) for m in SIG.finditer(raw)))


def replay(receipt, hosted_bytes, checkout, historical_module=None):
    validate_hold(receipt)
    if receipt.get('classification') != 'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD':
        return {**HOLD, 'classification': 'HOSTED_FAILED_JOB_NOT_QUALIFIED_HOLD'}
    require(receipt.get('failure_reproduced') is False, 'UNAUTHORIZED_REPLAY_CLAIM')
    phase = receipt.get('phase')
    require(type(phase) is int and 405 <= phase <= 417, 'PHASE_OUT_OF_RANGE')
    require(type(receipt.get('source_job_id')) is int and receipt['source_job_id'] > 0,
            'SOURCE_JOB_ID')
    require(type(receipt.get('source_run_id')) is int and receipt['source_run_id'] > 0,
            'SOURCE_RUN_ID')
    require(type(hosted_bytes) is bytes and 0 < len(hosted_bytes) <= MAX_LOG,
            'HOSTED_BYTES_UNAVAILABLE')
    require(digest(hosted_bytes) == receipt.get('complete_received_log_sha256') and
            len(hosted_bytes) == receipt.get('complete_received_log_bytes'),
            'HOSTED_LOG_BYTE_FORK')
    if historical_module is None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '418'))
        import historical_regression as historical_module
    # AETHER-418 checks both pinned git-blob identities before subprocess execution.
    local = historical_module.check_phase(Path(checkout).resolve(), phase)
    result = {**HOLD, 'phase': phase, 'source_run_id': receipt['source_run_id'],
              'source_job_id': receipt['source_job_id'],
              'hosted_log_sha256': digest(hosted_bytes),
              'local_classification': local['classification'],
              'local_output_sha256': local.get('combined_output_sha256'),
              'local_exit_code': local.get('exit_code'), 'failure_reproduced': False}
    if local['classification'] in ('SOURCE_FILES_NOT_EXACTLY_TWO_HOLD',
                                   'FROZEN_SOURCE_MISMATCH_HOLD'):
        return {**result, 'classification': 'FROZEN_SOURCE_NOT_REPLAYABLE_HOLD'}
    if local['classification'] != 'FROZEN_REGRESSION_FAILURE_HOLD':
        return {**result, 'classification': 'LOCAL_FAILURE_NOT_REPRODUCED_HOLD'}
    # The original frozen runner outputs only a hash, not the raw test output.
    # Execute no second unpinned command and claim no matching assertion here.
    return {**result, 'classification': 'LOCAL_NONZERO_OBSERVED_SIGNATURE_UNVERIFIED_HOLD',
            'failure_reproduced': False, 'hosted_signatures': signatures(hosted_bytes)}


def assess(receipt, hosted_bytes, checkout, historical_module=None):
    try:
        return replay(receipt, hosted_bytes, checkout, historical_module)
    except (ValueError, TypeError, OSError, KeyError, AttributeError) as exc:
        return {**HOLD, 'classification': 'AETHER424_REPLAY_QUARANTINE_HOLD',
                'reason': str(exc)[:160]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--hosted-log', type=Path)
    parser.add_argument('--checkout', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.receipt is None or args.hosted_log is None:
        result = {**HOLD, 'classification': 'HOSTED_LOG_BYTES_NOT_AVAILABLE_HOLD'}
    else:
        require(not args.receipt.is_symlink() and not args.hosted_log.is_symlink(), 'INPUT_SYMLINK')
        source = args.receipt.read_bytes()
        require(0 < len(source) <= 65536, 'RECEIPT_SIZE')
        result = assess(json.loads(source), args.hosted_log.read_bytes(), args.checkout)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    require(not args.output.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.output.open('xb') as out:
        out.write(raw)
        out.flush()
    require(args.output.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'], 'receipt_sha256': digest(raw)}))
    return 0 if result['classification'] == 'LOCAL_NONZERO_OBSERVED_SIGNATURE_UNVERIFIED_HOLD' else 1


if __name__ == '__main__':
    raise SystemExit(main())
