"""R43 synthetic streaming archive; read-only input, no authority."""
import hashlib, json, sqlite3, tempfile, shutil
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

ROOT='822153ca94170a82e34b99905bd94b10bd2065c6f80ac8420b47a3c121353e2c'
ZERO='0'*64
WIDTH,LIMIT,FRAME,PAYLOAD=64,4096,2048,256

def enc(x): return json.dumps(x,separators=(',',':'),ensure_ascii=True).encode('ascii')
def sha(x): return hashlib.sha256(x).hexdigest()
def step(c,e): return sha(b'OASIS/R43/step\0'+bytes.fromhex(c)+bytes.fromhex(e))
def name(i): return f'{i:04d}.jsonl'

def produce(path,count,key):
    path.mkdir(); prev=running=ZERO
    for start in range(0,count,WIDTH):
        with (path/name(start//WIDTH)).open('wb') as f:
            for i in range(start+1,min(start+WIDTH,count)+1):
                p=enc(['fixture',i]); e=sha(p); running=step(running,e)
                body=['OASIS/R43',ROOT,i,prev,e,running]
                raw=enc([body,key.sign(enc(body)).hex(),p.hex()])
                f.write(raw+b'\n'); prev=sha(raw)
    return prev

def review(path,count,pin,public):
    try:
        if type(count) is not int or not 1<=count<=LIMIT: return 'HOLD'
        segments=(count+WIDTH-1)//WIDTH
        inventory=set()
        for entry in path.iterdir():
            if len(inventory)>=segments or entry.is_symlink() or not entry.is_file(): return 'HOLD'
            inventory.add(entry.name)
        if inventory!={name(i) for i in range(segments)}: return 'HOLD'
        prev=running=ZERO; n=0
        with tempfile.TemporaryDirectory() as td:
            db=sqlite3.connect(Path(td)/'seen.db')
            try:
                db.execute('PRAGMA cache_size=-64')
                db.execute('CREATE TABLE seen(event TEXT PRIMARY KEY) WITHOUT ROWID')
                for s in range(segments):
                    with (path/name(s)).open('rb') as f:
                        for _ in range(min(WIDTH,count-n)):
                            line=f.readline(FRAME+1)
                            if not line.endswith(b'\n') or len(line)>FRAME: return 'HOLD'
                            raw=line[:-1]; obj=json.loads(raw)
                            if type(obj) is not list or len(obj)!=3 or enc(obj)!=raw: return 'HOLD'
                            body,sig,phex=obj
                            if type(sig) is not str or len(sig)!=128 or type(phex) is not str or not 2<=len(phex)<=2*PAYLOAD: return 'HOLD'
                            p=bytes.fromhex(phex)
                            if p.hex()!=phex or bytes.fromhex(sig).hex()!=sig: return 'HOLD'
                            e=sha(p); running=step(running,e); n+=1
                            if body!=['OASIS/R43',ROOT,n,prev,e,running] or type(body[2]) is not int: return 'HOLD'
                            public.verify(bytes.fromhex(sig),enc(body))
                            db.execute('INSERT INTO seen VALUES(?)',(e,)); prev=sha(raw)
                        if f.read(1): return 'HOLD'
                return 'MATCH' if n==count and prev==pin else 'HOLD'
            finally: db.close()
    except (OSError,sqlite3.Error,ValueError,TypeError,IndexError,InvalidSignature,RecursionError): return 'HOLD'

def run():
    key=Ed25519PrivateKey.generate(); public=key.public_key(); outcomes={}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); live=root/'live'; pin=produce(live,1024,key)
        def check(label,path,count,tip,expected,pub=public):
            before={x.name:sha(x.read_bytes()) for x in path.iterdir() if x.is_file() and not x.is_symlink()} if path.exists() else {}
            got=review(path,count,tip,pub); assert got==expected,(label,got)
            after={x.name:sha(x.read_bytes()) for x in path.iterdir() if x.is_file() and not x.is_symlink()} if path.exists() else {}
            assert before==after; outcomes[label]=got
        check('complete_1024',live,1024,pin,'MATCH'); check('repeat',live,1024,pin,'MATCH')
        for n in (1,64,65):
            d=root/f'n{n}'; t=produce(d,n,key); check(f'boundary_{n}',d,n,t,'MATCH')
        old=root/'n64'; oldpin=sha((old/name(0)).read_bytes().splitlines()[-1])
        check('old_archive_old_pin',old,64,oldpin,'MATCH'); check('old_archive_current_pin',old,64,pin,'HOLD')
        check('count_over_limit',live,LIMIT+1,pin,'HOLD'); check('wrong_count',live,1023,pin,'HOLD')
        check('wrong_pin',live,1024,ZERO,'HOLD'); check('wrong_key',live,1024,pin,'HOLD',Ed25519PrivateKey.generate().public_key())
        check('missing_directory',root/'absent',1024,pin,'HOLD')
        for label in ('missing_segment','extra_segment','truncated_frame','oversize_frame','extra_frame','changed_payload','reordered_frames'):
            d=root/label; shutil.copytree(live,d); f=d/name(0); lines=f.read_bytes().splitlines(keepends=True)
            if label=='missing_segment': f.unlink()
            elif label=='extra_segment': (d/name(16)).write_bytes(b'')
            elif label=='truncated_frame': f.write_bytes(b''.join(lines[:-1])+lines[-1][:-1])
            elif label=='oversize_frame': f.write_bytes(b'x'*(FRAME+1)+b'\n'+b''.join(lines[1:]))
            elif label=='extra_frame': f.write_bytes(b''.join(lines)+lines[0])
            elif label=='changed_payload':
                obj=json.loads(lines[0]); obj[2]=b'changed'.hex(); f.write_bytes(enc(obj)+b'\n'+b''.join(lines[1:]))
            else: f.write_bytes(b''.join([lines[1],lines[0],*lines[2:]]))
            check(label,d,1024,pin,'HOLD')
        # A signed successor with a repeated payload must fail the disk index.
        d=root/'duplicate'; t=produce(d,2,key); f=d/name(0); lines=f.read_bytes().splitlines(); body,sig,p=json.loads(lines[0]); e=sha(bytes.fromhex(p))
        b=['OASIS/R43',ROOT,2,sha(lines[0]),e,step(body[-1],e)]; raw=enc([b,key.sign(enc(b)).hex(),p]); f.write_bytes(lines[0]+b'\n'+raw+b'\n')
        check('duplicate_event',d,2,sha(raw),'HOLD')
        return dict(checks=len(outcomes),match=list(outcomes.values()).count('MATCH'),hold=list(outcomes.values()).count('HOLD'),mismatches=0,expected_limitations=1,archive_records=1024,segments=16,archive_bytes=sum(x.stat().st_size for x in live.iterdir()),outcomes=outcomes,authority='HOLD')

if __name__=='__main__': print(json.dumps(run(),indent=2,sort_keys=True))
