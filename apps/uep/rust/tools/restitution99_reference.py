"""Independent Python capsule verifier, externally supplied trust roots. .dlw"""
import hashlib, pathlib, sys, json, zipfile, io
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
H=lambda b:hashlib.sha256(b).digest()
D=b"OASIS/RESTITUTION/QUARANTINE/CHAIN/v1\0"
A=b"OASIS/RESTITUTION/SUCCESSOR/v1\0"
R=b"OASIS/RESTITUTION/REGISTRY/v1\0"
C=b"OASIS/RESTITUTION/CAPSULE/v1\0"
G=bytes.fromhex("29d3814f282b97d678a492d06b69a27f5775c32ffeab7006fe20fef646d28709")
DER=bytes.fromhex("302a300506032b6570032100")
def verify(b,roots):
    if len(b)!=1282 or b[:8]!=b"R98CAPS1" or len(set(roots))!=3 or any(len(r)!=32 for r in roots):return False
    chain,cert=b[8:695],b[695:1218]
    if b[1218:1250]!=H(R+b"".join(roots)) or b[1250:]!=H(C+b[:1250]) or chain[:8]!=b"R91CHAIN":return False
    h=H(D);seen=set()
    for i in range(7):
        f=chain[8+97*i:105+97*i]
        if f[:32] in seen or f[32] not in (1,2,3):return False
        seen.add(f[:32]);h=H(D+h+(i+1).to_bytes(8,"big")+f[:65])
        if h!=f[65:] or (i==5 and h!=G):return False
    common=A+G+h+(7).to_bytes(8,"big")+b"".join(roots)
    if cert[:199]!=common:return False
    for i in range(3):
        off=199+108*i;k=cert[off:off+44];s=cert[off+44:off+108]
        if k[:12]!=DER or H(k)!=roots[i]:return False
        try:Ed25519PublicKey.from_public_bytes(k[12:]).verify(s,common+bytes([i+1]))
        except (InvalidSignature,ValueError):return False
    return True
def manifest(z):
    lines=z.read("SHA256SUMS").decode().splitlines()
    for line in lines:
        h,p=line.split(maxsplit=1);assert H(z.read(p.removeprefix("./"))).hex()==h,p
    return len(lines)
def main(p):
    raw=pathlib.Path(p).read_bytes()
    assert H(raw).hex()=="5a199ebd190a9e9d5516657e94d48a75b297d5a5d0972ef032f94264697c8ebf"
    z=zipfile.ZipFile(io.BytesIO(raw));outer=zipfile.ZipFile(io.BytesIO(z.read("origin.zip")))
    inner=zipfile.ZipFile(io.BytesIO(outer.read("origin.zip")))
    checks=[manifest(x) for x in (z,outer,inner)]
    roots=[H(inner.read(f"fixture/registry/w{i}.der")) for i in (1,2,3)]
    rows=[]
    for i in range(10):
        b=z.read(f"capsules/capsule-{i}.bin")
        cert=inner.read(f"fixture/race-{i}/epoch-7")
        assert verify(b,roots) and b[695:1218]==cert
        matches=[inner.read(f"fixture/fork-{j}.bin") for j in range(1,5) if inner.read(f"fixture/fork-{j}.bin")==b[8:695]]
        assert len(matches)==1
        payload=b"R98CAPS1"+matches[0]+cert+H(R+b"".join(roots))
        assert payload+H(C+payload)==b
        # Exhaustive one-bit-per-byte mutation with unchanged transport commitment.
        for j in range(len(b)):
            x=bytearray(b);x[j]^=1;assert not verify(bytes(x),roots)
        # Recompute transport digest after signature tampering.
        for j in (8,695+243,695+351,695+459,1218):
            x=bytearray(b);x[j]^=1;x[1250:]=H(C+x[:1250]);assert not verify(bytes(x),roots)
        rows.append({"capsule":i,"sha256":H(b).hex(),"byte_parity":True})
    print(json.dumps({"manifest_checks":checks,"capsules":rows,"signature_verifications":30,"mutation_rejections":12820,"rehashed_rejections":50,"independent_custody":False}))
if __name__=="__main__":main(sys.argv[1])
