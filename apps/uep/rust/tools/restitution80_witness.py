"""RESTITUTION-80: Ed25519 test witnesses and durable append-only highwater. .dlw"""
import hashlib, pathlib, subprocess, tempfile, os, json, sys
PIN = bytes.fromhex("667190a55cced3ea80e3d8b675c4a8330e7ae92f4f70ba04e52399e538a306ba")
DOMAIN = b"OASIS/RESTITUTION/WITNESS/v1\0"
def message(root, epoch, digest):
    return DOMAIN + bytes([root]) + epoch.to_bytes(8,"big") + digest
def run(*args):
    return subprocess.run(args, capture_output=True, check=False)
def verify(pub, msg, sig):
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)
        (p/"msg").write_bytes(msg); (p/"sig").write_bytes(sig)
        return run("openssl","pkeyutl","-verify","-pubin","-inkey",str(pub),"-rawin","-in",str(p/"msg"),"-sigfile",str(p/"sig")).returncode==0
def admit(directory, package, claims, registry):
    digest=hashlib.sha256(package).digest()
    if len(package)<208 or len(package)>1048576 or digest!=PIN: return False
    epoch=int.from_bytes(package[:8],"big")
    if epoch!=1260 or set(registry)!={1,2,3}: return False
    if len({hashlib.sha256(p.read_bytes()).digest() for p in registry.values()})!=3: return False
    if len(claims)!=3 or {r for r,s in claims}!={1,2,3}: return False
    if not all(verify(registry[r],message(r,epoch,digest),s) for r,s in claims): return False
    # Fixed epoch, exclusive creation rejects concurrent replay and survives process restart.
    # Deletion or replacement by a privileged storage actor is outside this threat model.
    record=directory/str(epoch)
    try: fd=os.open(record,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError: return False
    with os.fdopen(fd,"wb") as f:
        f.write(digest.hex().encode()+b"\n"); f.flush(); os.fsync(f.fileno())
    fd=os.open(directory,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return True
def main():
    package=pathlib.Path(sys.argv[1]).read_bytes()
    out=pathlib.Path(sys.argv[2]); out.mkdir()
    registry={}; claims=[]
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)
        for r in (1,2,3):
            key=p/f"{r}.key"; pub=out/f"w{r}.pem"; msg=p/"msg"; sig=out/f"w{r}.sig"
            assert run("openssl","genpkey","-algorithm","ED25519","-out",str(key)).returncode==0
            assert run("openssl","pkey","-in",str(key),"-pubout","-out",str(pub)).returncode==0
            msg.write_bytes(message(r,1260,PIN))
            assert run("openssl","pkeyutl","-sign","-inkey",str(key),"-rawin","-in",str(msg),"-out",str(sig)).returncode==0
            registry[r]=pub; claims.append((r,sig.read_bytes()))
        state=out/"highwater"; state.mkdir()
        assert not admit(state,package,claims[:2],registry)
        assert not admit(state,package,[claims[0],claims[0],claims[2]],registry)
        assert not admit(state,package,claims,{1:registry[1],2:registry[1],3:registry[3]})
        assert not admit(state,package,[(1,claims[1][1]),*claims[1:]],registry)
        assert not admit(state,package[:-1]+bytes([package[-1]^1]),claims,registry)
        assert not admit(state,package,[(1,bytes(64)),*claims[1:]],registry)
        assert not list(state.iterdir())
        assert admit(state,package,claims,registry)
        assert not admit(state,package,claims,registry)
        assert (state/"1260").read_text().strip()==PIN.hex()
    print(json.dumps({"accepted":1,"rejected":7,"algorithm":"Ed25519","custody":"same-run synthetic keys","persistent_fixed_epoch":True,"independent_custody":False}))
if __name__=="__main__": main()
