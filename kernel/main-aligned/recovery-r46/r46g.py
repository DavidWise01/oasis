import tempfile, pathlib, shutil, hashlib, json
from r46c import publish
from r46e import verify
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

def trial(mode):
    with tempfile.TemporaryDirectory() as root:
        p=pathlib.Path(root); s=p/'source'; s.mkdir(); k=Ed25519PrivateKey.generate()
        b=b'original'; m=json.dumps({'sha256':hashlib.sha256(b).hexdigest()}).encode()
        for name,data in [('segment',b),('manifest',m),('signature',k.sign(m))]: (s/name).write_bytes(data)
        private=p/'private'; private.mkdir(mode=0o700); snap=private/'snapshot'; shutil.copytree(s,snap)
        if mode=='source': (s/'segment').write_bytes(b'changed')
        if mode=='snapshot': (snap/'segment').write_bytes(b'changed')
        if mode=='signature': (snap/'signature').write_bytes(bytes(64))
        valid=verify(snap,k.public_key())
        assert valid==(mode in ('clean','source','existing'))
        if not valid: assert not (p/'archive').exists(); return
        if mode=='existing': (p/'archive').mkdir(); (p/'archive'/'retained').write_bytes(b'prior')
        expected={x.name:x.read_bytes() for x in snap.iterdir()}
        result=publish(snap,p/'archive')
        assert result==('HOLD' if mode=='existing' else 'ADMIT')
        assert {x.name:x.read_bytes() for x in (p/'archive').iterdir()}==({'retained':b'prior'} if mode=='existing' else expected)
if __name__=='__main__':
    for mode in ('clean','source','snapshot','signature','existing'):
        for _ in range(20): trial(mode)
        print(mode,'20/20 PASS')
