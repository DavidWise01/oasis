import multiprocessing as mp
import pathlib,tempfile,shutil,hashlib,json,signal
from r46c import publish
from r46e import verify
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

def worker(root,i,key,conn,mode):
    p=pathlib.Path(root); private=p/f'private{i}'; private.mkdir(mode=0o700)
    s=private/'snapshot'; shutil.copytree(p/f'source{i}',s)
    if not verify(s,key): conn.send('INVALID'); return
    conn.send('READY'); assert conn.recv()=='GO'
    if mode=='before' and i==0: signal.pause()
    result=publish(s,p/'archive'); conn.send(result)
    if mode=='after' and result=='ADMIT': signal.pause()

def trial(mode):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); k=Ed25519PrivateKey.generate(); key=k.public_key(); ps=[]; pipes=[]; states=[]
        for i in range(4):
            s=p/f'source{i}';s.mkdir(); b=str(i).encode(); m=json.dumps({'sha256':hashlib.sha256(b).hexdigest()}).encode()
            for name,data in [('segment',b),('manifest',m),('signature',k.sign(m))]: (s/name).write_bytes(data)
            if mode=='mixed' and i>0 or mode=='invalid': (s/'segment').write_bytes(b'changed')
            rx,tx=mp.Pipe(True); proc=mp.Process(target=worker,args=(root,i,key,tx,mode));proc.start();tx.close();ps.append(proc);pipes.append(rx)
        try:
            for rx in pipes: assert rx.poll(5); states.append(rx.recv())
            for i in range(4): (p/f'source{i}'/'segment').write_bytes(b'new source')
            if mode=='before': ps[0].kill();ps[0].join(5);assert ps[0].exitcode==-signal.SIGKILL
            for i,rx in enumerate(pipes):
                if states[i]!='INVALID' and not (mode=='before' and i==0): rx.send('GO')
            winners=[]
            for i,rx in enumerate(pipes):
                if states[i]=='INVALID' or (mode=='before' and i==0): continue
                assert rx.poll(5); result=rx.recv();assert result in ('ADMIT','HOLD')
                if result=='ADMIT':
                    winners.append(i)
                    if mode=='after': ps[i].kill();ps[i].join(5);assert ps[i].exitcode==-signal.SIGKILL
            assert len(winners)==int(mode!='invalid')
            if winners: assert verify(p/'archive',key) and (p/'archive'/'segment').read_bytes()==str(winners[0]).encode()
            else: assert not (p/'archive').exists()
            for i,proc in enumerate(ps):
                proc.join(5);assert proc.exitcode==(-signal.SIGKILL if (mode=='before' and i==0) or (mode=='after' and i in winners) else 0)
        finally:
            for proc in ps:
                if proc.is_alive():proc.kill()
                proc.join()
            for rx in pipes:rx.close()
if __name__=='__main__':
    for mode in ('valid','mixed','invalid','before','after'):
        for _ in range(10):trial(mode)
        print(mode,'10/10 PASS')
