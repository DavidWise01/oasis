#!/usr/bin/env python3
"""AETHER-422: first unresolved matrix phase and observed job-step triage.
No absence of evidence is promoted into evidence of a failed test.
"""
import argparse, hashlib, json, os, re, urllib.error, urllib.request
from pathlib import Path
API='https://api.github.com/repos/DavidWise01/oasis/actions'
SHA='80318b923e92e7e66f09b4f4514649f67581872f'
WORKFLOW='.github/workflows/aether421-matrix-evidence.yml'
HOLD={'operational_authority':'HOLD','physical_act_allowed':False,'physical_qualification_percent':0,'independent_custody_verified':False,'trusted_timestamp_verified':False,'historical_finality_verified':False}
PASS='HOSTED_PHASE_PASS_CORRELATED_HOLD'
KNOWN={PASS,'HOSTED_PHASE_NONPASS_CORRELATED_HOLD','JOB_NOT_OBSERVED_HOLD','JOB_INCOMPLETE_HOLD','ARTIFACT_NOT_OBSERVED_HOLD','ARTIFACT_EXPIRED_HOLD','PHASE_EVIDENCE_QUARANTINE_HOLD'}

def need(v,why):
    if not v: raise ValueError(why)
def canonical(v): return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def verify_hold(v):
    need(type(v) is dict and all(type(v.get(k)) is type(x) and v.get(k)==x for k,x in HOLD.items()),'AUTHORITY_FORK')
def choose(report):
    verify_hold(report)
    if report.get('classification')!='MATRIX_PHASES_RECONCILED_HOLD':
        need(report.get('classification') in ('MATRIX_RUN_NOT_OBSERVED_HOLD','MATRIX_RUN_INCOMPLETE_HOLD','MATRIX_EVIDENCE_QUARANTINE_HOLD'), 'UNRECOGNIZED_MATRIX_CLASS')
        return {'classification':'MATRIX_SOURCE_UNAVAILABLE_HOLD','source_classification':report['classification']}
    rows=report.get('phases')
    need(type(rows) is list and len(rows)==13 and [r.get('phase') for r in rows if type(r) is dict]==list(range(405,418)),'PHASE_SEQUENCE')
    need(type(report.get('run_id')) is int and report['run_id']>0 and type(report.get('run_attempt')) is int and report['run_attempt']>0,'RUN_OR_ATTEMPT')
    need(type(report.get('correlated_passes')) is int and report['correlated_passes']==sum(r.get('classification')==PASS for r in rows),'PASS_RECOUNT')
    need(report.get('all_correlated_pass') is (report['correlated_passes']==13),'ALL_PASS_FORK')
    for r in rows:
        need(r.get('classification') in KNOWN,'UNKNOWN_PHASE_CLASS')
    for r in rows:
        if r['classification']!=PASS:
            return {'classification':'FIRST_UNRESOLVED_PHASE_HOLD','phase':r['phase'], 'phase_classification':r['classification'],'source_run_id':report['run_id'],'source_run_attempt':report['run_attempt'],'job_id':r.get('job_id')}
    return {'classification':'ALL_THIRTEEN_REPORTED_CORRELATED_HOLD','source_run_id':report['run_id']}

def api_json(url,transport=None):
    need(type(url) is str and url.startswith(API+'/'),'URL_DENIED')
    if transport: raw=transport(url)
    else:
        hdr={'User-Agent':'AETHER-422-RS','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
        if os.getenv('GITHUB_TOKEN'):hdr['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
        with urllib.request.urlopen(urllib.request.Request(url,headers=hdr),timeout=15) as response:
            need(response.status==200,'HTTP_STATUS')
            raw=response.read(1048577)
    need(type(raw) is bytes and 0<len(raw)<=1048576,'BODY_BOUND')
    try: result=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise ValueError('API_JSON') from e
    need(type(result) is dict,'API_OBJECT')
    return result

def inspect(report, transport=None):
    target=choose(report)
    if target['classification']!='FIRST_UNRESOLVED_PHASE_HOLD': return {**HOLD,**target}
    cls=target['phase_classification']; phase=target['phase']
    if cls in ('JOB_NOT_OBSERVED_HOLD','ARTIFACT_NOT_OBSERVED_HOLD','ARTIFACT_EXPIRED_HOLD','JOB_INCOMPLETE_HOLD'):
        return {**HOLD,**target,'diagnosis':'EVIDENCE_OR_EXECUTION_UNAVAILABLE_NOT_TEST_FAILURE'}
    jid=target.get('job_id')
    if type(jid) is not int or jid<=0:
        return {**HOLD,**target,'diagnosis':'JOB_ID_NOT_ATTESTED'}
    job=api_json(API+'/jobs/'+str(jid),transport)
    need(job.get('id')==jid and job.get('run_id')==target['source_run_id'] and job.get('run_attempt',target['source_run_attempt'])==target['source_run_attempt'],'JOB_RUN_FORK')
    need(job.get('name')==f'historical-matrix ({phase})','JOB_PHASE_FORK')
    steps=job.get('steps');need(type(steps) is list and 0<len(steps)<=50,'STEPS_NOT_OBSERVED')
    for s in steps:
        need(type(s) is dict and type(s.get('name')) is str and s.get('conclusion') in ('success','failure','cancelled','skipped',None),'STEP_SCHEMA')
    first=next((s for s in steps if s['conclusion'] in ('failure','cancelled')),None)
    if cls=='HOSTED_PHASE_NONPASS_CORRELATED_HOLD':
        need(job.get('conclusion') in ('failure','cancelled','timed_out','skipped'),'JOB_NONPASS_FORK')
        diagnosis=('OBSERVED_FAILING_STEP_REQUIRES_LOG_REPLAY' if first else 'NONPASS_WITHOUT_NAMED_FAILURE_HOLD')
    else:
        diagnosis='QUARANTINED_PHASE_REQUIRES_SOURCE_RECONCILIATION'
    return {**HOLD,**target,'classification':'FIRST_UNRESOLVED_JOB_TRIAGED_HOLD','job_conclusion':job.get('conclusion'),'diagnosis':diagnosis,'first_nonpassing_step':{'name':first['name'],'number':first.get('number'),'conclusion':first['conclusion']} if first else None,'step_count':len(steps)}

def assess(report,transport=None):
    try:return inspect(report,transport)
    except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as e:
        return {**HOLD,'classification':'AETHER422_TRIAGE_QUARANTINE_HOLD','reason':str(e)[:120]}

def main():
    p=argparse.ArgumentParser();p.add_argument('--matrix',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    if args.matrix:
        raw=args.matrix.read_bytes();need(0<len(raw)<=1048576,'INPUT_SIZE')
        result=assess(json.loads(raw))
    else:result={**HOLD,'classification':'MATRIX_RECEIPT_NOT_OBSERVED_HOLD'}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    need(not args.output.is_symlink(),'OUTPUT_SYMLINK')
    data=canonical(result)+b'\n'
    with args.output.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    need(args.output.read_bytes()==data,'OUTPUT_READBACK')
    print(json.dumps({'classification':result['classification'],'sha256':hashlib.sha256(data).hexdigest()}))
    return 0 if result['classification'] in ('FIRST_UNRESOLVED_JOB_TRIAGED_HOLD','ALL_THIRTEEN_REPORTED_CORRELATED_HOLD') else 1
if __name__=='__main__':raise SystemExit(main())
