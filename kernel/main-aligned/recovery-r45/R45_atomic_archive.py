"""R45: single-writer publication fixture, read-only verification, HOLD authority."""
import hashlib, importlib.util, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

R43_SHA='5c11ad63aa29384e943395e4bea04e411c25f252e993d2cab257ebd5558a3385'

def sha(b): return hashlib.sha256(b).hexdigest()
def enc(x): return json.dumps(x,sort_keys=True,separators=(',',':')).encode('ascii')
def load(source):
    if sha(source.read_bytes())!=R43_SHA: raise ValueError('source mismatch')
    spec=importlib.util.spec_from_file_location('r43',source)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def inventory(path):
    out=[]
    for p in sorted(path.iterdir()):
        if p.is_symlink() or not p.is_file() or len(out)>=64: raise ValueError('inventory')
        h=hashlib.sha256(); size=0
        with p.open('rb') as f:
            while b:=f.read(8192):
                size+=len(b)
                if size>64*2048: raise ValueError('segment bound')
                h.update(b)
        out.append([p.name,size,h.hexdigest()])
    return out

def review(m,path,pin,public):
    try:
        if path.is_symlink() or set(p.name for p in path.iterdir())!={'manifest.json','archive'}: return 'HOLD'
        manifest=path/'manifest.json'; archive=path/'archive'
        if manifest.is_symlink() or archive.is_symlink(): return 'HOLD'
        with manifest.open('rb') as f: raw=f.read(16385)
        if len(raw)>16384 or sha(raw)!=pin: return 'HOLD'
        body=json.loads(raw)
        if type(body) is not dict or set(body)!={'domain','count','tip','segments'} or enc(body)!=raw: return 'HOLD'
        if body['domain']!='OASIS/R45' or body['segments']!=inventory(archive): return 'HOLD'
        return m.review(archive,body['count'],body['tip'],public)
    except (OSError,ValueError,TypeError,RecursionError): return 'HOLD'

def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def publish(m,stage,final,pin,public,fault):
    # Assumes one publisher, stable staging directory, same filesystem.
    if final.exists() or final.is_symlink() or stage.parent!=final.parent: return 'HOLD'
    if review(m,stage,pin,public)!='MATCH': return 'HOLD'
    for p in [stage/'manifest.json',*(stage/'archive').iterdir()]:
        with p.open('rb') as f: os.fsync(f.fileno())
    sync_dir(stage/'archive'); sync_dir(stage)
    if fault=='before_rename': os._exit(71)
    os.rename(stage,final)
    if fault=='after_rename': os._exit(72)
    sync_dir(final.parent)
    return 'PUBLISHED'

def run(source):
    m=load(source); key=Ed25519PrivateKey.generate(); pub=key.public_key(); pubhex=pub.public_bytes_raw().hex(); outcomes={}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); template=root/'template'; template.mkdir()
        tip=m.produce(template/'archive',65,key)
        raw=enc(dict(domain='OASIS/R45',count=65,tip=tip,segments=inventory(template/'archive')))
        (template/'manifest.json').write_bytes(raw); pin=sha(raw)
        def check(label,actual,expected):
            assert actual==expected,(label,actual,expected); outcomes[label]=actual
        def stage(label):
            p=root/(label+'.stage'); shutil.copytree(template,p); return p,root/(label+'.final')
        def worker(s,f,fault):
            return subprocess.run([sys.executable,__file__,'publish',str(source),str(s),str(f),pin,pubhex,fault],capture_output=True,text=True,timeout=60)
        check('template',review(m,template,pin,pub),'MATCH')
        s,f=stage('normal'); r=worker(s,f,'none'); check('normal_exit',r.returncode,0); check('normal_publication',r.stdout.strip(),'PUBLISHED'); check('normal_readback',review(m,f,pin,pub),'MATCH'); check('normal_stage_absent',s.exists(),False)
        s2,_=stage('existing'); before=inventory(f/'archive'); r=worker(s2,f,'none'); check('existing_final',r.stdout.strip(),'HOLD'); check('existing_unchanged',inventory(f/'archive')==before,True)
        s,f=stage('pre'); r=worker(s,f,'before_rename'); check('pre_exit',r.returncode,71); check('pre_final_absent',f.exists(),False); check('pre_stage_recoverable',review(m,s,pin,pub),'MATCH'); r=worker(s,f,'none'); check('pre_retry',r.stdout.strip(),'PUBLISHED'); check('pre_retry_readback',review(m,f,pin,pub),'MATCH')
        s,f=stage('post'); r=worker(s,f,'after_rename'); check('post_exit',r.returncode,72); check('post_stage_absent',s.exists(),False); check('post_readback',review(m,f,pin,pub),'MATCH')
        s,f=stage('damaged'); p=s/'archive'/m.name(1); p.write_bytes(p.read_bytes()[:-1]); r=worker(s,f,'none'); check('damaged_stage',r.stdout.strip(),'HOLD'); check('damaged_final_absent',f.exists(),False)
        s,f=stage('manifest'); (s/'manifest.json').write_bytes(b'{}'); r=worker(s,f,'none'); check('changed_manifest',r.stdout.strip(),'HOLD'); check('changed_final_absent',f.exists(),False)
        check('wrong_pin',review(m,template,'0'*64,pub),'HOLD'); check('wrong_key',review(m,template,pin,Ed25519PrivateKey.generate().public_key()),'HOLD')
        return dict(checks=len(outcomes),mismatches=0,records=65,segments=2,manifest_bytes=len(raw),outcomes=outcomes,authority='HOLD')

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='publish':
        _,_,source,s,f,pin,pub,fault=sys.argv
        print(publish(load(Path(source)),Path(s),Path(f),pin,Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub)),fault))
    else:
        source=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).with_name('R43_streaming_archive.py').resolve()
        print(json.dumps(run(source),indent=2,sort_keys=True))
