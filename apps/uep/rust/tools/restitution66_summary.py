"""RESTITUTION-66: process-level replicated descriptive statistics. .dlw"""
import csv, json, statistics, sys, pathlib, math
def summarize(folder):
    results=[]
    for i in range(1,6):
        with (folder/f"timings-{i}.csv").open(newline="") as f:
            rows=list(csv.DictReader(f))
        expected=[(s,t) for s in ("balanced","scarcity","churn") for t in range(360)]
        if [(x["scenario"],int(x["transition"])) for x in rows]!=expected:
            raise ValueError("missing, duplicate or reordered transition")
        record={"replicate":i}
        for s in ("balanced","scarcity","churn","all"):
            a=[int(x["base_ns"]) for x in rows if s=="all" or x["scenario"]==s]
            b=[int(x["opt_ns"]) for x in rows if s=="all" or x["scenario"]==s]
            if min(a+b)<=0: raise ValueError("nonpositive timing")
            record[s]={"pairs":len(a),"ratio":sum(a)/sum(b),"base_total_ns":sum(a),"opt_total_ns":sum(b),"base_median_ns":statistics.median(a),"opt_median_ns":statistics.median(b),"base_p95_ns":sorted(a)[math.ceil(.95*len(a))-1],"opt_p95_ns":sorted(b)[math.ceil(.95*len(b))-1],"faster_pairs":sum(y<x for x,y in zip(a,b))}
        results.append(record)
    aggregate={}
    for s in ("balanced","scarcity","churn","all"):
        v=[r[s]["ratio"] for r in results]
        aggregate[s]={"median_ratio":statistics.median(v),"min_ratio":min(v),"max_ratio":max(v),"sample_sd":statistics.stdev(v),"runs_faster":sum(x>1 for x in v),"pooled_ratio":sum(r[s]["base_total_ns"] for r in results)/sum(r[s]["opt_total_ns"] for r in results)}
    return {"scope":"five fresh processes on one runner; descriptive only","replicates":results,"aggregate":aggregate}
if __name__=="__main__":
    print(json.dumps(summarize(pathlib.Path(sys.argv[1])),indent=2,sort_keys=True))
