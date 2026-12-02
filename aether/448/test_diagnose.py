import unittest
import diagnose as d

class Test448(unittest.TestCase):
    def test_http_classes(self):
        for code, expected in [(401,"API_AUTHORIZATION_UNAVAILABLE_HOLD"),(403,"API_AUTHORIZATION_UNAVAILABLE_HOLD"),(404,"API_RESOURCE_NOT_FOUND_HOLD"),(410,"ARTIFACT_EXPIRED_OR_GONE_HOLD"),(429,"API_RATE_LIMITED_HOLD"),(500,"API_HTTP_UNAVAILABLE_HOLD")]:
            self.assertEqual(d.classify_http(code),expected)
    def test_page_boundary(self):
        self.assertTrue(d.page_complete({"total_count":1,"workflow_runs":[{}]},"workflow_runs"))
        self.assertFalse(d.page_complete({"total_count":101,"workflow_runs":[{}]},"workflow_runs"))
    def test_missing(self):
        r=d.probe(lambda path:{"total_count":0,"workflow_runs":[]})
        self.assertEqual(r["classification"],"PINNED_RUN_MISSING_HOLD")
    def test_partial(self):
        r=d.probe(lambda path:{"total_count":2,"workflow_runs":[]})
        self.assertEqual(r["classification"],"RUN_PAGE_INCOMPLETE_HOLD")
    def test_duplicate(self):
        run={"head_sha":d.PIN,"path":".github/workflows/"+d.WORKFLOW,"id":10}
        r=d.probe(lambda path:{"total_count":2,"workflow_runs":[run,run]})
        self.assertEqual(r["classification"],"PINNED_RUN_AMBIGUOUS_HOLD")
    def test_transport(self):
        def f(_):raise d.DiagnosticError("API_TRANSPORT_UNAVAILABLE_HOLD")
        self.assertEqual(d.probe(f)["classification"],"API_TRANSPORT_UNAVAILABLE_HOLD")
    def test_expired(self):
        run={"head_sha":d.PIN,"path":".github/workflows/"+d.WORKFLOW,"id":10}
        def api(path):
            if path.startswith("/workflows/"):return {"total_count":1,"workflow_runs":[run]}
            if path=="/runs/10":return {"run_attempt":1,"head_sha":d.PIN}
            if "/jobs?" in path:return {"total_count":1,"jobs":[{"name":d.JOB,"run_id":10,"run_attempt":1,"id":11}]}
            return {"total_count":1,"artifacts":[{"name":d.ARTIFACT,"workflow_run":{"id":10},"expired":True,"id":12}]}
        r=d.probe(api)
        self.assertEqual(r["classification"],"PINNED_ARTIFACT_EXPIRED_HOLD")
        self.assertEqual(r["operational_authority"],"HOLD")
    def test_metadata_not_bytes(self):
        run={"head_sha":d.PIN,"path":".github/workflows/"+d.WORKFLOW,"id":10}
        def api(path):
            if path.startswith("/workflows/"):return {"total_count":1,"workflow_runs":[run]}
            if path=="/runs/10":return {"run_attempt":1,"head_sha":d.PIN}
            if "/jobs?" in path:return {"total_count":1,"jobs":[{"name":d.JOB,"run_id":10,"run_attempt":1,"id":11}]}
            return {"total_count":1,"artifacts":[{"name":d.ARTIFACT,"workflow_run":{"id":10},"expired":False,"id":12}]}
        r=d.probe(api)
        self.assertEqual(r["classification"],"ARCHIVE_METADATA_LOCATED_BYTES_UNVERIFIED_HOLD")
        self.assertFalse(r["independent_custody_verified"])

if __name__=="__main__":unittest.main()
