"""RESTITUTION-81: fresh-process race against retained Ed25519 evidence. .dlw"""
import pathlib, sys, subprocess, json, tempfile, concurrent.futures, hashlib
from restitution80_witness import admit
def worker():
    package, witness, state = map(pathlib.Path, sys.argv[2:5])
    registry={r:witness/f"w{r}.pem" for r in (1,2,3)}
    claims=[(r,(witness/f"w{r}.sig").read_bytes()) for r in registry]
    print(json.dumps({"admitted":admit(state,package.read_bytes(),claims,registry)}))
def main():
    package,witness,out=map(pathlib.Path,sys.argv[1:4])
    out.mkdir()
    def call(state):
        p=subprocess.run([sys.executable,__file__,"worker",str(package),str(witness),str(state)],capture_output=True,text=True,check=True)
        return json.loads(p.stdout)["admitted"]
    rows=[]
    for i in range(10):
        state=out/f"race-{i}";state.mkdir()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            result=list(pool.map(lambda _:call(state),range(8)))
        assert sum(result)==1
        assert not call(state)
        record=state/"1260"
        assert record.read_text().strip()==hashlib.sha256(package.read_bytes()).hexdigest()
        rows.append({"trial":i,"accepted":sum(result),"rejected":8-sum(result),"restart_rejected":True})
    print(json.dumps({"trials":rows,"accepted":10,"race_rejected":70,"restart_rejected":10,"independent_custody":False}))
if __name__=="__main__":
    worker() if sys.argv[1]=="worker" else main()
