#!/usr/bin/env python3
"""AETHER-420: independently execute ONE pinned historical regression suite.

Designed for a fail-fast-disabled GitHub Actions matrix, so one failing phase
cannot suppress receipt creation for unrelated phases. Historical HOLD remains.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'aether418'))  # local qualification directory
sys.path.insert(0, str(BASE / '418'))        # canonical GitHub repository checkout
import historical_regression as frozen

HOLD = dict(frozen.HOLD)
KNOWN = {
    'FROZEN_REGRESSION_PASS_HOLD', 'FROZEN_REGRESSION_FAILURE_HOLD',
    'REGRESSION_TIMEOUT_HOLD', 'FROZEN_SOURCE_MISMATCH_HOLD',
    'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD',
}

def require(value, code):
    if not value:
        raise ValueError(code)

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()

def qualify(root, phase):
    require(type(phase) is int and phase in frozen.PINS, 'PHASE_OUTSIDE_FROZEN_SET')
    result = frozen.check_phase(Path(root).resolve(), phase)
    require(result.get('classification') in KNOWN and result.get('phase') == phase,
            'UNRECOGNIZED_HISTORICAL_RECORD')
    verdict = result['classification']
    return {
        **HOLD,
        'schema': 'AETHER-420/matrix-phase-v1',
        'source_phase': phase,
        'classification': verdict,
        'pinned_git_blobs': list(frozen.PINS[phase]),
        'historical_record': result,
        'qualified': verdict == 'FROZEN_REGRESSION_PASS_HOLD',
        'limits': ['NO_HOSTED_RUN_CLAIM_FROM_SOURCE', 'NO_INDEPENDENT_HISTORICAL_CUSTODY'],
    }

def write_once(outpath, result):
    target = Path(outpath)
    require(not target.is_symlink(), 'OUTPUT_SYMLINK')
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = canon(result) + b'\n'
    with target.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    require(target.read_bytes() == raw, 'WRITE_READBACK')
    return hashlib.sha256(raw).hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--phase', type=int, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    record = qualify(args.root, args.phase)
    digest = write_once(args.output, record)
    print(json.dumps({'phase': args.phase, 'classification': record['classification'],
                      'receipt_sha256': digest, 'authority': 'HOLD'}, sort_keys=True))
    return 0 if record['qualified'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
