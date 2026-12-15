"""R44: synthetic R43 capacity benchmark; no authority or production claims."""
import hashlib, importlib.util, json, resource, subprocess, sys, tempfile, time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

EXPECTED='5c11ad63aa29384e943395e4bea04e411c25f252e993d2cab257ebd5558a3385'
def load(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=EXPECTED: raise ValueError('R43 source digest mismatch')
    spec=importlib.util.spec_from_file_location('r43',path)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def worker(source,path,count,pin,pub):
    m=load(source); key=Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub))
    start=time.perf_counter(); verdict=m.review(path,count,pin,key); elapsed=time.perf_counter()-start
    return dict(verdict=verdict,seconds=elapsed,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

def inventory(path):
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(path.iterdir())}

def run(source):
    m=load(source); key=Ed25519PrivateKey.generate(); pub=key.public_key().public_bytes_raw().hex(); outcomes={}; benchmarks=[]
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        def check(label,path,count,pin,expected,measure=False):
            before=inventory(path)
            r=subprocess.run([sys.executable,__file__,'worker',str(source),str(path),str(count),pin,pub],capture_output=True,text=True,check=True,timeout=30)
            result=json.loads(r.stdout); assert result['verdict']==expected,(label,result)
            assert before==inventory(path),label
            outcomes[label]=result['verdict']
            if measure: benchmarks.append(dict(label=label,records=count,segments=len(before),archive_bytes=sum(p.stat().st_size for p in path.iterdir()),records_per_second=count/result['seconds'],**result))
        for n in (1024,2048,4095,4096):
            d=root/str(n); pin=m.produce(d,n,key)
            check('capacity_'+str(n),d,n,pin,'MATCH',True)
        d=root/'4096'; check('full_repeat',d,4096,pin,'MATCH',True)
        check('over_capacity',d,4097,pin,'HOLD')
        check('wrong_count',d,4095,pin,'HOLD')
        check('wrong_pin',d,4096,m.ZERO,'HOLD')
        last=d/m.name(63); saved=last.read_bytes()
        last.write_bytes(saved[:-1]); check('truncated_final_frame',d,4096,pin,'HOLD'); last.write_bytes(saved)
        last.unlink(); check('missing_final_segment',d,4096,pin,'HOLD'); last.write_bytes(saved)
        (d/m.name(64)).write_bytes(b''); check('extra_segment',d,4096,pin,'HOLD'); (d/m.name(64)).unlink()
        check('restored_fixture',d,4096,pin,'MATCH')
    return dict(checks=len(outcomes),match=list(outcomes.values()).count('MATCH'),hold=list(outcomes.values()).count('HOLD'),mismatches=0,outcomes=outcomes,benchmarks=benchmarks,authority='HOLD',scope='Linux child peak RSS includes interpreter and imports; timings exclude worker startup and inventory hashing; same-host warm-cache runs; synthetic fixtures')

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='worker': print(json.dumps(worker(Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]),sys.argv[5],sys.argv[6])))
    else: print(json.dumps(run(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).with_name('R43_streaming_archive.py').resolve()),indent=2,sort_keys=True))
