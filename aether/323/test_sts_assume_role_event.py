import copy,datetime,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"322"))
from test_iam_role_trust_boundary import IAM322Tests
from sts_assume_role_event import capture,verify_saved,qualify,sha,check_event
UTC=datetime.timezone.utc
class STS:
    def __init__(self,account,arn):
        self.account=account;self.arn=arn
    def get_caller_identity(self):return {"Account":self.account,"Arn":self.arn}
class Trail:
    def __init__(self,event):
        self.event=event;self.cycle=False;self.empty=False
    def lookup_events(self,**kw):
        if self.empty:return {"Events":[]}
        if self.cycle:return {"Events":[self.event],"NextToken":"repeat"}
        return {"Events":[self.event]}
class AETHER323(unittest.TestCase):
    def setUp(self):
        fx=IAM322Tests();fx.setUp()
        self.p322=fx.plan;self.r322=fx.read()
        self.p321=fx.p321;self.r321=fx.r321
        self.p320=fx.p320;self.p319=fx.p319;self.p318=fx.p318;self.r318=fx.r318
        self.auth=fx.auth;self.anchor=fx.anchor;self.h319=fx.h319
        self.checks=fx.checks;self.h320=fx.h320
        self.targets=[];self.clients=[]
        for i,target in enumerate(self.p321["capture_targets"]):
            account=target["expected_account"]
            role=self.p322["custodian_roles"][i]
            session="arn:aws:sts::"+account+":assumed-role/"+role.rsplit("/",1)[-1]+"/session-322"
            eventid="event-id-323-custodian-"+str(i)
            t={"aws_profile":"custodian323_"+str(i),"region":"us-east-1",
               "account":account,"role_arn":role,"expected_session_arn":session,
               "source_principal_arn":self.p322["trusted_principals"][i],
               "event_start":"2026-11-27T00:00:00Z","event_end":"2026-11-28T00:00:00Z",
               "expected_event_id":eventid}
            raw={"eventSource":"sts.amazonaws.com","eventName":"AssumeRole",
                "eventID":eventid,"awsRegion":"us-east-1",
                "eventTime":"2026-11-27T14:00:00Z",
                "userIdentity":{"arn":t["source_principal_arn"]},
                "requestParameters":{"roleArn":role,"roleSessionName":"session-322"},
                "responseElements":{"assumedRoleUser":{"arn":session}}}
            wrap={"EventId":eventid,"EventTime":datetime.datetime(2026,11,27,14,tzinfo=UTC),
                  "CloudTrailEvent":json.dumps(raw,separators=(",",":"),sort_keys=True)}
            self.targets.append(t);self.clients.append((STS(account,session),Trail(wrap)))
        self.plan={"schema":"AETHER-323/plan-v1",
                   "source322_plan_sha256":sha(self.p322),
                   "source322_record_sha256":sha(self.r322),
                   "targets":self.targets,"explicit_region_event_history_only":True}
        self.pin=sha(self.plan)
    def captured(self):return capture(self.plan,self.pin,self.p322,self.r322,self.clients)
    def check(self):
        return qualify(self.plan,self.pin,self.p322,self.r322,self.captured(),
            self.p321,self.r321,self.p320,self.p319,self.p318,self.r318,
            self.auth,self.anchor,self.h319,self.checks,self.h320)
    def mutate_event(self,i,method):
        wrapper=self.clients[i][1].event
        raw=json.loads(wrapper["CloudTrailEvent"]);method(raw)
        wrapper["CloudTrailEvent"]=json.dumps(raw,separators=(",",":"),sort_keys=True)
    def test_two_event_parity(self):
        self.assertTrue(verify_saved(self.plan,self.pin,self.p322,self.r322,self.captured())["two_sts_events_match"])
    def test_complete_frozen_chain(self):
        self.assertTrue(self.check()["frozen_iam_trust_parity"])
    def test_remains_hold(self):
        r=self.check();self.assertFalse(r["physical_act_allowed"])
        self.assertEqual(r["physical_qualification_percent"],0)
    def test_no_independence_promoted(self):
        self.assertFalse(self.check()["assumer_independence_verified"])
    def test_wrong_sts_account(self):
        self.clients[0][0].account="000000000000"
        with self.assertRaisesRegex(ValueError,"LIVE_STS_SESSION_CHANGED"):self.captured()
    def test_wrong_sts_session(self):
        self.clients[0][0].arn="arn:aws:sts::111111111111:assumed-role/fake/session"
        with self.assertRaisesRegex(ValueError,"LIVE_STS_SESSION_CHANGED"):self.captured()
    def test_wrong_event_source(self):
        self.mutate_event(0,lambda x:x.update(eventSource="iam.amazonaws.com"))
        with self.assertRaisesRegex(ValueError,"EVENT_NOT_STS_ASSUME_ROLE"):self.captured()
    def test_wrong_event_name(self):
        self.mutate_event(1,lambda x:x.update(eventName="GetCallerIdentity"))
        with self.assertRaisesRegex(ValueError,"EVENT_NOT_STS_ASSUME_ROLE"):self.captured()
    def test_wrong_event_id(self):
        self.mutate_event(0,lambda x:x.update(eventID="different-event-323"))
        with self.assertRaisesRegex(ValueError,"EVENT_ID_OR_REGION_CHANGED"):self.captured()
    def test_wrong_region(self):
        self.mutate_event(0,lambda x:x.update(awsRegion="us-west-2"))
        with self.assertRaisesRegex(ValueError,"EVENT_ID_OR_REGION_CHANGED"):self.captured()
    def test_wrong_target_role(self):
        self.mutate_event(0,lambda x:x["requestParameters"].update(roleArn="arn:aws:iam::111111111111:role/other"))
        with self.assertRaisesRegex(ValueError,"ROLE_OR_SESSION_BINDING_CHANGED"):self.captured()
    def test_wrong_response_session(self):
        self.mutate_event(0,lambda x:x["responseElements"]["assumedRoleUser"].update(arn="forged"))
        with self.assertRaisesRegex(ValueError,"ROLE_OR_SESSION_BINDING_CHANGED"):self.captured()
    def test_wrong_caller_arn(self):
        self.mutate_event(0,lambda x:x["userIdentity"].update(arn="arn:aws:iam::333333333333:role/other"))
        with self.assertRaisesRegex(ValueError,"CALLING_PRINCIPAL_NOT_MATCHED"):self.captured()
    def test_failed_assume_role_does_not_count(self):
        self.mutate_event(0,lambda x:x.update(errorCode="AccessDenied"))
        with self.assertRaisesRegex(ValueError,"FAILED_ROLE_ASSUMPTION_EVENT"):self.captured()
    def test_event_outside_interval(self):
        self.mutate_event(0,lambda x:x.update(eventTime="2026-11-26T14:00:00Z"))
        with self.assertRaisesRegex(ValueError,"EVENT_TIME_OUTSIDE_WINDOW"):self.captured()
    def test_wrapper_timestamp_conflict(self):
        self.clients[0][1].event["EventTime"]=datetime.datetime(2026,11,27,18,tzinfo=UTC)
        with self.assertRaisesRegex(ValueError,"LOOKUP_WRAPPER_TIME_CONFLICT"):self.captured()
    def test_lookup_missing(self):
        self.clients[0][1].empty=True
        with self.assertRaisesRegex(ValueError,"UNIQUE_ROLE_EVENT_NOT_FOUND"):self.captured()
    def test_lookup_pagination_cycle(self):
        self.clients[0][1].cycle=True
        with self.assertRaisesRegex(ValueError,"LOOKUP_TOKEN_CYCLE"):self.captured()
    def test_saved_record_substitution(self):
        rec=self.captured();rec["entries"][0]["raw_event"]="{}"
        with self.assertRaisesRegex(ValueError,"EVENT_NOT_STS_ASSUME_ROLE"):
            verify_saved(self.plan,self.pin,self.p322,self.r322,rec)
    def test_frozen_322_mutation(self):
        self.r322["roles"][0]["trust_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"SOURCE_322_CHANGED"):self.captured()
if __name__=="__main__":unittest.main()
