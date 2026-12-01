#!/usr/bin/env python3
"""AETHER-440: new instrumented frozen source replay; no historical log backfill."""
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
PINS = {'prospective_admission.py':'f8a1e8f4ff08d2a4118899988a80a29854a82887',
        'test_prospective_admission.py':'d2ccb05dc2d87198aff7630a264dd0461defa065'}
MAX_OUTPUT = 1024*1024
MAX_LOG = 8*1024*1024
SHA40 = re.compile(r'[0-9a-f]{40}\Z')
MARKER = re.compile(rb'^AETHER440:(BEGIN|END):([0-9]+):([0-9]+):([0-9a-f]{40}):([a-z0-9-]+)(?::([0-9]+):([0-9a-f]{64}):(-?[0-9]+))?\r?\n$')
STAMP = re.compile(rb'^20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z ')


def need(ok, why):
    if not ok: raise ValueError(why)


def sha(raw): return hashlib.sha256(raw).hexdigest()


def blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def identity(env):
    keys=('GITHUB_ACTIONS','GITHUB_REPOSITORY','GITHUB_SHA','GITHUB_RUN_ID',
          'GITHUB_RUN_ATTEMPT','GITHUB_JOB')
    need(type(env) is dict and all(type(env.get(k)) is str for k in keys), 'MISSING_CONTEXT')
    need(env['GITHUB_ACTIONS']=='true' and env['GITHUB_REPOSITORY']=='DavidWise01/oasis', 'NOT_TRUSTED_JOB_CONTEXT')
    need(SHA40.fullmatch(env['GITHUB_SHA']), 'SOURCE_COMMIT_INVALID')
    for key in ('GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT'):
        need(env[key].isascii() and env[key].isdecimal() and int(env[key])>0, 'RUN_CONTEXT_INVALID')
    need(env['GITHUB_JOB']=='instrumented-replay', 'JOB_CONTEXT_INVALID')
    return dict(run_id=int(env['GITHUB_RUN_ID']), attempt=int(env['GITHUB_RUN_ATTEMPT']),
                commit=env['GITHUB_SHA'], job=env['GITHUB_JOB'])


def marker(kind, ctx, data=b'', exit_code=None):
    prefix='AETHER440:'+kind+':'+str(ctx['run_id'])+':'+str(ctx['attempt'])+':'+ctx['commit']+':'+ctx['job']
    if kind=='BEGIN':
        need(not data and exit_code is None, 'BEGIN_PAYLOAD_INVALID')
        return (prefix+'\n').encode()
    need(kind=='END' and type(data) is bytes and type(exit_code) is int, 'END_PAYLOAD_INVALID')
    return (prefix+':'+str(len(data))+':'+sha(data)+':'+str(exit_code)+'\n').encode()


def pinned(directory):
    directory=Path(directory)
    for filename, expected in PINS.items():
        file=directory/filename
        need(file.is_file() and not file.is_symlink() and blob(file.read_bytes())==expected,
             'FROZEN_SOURCE_NOT_PINNED')


def replay(root, ctx):
    root=Path(root).resolve()
    directory=root/'aether'/'434'
    pinned(directory)
    with tempfile.TemporaryFile() as output:
        try:
            process=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(directory),
                                    '-p','test_*.py','-v'],cwd=root,stdin=subprocess.DEVNULL,
                                   stdout=output,stderr=subprocess.STDOUT,timeout=90,check=False)
        except subprocess.TimeoutExpired as error:
            raise ValueError('REPLAY_TIMEOUT_HOLD') from error
        count=output.tell()
        need(0<count<=MAX_OUTPUT, 'REPLAY_OUTPUT_BOUND')
        output.seek(0)
        body=output.read()
    receipt={**HOLD,'schema':'AETHER-440/instrumented-step-v1','source_phase':434,
             'context':ctx,'output_bytes':len(body),'output_sha256':sha(body),
             'exit_code':process.returncode, 'historical_log_rewritten':False,
             'independent_custody_verified':False}
    need(body.endswith(b'\n'), 'REPLAY_OUTPUT_NOT_LINE_TERMINATED')
    return receipt, body


def isolate(raw, receipt):
    need(type(raw) is bytes and 0<len(raw)<=MAX_LOG, 'LOG_BOUND')
    need(type(receipt) is dict and receipt.get('schema')=='AETHER-440/instrumented-step-v1', 'RECEIPT_SCHEMA')
    need(all(type(receipt.get(k)) is type(v) and receipt[k]==v for k,v in HOLD.items()), 'AUTHORITY_FORK')
    ctx=receipt.get('context')
    need(type(ctx) is dict and type(ctx.get('run_id')) is int and ctx['run_id']>0 and
         type(ctx.get('attempt')) is int and ctx['attempt']>0 and
         type(ctx.get('commit')) is str and SHA40.fullmatch(ctx['commit']) and
         ctx.get('job')=='instrumented-replay', 'CONTEXT_FORK')
    lines=[STAMP.sub(b'',line,count=1) for line in raw.splitlines(keepends=True)]
    begin=marker('BEGIN',ctx)
    beginnings=[i for i,line in enumerate(lines) if line==begin]
    endings=[(i,MARKER.fullmatch(line)) for i,line in enumerate(lines) if line.startswith(b'AETHER440:END:')]
    need(len(beginnings)==1 and len(endings)==1, 'MARKER_UNIQUENESS_FORK')
    i=beginnings[0]
    j,match=endings[0]
    need(match is not None and i<j, 'MARKER_ORDER_FORK')
    kind,run,attempt,commit,job,length,digest,exit_bytes=match.groups()
    need(kind==b'END' and int(run)==ctx['run_id'] and int(attempt)==ctx['attempt'] and
         commit.decode()==ctx['commit'] and job.decode()==ctx['job'], 'MARKER_IDENTITY_FORK')
    body=b''.join(lines[i+1:j])
    need(0<len(body)<=MAX_OUTPUT and len(body)==int(length)==receipt.get('output_bytes') and
         sha(body)==digest.decode()==receipt.get('output_sha256') and
         int(exit_bytes)==receipt.get('exit_code'), 'STEP_BYTES_FORK')
    return {**HOLD,'classification':'PROSPECTIVE_MARKED_STEP_BYTES_CORRELATED_HOLD',
            'run_id':ctx['run_id'],'run_attempt':ctx['attempt'],
            'output_bytes':len(body),'output_sha256':sha(body),
            'exit_code':receipt['exit_code'],'independent_log_custody_verified':False,
            'historical_434_step_isolation_verified':False}


def assess(raw=None, receipt=None):
    if raw is None or receipt is None:
        return {**HOLD,'classification':'HOSTED_MARKED_LOG_UNOBSERVED_HOLD'}
    try:return isolate(raw,receipt)
    except (ValueError,TypeError,KeyError,AttributeError) as error:
        return {**HOLD,'classification':'MARKED_LOG_QUARANTINE_HOLD','reason':str(error)[:100]}


def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    ctx=identity(dict(os.environ))
    receipt,body=replay(a.root,ctx)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    need(not a.out.is_symlink(), 'OUTPUT_SYMLINK')
    with a.out.open('xb') as file:
        file.write(json.dumps(receipt,sort_keys=True,separators=(',',':')).encode()+b'\n')
        file.flush();os.fsync(file.fileno())
    sys.stdout.buffer.write(marker('BEGIN',ctx));sys.stdout.buffer.write(body)
    sys.stdout.buffer.write(marker('END',ctx,body,receipt['exit_code']))
    sys.stdout.buffer.flush()
    return receipt['exit_code']

if __name__=='__main__':raise SystemExit(main())
