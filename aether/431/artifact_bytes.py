#!/usr/bin/env python3
"""AETHER-431: bounded run-bound ZIP bytes, beyond artifact metadata."""
import argparse, hashlib, io, json, os, urllib.error, urllib.request, zipfile
from pathlib import Path

API='https://api.github.com/repos/DavidWise01/oasis/actions'
HOLD={'operational_authority':'HOLD','physical_act_allowed':False,'physical_qualification_percent':0,'independent_custody_verified':False,'trusted_timestamp_verified':False,'historical_finality_verified':False}
TARGETS={
'427':{'source_commit':'32c095cbede3daa6da5f7592a6497f1fba48f764','workflow':'.github/workflows/aether427-runtime.yml','job':'runtime-fingerprint','artifact':'aether427-prospective-runtime-hold','member':'runtime.json'},
'428':{'source_commit':'9687310bd398127463648b8f5d1cab1aa6f5aced','workflow':'.github/workflows/aether428-runtime-reconcile.yml','job':'reconcile-runtime','artifact':'aether428-runtime-job-reconciliation-hold','member':'reconciliation.json'}}
MAX_ZIP=1048576;MAX_MEMBER=65536

def need(flag,reason):
    if not flag: raise ValueError(reason)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def validate_hold(obj):
    need(type(obj) is dict and all(type(obj.get(k)) is type(v) and obj[k]==v for k,v in HOLD.items()),'HOLD_FORK')
def unzip(raw,member):
    need(type(raw) is bytes and 0<len(raw)<=MAX_ZIP,'ZIP_SIZE')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members=z.infolist();need(len(members)==1,'ZIP_MEMBER_COUNT')
            info=members[0]
            directory='aether'+('427' if member=='runtime.json' else '428')+'-output/'
            need(info.filename in (member,directory+member),'ZIP_MEMBER_NAME')
            need(not info.is_dir() and 0<info.file_size<=MAX_MEMBER,'ZIP_MEMBER_SIZE')
            need((info.external_attr>>16)&0o170000!=0o120000,'ZIP_SYMLINK')
            data=z.read(info)
    except (zipfile.BadZipFile,RuntimeError,OSError) as error:
        raise ValueError('ZIP_CORRUPT') from error
    need(0<len(data)<=MAX_MEMBER,'ZIP_DECOMPRESS_BOUND')
    return data
def verify(phase,run,job,artifact,archive):
    need(phase in TARGETS,'UNKNOWN_PHASE')
    target=TARGETS[phase]
    need(type(run) is dict and type(run.get('id')) is int and run['id']>0
         and type(run.get('run_attempt')) is int and run['run_attempt']>0
         and run.get('head_sha')==target['source_commit']
         and run.get('path') in (target['workflow'],target['workflow']+'@refs/heads/main')
         and run.get('status')=='completed','RUN_IDENTITY')
    need(type(job) is dict and type(job.get('id')) is int and job['id']>0
         and job.get('run_id')==run['id'] and job.get('name')==target['job']
         and job.get('run_attempt',run['run_attempt'])==run['run_attempt']
         and job.get('status')=='completed' and job.get('conclusion')=='success','JOB_IDENTITY')
    need(type(artifact) is dict and type(artifact.get('id')) is int and artifact['id']>0
         and artifact.get('name')==target['artifact'] and artifact.get('expired') is False
         and type(artifact.get('workflow_run')) is dict
         and artifact['workflow_run'].get('id')==run['id'],'ARTIFACT_IDENTITY')
    content=unzip(archive,target['member'])
    try: receipt=json.loads(content)
    except (ValueError,UnicodeError) as error:raise ValueError('INVALID_MEMBER_JSON') from error
    need(type(receipt) is dict,'MEMBER_JSON_OBJECT')
    if phase=='427':
        need(set(receipt)=={'payload','payload_sha256'},'427_RECEIPT_KEYS')
        payload=receipt['payload'];validate_hold(payload)
        need(receipt['payload_sha256']==sha(canonical(payload)),'427_PAYLOAD_DIGEST')
        need(payload.get('schema')=='AETHER-427/prospective-job-runtime-v1'
             and payload.get('repository')=='DavidWise01/oasis'
             and payload.get('source_commit')==target['source_commit']
             and type(payload.get('run_id')) is int and payload['run_id']==run['id']
             and type(payload.get('run_attempt')) is int and payload['run_attempt']==run['run_attempt']
             and payload.get('job_key')==target['job']
             and payload.get('workflow_ref')=='DavidWise01/oasis/'+target['workflow']+'@refs/heads/main','427_PAYLOAD_IDENTITY')
        need(type(payload.get('runtime')) is dict and set(payload['runtime'])=={'python','os','architecture'},'427_RUNTIME_SCHEMA')
    else:
        validate_hold(receipt)
        need(receipt.get('classification') in ('HOSTED_RUNTIME_JOB_ARTIFACT_CORRELATED_HOLD',
           'SOURCE_RUN_NOT_OBSERVED_HOLD','JOBS_NOT_OBSERVED_HOLD',
           'ARTIFACT_BYTES_NOT_OBSERVED_HOLD','RUNTIME_RECONCILIATION_QUARANTINE_HOLD',
           'HOSTED_ACQUISITION_QUARANTINE_HOLD'),'428_REPORT_CLASSIFICATION')
    return {**HOLD,'classification':'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD',
            'phase':phase,'run_id':run['id'],'run_attempt':run['run_attempt'],
            'job_id':job['id'],'artifact_id':artifact['id'],
            'zip_bytes':len(archive),'zip_sha256':sha(archive),
            'member_bytes':len(content),'member_sha256':sha(content),
            'artifact_contents_verified':True,'independent_artifact_custody_verified':False,
            'source_job_report_classification':receipt.get('classification') if phase=='428' else 'PROSPECTIVE_JOB_FINGERPRINT_VALID_HOLD'}
def assess(phase,run=None,job=None,artifact=None,archive=None):
    if run is None:return {**HOLD,'classification':'SOURCE_RUN_NOT_OBSERVED_HOLD','phase':phase}
    if job is None:return {**HOLD,'classification':'SOURCE_JOB_NOT_OBSERVED_HOLD','phase':phase}
    if artifact is None:return {**HOLD,'classification':'SOURCE_ARTIFACT_NOT_OBSERVED_HOLD','phase':phase}
    if archive is None:return {**HOLD,'classification':'SOURCE_ARTIFACT_BYTES_NOT_OBSERVED_HOLD','phase':phase}
    try:return verify(phase,run,job,artifact,archive)
    except (ValueError,TypeError,KeyError,AttributeError) as error:
        return {**HOLD,'phase':phase,'classification':'ARTIFACT_BYTES_QUARANTINE_HOLD','reason':str(error)[:120]}
def get_bytes(url,max_size=MAX_ZIP):
    need(url.startswith(API+'/'),'API_HOST')
    headers={'Accept':'application/vnd.github+json','User-Agent':'AETHER-431-RS','X-GitHub-Api-Version':'2022-11-28'}
    if os.environ.get('GITHUB_TOKEN'):headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    class Redirection(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,hdrs,newurl):
            need(newurl.startswith('https://'),'REDIRECT_HTTPS')
            redirected=super().redirect_request(req,fp,code,msg,hdrs,newurl)
            if redirected:
                redirected.remove_header('Authorization')
                redirected.remove_unredirected_header('Authorization')
            return redirected
    with urllib.request.build_opener(Redirection()).open(
            urllib.request.Request(url,headers=headers),timeout=20) as response:
        data=response.read(max_size+1)
    need(0<len(data)<=max_size,'HTTP_BODY_BOUND')
    return data
def live(phase,run_id):
    need(phase in TARGETS,'UNKNOWN_PHASE')
    need(type(run_id) is int and run_id>0,'RUN_ID')
    def get(path):return json.loads(get_bytes(API+path,1048576))
    run=get('/runs/'+str(run_id))
    jobs=get('/runs/'+str(run_id)+'/jobs?per_page=100')
    arts=get('/runs/'+str(run_id)+'/artifacts?per_page=100')
    need(jobs.get('total_count')==len(jobs.get('jobs',[])) and
         arts.get('total_count')==len(arts.get('artifacts',[])),'PAGINATION_INCOMPLETE')
    matches=[j for j in jobs['jobs'] if j.get('name')==TARGETS[phase]['job']]
    artifacts=[a for a in arts['artifacts'] if a.get('name')==TARGETS[phase]['artifact']]
    need(len(matches)==1 and len(artifacts)==1,'JOB_OR_ARTIFACT_NOT_UNIQUE')
    archive=get_bytes(API+'/artifacts/'+str(artifacts[0]['id'])+'/zip')
    return verify(phase,run,matches[0],artifacts[0],archive)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--phase',choices=('427','428'),required=True)
    parser.add_argument('--run-id',type=int)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    try:result=live(args.phase,args.run_id) if args.run_id else assess(args.phase)
    except (ValueError,OSError,urllib.error.URLError) as error:
        result={**HOLD,'phase':args.phase,'classification':'LIVE_ACQUISITION_UNAVAILABLE_HOLD','error_type':type(error).__name__}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    need(not args.out.is_symlink(),'OUTPUT_SYMLINK')
    raw=canonical(result)+b'\n'
    with args.out.open('xb') as file:file.write(raw);file.flush();os.fsync(file.fileno())
    print(json.dumps({'classification':result['classification'],'sha256':sha(raw)}))
    return 0 if result['classification']=='SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD' else 1
if __name__=='__main__':raise SystemExit(main())
