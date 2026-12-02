import io
import unittest
import urllib.request
from unittest.mock import patch
import reacquire as r

class FakeResponse:
    def __init__(self,body):self.body=io.BytesIO(body)
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,n):return self.body.read(n)

class Test451(unittest.TestCase):
    def test_strip_authorization(self):
        h=r.CredentialStrippingRedirect()
        req=urllib.request.Request('https://api.github.com/example',headers={'Authorization':'Bearer SECRET','X-Test':'x'})
        target=h.redirect_request(req,None,302,'Found',{},'https://storage.example.org/artifact.zip')
        self.assertIsNone(target.get_header('Authorization'))
        self.assertIsNone(target.get_header('Proxy-Authorization'))
        self.assertEqual(target.get_header('X-test'),'x')
    def test_reject_http_redirect(self):
        h=r.CredentialStrippingRedirect()
        req=urllib.request.Request('https://api.github.com/example',headers={'Authorization':'Bearer SECRET'})
        with self.assertRaises(ValueError):
            h.redirect_request(req,None,302,'Found',{},'http://storage.example.org/file')
    def test_safe_fetch_credential_scope(self):
        seen=[]
        class Opener:
            def open(self,req,timeout):
                seen.append(req)
                return FakeResponse(b'hello')
        with patch.dict('os.environ',{'GITHUB_TOKEN':'SECRET'}):
            self.assertEqual(r.safe_fetch('/runs/123',opener=Opener()),b'hello')
        self.assertIn('Bearer SECRET',seen[0].get_header('Authorization'))
        self.assertTrue(seen[0].full_url.startswith(r.old.API))
    def test_reject_invalid_api_paths(self):
        with self.assertRaises(ValueError):r.safe_fetch('https://evil.test/')
    def test_response_capacity(self):
        class Opener:
            def open(self,req,timeout):return FakeResponse(b'12345')
        with self.assertRaises(ValueError):r.safe_fetch('/runs/123',cap=4,opener=Opener())
    def test_frozen_authority(self):
        self.assertEqual(r.q.HOLD['operational_authority'],'HOLD')
        self.assertFalse(r.q.HOLD['independent_custody_verified'])

if __name__=='__main__':unittest.main()
