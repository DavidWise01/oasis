"""R46B isolated file admission primitive; not archive integration."""
import multiprocessing as mp
import os, tempfile, pathlib

def worker(root, i, gate, q):
    p=pathlib.Path(root); stage=p/f'candidate-{i}'
    stage.write_bytes(f'candidate:{i}'.encode())
    gate.wait()
    try:
        os.link(stage,p/'admitted'); q.put((i,'ADMIT'))
    except FileExistsError: q.put((i,'HOLD'))
    except OSError: q.put((i,'ERROR'))

def trial(n, existing=False):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); dest=p/'admitted'
        if existing: dest.write_bytes(b'original')
        ctx=mp.get_context('fork'); gate=ctx.Event(); q=ctx.Queue()
        ps=[ctx.Process(target=worker,args=(root,i,gate,q)) for i in range(n)]
        for x in ps:x.start()
        gate.set()
        results=[q.get(timeout=10) for _ in ps]
        for x in ps:x.join(10); assert x.exitcode==0
        winners=[i for i,s in results if s=='ADMIT']
        assert all(s in ('ADMIT','HOLD') for _,s in results)
        assert len(winners)==(0 if existing else 1)
        assert dest.read_bytes()==(b'original' if existing else f'candidate:{winners[0]}'.encode())
        return len(winners)
if __name__=='__main__':
    for n in (2,8,16):
        for existing in (False,True):
            for _ in range(10):trial(n,existing)
            print(n,existing,'10/10 PASS')
