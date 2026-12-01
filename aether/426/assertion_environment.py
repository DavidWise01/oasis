#!/usr/bin/env python3
"""AETHER-426: source-pinned assertion detail and environment-delta qualification.

Replays a pinned unittest suite once, retaining only bounded output in memory.
Case identity alone never establishes identical assertion details or environment.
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

HOLD = {'operational_authority':'HOLD','physical_act_allowed':False,
        'physical_qualification_percent':0,'independent_custody_verified':False,
        'trusted_timestamp_verified':False,'historical_finality_verified':False}
MAX_LOG = 8*1024*1024
MAX_LOCAL = 1024*1024
CASE = re.compile(rb'(?m)^[^\r\n]{0,120}?(FAIL|ERROR): (test_[A-Za-z0-9_]+) \(([A-Za-z_][A-Za-z0-9_.]{0,180})\)\s*$')
ASSERTION = re.compile(rb'(?m)^AssertionError: ([^\r\n]{1,512})\s*$')
VERSION = re.compile(r'^3\.[0-9]+\.[0-9]+$')
HEX = re.compile(r'^[0-9a-f]{40}$')


def require(ok, reason):
    if not ok: raise ValueError(reason)

def digest(raw): return hashlib.sha256(raw).hexdigest()

def blob(raw): return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def authority(value):
    require(type(value) is dict and all(type(value.get(k)) is type(v) and value[k]==v
            for k,v in HOLD.items()),'HOLD_FORK')

def normalized_cases(raw):
    require(type(raw) is bytes and 0<len(raw)<=MAX_LOG,'LOG_BOUND')
    result=[]
    for kind,test,owner in CASE.findall(raw):
        k,t,o=kind.decode(),test.decode(),owner.decode()
        if o.endswith('.'+t):o=o[:-(len(t)+1)]
        result.append((k,t,o))
    return sorted(set(result))

def assertion_details(raw):
    """Extract only bounded, literal AssertionError message lines, not whole logs."""
    require(type(raw) is bytes and 0<len(raw)<=MAX_LOG,'LOG_BOUND')
    return sorted(set(x.decode('utf-8','replace') for x in ASSERTION.findall(raw)))[:64]

def env(value):
    require(type(value) is dict and set(value)=={'python','os','architecture'},'ENV_SCHEMA')
    require(type(value['python']) is str and VERSION.fullmatch(value['python']), 'PYTHON_VERSION')
    require(value['os'] in ('Linux','Windows','Darwin'),'OS_VALUE')
    require(type(value['architecture']) is str and
            value['architecture'] in ('x86_64','AMD64','aarch64','arm64'),'ARCH_VALUE')
    return value

def pinned_run(root,phase,pins):
    require(type(phase) is int and 405<=phase<=417,'PHASE_RANGE')
    require(type(pins) in (list,tuple) and len(pins)==2 and
            all(type(x) is str and HEX.fullmatch(x) for x in pins),'PINS_SCHEMA')
    root=Path(root).resolve()
    directory=root/'aether'/str(phase)
    files=sorted(directory.glob('*.py')) if directory.is_dir() else []
    if len(files)!=2 or len(list(directory.glob('test_*.py')))!=1:
        return {'classification':'SOURCE_NOT_AVAILABLE_HOLD'}
    if any(f.is_symlink() or not f.is_file() for f in files):
        return {'classification':'FROZEN_SOURCE_MISMATCH_HOLD'}
    if set(blob(f.read_bytes()) for f in files)!=set(pins):
        return {'classification':'FROZEN_SOURCE_MISMATCH_HOLD'}
    with tempfile.TemporaryFile() as sink:
        try:
            outcome=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(directory),
                                    '-p','test_*.py','-v'],cwd=root,stdin=subprocess.DEVNULL,
                                   stdout=sink,stderr=subprocess.STDOUT,timeout=90,check=False)
        except subprocess.TimeoutExpired:
            return {'classification':'REPLAY_TIMEOUT_HOLD'}
        length=sink.tell()
        if not 0<length<=MAX_LOCAL:
            return {'classification':'REPLAY_OUTPUT_OVERBOUND_HOLD','observed_bytes':length}
        sink.seek(0)
        raw=sink.read()
    return {'classification':'LOCAL_EXECUTION_OBSERVED_HOLD','exit_code':outcome.returncode,
            'local_sha256':digest(raw),'local_bytes':len(raw),
            'cases':normalized_cases(raw),'assertion_details':assertion_details(raw)}

def qualify(receipt,hosted_log,root,pins,hosted_environment,local_environment,runner=pinned_run):
    authority(receipt)
    if receipt.get('classification')!='COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD':
        return {**HOLD,'classification':'ORIGINAL_JOB_LOG_UNOBSERVED_HOLD'}
    phase=receipt.get('phase')
    require(type(phase) is int and 405<=phase<=417,'PHASE_INVALID')
    require(receipt.get('first_failed_step')=='Run original source-pinned historical phase',
            'NOT_TEST_STEP')
    require(receipt.get('failure_reproduced') is False,'EARLIER_REPRODUCTION_FORK')
    require(type(hosted_log) is bytes and 0<len(hosted_log)<=MAX_LOG,'HOSTED_LOG_BOUND')
    require(receipt.get('complete_received_log_bytes')==len(hosted_log) and
            receipt.get('complete_received_log_sha256')==digest(hosted_log),'HOSTED_DIGEST_FORK')
    remote=env(hosted_environment)
    local=env(local_environment)
    local_result=runner(root,phase,pins)
    result={**HOLD,'phase':phase,'hosted_log_sha256':digest(hosted_log),
            'local_classification':local_result['classification'],
            'environment_equal':remote==local,
            'environment_differences':sorted(k for k in remote if remote[k]!=local[k]),
            'same_case_identifiers':False,'same_assertion_details':False,
            'algorithmic_cause_verified':False}
    if local_result['classification']!='LOCAL_EXECUTION_OBSERVED_HOLD':
        return {**result,'classification':'SOURCE_OR_EXECUTION_NOT_QUALIFIED_HOLD'}
    hosted_cases=normalized_cases(hosted_log)
    host_details=assertion_details(hosted_log)
    result.update({'local_exit_code':local_result['exit_code'],
                   'local_sha256':local_result['local_sha256'],
                   'local_bytes':local_result['local_bytes'],
                   'hosted_cases':hosted_cases,'local_cases':local_result['cases'],
                   'same_case_identifiers':bool(hosted_cases) and hosted_cases==local_result['cases'],
                   'same_assertion_details':bool(host_details) and
                         host_details==local_result['assertion_details'],
                   'hosted_assertions':host_details,'local_assertions':local_result['assertion_details']})
    if local_result['exit_code']==0:
        result['classification']='LOCAL_TESTS_PASSED_NO_FAILURE_HOLD'
    elif not result['same_case_identifiers']:
        result['classification']='CASE_IDENTITIES_DIVERGED_HOLD'
    elif not result['same_assertion_details']:
        result['classification']='ASSERTION_DETAILS_DIVERGED_HOLD'
    elif remote!=local:
        result['classification']='ASSERTIONS_MATCH_ENVIRONMENT_DIFFERS_HOLD'
    else:
        result['classification']='ASSERTION_AND_ENVIRONMENT_MATCHED_HOLD'
    return result

def assess(*args,**kwargs):
    try:return qualify(*args,**kwargs)
    except (ValueError,TypeError,KeyError,AttributeError,OSError) as error:
        return {**HOLD,'classification':'AETHER426_QUARANTINE_HOLD','reason':str(error)[:140]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--receipt',type=Path)
    p.add_argument('--hosted-log',type=Path)
    p.add_argument('--hosted-environment',type=Path)
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if not (a.receipt and a.hosted_log and a.hosted_environment):
        result={**HOLD,'classification':'REAL_HOSTED_INPUTS_MISSING_HOLD'}
    else:
        require(all(not x.is_symlink() for x in
                    (a.receipt,a.hosted_log,a.hosted_environment)),'INPUT_SYMLINK')
        receipt_bytes=a.receipt.read_bytes()
        require(0<len(receipt_bytes)<=65536,'RECEIPT_BOUND')
        receipt=json.loads(receipt_bytes)
        root=Path(__file__).resolve().parents[1]
        sys.path.insert(0,str(root/'418'))
        import historical_regression
        phase=receipt.get('phase')
        require(type(phase) is int and phase in historical_regression.PINS,'UNKNOWN_PHASE')
        import platform
        result=assess(receipt,a.hosted_log.read_bytes(),a.root,
                      historical_regression.PINS[phase],
                      json.loads(a.hosted_environment.read_text()),
                      {'python':platform.python_version(),'os':platform.system(),
                       'architecture':platform.machine()})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    require(not a.out.is_symlink(),'OUTPUT_SYMLINK')
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n'
    with a.out.open('xb') as file:file.write(raw);file.flush();os.fsync(file.fileno())
    print(json.dumps({'classification':result['classification'],'report_sha256':digest(raw)}))
    return 0 if result['classification']=='ASSERTION_AND_ENVIRONMENT_MATCHED_HOLD' else 1
if __name__=='__main__':raise SystemExit(main())
