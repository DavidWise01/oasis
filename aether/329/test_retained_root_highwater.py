import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"328"))
from test_out_of_band_root import OutOfBand328
from retained_root_highwater import compare,qualify,sha,canon,digest,HOLD
def sign(key,body):
    return {**body,"signature_b64":base64.b64encode(key.sign(canon(body))).decode()}
class RetainedRoot329(unittest.TestCase):
    def setUp(self):
        f=OutOfBand328();f.setUp()
        self.f=f
        self.key=Ed25519PrivateKey.generate()
        pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
                                                serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        root=sha(f.root)
        self.prior=sign(self.key,{"schema":"AETHER-329/signed-receipt-v1",
            "sequence":7,"root_sha256":root,"prior_receipt_sha256":"0"*64,
            "source328_root_sha256":root,"controller_claim":"claimed-outside-custodian-329",
            "recorded_utc_claim":"2026-11-27T00:00:00Z",
            "nonce":"prior-nonce-329-unique"})
        self.plan={"schema":"AETHER-329/plan-v1",
            "source328_root_sha256":root,
            "external_baseline_sha256":sha(self.prior),
            "receipt_signer_pem":pem,"receipt_signer_sha256":digest(pem.encode()),
            "controller_claim":"claimed-outside-custodian-329",
            "minimum_sequence":9,"expected_new_root_sha256":"e"*64}
        self.resign()
    def resign(self):
        previous=self.prior;self.receipts=[]
        for i in range(2):
            entry=sign(self.key,{"schema":"AETHER-329/signed-receipt-v1",
                "sequence":8+i,"root_sha256":("d"*64 if i==0 else "e"*64),
                "prior_receipt_sha256":sha(previous),
                "source328_root_sha256":sha(self.f.root),
                "controller_claim":"claimed-outside-custodian-329",
                "recorded_utc_claim":"2026-11-28T0"+str(i)+":00:00Z",
                "nonce":"receipt-nonce-329-"+str(i)+"-unique"})
            self.receipts.append(entry);previous=entry
        self.pin=sha(self.plan);self.external_pin=sha(self.prior)
    def check(self):
        return compare(self.plan,self.pin,self.f.root,self.prior,self.receipts,self.external_pin)
    def full(self):
        f=self.f
        return qualify(self.plan,self.pin,f.root,f.pin,self.prior,self.receipts,
            self.external_pin,f.p327,f.p325,f.p326,f.bundles,f.cap,
            f.witness,f.pub327,f.statements,f.pems)
    def resign_row(self,i,changes):
        body={k:v for k,v in self.receipts[i].items() if k!="signature_b64"}
        body.update(changes);self.receipts[i]=sign(self.key,body)
    def test_monotone_receipts(self):
        self.assertTrue(self.check()["signed_receipt_chain_consistent"])
        self.assertEqual(self.check()["end_sequence"],9)
    def test_full_frozen_ancestry(self):
        self.assertTrue(self.full()["frozen_root_328_requalified"])
    def test_physical_gate_stays_closed(self):
        r=self.full()
        self.assertFalse(r["physical_act_allowed"])
        self.assertEqual(r["physical_qualification_percent"],0)
    def test_independence_not_claimed(self):
        self.assertFalse(self.check()["independent_root_custody_verified"])
    def test_prior_receipt_pin_replaced(self):
        with self.assertRaisesRegex(ValueError,"EXTERNAL_BASELINE_PIN_CHANGED"):
            compare(self.plan,self.pin,self.f.root,self.prior,self.receipts,"f"*64)
    def test_prior_receipt_rewritten(self):
        self.prior["root_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"EXTERNAL_BASELINE_CHANGED"):self.check()
    def test_root_328_rewritten(self):
        self.f.root["highwater_head_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"SOURCE328_ROOT_CHANGED"):self.check()
    def test_receipt_sequence_gap(self):
        self.resign_row(0,{"sequence":10})
        with self.assertRaisesRegex(ValueError,"RECEIPT_CHAIN_REWRITE_OR_GAP"):self.check()
    def test_receipt_sequence_rollback(self):
        self.resign_row(0,{"sequence":7})
        with self.assertRaisesRegex(ValueError,"RECEIPT_CHAIN_REWRITE_OR_GAP"):self.check()
    def test_receipt_signature_corrupt(self):
        self.receipts[0]["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"RECEIPT_SIGNATURE_INVALID"):self.check()
    def test_receipt_chain_fork(self):
        self.resign_row(1,{"prior_receipt_sha256":"f"*64})
        with self.assertRaisesRegex(ValueError,"RECEIPT_CHAIN_REWRITE_OR_GAP"):self.check()
    def test_controller_replacement(self):
        self.resign_row(0,{"controller_claim":"new-controller"})
        with self.assertRaisesRegex(ValueError,"RECEIPT_CHAIN_REWRITE_OR_GAP"):self.check()
    def test_time_claim_backward(self):
        self.resign_row(0,{"recorded_utc_claim":"2026-11-26T00:00:00Z"})
        with self.assertRaisesRegex(ValueError,"RECEIPT_CLOCK_CLAIM_BACKWARDS"):self.check()
    def test_missing_final_highwater(self):
        self.resign_row(1,{"root_sha256":"f"*64})
        with self.assertRaisesRegex(ValueError,"HIGHWATER_NOT_REACHED_OR_ROOT_CHANGED"):self.check()
    def test_replayed_nonce(self):
        self.resign_row(1,{"nonce":self.receipts[0]["nonce"]})
        with self.assertRaisesRegex(ValueError,"RECEIPT_NONCE_REPLAY"):self.check()
    def test_prior_signer_substitution(self):
        alt=Ed25519PrivateKey.generate()
        pem=alt.public_key().public_bytes(serialization.Encoding.PEM,
                      serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.plan["receipt_signer_pem"]=pem;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"RECEIPT_SIGNER_PIN_CHANGED"):self.check()
if __name__=="__main__":unittest.main()
