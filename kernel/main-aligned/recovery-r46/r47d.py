import multiprocessing as mp, pathlib, tempfile, signal
from r47a import build, verify, Ed25519PrivateKey
from r47b import inventory
from r46c import publish

def worker(p,i,key,c):
    s=p/str(i)
    valid=verify(s,key)
    c.send('ready'); c.recv()
    c.send(publish(s,p/'archive') if valid else 'INVALID'); c.recv()

def trial(phase):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); k=Ed25519PrivateKey.generate(); key=k.public_key()
        ctx=mp.get_context('fork'); workers=[]; expected=[]
        try:
            for i in range(4):
                build(p/str(i),i,k)
                if i==1: (p/str(i)/'signature').write_bytes(bytes(64))
                expected.append(inventory(p/str(i)))
                a,b=ctx.Pipe(); x=ctx.Process(target=worker,args=(p,i,key,b)); x.start(); b.close(); workers.append((x,a))
            for x,a in workers: assert a.poll(5) and a.recv()=='ready'
            if phase=='after':
                workers[0][1].send('go'); assert workers[0][1].poll(5) and workers[0][1].recv()=='ADMIT'
            workers[0][0].kill(); workers[0][0].join(5); assert workers[0][0].exitcode==-signal.SIGKILL
            for x,a in workers[1:]: a.send('go')
            results=[]
            for i,(x,a) in enumerate(workers[1:],1):
                assert a.poll(5); results.append((i,a.recv())); a.send('exit'); x.join(5); assert x.exitcode==0
            winners=[i for i,s in results if s=='ADMIT']; assert len(winners)==int(phase=='before')
            assert dict(results)[1]=='INVALID'
            assert all(s in ('ADMIT','HOLD') for i,s in results if i!=1)
            assert verify(p/'archive',key) and inventory(p/'archive')==expected[0 if phase=='after' else winners[0]]
        finally:
            for x,a in workers:
                if x.is_alive(): x.kill()
                x.join(5); a.close()
if __name__=='__main__':
    for phase in ('before','after'):
        for _ in range(5): trial(phase)
        print(phase,'5/5 PASS',flush=True)
