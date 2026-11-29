import copy,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"321"))
from test_cross_account_checkpoint_readback import CrossAccount321
from iam_role_trust_boundary import capture,verify_saved,qualify,sha,trust_policy
class FakeIAM:
    def __init__(self,arn,role_id,policy):
        self.arn=arn;self.role_id=role_id;self.policy=policy
    def get_role(self,RoleName):
        return {"Role":{"Arn":self.arn,"RoleId":self.role_id,
                        "AssumeRolePolicyDocument":self.policy}}
class FakeSTS:
    def __init__(self,account,role):
        self.account=account;self.role=role
    def get_caller_identity(self):
        return {"Account":self.account,
           "Arn":"arn:aws:sts::"+self.account+":assumed-role/"+self.role+"/session-322",
           "UserId":"AROA"+self.account+":session-322"}
class IAM322Tests(unittest.TestCase):
    def setUp(self):
        fx=CrossAccount321();fx.setUp()
        self.p321=fx.plan;self.r321=fx.captured()
        self.p320=fx.p320;self.p319=fx.p319;self.p318=fx.p318;self.r318=fx.r318
        self.auth=fx.auth;self.anchor=fx.anchor;self.h319=fx.hist319
        self.checks=fx.checkpoints;self.h320=fx.hist320
        self.principals=["arn:aws:iam::333333333333:role/trusted-322-a",
                         "arn:aws:iam::444444444444:role/trusted-322-b"]
        self.extids=["custody-322-externalid-a","custody-322-externalid-b"]
        self.plan={"schema":"AETHER-322/plan-v1",
            "source321_plan_sha256":sha(self.p321),"source321_record_sha256":sha(self.r321),
            "custodian_roles":[x["expected_principal_arn"] for x in self.p321["capture_targets"]],
            "trusted_principals":self.principals,"external_ids":self.extids,
            "distinct_controller_claims":True}
        self.pin=sha(self.plan)
        self.clients=[]
        for i,target in enumerate(self.p321["capture_targets"]):
            policy={"Version":"2012-10-17","Statement":[{
                "Effect":"Allow","Principal":{"AWS":self.principals[i]},
                "Action":"sts:AssumeRole",
                "Condition":{"StringEquals":{"sts:ExternalId":self.extids[i]}}}]}
            role=target["expected_principal_arn"].rsplit("/",1)[-1]
            self.clients.append((FakeIAM(target["expected_principal_arn"],
                                        "AROA"+str(i+1)*16,policy),
                                 FakeSTS(target["expected_account"],role)))
    def read(self):return capture(self.plan,self.pin,self.p321,self.r321,
                [x[0] for x in self.clients],[x[1] for x in self.clients])
    def check(self):
        return qualify(self.plan,self.pin,self.p321,self.r321,self.read(),
            self.p320,self.p319,self.p318,self.r318,self.auth,self.anchor,
            self.h319,self.checks,self.h320)
    def test_two_policy_and_role_id_parity(self):
        self.assertTrue(verify_saved(self.plan,self.pin,self.p321,self.r321,self.read())["trust_policies_match"])
    def test_full_frozen_ancestry(self):
        self.assertTrue(self.check()["earlier_checkpoint_parity"])
    def test_hard_hold(self):
        out=self.check();self.assertFalse(out["physical_act_allowed"])
        self.assertFalse(out["independent_administration_verified"])
    def test_wildcard_principal_rejected(self):
        self.clients[0][0].policy["Statement"][0]["Principal"]="*"
        with self.assertRaisesRegex(ValueError,"TRUST_PRINCIPAL_TOO_BROAD"):self.read()
    def test_root_account_principal_rejected(self):
        self.clients[0][0].policy["Statement"][0]["Principal"]={"AWS":"arn:aws:iam::333333333333:root"}
        with self.assertRaisesRegex(ValueError,"TRUST_PRINCIPAL_TOO_BROAD"):self.read()
    def test_missing_external_id_rejected(self):
        self.clients[0][0].policy["Statement"][0].pop("Condition")
        with self.assertRaisesRegex(ValueError,"TRUST_EXTERNAL_ID_NOT_PINNED"):self.read()
    def test_external_id_changed_rejected(self):
        self.clients[0][0].policy["Statement"][0]["Condition"]["StringEquals"]["sts:ExternalId"]="wrong"
        with self.assertRaisesRegex(ValueError,"TRUST_EXTERNAL_ID_NOT_PINNED"):self.read()
    def test_wildcard_action_rejected(self):
        self.clients[0][0].policy["Statement"][0]["Action"]="sts:*"
        with self.assertRaisesRegex(ValueError,"ACTION_NOT_EXACT"):self.read()
    def test_additional_trust_statement_rejected(self):
        self.clients[0][0].policy["Statement"].append({"Effect":"Allow","Principal":"*","Action":"sts:AssumeRole"})
        with self.assertRaisesRegex(ValueError,"TRUST_STATEMENTS_NOT_EXACT"):self.read()
    def test_explicit_deny_rejected(self):
        self.clients[0][0].policy["Statement"][0]["Effect"]="Deny"
        with self.assertRaisesRegex(ValueError,"TRUST_PRINCIPAL_TOO_BROAD"):self.read()
    def test_changed_role_arn_rejected(self):
        self.clients[0][0].arn="arn:aws:iam::111111111111:role/unexpected"
        with self.assertRaisesRegex(ValueError,"IAM_ROLE_ARN_CHANGED"):self.read()
    def test_changed_sts_account_rejected(self):
        self.clients[0][1].account="000000000000"
        with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):self.read()
    def test_missing_role_id_rejected(self):
        self.clients[0][0].role_id=""
        with self.assertRaisesRegex(ValueError,"IAM_ROLE_ID_INVALID"):self.read()
    def test_reused_role_id_rejected(self):
        self.clients[1][0].role_id=self.clients[0][0].role_id
        with self.assertRaisesRegex(ValueError,"ROLE_ID_REUSED"):self.read()
    def test_changed_source321_capture_rejected(self):
        self.r321["entries"][0]["version"]="rollback"
        with self.assertRaisesRegex(ValueError,"SOURCE_321_CHANGED"):self.read()
    def test_duplicate_trusted_principal_rejected(self):
        self.plan["trusted_principals"][1]=self.principals[0]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"REUSED_ROLE_PRINCIPAL_OR_EXTERNAL_ID"):self.read()
    def test_same_external_id_rejected(self):
        self.plan["external_ids"][1]=self.plan["external_ids"][0]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"REUSED_ROLE_PRINCIPAL_OR_EXTERNAL_ID"):self.read()
    def test_saved_trust_policy_changed(self):
        row=self.read();row["roles"][0]["trust_policy"]["Statement"][0]["Principal"]={"AWS":"*"}
        with self.assertRaisesRegex(ValueError,"TRUST_PRINCIPAL_TOO_BROAD"):
            verify_saved(self.plan,self.pin,self.p321,self.r321,row)
    def test_saved_sts_session_account_changed(self):
        row=self.read();row["roles"][0]["caller_arn"]="arn:aws:sts::000000000000:assumed-role/external-a/session"
        with self.assertRaisesRegex(ValueError,"STS_ROLE_SESSION_INVALID"):
            verify_saved(self.plan,self.pin,self.p321,self.r321,row)
    def test_saved_trust_hash_changed(self):
        row=self.read();row["roles"][0]["trust_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"POLICY_BYTES_CHANGED"):
            verify_saved(self.plan,self.pin,self.p321,self.r321,row)
if __name__=="__main__":unittest.main()
