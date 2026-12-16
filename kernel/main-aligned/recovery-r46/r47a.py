import hashlib,json,tempfile,pathlib,multiprocessing as mp
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey,Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from r46c import publish

def digest(b): return hashlib.sha256(b).hexdigest()
def build(p,i,k):
    p.mkdir(); hashes={}
    for j in range(64):
        name=f'{j:02}.jsonl'; b=b''.join((json.dumps([i,j*64+r])+'\n').encode() for r in range(64)); (p/name).write_bytes(b); hashes[name]=digest(b)
    m=json.dumps(hashes,sort_keys=True).encode(); (p/'manifest').write_bytes(m); (p/'signature').write_bytes(k.sign(m))
def verify(p,k):
    try:
        m=(p/'manifest').read_bytes(); k.verify((p/'signature').read_bytes(),m); h=json.loads(m)
        names={f'{j:02}.jsonl' for j in range(64)}
        return set(h)==names and {x.name for x in p.iterdir()}==names|{'manifest','signature'} and all(digest((p/n).read_bytes())==h[n] and len((p/n).read_bytes().splitlines())==64 for n in names)
    except Exception:return False
def worker(root,i,key,gate,q):
    p=pathlib.Path(root); s=p/str(i); gate.wait(); q.put((i,publish(s,p/'archive') if verify(s,Ed25519PublicKey.from_public_bytes(key)) else 'INVALID'))
def trial(mode):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); k=Ed25519PrivateKey.generate(); key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        for i in range(4):
            build(p/str(i),i,k)
            if mode=='invalid' or mode=='mixed' and i>0:(p/str(i)/'00.jsonl').write_bytes(b'changed')
        gate=mp.Event();q=mp.Queue();ps=[mp.Process(target=worker,args=(root,i,key,gate,q)) for i in range(4)]
        for x in ps:x.start()
        gate.set();r=[q.get(timeout=10) for x in ps]
        for x in ps:x.join(5);assert x.exitcode==0
        w=[i for i,s in r if s=='ADMIT'];assert len(w)==int(mode!='invalid');assert sum(s=='INVALID' for i,s in r)=={'valid':0,'mixed':3,'invalid':4}[mode]
        if w:assert verify(p/'archive',k.public_key())
        else:assert not (p/'archive').exists()
if __name__=='__main__':
    for mode in ('valid','mixed','invalid'):
        for _ in range(5):trial(mode)
        print(mode,'5/5 PASS',flush=True)
