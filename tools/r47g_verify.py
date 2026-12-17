#!/usr/bin/env python3
"""Read-only digest/structure verifier for R47G-R22R3 historical receipts."""
import argparse, hashlib, json
from pathlib import Path
FIELDS={'history_exit','history_recovery','state_exit','state_recovery','commit_exit','commit_recovery','replay_rejected','integrity','reopen_retention'}
def verify(folder, manifest):
    entries=manifest['receipts']
    assert len(entries)==12 and {x['trial'] for x in entries}==set(range(12))
    assert {x['filename'] for x in entries}=={f'r47g_r22r3-trial-{i:02d}.json' for i in range(12)}
    for x in entries:
        f=folder/x['filename']; raw=f.read_bytes(); data=json.loads(raw)
        assert hashlib.sha256(raw).hexdigest()==x['sha256'],f'digest mismatch: {f.name}'
        assert data['generation']=='R47G-R22R3' and data['trial']==x['trial']
        assert data['trials']==1 and data['passed']==9
        assert set(data['counts'])==FIELDS
        assert all(type(data['counts'][k]) is int and data['counts'][k]==1 for k in FIELDS)
    return len(entries)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);p.add_argument('manifest',type=Path);a=p.parse_args()
    print(json.dumps({'structural_digest_checks':verify(a.folder,json.loads(a.manifest.read_text())),'historical_execution_replayed':False,'authority':'HOLD'}))
