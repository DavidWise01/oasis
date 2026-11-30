import base64,socket,ssl,unittest,urllib.error
from datetime import datetime,timezone
from acquisition import capture,validate_capture,digest,canonical
BODY=b'{"signed_checkpoint":"synthetic","seq":370}'
NOW=datetime(2026,11,30,13,20,tzinfo=timezone.utc)
class Acquisition370(unittest.TestCase):
 def setUp(self):
  self.plan={'schema':'AETHER-370/acquisition-plan-v1','source_id':'mirror-a',
   'url':'https://example.org/checkpoints/370.json','host':'example.org',
   'expected_body_sha256':digest(BODY),'source_key_sha256':'b'*64,'max_bytes':1024,'timeout_seconds':5}
  self.pin=digest(canonical(self.plan))
 def transport(self,url,limit,timeout):return 200,{'Content-Encoding':'identity'},BODY
 def get(self,transport=None):return capture(self.plan,self.pin,transport or self.transport,lambda:NOW)
 def change(self,key,value):self.plan[key]=value;self.pin=digest(canonical(self.plan))
 def invalid(self,code,transport):
  x=self.get(transport);self.assertEqual(x['error_code'],code)
 def test_valid_hold(self):
  x=self.get();self.assertEqual(x['status'],'PRESENT')
  self.assertEqual(x['content_sha256'],digest(BODY))
  self.assertEqual(x['retrieved_utc_claim'],'2026-11-30T13:20:00Z')
  self.assertFalse(validate_capture(self.plan,self.pin,x)['transport_provenance_authenticated'])
 def test_https_only(self):
  self.change('url','http://example.org/checkpoints/370.json')
  with self.assertRaisesRegex(ValueError,'URL_POLICY'):self.get()
 def test_host_pin(self):
  self.change('url','https://other.example/checkpoints')
  with self.assertRaisesRegex(ValueError,'HOST_MISMATCH'):self.get()
 def test_redirect(self):
  self.invalid('REDIRECT_REJECTED',lambda *_: (_ for _ in ()).throw(ValueError('REDIRECT_REJECTED')))
 def test_body_digest(self):self.invalid('BODY_PIN_MISMATCH',lambda *_:(200,{},b'tampered'))
 def test_overflow(self):self.invalid('BODY_OVERFLOW',lambda *_:(200,{},b'x'*1025))
 def test_gzip(self):self.invalid('ENCODING_REJECTED',lambda *_:(200,{'content-encoding':'gzip'},BODY))
 def test_http(self):self.invalid('HTTP_STATUS',lambda *_:(404,{},BODY))
 def test_timeout(self):
  x=self.get(lambda *_: (_ for _ in ()).throw(socket.timeout('timeout')))
  self.assertEqual(x['status'],'REMOTE_UNAVAILABLE')
 def test_tls(self):self.invalid('TLS_FAILURE',lambda *_: (_ for _ in ()).throw(ssl.SSLError('bad cert')))
 def test_network(self):
  x=self.get(lambda *_: (_ for _ in ()).throw(urllib.error.URLError('offline')))
  self.assertEqual(x['status'],'REMOTE_UNAVAILABLE')
 def test_plan_pin(self):
  with self.assertRaisesRegex(ValueError,'PLAN_PIN_CHANGED'):capture(self.plan,'f'*64,self.transport)
 def test_credentials(self):
  self.change('url','https://user:pass@example.org/checkpoints')
  with self.assertRaisesRegex(ValueError,'URL_POLICY'):self.get()
 def test_port(self):
  self.change('url','https://example.org:8443/checkpoints')
  with self.assertRaisesRegex(ValueError,'URL_POLICY'):self.get()
 def test_fragment(self):
  self.change('url','https://example.org/checkpoints#secret')
  with self.assertRaisesRegex(ValueError,'URL_POLICY'):self.get()
 def test_boolean_bound(self):
  self.change('max_bytes',True)
  with self.assertRaisesRegex(ValueError,'BYTE_BOUND'):self.get()
 def test_modified_capture(self):
  x=self.get();x['body_b64']=base64.b64encode(b'wrong').decode()
  with self.assertRaisesRegex(ValueError,'CAPTURE_HASH_MISMATCH'):validate_capture(self.plan,self.pin,x)
 def test_mutated_hold(self):
  x=self.get();x['physical_act_allowed']=True
  with self.assertRaisesRegex(ValueError,'HOLD_CHANGED'):validate_capture(self.plan,self.pin,x)
 def test_invalid_failure_payload(self):
  x=self.get(lambda *_: (_ for _ in ()).throw(socket.timeout()))
  x['body_b64']='YWJj'
  with self.assertRaisesRegex(ValueError,'FAILURE_SCHEMA'):validate_capture(self.plan,self.pin,x)
 def test_valid_failure_receipt(self):
  x=self.get(lambda *_: (_ for _ in ()).throw(socket.timeout()))
  self.assertEqual(validate_capture(self.plan,self.pin,x)['capture_status'],'REMOTE_UNAVAILABLE')
 def test_full_repin_counterexample(self):
  self.change('expected_body_sha256',digest(b'forged'))
  x=self.get(lambda *_:(200,{},b'forged'))
  self.assertEqual(x['status'],'PRESENT');self.assertFalse(x['independent_custody_verified'])
 def test_empty_body(self):
  self.change('expected_body_sha256',digest(b''))
  self.assertEqual(self.get(lambda *_:(200,{},b''))['status'],'PRESENT')
 def test_injected_transport_not_tls(self):
  self.assertEqual(self.get()['transport_tls_policy'],'INJECTED_TRANSPORT')
if __name__=='__main__':unittest.main()
