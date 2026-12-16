import multiprocessing as mp, pathlib, tempfile, signal
from r47a import build, verify, Ed25519PrivateKey
from r46c import publish

def worker(root, phase, key, tx):
    p=pathlib.Path(root)
    assert verify(p/'candidate',key)
    if phase=='after': assert publish(p/'candidate',p/'archive')=='ADMIT'
    tx.send('ready'); signal.pause()

def inventory(p): return {x.name:x.read_bytes() for x in p.iterdir()}

def trial(phase):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); k=Ed25519PrivateKey.generate(); key=k.public_key()
        build(p/'candidate',1,k); expected=inventory(p/'candidate')
        ctx=mp.get_context('fork'); rx,tx=ctx.Pipe(False)
        proc=ctx.Process(target=worker,args=(root,phase,key,tx));proc.start();tx.close()
        try: assert rx.poll(5) and rx.recv()=='ready'
        finally: proc.kill();proc.join(5);rx.close()
        assert proc.exitcode==-signal.SIGKILL
        dest=p/'archive'
        if phase=='before':
            assert not dest.exists() and verify(p/'candidate',key)
            assert publish(p/'candidate',dest)=='ADMIT'
        else: assert not (p/'candidate').exists()
        assert verify(dest,key) and inventory(dest)==expected
        build(p/'retry',2,k); assert verify(p/'retry',key)
        assert publish(p/'retry',dest)=='HOLD'
        assert inventory(dest)==expected

if __name__=='__main__':
    for phase in ('before','after'):
        for _ in range(10): trial(phase)
        print(phase,'10/10 PASS',flush=True)
