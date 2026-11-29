import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"312"),str(ROOT/"326")]
from test_cloudtrail_key_provenance import TestCloudTrail312
from test_aws_key_digest_provenance import AETHER326Tests
from independent_key_anchor import (verify,forgery_probe,sha,canon,digest,key_roots,
                                    signed_anchor,validate,HOLD)
def sign(key,body):
    return {**body,"signature_b64":base64.b64encode(key.sign(canon(body))).decode()}
class AETHER327Tests(unittest.TestCase):
    def setUp(self):
        fx=AETHER326Tests();fx.setUp()
        self.p326=fx.plan;self.p325=fx.source325;self.bundles=fx.bundles
        self.cap=fx.capture()
        self.key=Ed25519PrivateKey.generate()
        self.pem=self.key.public_key().public_bytes(
            serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.plan={"schema":"AETHER-327/plan-v1",
            "source326_plan_sha256":sha(self.p326),
            "source_bundles_sha256":sha(self.bundles),
            "expected_key_roots":key_roots(self.bundles),
            "witness_key_sha256":digest(self.pem.encode()),
            "witness_domain_claim":"separately-administered-claim-327",
            "expected_anchor_sequence":7,
            "expected_anchor_head_sha256":"b"*64}
        self.resign()
    def resign(self):
        self.pin=sha(self.plan)
        self.statement=sign(self.key,{
            "schema":"AETHER-327/key-source-witness-v1",
            "source_plan_sha256":self.pin,
            "key_roots":copy.deepcopy(self.plan["expected_key_roots"]),
            "sequence":7,"head_sha256":"b"*64,
            "custodian_domain_claim":"separately-administered-claim-327",
            "nonce":"unique-witness-327-nonce"})
    def check(self):
        return verify(self.plan,self.pin,self.p325,self.p326,self.bundles,self.cap,
                      self.statement,self.pem)
    def test_matching_rsa_and_witness_key(self):
        r=self.check()
        self.assertTrue(r["rsa_digest_parity_with_supplied_keys"])
        self.assertTrue(r["key_roots_equal_signed_statement"])
    def test_hold_always(self):
        r=self.check()
        self.assertFalse(r["physical_act_allowed"])
        self.assertFalse(r["aws_key_origin_independently_authenticated"])
    def test_coordinated_forgery_locally_valid_but_anchored_rejection(self):
        substitute=[]
        for original in self.bundles:
            f=TestCloudTrail312();f.setUp()
            replacement=f.bundle
            self.assertTrue(replacement)
            substitute.append(replacement)
        output=forgery_probe(self.bundles,substitute,self.plan["expected_key_roots"])
        self.assertTrue(output["substitute_local_rsa_parity"])
        self.assertTrue(output["independent_pin_rejects_coordinated_key_substitution"])
    def test_witness_signature_forged(self):
        self.statement["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"WITNESS_SIGNATURE_INVALID"):self.check()
    def test_witness_public_key_changed(self):
        alt=Ed25519PrivateKey.generate().public_key().public_bytes(
            serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        with self.assertRaisesRegex(ValueError,"EXTERNAL_WITNESS_KEY_PIN_CHANGED"):
            verify(self.plan,self.pin,self.p325,self.p326,self.bundles,self.cap,self.statement,alt)
    def test_anchored_sequence_rollback(self):
        body={k:v for k,v in self.statement.items() if k!="signature_b64"}
        body["sequence"]=6;self.statement=sign(self.key,body)
        with self.assertRaisesRegex(ValueError,"WITNESS_ANCHOR_SUBSTITUTED"):self.check()
    def test_anchored_head_replaced(self):
        body={k:v for k,v in self.statement.items() if k!="signature_b64"}
        body["head_sha256"]="c"*64;self.statement=sign(self.key,body)
        with self.assertRaisesRegex(ValueError,"WITNESS_ANCHOR_SUBSTITUTED"):self.check()
    def test_witness_roots_replaced(self):
        body={k:v for k,v in self.statement.items() if k!="signature_b64"}
        body["key_roots"][0]["keys"][0]["der_sha256"]="f"*64
        self.statement=sign(self.key,body)
        with self.assertRaisesRegex(ValueError,"WITNESS_ANCHOR_SUBSTITUTED"):self.check()
    def test_bundle_key_substitution(self):
        self.bundles[0]["list_public_keys"]["PublicKeyList"][0]["Fingerprint"]="f"*32
        with self.assertRaisesRegex(ValueError,"SOURCE_326_CHANGED"):self.check()
    def test_witness_pin_changed(self):
        self.plan["witness_key_sha256"]="a"*64;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"EXTERNAL_WITNESS_KEY_PIN_CHANGED"):
            verify(self.plan,self.pin,self.p325,self.p326,self.bundles,self.cap,self.statement,self.pem)
    def test_source326_plan_substitution(self):
        self.p326["targets"][0]["profile"]="changed"
        with self.assertRaisesRegex(ValueError,"SOURCE_326_CHANGED"):self.check()
    def test_capture326_tamper_rejected(self):
        self.cap["chains"][0]["objects"][0]["version"]="stale"
        with self.assertRaisesRegex(ValueError,"CAPTURE_DIGEST_SUBSTITUTED"):self.check()
    def test_invalid_original_anchor(self):
        alt=copy.deepcopy(self.plan["expected_key_roots"])
        alt[0]["keys"][0]["der_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"ORIGINAL_ROOT_ANCHOR_CHANGED"):
            forgery_probe(self.bundles,self.bundles,alt)
    def test_no_forgery_if_same_key_root(self):
        with self.assertRaisesRegex(ValueError,"NO_KEY_ROOT_CHANGE_DETECTED"):
            forgery_probe(self.bundles,self.bundles,self.plan["expected_key_roots"])
if __name__=="__main__":unittest.main()
