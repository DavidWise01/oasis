#!/usr/bin/env python3
"""AETHER-419: independently recount AETHER-418 phase results and replay AETHER-417.
No claim of all-history PASS without all thirteen real, pinned executions.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '418'))
try:
    import historical_regression as historical
except ModuleNotFoundError:
    # Explicit local source directory; hosted checkouts use the sibling AETHER-418 source.
    source_dir = os.environ.get('AETHER418_SOURCE_DIR')
    if source_dir:
        sys.path.insert(0, source_dir)
    import historical_regression as historical

HOLD = dict(historical.HOLD)
PHASES = tuple(range(405, 418))
PASS = 'FROZEN_REGRESSION_PASS_HOLD'
KNOWN = {PASS, 'FROZEN_REGRESSION_FAILURE_HOLD', 'REGRESSION_TIMEOUT_HOLD',
         'FROZEN_SOURCE_MISMATCH_HOLD', 'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD'}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def raw_sha(data):
    return hashlib.sha256(data).hexdigest()

def classify_phase(record):
    require(type(record) is dict and type(record.get('phase')) is int, 'PHASE_TYPE')
    status = record.get('classification')
    require(status in KNOWN, 'STATUS_UNKNOWN')
    if status in (PASS, 'FROZEN_REGRESSION_FAILURE_HOLD'):
        code = record.get('exit_code')
        nbytes = record.get('combined_output_bytes')
        digest = record.get('combined_output_sha256')
        require(type(code) is int and type(nbytes) is int and nbytes > 0 and
                type(digest) is str and re.fullmatch(r'[0-9a-f]{64}', digest),
                'EXECUTION_RECORD_INCOMPLETE')
        require(record.get('output_over_limit') is (nbytes > 1048576), 'OUTPUT_BOUND_FORK')
        if status == PASS:
            require(code == 0 and nbytes <= 1048576, 'FALSE_PASS')
        else:
            require(code != 0 or nbytes > 1048576, 'FALSE_FAILURE')
    return status

def audit(report, root=None):
    require(type(report) is dict and report.get('schema') ==
            'AETHER-418/actual-regression-v1', 'SCHEMA')
    for key, expected in HOLD.items():
        require(report.get(key) == expected and type(report.get(key)) is type(expected),
                'HOLD_INVARIANT')
    rows = report.get('records')
    require(type(rows) is list and len(rows) == 13, 'RECORD_COUNT')
    require([r.get('phase') for r in rows if type(r) is dict] == list(PHASES),
            'PHASE_ORDER_OR_DUPLICATE')
    statuses = [classify_phase(r) for r in rows]
    count = statuses.count(PASS)
    require(report.get('qualified_count') == count and
            type(report.get('qualified_count')) is int, 'PASS_RECOUNT_FORK')
    require(report.get('phase_count') == 13 and
            type(report.get('phase_count')) is int, 'PHASE_COUNT_FORK')
    require(report.get('all_passed') is (count == 13), 'ALL_PASS_FORK')
    result = {**HOLD, 'classification': 'HISTORICAL_REPORT_AUDITED_HOLD',
              'total_phases': 13, 'reported_passes': count,
              'unexecuted_or_unqualified': 13 - count,
              'classifications': {str(rows[i]['phase']): statuses[i]
                                  for i in range(13)}}
    if root is not None:
        recorded = rows[-1]
        fresh = historical.check_phase(Path(root).resolve(), 417)
        fields = ('classification', 'exit_code', 'combined_output_bytes',
                  'combined_output_sha256', 'output_over_limit')
        equal = all(fresh.get(field) == recorded.get(field) for field in fields)
        result['phase417_replay'] = {'classification': fresh['classification'],
                                     'exact_output_match': equal}
        if not equal:
            result['classification'] = 'PHASE417_REPLAY_DIVERGENCE_HOLD'
    return result

def assess(report, root=None):
    try:
        return audit(report, root)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return {**HOLD, 'classification': 'HISTORICAL_REPORT_QUARANTINE_HOLD',
                'reason': str(exc)[:120]}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--replay-root', type=Path)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    raw = args.report.read_bytes()
    require(0 < len(raw) <= 1048576, 'INPUT_BOUND')
    result = assess(json.loads(raw), args.replay_root)
    result['source_report_sha256'] = raw_sha(raw)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as fp:
        fp.write(data)
    print(json.dumps({'classification': result['classification'],
                      'reported_passes': result.get('reported_passes')}))
    return 0 if result['classification'] == 'HISTORICAL_REPORT_AUDITED_HOLD' else 1

if __name__ == '__main__':
    raise SystemExit(main())
