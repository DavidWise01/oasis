import multiprocessing as mp
import pathlib, tempfile, os, signal, json
from r46c import publish, stage

def worker(root, phase, conn):
    p=pathlib.Path(root)
    if phase=='after':
        assert publish(p/'candidate',p/'archive')=='ADMIT'
    conn.send('boundary')
    signal.pause()

def trial(phase):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); dest=p/'archive'
        stage(p/'candidate',1)
        ctx=mp.get_context('fork'); rx,tx=ctx.Pipe(False)
        proc=ctx.Process(target=worker,args=(root,phase,tx));proc.start();tx.close()
        try:
            assert rx.poll(5) and rx.recv()=='boundary'
        finally:
            proc.kill();proc.join(5);rx.close()
        assert proc.exitcode==-signal.SIGKILL
        if phase=='before':
            assert not dest.exists()
            assert publish(p/'candidate',dest)=='ADMIT'
        else:
            assert not (p/'candidate').exists()
        assert {x.name:x.read_bytes() for x in dest.iterdir()}=={'manifest':b'1','segment':b'segment:1'}
        stage(p/'retry',2)
        assert publish(p/'retry',dest)=='HOLD'
        assert {x.name:x.read_bytes() for x in dest.iterdir()}=={'manifest':b'1','segment':b'segment:1'}

if __name__=='__main__':
    results={}
    for phase in ('before','after'):
        for _ in range(20):trial(phase)
        results[phase]=20
    print(json.dumps(results))
