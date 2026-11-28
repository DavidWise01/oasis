import base64,copy,json,sqlite3,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from witness_challenge import append,audit,validate_plan,validate_packet,canon,sha,ZERO
def keypair():
    k=Ed25519PrivateKey.generate()
    pem=k.public_key().public_bytes(serialization.Encoding.PEM,
       serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return k,pem
def sign(key,body):
    return base64.b64encode(key.sign(canon(body))).decode()
class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"witness.sqlite"
        self.controller,self.cpem=keypair()
        self.witness,self.wpem=keypair()
        self.plan={"schema":"AETHER-305/plan-v1",
                   "controller_id":"controller-305","witness_id":"witness-305",
                   "controller_pem":self.cpem,"witness_pem":self.wpem,
                   "source_head_sha256":"a"*64,"receipt_head_sha256":"b"*64,
                   "ancestry_claims":{"source_claim":"source",
                                      "controller_claim":"controller","witness_claim":"witness"}}
        self.pin=sha(self.plan)
    def packet(self,nonce="nonce-305-window-one-unique",prior=ZERO):
        challenge={"schema":"AETHER-305/challenge-v1","nonce":nonce,
                   "source_head_sha256":self.plan["source_head_sha256"],
                   "receipt_head_sha256":self.plan["receipt_head_sha256"],
                   "previous_challenge_sha256":prior}
        cr={"schema":"AETHER-305/controller-response-v1",
            "controller_id":self.plan["controller_id"],
            "challenge_sha256":sha(challenge)}
        cr["signature_b64"]=sign(self.controller,cr)
        wr={"schema":"AETHER-305/witness-response-v1",
            "witness_id":self.plan["witness_id"],
            "challenge_sha256":sha(challenge),
            "controller_response_sha256":sha(cr),
            "source_head_sha256":self.plan["source_head_sha256"]}
        wr["signature_b64"]=sign(self.witness,wr)
        return {"schema":"AETHER-305/controller-witness-v1",
                "challenge":challenge,"controller_response":cr,
                "witness_response":wr}
    def first(self):return append(self.path,self.plan,self.pin,self.packet())
    def test_first_signed_acceptance(self):
        r=self.first()
        self.assertTrue(r["witness_signature_verified"])
        self.assertFalse(r["independent_witness_custody_verified"])
    def test_audit_chain(self):
        self.first()
        r=audit(self.path,self.plan,self.pin)
        self.assertEqual(r["witness_rows"],1)
        self.assertNotIn("LEDGER_HEAD_CHANGED",r["reasons"])
    def test_second_chain(self):
        p=self.packet();self.first()
        second=self.packet("nonce-305-window-two-unique",sha(p["challenge"]))
        append(self.path,self.plan,self.pin,second)
        self.assertEqual(audit(self.path,self.plan,self.pin)["witness_rows"],2)
    def test_challenge_nonce_replay(self):
        self.first()
        with self.assertRaisesRegex(ValueError,"CHALLENGE_NONCE_REPLAY_OR_INVALID"):
            append(self.path,self.plan,self.pin,self.packet())
    def test_missing_predecessor(self):
        self.first()
        with self.assertRaisesRegex(ValueError,"CHALLENGE_PREDECESSOR_INVALID"):
            append(self.path,self.plan,self.pin,self.packet("nonce-305-window-two-unique"))
    def test_short_nonce(self):
        with self.assertRaisesRegex(ValueError,"CHALLENGE_NONCE_REPLAY_OR_INVALID"):
            append(self.path,self.plan,self.pin,self.packet("short"))
    def test_source_changed(self):
        p=self.packet();p["challenge"]["source_head_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CHALLENGE_SUBJECT_CHANGED"):
            append(self.path,self.plan,self.pin,p)
    def test_controller_signature_forged(self):
        p=self.packet();p["controller_response"]["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"SIGNATURE_INVALID:signature_b64"):
            append(self.path,self.plan,self.pin,p)
    def test_witness_signature_forged(self):
        p=self.packet();p["witness_response"]["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"SIGNATURE_INVALID:signature_b64"):
            append(self.path,self.plan,self.pin,p)
    def test_wrong_witness_binding(self):
        p=self.packet();p["witness_response"]["controller_response_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"WITNESS_BINDING_INVALID"):
            append(self.path,self.plan,self.pin,p)
    def test_wrong_controller_binding(self):
        p=self.packet();p["controller_response"]["challenge_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CONTROLLER_BINDING_INVALID"):
            append(self.path,self.plan,self.pin,p)
    def test_pin_mismatch(self):
        with self.assertRaisesRegex(ValueError,"PLAN_PIN_INVALID"):
            append(self.path,self.plan,"f"*64,self.packet())
    def test_shared_key_rejected(self):
        self.plan["witness_pem"]=self.cpem;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"SHARED_SIGNER"):
            append(self.path,self.plan,self.pin,self.packet())
    def test_shared_ancestry_rejected(self):
        self.plan["ancestry_claims"]["witness_claim"]="controller";self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"DECLARED_SHARED_ANCESTRY"):
            append(self.path,self.plan,self.pin,self.packet())
    def test_frozen_plan_between_rows(self):
        self.first();self.plan["source_head_sha256"]="f"*64;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"PLAN_CHANGED"):
            append(self.path,self.plan,self.pin,self.packet("nonce-305-window-two-unique"))
    def test_external_anchor_matches(self):
        h=self.first()["head_sha256"]
        self.assertNotIn("EXTERNAL_ANCHOR_CHANGED",
                         audit(self.path,self.plan,self.pin,1,h)["reasons"])
    def test_external_anchor_conflicts(self):
        self.first()
        self.assertIn("EXTERNAL_ANCHOR_CHANGED",
                      audit(self.path,self.plan,self.pin,1,"f"*64)["reasons"])
    def test_deleted_row_detected_by_pin(self):
        h=self.first()["head_sha256"]
        with sqlite3.connect(self.path) as db:db.execute("DELETE FROM witness")
        self.assertIn("EXTERNAL_ANCHOR_REMOVED",
                      audit(self.path,self.plan,self.pin,1,h)["reasons"])
    def test_head_corruption(self):
        self.first()
        with sqlite3.connect(self.path) as db:db.execute("UPDATE witness SET head=?",("f"*64,))
        self.assertIn("LEDGER_HEAD_CHANGED",audit(self.path,self.plan,self.pin)["reasons"])
    def test_signed_packet_tamper(self):
        self.first()
        with sqlite3.connect(self.path) as db:
            entry=json.loads(db.execute("SELECT packet_json FROM witness").fetchone()[0])
            entry["challenge"]["receipt_head_sha256"]="f"*64
            db.execute("UPDATE witness SET packet_json=?",(canon(entry).decode(),))
        self.assertIn("RETAINED_CHALLENGE_OR_SIGNATURE_INVALID",
                      audit(self.path,self.plan,self.pin)["reasons"])
    def test_no_physical_act(self):
        self.assertFalse(self.first()["physical_act_allowed"])
if __name__=="__main__":unittest.main()
