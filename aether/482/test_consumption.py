import dataclasses,hashlib,multiprocessing,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from consumption import consume,readback,reconcile,nonce_digest,canonical,ExternalClaim,ExternalPin
NONCE="q"*32
HEAD=hashlib.sha256(b"synthetic frozen head").hexdigest()
def worker(args):
    path,cust,art,nonce=args
    return consume(Path(path),cust,art,nonce)["classification"]
class Qualification(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/"nonce.sqlite"
        self.digest=nonce_digest("keeper-a",15633242795,NONCE)
        self.key=Ed25519PrivateKey.generate()
        pub=self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        self.pin=ExternalPin("keeper-b","keeper-b.example","key-b",pub)
        unsigned=ExternalClaim("keeper-b","keeper-b.example","key-b",self.digest,HEAD,b"")
        self.claim=dataclasses.replace(unsigned,signature=self.key.sign(canonical(unsigned.payload())))
    def check(self,got,expected):
        self.assertEqual(got["classification"],expected)
        self.assertEqual(got["authority"],"HOLD")
        self.assertEqual(got["accepted_witnesses"],0)
        self.assertFalse(got["external_consumption_verified"])
        self.assertFalse(got["independent_custody_verified"])
        self.assertFalse(got["recovery_authorized"])
        return got
    def spend(self):return consume(self.path,"keeper-a",15633242795,NONCE)
    def test_01_first(self):self.check(self.spend(),"LOCAL_CONSUMPTION_COMMITTED_CUSTODY_UNPROVEN_HOLD")
    def test_02_duplicate(self):
        self.spend();self.check(self.spend(),"NONCE_DUPLICATE_REJECTED_HOLD")
    def test_03_new_nonce(self):
        self.spend();self.check(consume(self.path,"keeper-a",15633242795,"r"*32),"LOCAL_CONSUMPTION_COMMITTED_CUSTODY_UNPROVEN_HOLD")
    def test_04_new_custodian(self):
        self.spend();self.check(consume(self.path,"keeper-c",15633242795,NONCE),"LOCAL_CONSUMPTION_COMMITTED_CUSTODY_UNPROVEN_HOLD")
    def test_05_bad_nonce(self):self.check(consume(self.path,"keeper-a",1,"short"),"INVALID_NONCE_HOLD")
    def test_06_bad_artifact(self):self.check(consume(self.path,"keeper-a",0,NONCE),"INVALID_NONCE_HOLD")
    def test_07_missing_parent(self):
        self.check(consume(self.path/"missing"/"x","keeper-a",1,NONCE),"LOCAL_STORE_UNAVAILABLE_HOLD")
    def test_08_success_readback(self):
        self.spend();self.assertTrue(self.check(readback(self.path,self.digest),"LOCAL_CONSUMPTION_READBACK_CUSTODY_UNPROVEN_HOLD")["local_consumption_verified"])
    def test_09_missing_store(self):self.check(readback(self.path,self.digest),"LOCAL_STORE_UNAVAILABLE_HOLD")
    def test_10_missing_row(self):
        self.spend();self.check(readback(self.path,"f"*64),"LOCAL_CONSUMPTION_MISSING_HOLD")
    def test_11_bad_readback_digest(self):self.check(readback(self.path,"bad"),"INVALID_RECEIPT_HOLD")
    def test_12_matching_signed_claim_still_hold(self):
        self.spend();self.check(reconcile(self.path,self.digest,self.claim,self.pin,HEAD),"SIGNED_EXTERNAL_CLAIM_CUSTODY_UNPROVEN_HOLD")
    def test_13_absent_claim(self):
        self.spend();self.check(reconcile(self.path,self.digest,None,self.pin,HEAD),"EXTERNAL_EVIDENCE_UNAVAILABLE_HOLD")
    def test_14_absent_pin(self):
        self.spend();self.check(reconcile(self.path,self.digest,self.claim,None,HEAD),"EXTERNAL_EVIDENCE_UNAVAILABLE_HOLD")
    def test_15_receipt_fork(self):
        self.spend();self.check(reconcile(self.path,self.digest,dataclasses.replace(self.claim,receipt_sha256="f"*64),self.pin,HEAD),"EXTERNAL_CONSUMPTION_OR_HEAD_FORK_HOLD")
    def test_16_head_fork(self):
        self.spend();self.check(reconcile(self.path,self.digest,self.claim,self.pin,"f"*64),"EXTERNAL_CONSUMPTION_OR_HEAD_FORK_HOLD")
    def test_17_custodian_fork(self):
        self.spend();self.check(reconcile(self.path,self.digest,dataclasses.replace(self.claim,custodian="other"),self.pin,HEAD),"EXTERNAL_CUSTODIAN_PIN_FORK_HOLD")
    def test_18_forged_signature(self):
        self.spend();self.check(reconcile(self.path,self.digest,dataclasses.replace(self.claim,signature=b"bad"),self.pin,HEAD),"EXTERNAL_SIGNATURE_INVALID_HOLD")
    def test_19_substituted_key(self):
        self.spend();p=Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        self.check(reconcile(self.path,self.digest,self.claim,dataclasses.replace(self.pin,public_key=p),HEAD),"EXTERNAL_SIGNATURE_INVALID_HOLD")
    def test_20_same_source_provider(self):
        self.spend();self.check(reconcile(self.path,self.digest,dataclasses.replace(self.claim,domain="github.com"),dataclasses.replace(self.pin,domain="github.com"),HEAD),"EXTERNAL_CUSTODIAN_PIN_FORK_HOLD")
    def test_21_process_race(self):
        with multiprocessing.get_context("spawn").Pool(5) as p:
            outcomes=p.map(worker,[(str(self.path),"keeper-a",15633242795,NONCE)]*5)
        self.assertEqual(outcomes.count("LOCAL_CONSUMPTION_COMMITTED_CUSTODY_UNPROVEN_HOLD"),1)
        self.assertEqual(outcomes.count("NONCE_DUPLICATE_REJECTED_HOLD"),4)
    def test_22_deleted_store(self):
        self.spend();self.path.unlink();self.check(readback(self.path,self.digest),"LOCAL_STORE_UNAVAILABLE_HOLD")
    def test_23_deleted_store_allows_reuse(self):
        self.spend();self.path.unlink();self.check(self.spend(),"LOCAL_CONSUMPTION_COMMITTED_CUSTODY_UNPROVEN_HOLD")
    def test_24_deterministic_digest(self):
        self.assertEqual(self.digest,nonce_digest("keeper-a",15633242795,NONCE))
    def test_25_malformed_signed_claim(self):
        self.spend();self.check(reconcile(self.path,self.digest,dataclasses.replace(self.claim,receipt_sha256="bad"),self.pin,HEAD),"EXTERNAL_CLAIM_INVALID_HOLD")
if __name__=="__main__":unittest.main()
