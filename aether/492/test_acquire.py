import dataclasses,hashlib,io,unittest,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from acquire import Pin,Receipt,canonical,qualify,MAX_ZIP

def h(x):return hashlib.sha256(x.encode()).hexdigest()
HEAD=h("frozen");REVOKE=h("revokes");BALLOTS=h("ballots")

def archive():
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("original/proof.txt","frozen original archive\n")
    return stream.getvalue()

class ZIPReadbackTests(unittest.TestCase):
    def setUp(self):
        self.data=archive();self.original=hashlib.sha256(self.data).hexdigest()
        self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
        self.pins=[];self.challenges={}
        for i,key in enumerate(self.keys):
            p=Pin("custodian-"+str(i),"keeper-"+str(i)+".example","key-"+str(i),
                  key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
            self.pins.append(dataclasses.replace(p,enrollment_sha256=p.digest()))
            self.challenges[p.custodian]={
                "session-A-"+str(i)+"-12345":"a"+str(i)*30,
                "session-B-"+str(i)+"-12345":"b"+str(i)*30}
    def signed(self,i,session,nonce,**changes):
        p=self.pins[i]
        r=Receipt(p.custodian,p.domain,p.key_id,15633242795,self.original,
                  len(self.data),HEAD,REVOKE,BALLOTS,session,nonce,b"")
        r=dataclasses.replace(r,**changes)
        return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
    def transport(self,p,session,nonce,max_size):
        i=int(p.custodian[-1])
        return (self.data,self.signed(i,session,nonce))
    def check(self,expected="EXACT_ZIP_AND_SIGNED_RECEIPT_PARITY_CUSTODY_UNPROVEN_HOLD",
              transport=None,pins=None,challenges=None,**kw):
        args=dict(artifact_id=15633242795,original_zip_sha256=self.original,
                  frozen_prefix_sha256=HEAD,revocation_sha256=REVOKE,ballot_sha256=BALLOTS)
        args.update(kw)
        r=qualify(self.pins if pins is None else pins,
                  self.challenges if challenges is None else challenges,
                  self.transport if transport is None else transport,**args)
        self.assertEqual(r["classification"],expected)
        self.assertEqual(r["authority"],"HOLD")
        self.assertEqual(r["accepted_witnesses"],0)
        for name in ("real_external_acquisition_verified","independent_custody_verified",
                     "recovery_authorized","historical_repair_authorized"):
            self.assertFalse(r[name])
        return r
    def test_01_six_matching_readbacks(self):
        r=self.check();self.assertEqual(r["readbacks_checked"],6)
        self.assertTrue(r["exact_zip_byte_parity_verified"])
    def test_02_no_real_independent_custody(self):self.check()
    def test_03_missing_custodian(self):
        self.check("THREE_PINNED_CUSTODIANS_REQUIRED_HOLD",pins=self.pins[:2])
    def test_04_cloned_signing_key(self):
        p=dataclasses.replace(self.pins[2],public_key=self.pins[0].public_key,enrollment_sha256="")
        p=dataclasses.replace(p,enrollment_sha256=p.digest())
        self.check("CLONED_CUSTODIAN_OR_KEY_HOLD",pins=[*self.pins[:2],p])
    def test_05_domain_reuse(self):
        p=dataclasses.replace(self.pins[2],domain=self.pins[0].domain,enrollment_sha256="")
        p=dataclasses.replace(p,enrollment_sha256=p.digest())
        self.check("CLONED_CUSTODIAN_OR_KEY_HOLD",pins=[*self.pins[:2],p])
    def test_06_bad_enrollment(self):
        p=dataclasses.replace(self.pins[0],enrollment_sha256=h("bad"))
        self.check("INVALID_ENROLLMENT_PIN_HOLD",pins=[p,*self.pins[1:]])
    def test_07_missing_second_session(self):
        c={k:dict(v) for k,v in self.challenges.items()}
        c["custodian-2"].pop(next(iter(c["custodian-2"])))
        self.check("TWO_SESSIONS_PER_CUSTODIAN_REQUIRED_HOLD",challenges=c)
    def test_08_reused_nonce(self):
        c={k:dict(v) for k,v in self.challenges.items()}
        key=next(iter(c["custodian-2"]))
        c["custodian-2"][key]=next(iter(c["custodian-0"].values()))
        self.check("INVALID_OR_REPLAYED_NONCE_HOLD",challenges=c)
    def test_09_missing_transport(self):
        self.check("EXTERNAL_TRANSPORT_UNCONFIGURED_HOLD",transport="not callable")
    def test_10_transport_timeout(self):
        def fail(*args):raise TimeoutError()
        self.check("ZIP_ACQUISITION_UNAVAILABLE_HOLD",transport=fail)
    def test_11_zip_substitution(self):
        wrong=archive()+b"wrong"
        def fake(p,s,n,m):return wrong,self.transport(p,s,n,m)[1]
        self.check("ORIGINAL_ZIP_BYTES_FORK_HOLD",transport=fake)
    def test_12_truncated_zip(self):
        def fake(p,s,n,m):return self.data[:-10],self.transport(p,s,n,m)[1]
        self.check("INVALID_OR_OVERSIZED_ZIP_HOLD",transport=fake)
    def test_13_oversized_zip(self):
        def fake(p,s,n,m):return b"X"*(MAX_ZIP+1),self.transport(p,s,n,m)[1]
        self.check("INVALID_OR_OVERSIZED_ZIP_HOLD",transport=fake)
    def test_14_malformed_transport_response(self):
        self.check("INVALID_ACQUISITION_RESPONSE_HOLD",transport=lambda *args:None)
    def test_15_forged_signature(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            return data,dataclasses.replace(r,signature=b"bad")
        self.check("INVALID_SIGNED_RECEIPT_HOLD",transport=fake)
    def test_16_stale_nonce(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            return data,self.signed(int(p.custodian[-1]),s,"oldnonce"*5)
        self.check("STALE_RECEIPT_OR_NONCE_REPLAY_HOLD",transport=fake)
    def test_17_changed_original_claim(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            return data,self.signed(int(p.custodian[-1]),s,n,original_zip_sha256=h("wrong"))
        self.check("SIGNED_ORIGINAL_ZIP_COMMITMENT_FORK_HOLD",transport=fake)
    def test_18_archive_length_fork(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            return data,self.signed(int(p.custodian[-1]),s,n,original_zip_length=len(data)+1)
        self.check("SIGNED_ORIGINAL_ZIP_COMMITMENT_FORK_HOLD",transport=fake)
    def test_19_wrong_archive_artifact(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            return data,self.signed(int(p.custodian[-1]),s,n,artifact_id=1)
        self.check("SIGNED_ORIGINAL_ZIP_COMMITMENT_FORK_HOLD",transport=fake)
    def test_20_forked_revocation(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            if p.custodian=="custodian-2":
                return data,self.signed(2,s,n,revocation_sha256=h("other"))
            return data,r
        x=self.check("SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD",transport=fake)
        self.assertTrue(x["conflicts"])
    def test_21_forked_ballot(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            if p.custodian=="custodian-1":return data,self.signed(1,s,n,ballot_sha256=h("fork"))
            return data,r
        self.check("SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD",transport=fake)
    def test_22_forked_frozen_prefix(self):
        def fake(p,s,n,m):
            data,r=self.transport(p,s,n,m)
            if s.startswith("session-B"):return data,self.signed(int(p.custodian[-1]),s,n,frozen_prefix_sha256=h("fork"))
            return data,r
        self.check("SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD",transport=fake)
    def test_23_invalid_original_requirement(self):
        with self.assertRaises(ValueError):
            qualify(self.pins,self.challenges,self.transport,artifact_id=0,
                original_zip_sha256=self.original,frozen_prefix_sha256=HEAD,
                revocation_sha256=REVOKE,ballot_sha256=BALLOTS)
    def test_24_deterministic(self):self.assertEqual(self.check(),self.check())

if __name__=="__main__":unittest.main()
