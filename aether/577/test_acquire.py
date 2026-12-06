#!/usr/bin/env python3
"""AETHER-577 deterministic adversarial tests, without fabricating network custody."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).with_name("acquire.py")
spec = importlib.util.spec_from_file_location("aether577", MODULE)
acq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acq)

DOCUMENT = json.dumps({
    "schema": "AETHER-571/observed-github-artifact-readback-v1",
    "operational_authority": "HOLD",
    "independently_authenticated_custody": False,
}).encode()
COMMIT = "b8e2640cf9f73566a8ca4fdeffbee4f24c3276da"
URL = ("https://raw.githubusercontent.com/DavidWise01/oasis/"
       + COMMIT + "/aether/571/observed-hosted-artifact-readback.json")


class FakeResponse:
    def __init__(self, body=DOCUMENT, url=URL, status=200, headers=None):
        self.body = body
        self.url = url
        self.status = status
        self.headers = headers or {}
        self.pos = 0
    def geturl(self):
        return self.url
    def getcode(self):
        return self.status
    def read(self, n):
        out = self.body[self.pos:self.pos + n]
        self.pos += len(out)
        return out
    def __enter__(self):
        return self
    def __exit__(self, *_):
        return False


class FakeOpener:
    def __init__(self, response):
        self.response = response
    def open(self, request, timeout):
        return self.response


class Readback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "evidence.json"
        self.pin = hashlib.sha256(DOCUMENT).hexdigest()
    def check(self, *, url=URL, pin=None, response=None):
        return acq.acquire(url, self.pin if pin is None else pin, self.out,
                           opener=FakeOpener(response or FakeResponse()))
    def refuse(self, reason, **kwargs):
        report = self.check(**kwargs)
        self.assertFalse(report["documentary_consistent"])
        self.assertIn(reason, report["reasons"])
        self.assertEqual(report["operational_authority"], "HOLD")
        self.assertFalse(self.out.exists())
    def test_pinned_exact_document_is_documentary_only(self):
        r = self.check()
        self.assertTrue(r["documentary_consistent"], r["reasons"])
        self.assertEqual(self.out.read_bytes(), DOCUMENT)
        self.assertTrue(r["authenticated_https_readback"])
        self.assertFalse(r["independently_authenticated_custody"])
        self.assertFalse(r["physical_act_allowed"])
    def test_changed_bytes(self):
        self.refuse("READBACK_DIGEST_MISMATCH", response=FakeResponse(body=DOCUMENT+b"x"))
    def test_different_commit(self):
        self.refuse("SOURCE_PATH_OR_COMMIT_NOT_PINNED", url=URL.replace(COMMIT, "main"))
    def test_http_downgrade(self):
        self.refuse("SOURCE_URL_NOT_PINNED_HTTPS", url=URL.replace("https:", "http:"))
    def test_redirect(self):
        self.refuse("SOURCE_REDIRECT_OR_URL_MISMATCH",
                    response=FakeResponse(url="https://example.com/elsewhere"))
    def test_non_200(self):
        self.refuse("HTTP_STATUS_NOT_200", response=FakeResponse(status=204))
    def test_content_encoding(self):
        self.refuse("CONTENT_ENCODING_UNEXPECTED",
                    response=FakeResponse(headers={"Content-Encoding": "gzip"}))
    def test_declared_oversized(self):
        self.refuse("CONTENT_LENGTH_INVALID",
                    response=FakeResponse(headers={"Content-Length": str(acq.MAX_BYTES+1)}))
    def test_actual_oversized(self):
        self.refuse("READBACK_SIZE_LIMIT",
                    response=FakeResponse(body=DOCUMENT+b"x"*(acq.MAX_BYTES+1)))
    def test_invalid_digest_format(self):
        self.refuse("EXPECTED_SHA256_NOT_PINNED", pin="A"*64)
    def test_untrusted_host(self):
        self.refuse("SOURCE_URL_NOT_PINNED_HTTPS",
                    url=URL.replace("raw.githubusercontent.com", "evil.example"))
    def test_invalid_json_matching_hash(self):
        raw=b"{"
        self.refuse("HTTPS_ACQUISITION_OR_STORAGE_FAILED",
                    pin=hashlib.sha256(raw).hexdigest(),
                    response=FakeResponse(body=raw))
    def test_schema_changed_with_matching_hash(self):
        raw=DOCUMENT.replace(b"AETHER-571/",b"CHANGED-571/")
        self.refuse("READBACK_DOCUMENT_SCHEMA_MISMATCH",
                    pin=hashlib.sha256(raw).hexdigest(),
                    response=FakeResponse(body=raw))
    def test_authority_escalation_refused(self):
        raw=DOCUMENT.replace(b'"HOLD"',b'"ACT"')
        self.refuse("READBACK_DOCUMENT_AUTHORITY_MISMATCH",
                    pin=hashlib.sha256(raw).hexdigest(),
                    response=FakeResponse(body=raw))
    def test_user_info_host_injection(self):
        self.refuse("SOURCE_URL_NOT_PINNED_HTTPS",
                    url=URL.replace("raw.githubusercontent.com", "evil@raw.githubusercontent.com"))
    def test_no_query_tracking(self):
        self.refuse("SOURCE_URL_NOT_PINNED_HTTPS",url=URL+"?ref=main")


if __name__ == "__main__":
    unittest.main()
