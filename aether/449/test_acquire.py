import unittest
import acquire as a

class Test449(unittest.TestCase):
    def test_missing_discovery(self):
        r=a.acquire(probe=lambda:{"classification":"PINNED_RUN_MISSING_HOLD"})
        self.assertEqual(r["classification"],"AETHER448_DISCOVERY_NOT_QUALIFIED_HOLD")
        self.assertEqual(r["operational_authority"],"HOLD")
    def test_metadata_api_unavailable(self):
        p=lambda:{"classification":"ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD","run_445_id":1,"run_445_attempt":1,"job_445_id":2,"artifact_445_id":3}
        def fail(_):raise RuntimeError("secret should not be surfaced")
        r=a.acquire(probe=p,api=fail)
        self.assertEqual(r["classification"],"LIVE_ORIGINAL_API_UNAVAILABLE_HOLD")
        self.assertNotIn("secret",str(r))
    def test_attempt_fork(self):
        p=lambda:{"classification":"ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD","run_445_id":1,"run_445_attempt":2,"job_445_id":3,"artifact_445_id":4}
        r=a.acquire(probe=p,api=lambda _:{"run_attempt":1})
        self.assertEqual(r["classification"],"SOURCE_BYTES_OR_IDENTITIES_QUARANTINED_HOLD")
    def test_partial_jobs(self):
        p=lambda:{"classification":"ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD","run_445_id":1,"run_445_attempt":1,"job_445_id":3,"artifact_445_id":4}
        def api(path):
            if path=="/runs/1":return {"run_attempt":1}
            return {"total_count":101,"jobs":[],"artifacts":[]}
        r=a.acquire(probe=p,api=api)
        self.assertEqual(r["classification"],"ARCHIVE_PAGINATION_UNRESOLVED_HOLD")
    def test_always_one_domain(self):
        r=a.result("sample","UNVERIFIED_HOLD")
        self.assertEqual(r["distinct_custody_domains"],1)
        self.assertFalse(r["independent_original_444_custody"])
        self.assertFalse(r["physical_act_allowed"])

if __name__=="__main__":unittest.main()
