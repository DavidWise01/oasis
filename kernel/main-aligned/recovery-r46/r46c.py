import ctypes, errno, multiprocessing as mp, tempfile, pathlib, os

def publish(src,dst):
    libc=ctypes.CDLL(None,use_errno=True)
    f=libc.renameat2
    f.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
    if f(-100,os.fsencode(src),-100,os.fsencode(dst),1)==0:return 'ADMIT'
    if ctypes.get_errno()==errno.EEXIST:return 'HOLD'
    raise OSError(ctypes.get_errno(),'atomic admission failed')

def stage(p,i):
    p.mkdir(); (p/'manifest').write_text(str(i)); (p/'segment').write_text('segment:'+str(i))

def worker(root,i,gate,q):
    p=pathlib.Path(root); gate.wait(); q.put((i,publish(p/str(i),p/'archive')))

def trial(n,existing):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); dest=p/'archive'
        if existing:stage(dest,-1)
        for i in range(n):stage(p/str(i),i)
        gate=mp.Event();q=mp.Queue(); ps=[mp.Process(target=worker,args=(root,i,gate,q)) for i in range(n)]
        for x in ps:x.start()
        gate.set(); r=[q.get(timeout=10) for x in ps]
        for x in ps:x.join(10);assert x.exitcode==0
        w=[i for i,s in r if s=='ADMIT'];assert len(w)==int(not existing)
        i=-1 if existing else w[0]
        assert (dest/'manifest').read_text()==str(i)
        assert (dest/'segment').read_text()=='segment:'+str(i)
        assert sorted(x.name for x in dest.iterdir())==['manifest','segment']

if __name__=='__main__':
    for n in (2,8,16):
        for existing in (False,True):
            for _ in range(10):trial(n,existing)
            print(n,existing,'10/10 PASS')
