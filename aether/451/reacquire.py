"""AETHER-451: repair GitHub artifact redirects without mutating frozen 445/446."""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
for p in (ROOT/'446',ROOT/'445'):
    sys.path.insert(0,str(p))
import reconcile as q
import diagnostic_receipt as old

PIN_RUN_445=46768632055
PIN_ARTIFACT_445=15549768830

class CredentialStrippingRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not newurl.lower().startswith('https://'):
            raise ValueError('REDIRECT_NOT_HTTPS')
        target=super().redirect_request(req,fp,code,msg,headers,newurl)
        if target is not None:
            target.remove_header('Authorization')
            target.remove_header('Proxy-Authorization')
        return target

def safe_fetch(path,cap=1048576,opener=None):
    if not isinstance(path,str) or not path.startswith('/') or '://' in path:
        raise ValueError('API_PATH_INVALID')
    headers={'Accept':'application/vnd.github+json',
             'User-Agent':'AETHER-451-RS',
             'X-GitHub-Api-Version':'2022-11-28'}
    if os.getenv('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    req=urllib.request.Request(old.API+path,headers=headers)
    op=opener or urllib.request.build_opener(CredentialStrippingRedirect())
    with op.open(req,timeout=20) as response:
        raw=response.read(cap+1)
    if not 0<len(raw)<=cap:
        raise ValueError('API_RESPONSE_BOUND')
    return raw

def execute(run_id=PIN_RUN_445):
    old.fetch=safe_fetch
    return q.live(run_id)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    try:
        record=execute()
    except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as exc:
        record={**q.HOLD,
                'classification':'AETHER451_TRANSPORT_OR_SOURCE_UNAVAILABLE_HOLD',
                'error_type':type(exc).__name__,
                'reason':str(exc)[:120],
                'source_445_run_id':PIN_RUN_445,
                'source_445_artifact_id':PIN_ARTIFACT_445,
                'distinct_custody_domains':1,
                'independent_original_444_custody':False}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():
        raise SystemExit('OUTPUT_ALREADY_EXISTS')
    raw=(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n').encode()
    with args.out.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=raw:
        raise SystemExit('OUTPUT_READBACK_FAILED')
    print(record['classification'])
    return 0 if record['classification']=='GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD' else 1

if __name__=='__main__':raise SystemExit(main())
