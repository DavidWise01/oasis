"""Actual SIGKILL at instrumented persistence boundaries; Linux process crash only. .dlw"""
import pathlib, subprocess, os, sys, tempfile, hashlib, json, selectors
bin=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]);out.mkdir()
def good(*a):
    return subprocess.check_output(list(map(str,a)),text=True).strip()
def kill_at(label,*a):
    p=subprocess.Popen(list(map(str,a)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,"R88_STOP":label})
    try:
        with selectors.DefaultSelector() as s:
            s.register(p.stdout,selectors.EVENT_READ)
            assert s.select(timeout=30),label
            assert p.stdout.readline().decode().strip()=="BOUNDARY "+label
        p.kill(); assert p.wait(timeout=10)==-9
    finally:
        if p.poll() is None:p.kill();p.wait()
def classify(reg,state,id):
    return good(bin/"restitution87",reg,state,id)
rows=[]
with tempfile.TemporaryDirectory() as td:
    t=pathlib.Path(td);key=t/"key";pub=out/"key.der"
    good("openssl","genpkey","-algorithm","ED25519","-out",key)
    good("openssl","pkey","-in",key,"-pubout","-outform","DER","-out",pub)
    for label,expected in [("reserved","QUARANTINE_ISSUANCE"),("partial-key","QUARANTINE_ISSUANCE"),("key-synced","QUARANTINE_ISSUANCE"),("partial-challenge","QUARANTINE_ISSUANCE"),("challenge-synced","ISSUED_UNCONSUMED"),("issued-synced","ISSUED_UNCONSUMED"),("receipt-created","QUARANTINE_RECEIPT"),("receipt-record","QUARANTINE_RECEIPT"),("receipt-synced","SIGNED_RECEIPT_PRESENT"),("receipt-dir-synced","SIGNED_RECEIPT_PRESENT")]:
        base=out/label;base.mkdir();reg=base/"registry";reg.mkdir();issued=reg/"issued";issued.mkdir();state=base/"receipts";state.mkdir()
        (reg/"root-1.pin").write_bytes(hashlib.sha256(pub.read_bytes()).digest())
        if label.startswith("receipt-"):
            id=good(bin/"restitution86",reg,pub,1,600)
            msg=t/"msg";msg.write_bytes(b"OASIS/RESTITUTION/ENROLL/v1\0"+(issued/id/"challenge.bin").read_bytes())
            sig=base/"signature";good("openssl","pkeyutl","-sign","-inkey",key,"-rawin","-in",msg,"-out",sig)
            kill_at(label,bin/"restitution88_receipt",reg,id,sig,state)
            assert good(bin/"restitution86_receipt",reg,id,sig,state)=="REJECT"
        else:
            kill_at(label,bin/"restitution88_issue",reg,pub,1,600)
            dirs=list(issued.iterdir());assert len(dirs)==1;id=dirs[0].name
        assert classify(reg,state,id)==expected
        old={str(x.relative_to(base)):hashlib.sha256(x.read_bytes()).hexdigest() for x in base.rglob("*") if x.is_file()}
        new=good(bin/"restitution86",reg,pub,1,600)
        assert new!=id and (issued/id).is_dir()
        assert all(hashlib.sha256((base/p).read_bytes()).hexdigest()==h for p,h in old.items())
        rows.append({"nonce":id,"successor":new,"boundary":label,"classification":expected,"signal":9,"restart_preserved":True})
print(json.dumps({"cases":rows,"actual_process_kills":10,"physical_power_loss":False,"independent_custody":False}))
