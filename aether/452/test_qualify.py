import io,json,unittest,zipfile
from unittest.mock import patch
import qualify as q

def build(obj):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:z.writestr('diagnostic.json',json.dumps(obj))
    return buf.getvalue()

class Test452(unittest.TestCase):
    def test_real_original_zip_hash_known(self):
        self.assertEqual(len(q.PIN445_ZIP),64)
        self.assertEqual(len(q.PIN445_MEMBER),64)
    def test_missing_archive(self):
        self.assertEqual(q.verdict(b'')["classification"],"445_ARCHIVE_SIZE_INVALID_HOLD")
    def test_wrong_hash(self):
        self.assertEqual(q.verdict(build(q.HOLD))["classification"],"445_ARCHIVE_HASH_MISMATCH_HOLD")
    def test_archived_blocker_missing_source_identity(self):
        o={**q.HOLD,"classification":"LIVE_444_ACQUISITION_UNAVAILABLE_HOLD","error_type":"AttributeError"}
        raw=build(o)
        with patch.object(q,"PIN445_ZIP",q.sha(raw)),patch.object(q,"PIN445_MEMBER",q.sha(json.dumps(o).encode())):
            r=q.verdict(raw)
        self.assertEqual(r["classification"],"ORIGINAL_444_RUN_ID_ABSENT_HOLD")
        self.assertFalse(r["source_444_id_inherited"])
    def test_untrusted_claim_never_authorizes(self):
        o={**q.HOLD,"classification":"CLAIM","source_444_run_id":123}
        raw=build(o)
        with patch.object(q,"PIN445_ZIP",q.sha(raw)),patch.object(q,"PIN445_MEMBER",q.sha(json.dumps(o).encode())):
            r=q.verdict(raw)
        self.assertEqual(r["classification"],"444_RUN_ID_PRESENT_REQUIRES_ORIGINAL_VALIDATION_HOLD")
        self.assertEqual(r["operational_authority"],"HOLD")
    def test_governance_fork(self):
        o={**q.HOLD,"physical_act_allowed":True}
        raw=build(o)
        with patch.object(q,"PIN445_ZIP",q.sha(raw)),patch.object(q,"PIN445_MEMBER",q.sha(json.dumps(o).encode())):
            self.assertEqual(q.verdict(raw)["classification"],"445_GOVERNANCE_FORK_HOLD")

if __name__=="__main__":unittest.main()
