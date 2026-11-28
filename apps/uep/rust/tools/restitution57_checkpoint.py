"""RESTITUTION-57: immutable observed checkpoint and strict JSON admission. .dlw"""
import json, sys
from restitution56_adversarial import qualify
EXPECTED="e6801a0094aa40d0c13c334dfd8afae98bbb93b5d801256a6897f4bd93bb4c26"
def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key]=value
    return result
def main(path):
    with open(path,encoding="utf-8") as f:
        rows=[json.loads(line,object_pairs_hook=unique) for line in f]
    for row in rows:
        for key in ("index","count","actual_transactions"):
            if key in row and type(row[key]) is not int:
                raise ValueError("noncanonical integer")
    result=qualify(rows)
    if result["terminal_digest"]!=EXPECTED or result["rejected"]!=12:
        raise ValueError("checkpoint mismatch")
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    main(sys.argv[1])
