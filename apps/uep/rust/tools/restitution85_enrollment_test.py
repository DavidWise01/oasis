"""Synthetic external enrollment qualification; never asserts independent custody. .dlw"""
import concurrent.futures, hashlib, json, pathlib, secrets, subprocess, sys, tempfile, time
exe=pathlib.Path(sys.argv[1]).resolve()
out=pathlib.Path(sys.argv[2]);out.mkdir()
domain=b"OASIS/RESTITUTION/ENROLL/v1\0"
def cmd(*a): return subprocess.run(a,check=True,capture_output=True)
def call(reg,sig,state):
    x=cmd(str(exe),str(reg),str(sig),str(state)).stdout.decode().strip()
    assert x in ("POSSESSION_VERIFIED","REJECT")
    return x
rows=[]
with tempfile.TemporaryDirectory() as td:
    tmp=pathlib.Path(td)
    for root in (1,2,3):
        reg=out/f"root-{root}";reg.mkdir()
        state=reg/"consumed";state.mkdir()
        key=tmp/f"key-{root}.pem"
        cmd("openssl","genpkey","-algorithm","ED25519","-out",str(key))
        cmd("openssl","pkey","-in",str(key),"-pubout","-outform","DER","-out",str(reg/"key.der"))
        der=(reg/"key.der").read_bytes()
        now=int(time.time())
        def record(nonce,issued,expires,fp=hashlib.sha256(der).digest()):
            return bytes([root])+nonce+issued.to_bytes(8,"big")+expires.to_bytes(8,"big")+fp
        def sign(raw,label):
            msg=tmp/"msg";msg.write_bytes(domain+raw)
            sig=reg/(label+".sig")
            cmd("openssl","pkeyutl","-sign","-inkey",str(key),"-rawin","-in",str(msg),"-out",str(sig))
            return sig
        def reject(raw,label):
            (reg/"challenge.bin").write_bytes(raw)
            assert call(reg,sign(raw,label),state)=="REJECT"
        reject(record(secrets.token_bytes(32),now-120,now-1),"expired")
        reject(record(secrets.token_bytes(32),now+3600,now+3610),"future")
        reject(record(secrets.token_bytes(32),now-1,now+3600),"overlong")
        reject(record(bytes(32),now-1,now+600),"zero")
        reject(record(secrets.token_bytes(32),now-1,now+600,bytes(32)),"wrong-key")
        raw=record(secrets.token_bytes(32),now-1,now+600)
        (reg/"challenge.bin").write_bytes(raw)
        sig=sign(raw,"valid")
        bad=reg/"bad.sig";bad.write_bytes(bytes(64))
        assert call(reg,bad,state)=="REJECT"
        assert not list(state.iterdir())
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:call(reg,sig,state),range(8)))
        assert results.count("POSSESSION_VERIFIED")==1 and results.count("REJECT")==7
        assert call(reg,sig,state)=="REJECT"
        assert list(state.iterdir())==[state/raw[1:33].hex()]
        assert (state/raw[1:33].hex()).read_bytes()==raw
        rows.append({"root":root,"accepted":1,"concurrent_rejected":7,"replay_rejected":1,"adversarial_rejected":6})
print(json.dumps({"rows":rows,"processes":45,"accepted":3,"rejected":42,"independent_custody":False}))
