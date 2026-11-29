import base64,json,sqlite3,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"316"))
from test_external_cli_custody import ExternalCustody316
from remote_retention_history import capture,audit,canonical,sha,raw_hash

class Retention317(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"317.sqlite"
        f=ExternalCustody316();f.setUp()
        self.trust=f.trust;self.trust_pin=f.pin
        self.source_plan=f.plan;self.cli=f.cli;self.history=f.history;self.receipt=f.receipt
        self.events={"schema":"AETHER-317/historical-events-v1",
            "trail_arn":self.history["trail_arn"],
            "period_config_hashes":[p["config_sha256"] for p in self.history["periods"]],
            "claimed_event_ids":["configuration-317-first","configuration-317-second"],
            "source_controller_claim":"aws-event-archive-317"}
        self.plan={"schema":"AETHER-317/plan-v1",
            "receipt_url":"https://custodian-317.example.net/receipt",
            "history_events_url":"https://configuration-317.example.org/history",
            "receipt_raw_sha256":sha(self.receipt),
            "history_events_raw_sha256":sha(self.events),
            "source_trust_sha256":self.trust_pin,"cli_sha256":sha(self.cli),
            "history_sha256":sha(self.history),"expected_retention_version":"retained-v317",
            "expected_owner_claim":"independent-custodian-317",
            "expected_sequence":self.receipt["sequence"],
            "expected_highwater_head_sha256":self.receipt["head_sha256"]}
        self.pin=sha(self.plan)
        self.payloads={self.plan["receipt_url"]:canonical(self.receipt),
                       self.plan["history_events_url"]:canonical(self.events)}
    def collector(self,url,hosts):
        raw=self.payloads[url]
        core={"schema":"AETHER-264/https-acquisition-v1",
              "requested_url":url,"host":url.split("/")[2],
              "pinned_ip":"8.8.8.8","dns_address_count":1,
              "tls_hostname_validation":True,"status":200,"elapsed_ms":1,
              "raw_length":len(raw),"raw_sha256":raw_hash(raw),
              "raw_b64":base64.b64encode(raw).decode()}
        return {**core,"observation_sha256":sha(core)}
    def record(self,nonce="window-317-first-unique"):
        return capture(self.db,self.plan,self.pin,self.trust,self.trust_pin,
                       self.source_plan,self.cli,self.history,self.receipt,
                       nonce,self.collector)
    def recover(self,seq=None,head=None):
        return audit(self.db,self.plan,self.pin,self.trust,self.trust_pin,
                     self.source_plan,self.cli,self.history,self.receipt,seq,head)
    def test_matching_receipt_and_historical_config(self):
        self.assertTrue(self.record()["remote_bytes_and_signed_receipt_matched"])
    def test_hard_hold(self):
        result=self.record();self.assertFalse(result["physical_act_allowed"])
        self.assertFalse(result["independent_remote_custody_verified"])
    def test_first_window_audits(self):
        self.record()
        self.assertNotIn("RETAINED_OBSERVATION_INVALID",self.recover()["reasons"])
    def test_second_window_audits(self):
        self.record();self.record("window-317-second-unique")
        self.assertEqual(self.recover()["windows"],2)
    def test_third_window_rejected(self):
        self.record();self.record("window-317-second-unique")
        with self.assertRaisesRegex(ValueError,"TWO_WINDOWS_ONLY"):
            self.record("window-317-third-unique")
    def test_replayed_nonce_rejected(self):
        self.record()
        with self.assertRaisesRegex(ValueError,"WINDOW_NONCE_REPLAY"):self.record()
    def test_receipt_replacement_rejected(self):
        self.payloads[self.plan["receipt_url"]]=canonical({"replaced":True})
        with self.assertRaisesRegex(ValueError,"REMOTE_RETAINED_BYTES_CHANGED:receipt"):self.record()
    def test_deleted_remote_receipt_rejected(self):
        self.payloads[self.plan["receipt_url"]]=b""
        with self.assertRaisesRegex(ValueError,"REMOTE_RETAINED_BYTES_CHANGED:receipt"):self.record()
    def test_historical_event_replacement_rejected(self):
        self.payloads[self.plan["history_events_url"]]=b"{}"
        with self.assertRaisesRegex(ValueError,"REMOTE_RETAINED_BYTES_CHANGED:history"):self.record()
    def test_historical_config_hash_substituted(self):
        self.events["period_config_hashes"][0]="f"*64
        self.payloads[self.plan["history_events_url"]]=canonical(self.events)
        self.plan["history_events_raw_sha256"]=sha(self.events);self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"HISTORICAL_CONFIG_PIN_CHANGED"):self.record()
    def test_wrong_event_source_trail(self):
        self.events["trail_arn"]="substitute"
        self.payloads[self.plan["history_events_url"]]=canonical(self.events)
        self.plan["history_events_raw_sha256"]=sha(self.events);self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"HISTORICAL_EVENT_SCOPE_INVALID"):self.record()
    def test_unexpected_same_host_rejected(self):
        self.plan["history_events_url"]="https://custodian-317.example.net/history"
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"RECEIPT_AND_HISTORY_SAME_HOST"):self.record()
    def test_plan_pin_changed(self):
        self.pin="f"*64
        with self.assertRaisesRegex(ValueError,"PLAN_PIN_INVALID"):self.record()
    def test_changed_source_trust(self):
        self.plan["source_trust_sha256"]="f"*64;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"SOURCE_PINS_CHANGED"):self.record()
    def test_highwater_rollback(self):
        self.plan["expected_sequence"]=0;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"RECEIPT_HIGHWATER_CHANGED"):self.record()
    def test_external_deleted_history(self):
        head=self.record()["head_sha256"]
        with sqlite3.connect(self.db) as db:db.execute("DELETE FROM observation")
        self.assertIn("RETAINED_HIGHWATER_REMOVED",self.recover(1,head)["reasons"])
    def test_external_replacement_history(self):
        self.record()
        self.assertIn("RETAINED_HIGHWATER_CHANGED",self.recover(1,"f"*64)["reasons"])
    def test_local_tamper_detected(self):
        self.record()
        with sqlite3.connect(self.db) as db:db.execute("UPDATE observation SET head=?",("f"*64,))
        self.assertIn("JOURNAL_ROW_HASH_INVALID",self.recover()["reasons"])
    def test_atomic_failure_no_row(self):
        self.payloads[self.plan["history_events_url"]]=b"bad"
        with self.assertRaises(ValueError):self.record()
        self.assertEqual(self.recover()["windows"],0)
    def test_no_authority_from_distinct_hosts(self):
        self.record();self.record("window-317-second-unique")
        self.assertFalse(self.recover()["externally_authenticated_highwater_verified"])
if __name__=="__main__":unittest.main()
