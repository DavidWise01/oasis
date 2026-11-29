import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"319"))
from test_custodian_authority_highwater import Custodian319
from two_custodian_authorization import qualify,sha,keyhash,canonical

def keypair():
    sk=Ed25519PrivateKey.generate()
    pem=sk.public_key().public_bytes(serialization.Encoding.PEM,
                                      serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return sk,pem
def signed(sk,body):
    value=dict(body);value["signature_b64"]=base64.b64encode(sk.sign(canonical(body))).decode()
    return value
class TwoCustodians320(unittest.TestCase):
    def setUp(self):
        f=Custodian319();f.setUp()
        self.p319=f.plan
        self.p318=f.source_plan
        self.r318=f.source_record
        self.authorization=f.authorization
        self.anchor=f.anchor
        self.old_history=f.history
        self.sk1,pub1=keypair();self.sk2,pub2=keypair()
        self.sk3,pub3=keypair()
        self.plan={"schema":"AETHER-320/plan-v1",
            "source_319_plan_sha256":sha(self.p319),
            "source_319_record_sha256":sha(self.r318),
            "source_highwater_sha256":self.p319["source_317_highwater_sha256"],
            "provider_account":self.p318["expected_bucket_owner"],
            "custodian_accounts":["111111111111","222222222222"],
            "controller_roots":{"provider":"aws-provider-320",
              "custodian_a":"external-a-320","custodian_b":"external-b-320",
              "operator":"repo-320","clock":"independent-clock-320"},
            "custodian_keys":[
                {"account":"111111111111","public_key_pem":pub1,
                 "key_sha256":keyhash(pub1),
                 "principal_arn":"arn:aws:iam::111111111111:role/external-a"},
                {"account":"222222222222","public_key_pem":pub2,
                 "key_sha256":keyhash(pub2),
                 "principal_arn":"arn:aws:iam::222222222222:role/external-b"}],
            "history_key_pem":pub3,"history_key_sha256":keyhash(pub3),
            "expected_sequence":4,"expected_head_sha256":"d"*64,
            "expected_retention_until":"2030-01-01T00:00:00Z"}
        self.resign()
    def resign(self):
        self.pin=sha(self.plan)
        self.checkpoints=[]
        for i,sk in enumerate((self.sk1,self.sk2)):
            self.checkpoints.append(signed(sk,{
                "schema":"AETHER-320/checkpoint-v1",
                "account":self.plan["custodian_accounts"][i],
                "principal_arn":self.plan["custodian_keys"][i]["principal_arn"],
                "sequence":self.plan["expected_sequence"],
                "head_sha256":self.plan["expected_head_sha256"],
                "source_319_record_sha256":self.plan["source_319_record_sha256"],
                "source_highwater_sha256":self.plan["source_highwater_sha256"],
                "plan_sha256":self.pin,"retention_mode_claim":"COMPLIANCE",
                "retention_until_claim":"2032-01-01T00:00:00Z",
                "version_claim":"custodian-320-version-"+str(i),
                "nonce":"custodian-checkpoint-nonce-320-"+str(i)}))
        self.history=signed(self.sk3,{
            "schema":"AETHER-320/management-ancestry-v1",
            "plan_sha256":self.pin,
            "source_record_sha256":sha(self.r318),
            "provider_account":self.plan["provider_account"],
            "trail_name":self.p318["trail_name"],
            "events":[{**e,"source_arn_claim":"arn:aws:cloudtrail:us-east-1:123456789012:trail/audit",
                        "source_region_claim":"us-east-1","selector_state_claim":"unknown"}
                      for e in self.r318["management_events"]],
            "history_controller_claim":"aws-history-controller-320"})
    def check(self):
        return qualify(self.plan,self.pin,self.p319,self.p318,self.r318,self.authorization,
                       self.anchor,self.old_history,self.checkpoints,self.history)
    def test_two_signed_checkpoints_match(self):
        self.assertTrue(self.check()["two_checkpoint_signatures_match"])
    def test_no_independent_custody_granted(self):
        self.assertFalse(self.check()["independent_custodian_authorization_verified"])
    def test_no_physical_authority(self):
        self.assertFalse(self.check()["physical_act_allowed"])
    def test_no_historical_event_coverage_assumed(self):
        self.assertFalse(self.check()["provider_event_origin_verified"])
    def test_first_signature_forged(self):
        self.checkpoints[0]["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_0_SIGNATURE_INVALID"):self.check()
    def test_second_signature_forged(self):
        self.checkpoints[1]["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_1_SIGNATURE_INVALID"):self.check()
    def test_history_signature_forged(self):
        self.history["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"HISTORY_SIGNATURE_INVALID"):self.check()
    def test_checkpoint_head_rollback(self):
        row={k:v for k,v in self.checkpoints[1].items() if k!="signature_b64"}
        row["head_sha256"]="e"*64
        self.checkpoints[1]=signed(self.sk2,row)
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_BINDING_CHANGED"):self.check()
    def test_checkpoint_sequence_rollback(self):
        row={k:v for k,v in self.checkpoints[0].items() if k!="signature_b64"}
        row["sequence"]=3
        self.checkpoints[0]=signed(self.sk1,row)
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_BINDING_CHANGED"):self.check()
    def test_claimed_account_collides_with_provider(self):
        self.plan["custodian_accounts"][0]="123456789012";self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"ACCOUNT_SEPARATION_INVALID"):self.check()
    def test_same_custodian_accounts_rejected(self):
        self.plan["custodian_accounts"][1]="111111111111";self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"ACCOUNT_SEPARATION_INVALID"):self.check()
    def test_controller_shared_root(self):
        self.plan["controller_roots"]["custodian_b"]="external-a-320"
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"DECLARED_SOURCE_OVERLAP"):self.check()
    def test_key_reuse(self):
        self.plan["custodian_keys"][1]["public_key_pem"]=self.plan["custodian_keys"][0]["public_key_pem"]
        self.plan["custodian_keys"][1]["key_sha256"]=self.plan["custodian_keys"][0]["key_sha256"]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"REUSED_OR_UNPINNED_KEY"):self.check()
    def test_invalid_principal_arn(self):
        self.plan["custodian_keys"][1]["principal_arn"]="arn:aws:iam::000000000000:role/wrong"
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_PRINCIPAL_ARN_INVALID"):self.check()
    def test_retention_downgrade_rejected(self):
        row={k:v for k,v in self.checkpoints[1].items() if k!="signature_b64"}
        row["retention_mode_claim"]="GOVERNANCE"
        self.checkpoints[1]=signed(self.sk2,row)
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_RETENTION_CLAIM_WEAKENED"):self.check()
    def test_nonce_replay_rejected(self):
        row={k:v for k,v in self.checkpoints[1].items() if k!="signature_b64"}
        row["nonce"]=self.checkpoints[0]["nonce"]
        self.checkpoints[1]=signed(self.sk2,row)
        with self.assertRaisesRegex(ValueError,"CHECKPOINT_NONCE_REPLAY"):self.check()
    def test_frozen_319_signature_required(self):
        self.authorization["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"AUTHORIZATION_SIGNATURE_INVALID"):self.check()
    def test_source_318_mutation_rejected(self):
        self.r318["retention_rows"][0]["legal_hold"]="OFF"
        with self.assertRaisesRegex(ValueError,"SOURCE_319_CHANGED"):self.check()
    def test_history_trail_substitution(self):
        body={k:v for k,v in self.history.items() if k!="signature_b64"}
        body["trail_name"]="other-trail"
        self.history=signed(self.sk3,body)
        with self.assertRaisesRegex(ValueError,"HISTORY_BINDING_CHANGED"):self.check()
    def test_source_319_plan_mismatch(self):
        self.p319["expected_anchor_sequence"]=8
        with self.assertRaisesRegex(ValueError,"SOURCE_319_CHANGED"):self.check()
if __name__=="__main__":unittest.main()
