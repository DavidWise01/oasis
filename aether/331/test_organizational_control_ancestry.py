import copy,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"330"))
from test_versioned_receipt_custody import VersionedReceipt330
from organizational_control_ancestry import capture,verify_saved,qualify,sha
class STS:
    def __init__(self,account,arn):self.account=account;self.arn=arn
    def get_caller_identity(self):return {"Account":self.account,"Arn":self.arn}
class Organizations:
    def __init__(self,org,manager,account):
        self.org=org;self.manager=manager;self.account=account;self.status="ACTIVE"
        self.requested=[]
    def describe_organization(self):
        return {"Organization":{"Id":self.org,"ManagementAccountId":self.manager}}
    def describe_account(self,**kw):
        self.requested.append(kw)
        return {"Account":{"Id":self.account,"Status":self.status}}
class AccountControl331(unittest.TestCase):
    def setUp(self):
        f=VersionedReceipt330();f.setUp();self.f=f
        self.p330=f.plan;self.c330=f.capture()
        self.targets=[];self.clients=[]
        owners=sorted(set(t["owner"] for t in self.p330["targets"]))
        for i,account in enumerate(owners):
            observed=next(x for x in self.c330["entries"] if x["account"]==account)
            t={"profile":"controller331_"+str(i),"account":account,
                "expected_session_arn":observed["principal_arn"],
                "organization_id":"o-"+str(i+1)*10,
                "management_account_id":"333333333333" if i==0 else "444444444444",
                "receipt_capture_sha256":sha(self.c330)}
            self.targets.append(t)
            self.clients.append((STS(account,t["expected_session_arn"]),
                                 Organizations(t["organization_id"],t["management_account_id"],account)))
        self.plan={"schema":"AETHER-331/plan-v1",
            "source330_plan_sha256":sha(self.p330),
            "source330_capture_sha256":sha(self.c330),
            "targets":self.targets,"require_distinct_organizations":True}
        self.pin=sha(self.plan)
    def recorded(self):
        return capture(self.plan,self.pin,self.p330,self.c330,self.clients)
    def saved(self,r=None):
        return verify_saved(self.plan,self.pin,self.p330,self.c330,
                            self.recorded() if r is None else r)
    def full(self):
        f=self.f;g=f.f;h=g.f
        return qualify(self.plan,self.pin,self.p330,self.c330,self.recorded(),
            g.plan,h.root,g.prior,g.receipts,g.external_pin,h.pin,
            h.p327,h.p325,h.p326,h.bundles,h.cap,
            h.witness,h.pub327,h.statements,h.pems)
    def test_two_separate_management_paths_claim(self):
        self.assertTrue(self.saved()["organization_claims_nonoverlapping"])
    def test_full_frozen_330_chain(self):
        self.assertTrue(self.full()["frozen_330_chain_requalified"])
    def test_hold_and_no_admin_independence(self):
        r=self.full()
        self.assertFalse(r["administrators_independently_verified"])
        self.assertFalse(r["physical_act_allowed"])
    def test_account_requested_exactly(self):
        self.recorded()
        self.assertEqual(self.clients[0][1].requested,[{"AccountId":self.targets[0]["account"]}])
    def test_reused_organization_detected(self):
        self.targets[1]["organization_id"]=self.targets[0]["organization_id"]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"SHARED_ORGANIZATION_OR_MANAGER"):self.recorded()
    def test_shared_management_detected(self):
        self.targets[1]["management_account_id"]=self.targets[0]["management_account_id"]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"SHARED_ORGANIZATION_OR_MANAGER"):self.recorded()
    def test_same_profile_rejected(self):
        self.targets[1]["profile"]=self.targets[0]["profile"]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"DUPLICATE_PROFILE_OR_ACCOUNT"):self.recorded()
    def test_wrong_sts_account(self):
        self.clients[0][0].account="000000000000"
        with self.assertRaisesRegex(ValueError,"STS_IDENTITY_CHANGED"):self.recorded()
    def test_wrong_sts_principal(self):
        self.clients[0][0].arn="arn:aws:sts::111111111111:assumed-role/other/session"
        with self.assertRaisesRegex(ValueError,"STS_IDENTITY_CHANGED"):self.recorded()
    def test_org_changed_at_provider(self):
        self.clients[0][1].org="o-9999999999"
        with self.assertRaisesRegex(ValueError,"ORGANIZATION_CHANGED"):self.recorded()
    def test_management_account_changed(self):
        self.clients[0][1].manager="999999999999"
        with self.assertRaisesRegex(ValueError,"MANAGEMENT_ACCOUNT_CHANGED"):self.recorded()
    def test_member_account_inactive(self):
        self.clients[1][1].status="SUSPENDED"
        with self.assertRaisesRegex(ValueError,"ACCOUNT_NOT_ACTIVE_OR_CHANGED"):self.recorded()
    def test_capture_account_substitution(self):
        row=self.recorded();row["observations"][0]["member_account_id"]="000000000000"
        with self.assertRaisesRegex(ValueError,"SAVED_CONTROLLER_CHANGED:member_account_id"):
            self.saved(row)
    def test_capture_replay(self):
        row=self.recorded();row["plan_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_SOURCE_CHANGED"):self.saved(row)
    def test_source_highwater_replacement(self):
        self.c330["entries"][0]["version"]="stale"
        with self.assertRaisesRegex(ValueError,"SOURCE330_PIN_CHANGED"):self.recorded()
    def test_source_owner_overlap(self):
        self.p330["targets"][1]["owner"]=self.p330["targets"][0]["owner"]
        with self.assertRaisesRegex(ValueError,"SOURCE330_PIN_CHANGED"):self.recorded()
if __name__=="__main__":unittest.main()
