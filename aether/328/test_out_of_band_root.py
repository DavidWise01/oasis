import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"327"))
from test_independent_key_anchor import AETHER327Tests
from out_of_band_root import qualify,sha,canon,digest,key_roots,root_check
def makekey():
    k=Ed25519PrivateKey.generate()
    p=k.public_key().public_bytes(serialization.Encoding.PEM,
                                   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return k,p
def sign(k,body):
    return {**body,"signature_b64":base64.b64encode(k.sign(canon(body))).decode()}
class OutOfBand328(unittest.TestCase):
    def setUp(self):
        a=AETHER327Tests();a.setUp()
        self.p327=a.plan;self.p325=a.p325;self.p326=a.p326
        self.bundles=a.bundles;self.cap=a.cap;self.witness=a.statement;self.pub327=a.pem
        self.keys=[];self.pems=[]
        for i in range(2):
            k,p=makekey();self.keys.append(k);self.pems.append(p)
        self.root={"schema":"AETHER-328/out-of-band-root-v1",
            "frozen_327_plan_sha256":sha(self.p327),
            "frozen_327_witness_sha256":digest(self.pub327.encode()),
            "frozen_key_roots_sha256":sha(key_roots(self.bundles)),
            "highwater_sequence":self.p327["expected_anchor_sequence"],
            "highwater_head_sha256":self.p327["expected_anchor_head_sha256"],
            "custodian_public_key_sha256s":[digest(p.encode()) for p in self.pems],
            "custodian_controller_labels":["custodian-328-a","custodian-328-b"]}
        self.resign()
    def resign(self):
        self.pin=sha(self.root)
        self.statements=[]
        for i in range(2):
            self.statements.append(sign(self.keys[i],{
                "schema":"AETHER-328/custodian-statement-v1",
                "root_sha256":self.pin,
                "source327_sha256":sha(self.p327),
                "key_roots_sha256":self.root["frozen_key_roots_sha256"],
                "sequence":self.root["highwater_sequence"],
                "head_sha256":self.root["highwater_head_sha256"],
                "controller_claim":self.root["custodian_controller_labels"][i],
                "nonce":"witness-328-nonce-"+str(i)}))
    def check(self):
        return qualify(self.root,self.pin,self.p327,self.p325,self.p326,self.bundles,
                       self.cap,self.witness,self.pub327,self.statements,self.pems)
    def test_valid_two_signatures_still_hold(self):
        r=self.check()
        self.assertTrue(r["two_signatures_match_precommitted_root"])
        self.assertFalse(r["root_independently_custodied"])
    def test_no_physical_act(self):
        r=self.check()
        self.assertFalse(r["physical_act_allowed"])
        self.assertEqual(r["physical_qualification_percent"],0)
    def test_operator_replaces_327_plan_and_resigns(self):
        self.p327["expected_anchor_head_sha256"]="e"*64
        with self.assertRaisesRegex(ValueError,"FROZEN_EXTERNAL_ROOT_DISAGREES"):self.check()
    def test_operator_replaces_rsa_root(self):
        self.bundles[0]["list_public_keys"]["PublicKeyList"][0]["Fingerprint"]="f"*32
        with self.assertRaisesRegex(ValueError,"FROZEN_EXTERNAL_ROOT_DISAGREES"):self.check()
    def test_operator_changes_witness_public_key(self):
        _,self.pub327=makekey()
        with self.assertRaisesRegex(ValueError,"FROZEN_EXTERNAL_ROOT_DISAGREES"):self.check()
    def test_root_tamper_without_out_of_band_repin(self):
        self.root["highwater_head_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"OUT_OF_BAND_ROOT_PIN_CHANGED"):self.check()
    def test_root_collaborator_same_key(self):
        self.root["custodian_public_key_sha256s"][1]=self.root["custodian_public_key_sha256s"][0]
        self.pin=sha(self.root)
        with self.assertRaisesRegex(ValueError,"ROOT_WITNESS_ROLES_NOT_DISTINCT"):self.check()
    def test_root_same_controller_labels(self):
        self.root["custodian_controller_labels"][1]="custodian-328-a"
        self.pin=sha(self.root)
        with self.assertRaisesRegex(ValueError,"ROOT_WITNESS_ROLES_NOT_DISTINCT"):self.check()
    def test_one_signature_forged(self):
        self.statements[0]["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_0_SIGNATURE_INVALID"):self.check()
    def test_second_public_key_substituted(self):
        _,self.pems[1]=makekey()
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_KEYS_NOT_PRECOMMITTED"):self.check()
    def test_highwater_sequence_rollback(self):
        body={k:v for k,v in self.statements[1].items() if k!="signature_b64"}
        body["sequence"]=6;self.statements[1]=sign(self.keys[1],body)
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_STATEMENT_BINDING_CHANGED:1"):self.check()
    def test_signed_controller_claim_substitution(self):
        body={k:v for k,v in self.statements[0].items() if k!="signature_b64"}
        body["controller_claim"]="forged-controller"
        self.statements[0]=sign(self.keys[0],body)
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_STATEMENT_BINDING_CHANGED:0"):self.check()
    def test_nonce_replay(self):
        body={k:v for k,v in self.statements[1].items() if k!="signature_b64"}
        body["nonce"]=self.statements[0]["nonce"]
        self.statements[1]=sign(self.keys[1],body)
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_NONCE_REPLAY"):self.check()
    def test_frozen_capture_mutation(self):
        self.cap["chains"][0]["objects"][0]["version"]="rollback"
        with self.assertRaisesRegex(ValueError,"CAPTURE_DIGEST_SUBSTITUTED"):self.check()
    def test_frozen_witness_replaced(self):
        self.witness["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"WITNESS_SIGNATURE_INVALID"):self.check()
if __name__=="__main__":unittest.main()
