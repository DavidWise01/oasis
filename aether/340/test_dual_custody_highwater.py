import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"339"))
from test_rotated_key_custody import RotatedKeyCustody339
from dual_custody_highwater import verify,sha,canon,rawsha
def pem(k):return k.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(k,body):
    return {**body,"signature_b64":base64.b64encode(k.sign(canon(body))).decode()}
class DualCustody340(unittest.TestCase):
 def setUp(self):
    f=RotatedKeyCustody339();f.setUp();self.f=f
    self.keys=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
    self.participants=[{"custodian_id":"custodian-340-"+str(i),
        "controller_claim":"controller-340-"+str(i),
        "domain_claim":"domain-340-"+str(i),"public_key_pem":pem(k),
        "public_key_sha256":rawsha(pem(k).encode())}
        for i,k in enumerate(self.keys)]
    self.plan={"schema":"AETHER-340/plan-v1",
        "source339_plan_sha256":sha(f.plan),
        "source338_plan_sha256":sha(f.source),
        "source338_capture_sha256":sha(f.capture),
        "rotation_manifest_sha256":sha(f.manifest),
        "prior339_sha256":sha(f.prior),
        "checkpoint339_sha256":sha(f.checkpoint),
        "custodians":self.participants,"minimum_receipt_sequence":33}
    self.pin=sha(self.plan)
    self.sign_all()
 def sign_all(self):
    self.pin=sha(self.plan);self.receipts=[]
    f=self.f
    for i,(t,k) in enumerate(zip(self.participants,self.keys)):
        body={"schema":"AETHER-340/signed-custody-receipt-v1",
            "custodian_id":t["custodian_id"],"controller_claim":t["controller_claim"],
            "domain_claim":t["domain_claim"],"sequence":33+i,
            "previous_receipt_sha256":sha(f.prior) if i==0 else sha(self.receipts[0]),
            "prior339_sha256":sha(f.prior),"checkpoint339_sha256":sha(f.checkpoint),
            "capture338_sha256":sha(f.capture),"rotation_manifest_sha256":sha(f.manifest),
            "observed_utc_claim":f"2026-11-29T0{i+1}:00:00Z",
            "nonce_b64":base64.b64encode(bytes([i+1])*32).decode()}
        self.receipts.append(sign(k,body))
 def resign(self,i,**updates):
    body={k:v for k,v in self.receipts[i].items() if k!="signature_b64"}
    body.update(updates)
    self.receipts[i]=sign(self.keys[i],body)
 def check(self):
    f=self.f
    return verify(self.plan,self.pin,f.plan,f.source,f.capture,f.manifest,f.prior,
                  f.checkpoint,self.receipts,f.external)
 def test_signed_two_custodian_records(self):
    self.assertTrue(self.check()["two_custodian_signatures_consistent"])
 def test_hold_no_real_world_independence(self):
    r=self.check();self.assertFalse(r["independent_custody_verified"])
    self.assertFalse(r["physical_act_allowed"])
    self.assertEqual(r["physical_qualification_percent"],0)
 def test_shared_signing_key_rejected(self):
    self.participants[1]["public_key_pem"]=self.participants[0]["public_key_pem"]
    self.participants[1]["public_key_sha256"]=self.participants[0]["public_key_sha256"]
    self.pin=sha(self.plan)
    with self.assertRaisesRegex(ValueError,"CUSTODIAN_KEY_REUSED"):self.check()
 def test_copied_controller_claim_rejected(self):
    self.participants[1]["controller_claim"]=self.participants[0]["controller_claim"]
    self.pin=sha(self.plan)
    with self.assertRaisesRegex(ValueError,"CONTROLLER_CLAIM_REUSED"):self.check()
 def test_shared_domain_claim_rejected(self):
    self.participants[1]["domain_claim"]=self.participants[0]["domain_claim"]
    self.pin=sha(self.plan)
    with self.assertRaisesRegex(ValueError,"DOMAIN_CLAIM_REUSED"):self.check()
 def test_witness_key_reuse_rejected(self):
    self.participants[0]["public_key_pem"]=pem(self.f.private)
    self.participants[0]["public_key_sha256"]=rawsha(pem(self.f.private).encode())
    self.pin=sha(self.plan)
    with self.assertRaisesRegex(ValueError,"SOURCE339_WITNESS_KEY_REUSED"):self.check()
 def test_bad_custodian_signature(self):
    self.receipts[1]["signature_b64"]=base64.b64encode(b"x"*64).decode()
    with self.assertRaisesRegex(ValueError,"RECEIPT_SIGNATURE_INVALID"):self.check()
 def test_prerequisite_prior_rewrite(self):
    self.f.prior["sequence"]=21
    with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_external_highwater_rewrite(self):
    self.f.external="f"*64
    with self.assertRaisesRegex(ValueError,"EXTERNAL_PRIOR_PIN_CHANGED"):self.check()
 def test_new_checkpoint_modified(self):
    self.f.checkpoint["sequence"]=33
    with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_first_predecessor_fork(self):
    self.resign(0,previous_receipt_sha256="f"*64)
    with self.assertRaisesRegex(ValueError,"RECEIPT_PREDECESSOR_CHANGED"):self.check()
 def test_second_predecessor_fork(self):
    self.resign(1,previous_receipt_sha256="f"*64)
    with self.assertRaisesRegex(ValueError,"RECEIPT_PREDECESSOR_CHANGED"):self.check()
 def test_second_sequence_rollback(self):
    self.resign(1,sequence=33)
    with self.assertRaisesRegex(ValueError,"CUSTODY_SEQUENCE_ROLLBACK_OR_GAP"):self.check()
 def test_prior_digest_substitution(self):
    self.resign(0,prior339_sha256="f"*64)
    with self.assertRaisesRegex(ValueError,"RECEIPT_SOURCE_BINDING_CHANGED"):self.check()
 def test_nonce_replay(self):
    self.resign(1,nonce_b64=self.receipts[0]["nonce_b64"])
    with self.assertRaisesRegex(ValueError,"NONCE_REPLAY"):self.check()
 def test_time_claim_backward(self):
    self.resign(1,observed_utc_claim="2026-11-28T00:00:00Z")
    with self.assertRaisesRegex(ValueError,"CUSTODY_TIME_CLAIM_BACKWARD"):self.check()
 def test_capture338_tampering(self):
    self.f.capture["sts_account"]="999999999999"
    with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
if __name__=="__main__":unittest.main()
