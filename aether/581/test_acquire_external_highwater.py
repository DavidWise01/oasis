"""Synthetic transport tests. Never interpret mock responses as external custody."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "aether581", Path(__file__).with_name("acquire_external_highwater.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

HOST = "custody.example.org"
URL = "https://" + HOST + "/history/frozen-580.json"
DOCUMENT = json.dumps({
    "record": {"schema": "AETHER-580/signed-consumption-highwater-v1",
               "ledger_id": "synthetic", "sequence": 1,
               "head_sha256": "a" * 64},
    "signature_hex": "ab" * 64,
}, sort_keys=True).encode()


class Response:
    def __init__(self, raw=DOCUMENT, url=URL, status=200, headers=None):
        self.raw, self.url, self.status = raw, url, status
        self.headers = headers or {}
        self.offset = 0
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def geturl(self): return self.url
    def getcode(self): return self.status
    def read(self, n):
        chunk = self.raw[self.offset:self.offset + n]
        self.offset += len(chunk)
        return chunk


class Opener:
    def __init__(self, response): self.response = response
    def open(self, request, timeout): return self.response


class ExternalHighwaterReadback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.target = Path(self.tmp.name) / "readback.json"
        self.pin = hashlib.sha256(DOCUMENT).hexdigest()
    def check(self, *, url=URL, host=HOST, pin=None, response=None):
        return module.acquire(url, host, self.pin if pin is None else pin,
                              self.target, opener=Opener(response or Response()))
    def rejected(self, reason, **kw):
        verdict = self.check(**kw)
        self.assertFalse(verdict["documentary_consistent"])
        self.assertIn(reason, verdict["reasons"])
        self.assertFalse(verdict["independently_authenticated_custody"])
        self.assertEqual(verdict["operational_authority"], "HOLD")
        self.assertFalse(self.target.exists())
    def test_synthetic_readback_is_documentary_only(self):
        report = self.check()
        self.assertTrue(report["documentary_consistent"], report["reasons"])
        self.assertTrue(report["externally_acquired_bytes"])
        self.assertFalse(report["historical_signature_verified"])
        self.assertFalse(report["independent_administration_verified"])
        self.assertFalse(report["independently_authenticated_custody"])
        self.assertEqual(self.target.read_bytes(), DOCUMENT)
    def test_same_github_origin_forbidden(self):
        self.rejected("SAME_ORIGIN_HOST_FORBIDDEN",
                      url="https://raw.githubusercontent.com/history/witness.json",
                      host="raw.githubusercontent.com")
    def test_github_pages_forbidden(self):
        self.rejected("SAME_ORIGIN_HOST_FORBIDDEN",
                      url="https://owner.github.io/history/witness.json",
                      host="owner.github.io")
    def test_http_downgrade(self):
        self.rejected("EXTERNAL_HTTPS_SOURCE_NOT_PINNED", url=URL.replace("https:", "http:"))
    def test_url_host_substitution(self):
        self.rejected("EXTERNAL_HTTPS_SOURCE_NOT_PINNED",
                      url=URL.replace(HOST, "other.example.org"))
    def test_response_redirect(self):
        self.rejected("EXTERNAL_TRANSPORT_STATUS_OR_REDIRECT",
                      response=Response(url="https://other.example.org/file.json"))
    def test_missing_response(self):
        self.rejected("EXTERNAL_TRANSPORT_STATUS_OR_REDIRECT", response=Response(status=404))
    def test_substituted_content(self):
        self.rejected("EXTERNAL_READBACK_DIGEST_MISMATCH",
                      response=Response(raw=DOCUMENT + b"!"))
    def test_wrong_digest_pin(self):
        self.rejected("EXTERNAL_SHA256_PIN_INVALID", pin="A" * 64)
    def test_gzip_response_not_accepted(self):
        self.rejected("EXTERNAL_CONTENT_ENCODING_INVALID",
                      response=Response(headers={"Content-Encoding": "gzip"}))
    def test_declared_oversize(self):
        self.rejected("EXTERNAL_CONTENT_LENGTH_INVALID",
                      response=Response(headers={"Content-Length": str(module.MAX_BYTES + 1)}))
    def test_actual_oversize(self):
        self.rejected("EXTERNAL_READBACK_SIZE_LIMIT",
                      response=Response(raw=DOCUMENT + b"0" * (module.MAX_BYTES + 1)))
    def test_invalid_json(self):
        raw = b"{"
        self.rejected("EXTERNAL_READBACK_INVALID_JSON",
                      pin=hashlib.sha256(raw).hexdigest(), response=Response(raw=raw))
    def test_false_schema(self):
        raw = DOCUMENT.replace(b"AETHER-580/", b"AETHER-999/")
        self.rejected("HIGHWATER_SCHEMA_MISMATCH",
                      pin=hashlib.sha256(raw).hexdigest(), response=Response(raw=raw))
    def test_bad_signature_structure(self):
        raw = DOCUMENT.replace(b"ab" * 64, b"00")
        self.rejected("HIGHWATER_SIGNATURE_FORMAT_INVALID",
                      pin=hashlib.sha256(raw).hexdigest(), response=Response(raw=raw))
    def test_unexpected_query(self):
        self.rejected("EXTERNAL_HTTPS_SOURCE_NOT_PINNED", url=URL + "?branch=main")
    def test_private_host_forbidden(self):
        self.rejected("LOCAL_HOST_FORBIDDEN",
                      url="https://custody.internal/history/frozen.json",
                      host="custody.internal")


if __name__ == "__main__":
    unittest.main()
