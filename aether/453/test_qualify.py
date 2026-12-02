import io,json,unittest,zipfile
from unittest.mock import patch
import qualify as q
def zipit(obj):
    body=json.dumps(obj,sort_keys=True).encode()
    o=io.BytesIO()
    with zipfile.ZipFile(o,"w") as z:z.writestr("blocker.json",body)
    return o.getvalue(),body
class Test453(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(q.qualify(None)["classification"],"ORIGINAL_444_ZIP_UNOBSERVED_HOLD")
    def test_digest_fork(self):
        self.assertEqual(q.qualify(b"other")["classification"],"ORIGINAL_444_ZIP_DIGEST_FORK_HOLD")
    def test_exact_pin_format(self):
        self.assertEqual(len(q.PIN_ZIP),64)
        self.assertEqual(len(q.PIN_JSON),64)
    def test_known_archived_blocker(self):
        raw,body=zipit({**q.HOLD,"classification":"ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD","run_id":46762052762})
        with patch.object(q,"PIN_ZIP",q.sha(raw)),patch.object(q,"PIN_JSON",q.sha(body)):
            r=q.qualify(raw)
        self.assertEqual(r["classification"],"ORIGINAL_444_ARCHIVE_BYTES_VERIFIED_GITHUB_HOLD")
        self.assertFalse(r["historical_445_receipt_amended"])
        self.assertEqual(r["distinct_custody_domains"],1)
    def test_governance_fork(self):
        raw,body=zipit({**q.HOLD,"physical_act_allowed":True,"classification":"ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD"})
        with patch.object(q,"PIN_ZIP",q.sha(raw)),patch.object(q,"PIN_JSON",q.sha(body)):
            self.assertEqual(q.qualify(raw)["classification"],"ORIGINAL_444_GOVERNANCE_FORK_HOLD")
    def test_classification_fork(self):
        raw,body=zipit({**q.HOLD,"classification":"NOT_ORIGINAL"})
        with patch.object(q,"PIN_ZIP",q.sha(raw)),patch.object(q,"PIN_JSON",q.sha(body)):
            self.assertEqual(q.qualify(raw)["classification"],"ORIGINAL_444_CLASSIFICATION_FORK_HOLD")
if __name__=="__main__":unittest.main()
