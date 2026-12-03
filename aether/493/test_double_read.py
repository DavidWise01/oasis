import dataclasses,hashlib,io,unittest,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from double_read import Keeper,Receipt,canonical,qualify,MAX_BYTES

def h(s):return hashlib.sha256(s.encode()).hexdigest()
HEAD=h("frozen-archive-head")
def archive():
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("original.txt","immutable acquisition fixture")
    return buf.getvalue()

class DoubleReadTests(unittest.TestCase):
    def setUp(self):
        self.data=archive()
        self.original=hashlib.sha256(self.data).hexdigest()
        self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
        self.keepers=[];self.challenges={}
        for i,key in enumerate(self.keys):
            k=Keeper("keeper-"+str(i),"external-"+str(i)+".example","key-"+str(i),
                key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
            self.keepers.append(dataclasses.replace(k,enrollment_sha256=k.digest()))
            self.challenges[k.custodian]={
                "session-A-"+str(i)+"-12345":("s"+str(i)+"x"*23,
                    "a"+str(i)+"x"*23,"b"+str(i)+"x"*23),
                "session-B-"+str(i)+"-12345":("t"+str(i)+"x"*23,
                    "c"+str(i)+"x"*23,"d"+str(i)+"x"*23)}
    def signed(self,k,s,snonce,attempt,nonce,**changes):
        i=int(k.custodian[-1])
        receipt=Receipt(k.custodian,k.domain,k.key_id,15633242795,
            self.original,len(self.data),HEAD,s,snonce,attempt,nonce,b"")
        receipt=dataclasses.replace(receipt,**changes)
        return dataclasses.replace(receipt,signature=self.keys[i].sign(canonical(receipt.payload())))
    def transport(self,k,s,snonce,attempt,nonce):
        chunks=[self.data[:5],self.data[5:]]
        return chunks,self.signed(k,s,snonce,attempt,nonce)
    def check(self,code="DOUBLE_READ_ZIP_PARITY_CUSTODY_UNPROVEN_HOLD",
              transport=None,keepers=None,challenges=None,**kwargs):
        args=dict(artifact_id=15633242795,original_zip_sha256=self.original,
                  frozen_head_sha256=HEAD);args.update(kwargs)
        got=qualify(self.keepers if keepers is None else keepers,
            self.challenges if challenges is None else challenges,
            self.transport if transport is None else transport,**args)
        self.assertEqual(got["classification"],code)
        self.assertEqual(got["authority"],"HOLD")
        self.assertEqual(got["accepted_witnesses"],0)
        for field in ("remote_transport_operated","independently_retained_archive_verified",
            "independent_custodians_verified","recovery_authorized","historical_repair_authorized"):
            self.assertFalse(got[field])
        return got
    def test_01_twelve_valid_fixture_attempts(self):
        r=self.check();self.assertEqual(r["verified_attempts"],12)
        self.assertTrue(r["exact_zip_parity_verified"])
    def test_02_no_independent_custody(self):self.check()
    def test_03_missing_third_keeper(self):
        self.check("THREE_KEEPERS_REQUIRED_HOLD",keepers=self.keepers[:2])
    def test_04_key_clone(self):
        p=dataclasses.replace(self.keepers[2],public_key=self.keepers[0].public_key,enrollment_sha256="")
        p=dataclasses.replace(p,enrollment_sha256=p.digest())
        self.check("CLONED_CUSTODIAN_OR_KEY_HOLD",keepers=[*self.keepers[:2],p])
    def test_05_domain_clone(self):
        p=dataclasses.replace(self.keepers[2],domain=self.keepers[0].domain,enrollment_sha256="")
        p=dataclasses.replace(p,enrollment_sha256=p.digest())
        self.check("CLONED_CUSTODIAN_OR_KEY_HOLD",keepers=[*self.keepers[:2],p])
    def test_06_invalid_enrollment(self):
        p=dataclasses.replace(self.keepers[0],enrollment_sha256=h("wrong"))
        self.check("UNTRUSTED_KEEPER_ENROLLMENT_HOLD",keepers=[p,*self.keepers[1:]])
    def test_07_missing_challenges(self):
        c=dict(self.challenges);c.pop("keeper-2")
        self.check("CHALLENGES_MISSING_HOLD",challenges=c)
    def test_08_one_session(self):
        c={k:dict(v) for k,v in self.challenges.items()}
        c["keeper-2"].pop(next(iter(c["keeper-2"])))
        self.check("TWO_SESSIONS_REQUIRED_HOLD",challenges=c)
    def test_09_reused_attempt_nonce(self):
        c={k:dict(v) for k,v in self.challenges.items()}
        name="session-B-2-12345"
        old=c["keeper-2"][name]
        c["keeper-2"][name]=(old[0],c["keeper-0"]["session-A-0-12345"][1],old[2])
        self.check("NONCE_REUSE_HOLD",challenges=c)
    def test_10_missing_transport(self):
        self.check("EXTERNAL_TRANSPORT_UNCONFIGURED_HOLD",transport="missing")
    def test_11_timeout_second_attempt(self):
        def transport(k,s,sn,a,n):
            if a==2:raise TimeoutError("interrupted")
            return self.transport(k,s,sn,a,n)
        self.check("INTERRUPTED_TRANSFER_QUARANTINE_HOLD",transport=transport)
    def test_12_partial_stream(self):
        def transport(k,s,sn,a,n):
            data,receipt=self.transport(k,s,sn,a,n)
            return [self.data[:12]],receipt
        self.check("INVALID_ZIP_TRANSFER_HOLD",transport=transport)
    def test_13_stream_exception(self):
        def broken():
            yield self.data[:10]
            raise OSError("broken channel")
        def transport(k,s,sn,a,n):
            _,r=self.transport(k,s,sn,a,n)
            return broken(),r
        self.check("INCOMPLETE_OR_OVERSIZED_TRANSFER_HOLD",transport=transport)
    def test_14_oversized_chunk(self):
        def transport(k,s,sn,a,n):
            _,r=self.transport(k,s,sn,a,n)
            return [b"z"*(MAX_BYTES+1)],r
        self.check("INCOMPLETE_OR_OVERSIZED_TRANSFER_HOLD",transport=transport)
    def test_15_empty_chunk(self):
        def transport(k,s,sn,a,n):
            _,r=self.transport(k,s,sn,a,n)
            return [b"",self.data],r
        self.check("INCOMPLETE_OR_OVERSIZED_TRANSFER_HOLD",transport=transport)
    def test_16_substituted_zip(self):
        def transport(k,s,sn,a,n):
            _,r=self.transport(k,s,sn,a,n)
            return [self.data+b"substitute"],r
        self.check("ORIGINAL_ZIP_BYTES_FORK_HOLD",transport=transport)
    def test_17_unsigned_receipt(self):
        def transport(k,s,sn,a,n):return [self.data],None
        self.check("SIGNED_RECEIPT_MISSING_HOLD",transport=transport)
    def test_18_forged_signature(self):
        def transport(k,s,sn,a,n):
            d,r=self.transport(k,s,sn,a,n)
            return d,dataclasses.replace(r,signature=b"forged")
        self.check("SIGNATURE_INVALID_HOLD",transport=transport)
    def test_19_old_attempt_nonce(self):
        def transport(k,s,sn,a,n):
            d,r=self.transport(k,s,sn,a,n)
            return d,self.signed(k,s,sn,a,"stale"*8)
        self.check("STALE_ATTEMPT_OR_NONCE_REPLAY_HOLD",transport=transport)
    def test_20_replayed_attempt_one(self):
        def transport(k,s,sn,a,n):
            d,r=self.transport(k,s,sn,a,n)
            return d,self.signed(k,s,sn,1,n)
        self.check("STALE_ATTEMPT_OR_NONCE_REPLAY_HOLD",transport=transport)
    def test_21_changed_archive_claim(self):
        def transport(k,s,sn,a,n):
            d,r=self.transport(k,s,sn,a,n)
            return d,self.signed(k,s,sn,a,n,original_zip_sha256=h("wrong"))
        self.check("SIGNED_ARCHIVE_ANCESTRY_FORK_HOLD",transport=transport)
    def test_22_wrong_frozen_head(self):
        def transport(k,s,sn,a,n):
            d,r=self.transport(k,s,sn,a,n)
            return d,self.signed(k,s,sn,a,n,frozen_head_sha256=h("other"))
        self.check("SIGNED_ARCHIVE_ANCESTRY_FORK_HOLD",transport=transport)
    def test_23_wrong_receipt_length(self):
        def transport(k,s,sn,a,n):
            d,r=self.transport(k,s,sn,a,n)
            return d,self.signed(k,s,sn,a,n,archive_length=len(self.data)+1)
        self.check("SIGNED_ARCHIVE_ANCESTRY_FORK_HOLD",transport=transport)
    def test_24_wrong_custodian(self):
        def transport(k,s,sn,a,n):
            d,r=self.transport(k,s,sn,a,n)
            return d,self.signed(k,s,sn,a,n,custodian="other")
        self.check("CUSTODIAN_IDENTITY_SUBSTITUTION_HOLD",transport=transport)
    def test_25_deterministic(self):self.assertEqual(self.check(),self.check())
    def test_26_invalid_original(self):
        with self.assertRaises(ValueError):
            qualify(self.keepers,self.challenges,self.transport,artifact_id=0,
                original_zip_sha256=self.original,frozen_head_sha256=HEAD)
if __name__=="__main__":unittest.main()
