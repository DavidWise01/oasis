#!/usr/bin/env python3
"""AETHER-434: read-only source ZIP admission then prospective link *proposal*.

An AETHER-434 proposal is not a historical AETHER-428-produced declaration.
The input verifier is frozen AETHER-431, and prior source is never modified.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HOLD = dict(operational_authority='HOLD', physical_act_allowed=False,
            physical_qualification_percent=0, independent_custody_verified=False,
            trusted_timestamp_verified=False, historical_finality_verified=False)
SOURCE_PHASE = '427'
HEX64 = re.compile(r'[0-9a-f]{64}\Z')


def need(ok, code):
    if not ok:
        raise ValueError(code)


def check_receipt(record):
    need(type(record) is dict and all(type(record.get(k)) is type(v) and
         record.get(k) == v for k, v in HOLD.items()), 'AUTHORITY_FORK')
    need(record.get('classification') == 'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD' and
         record.get('phase') == SOURCE_PHASE and
         record.get('artifact_contents_verified') is True and
         record.get('independent_artifact_custody_verified') is False,
         'SOURCE_BYTES_NOT_ADMITTED')
    for key in ('run_id', 'run_attempt', 'job_id', 'artifact_id'):
        need(type(record.get(key)) is int and record[key] > 0, 'SOURCE_ID_FORK')
    for key in ('zip_sha256', 'member_sha256'):
        need(type(record.get(key)) is str and HEX64.fullmatch(record[key]),
             'SOURCE_HASH_FORK')
    return record


def propose(source):
    """Create a new proposal, explicitly not an original historical witness."""
    check_receipt(source)
    declaration = {**HOLD,
        'schema': 'AETHER-433/prospective-upstream-link-v1',
        'creation_mode': 'prospective_after_source_acquisition',
        'source_run_id': source['run_id'],
        'source_run_attempt': source['run_attempt'],
        'source_job_id': source['job_id'],
        'source_artifact_id': source['artifact_id'],
        'source_zip_sha256': source['zip_sha256'],
        'source_member_sha256': source['member_sha256']}
    return {**HOLD, 'schema': 'AETHER-434/proposal-v1',
            'classification': 'PROSPECTIVE_LINK_PROPOSAL_ONLY_HOLD',
            'declared_by': 'AETHER-434-after-acquisition',
            'declared_by_historical_428_job': False,
            'independent_link_custody_verified': False,
            'source_receipt_sha256': hashlib.sha256(
                json.dumps(source, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
            'declaration': declaration}


def assess(source):
    if source is None:
        return {**HOLD, 'classification': 'ORIGINAL_427_ZIP_NOT_OBSERVED_HOLD'}
    try:
        return propose(source)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return {**HOLD, 'classification': 'SOURCE_LINK_QUARANTINE_HOLD',
                'reason': str(exc)[:128]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-427', type=int)
    parser.add_argument('--source-receipt', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    need(not (args.run_427 and args.source_receipt), 'CONFLICTING_INPUTS')
    if args.run_427:
        need(args.run_427 > 0, 'RUN_ID')
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '431'))
        import artifact_bytes
        try:
            source = artifact_bytes.live('427', args.run_427)
        except Exception:
            source = None
    elif args.source_receipt:
        need(not args.source_receipt.is_symlink(), 'INPUT_SYMLINK')
        raw = args.source_receipt.read_bytes()
        need(0 < len(raw) <= 65536, 'INPUT_BOUND')
        source = json.loads(raw)
    else:
        source = None
    result = assess(source)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    need(not args.out.is_symlink(), 'OUTPUT_SYMLINK')
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with args.out.open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    need(args.out.read_bytes() == raw, 'OUTPUT_READBACK')
    print(json.dumps({'classification': result['classification'],
                      'receipt_sha256': hashlib.sha256(raw).hexdigest()}))
    return 0 if result['classification'] == 'PROSPECTIVE_LINK_PROPOSAL_ONLY_HOLD' else 1

if __name__ == '__main__':
    raise SystemExit(main())
