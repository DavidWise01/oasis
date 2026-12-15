import hashlib,json,tempfile,pathlib,multiprocessing as mp
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey,Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from r46c import publish

def verify(p,key):
    try:
        m=(p/'manifest').read_bytes(); key.verify((p/'signature').read_bytes(),m)
        return json.loads(m)=={'sha256':hashlib.sha256((p/'segment').read_bytes()).hexdigest()}
    except Exception:return False

def worker(root,i,key,gate,q):
    p=pathlib.Path(root); s=p/str(i); gate.wait()
    q.put((i,publish(s,p/'archive') if verify(s,Ed25519PublicKey.from_public_bytes(key)) else 'INVALID'))

def trial(mode):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); k=Ed25519PrivateKey.generate(); key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        for i in range(4):
            s=p/str(i);s.mkdir(); b=str(i).encode();m=json.dumps({'sha256':hashlib.sha256(b).hexdigest()}).encode();(s/'segment').write_bytes(b);(s/'manifest').write_bytes(m);(s/'signature').write_bytes(k.sign(m))
            if mode=='mixed' and i>0 or mode=='invalid':(s/'segment').write_bytes(b'tampered')
        gate=mp.Event();q=mp.Queue();ps=[mp.Process(target=worker,args=(root,i,key,gate,q)) for i in range(4)]
        for x in ps:x.start()
        gate.set();r=[q.get(timeout=5) for x in ps]
        for x in ps:x.join(5);assert x.exitcode==0
        w=[i for i,s in r if s=='ADMIT'];assert len(w)==int(mode!='invalid')
        assert sum(s=='INVALID' for i,s in r)=={'mixed':3,'invalid':4,'valid':0}[mode]
        if w:assert verify(p/'archive',k.public_key()) and (p/'archive'/'segment').read_bytes()==str(w[0]).encode()
        else:assert not (p/'archive').exists()
if __name__=='__main__':
    for mode in ('valid','mixed','invalid'):
        for _ in range(10):trial(mode)
        print(mode,'10/10 PASS')
