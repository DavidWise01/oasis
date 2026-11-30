import base64,socket,unittest
from datetime import datetime,timezone
from retrieval import canonical,digest,capture,reconcile,assess
BODY=b'AETHER-379 public archive fixture\x00\xff'
NOW=datetime(2026,11,30,17,0,tzinfo=timezone.utc)
class Retrieval379(unittest.TestCase):
 def setUp(self):
  self.plan={'schema':'AETHER-379/retrieval-v1','source_id':'archive-a','url':'https://archive.example.org/public/receipt','body_sha256':digest(BODY),'anchor_sha256':'a'*64,'max_bytes':1024,'timeout_seconds':5}
  self.pin=digest(canonical(self.plan))
  self.anchor={'schema':'AETHER-379/anchor-claim-v1','anchor_sha256':'a'*64,'issuer_claim':'external-claimed'}
 def fetched(self,fetcher=None):
  return capture(self.plan,self.pin,fetcher if fetcher is not None else lambda *_:(200,{},BODY),lambda:NOW)
 def check(self,record=None):return reconcile(self.plan,self.pin,record if record is not None else self.fetched(),self.anchor)
 def changed(self,k,v):self.plan[k]=v;self.pin=digest(canonical(self.plan))
 def test_valid_mock_hold(self):
  x=self.check();self.assertEqual(x['classification'],'EXACT_CAPTURE_MATCH_HOLD');self.assertFalse(x['independent_custody_verified'])
 def test_default_network_opt_out(self):
  c=capture(self.plan,self.pin);self.assertEqual(c['error'],'NOT_ATTEMPTED')
  self.assertEqual(self.check(c)['classification'],'CAPTURE_UNAVAILABLE_HOLD')
 def test_bad_scheme(self):
  self.changed('url','http://archive.example.org/public/receipt')
  with self.assertRaisesRegex(ValueError,'HTTPS_TARGET_POLICY'):self.fetched()
 def test_redirect_rejected(self):
  c=self.fetched(lambda *_:(_ for _ in ()).throw(ValueError('REDIRECT_REJECTED')))
  self.assertEqual(c['status'],'INVALID')
 def test_credentials_denied(self):
  self.changed('url','https://user:pass@archive.example.org/public/receipt')
  with self.assertRaisesRegex(ValueError,'HTTPS_TARGET_POLICY'):self.fetched()
 def test_local_target_denied(self):
  self.changed('url','https://metadata.internal/public/receipt')
  with self.assertRaisesRegex(ValueError,'LOCAL_HOST_REJECTED'):self.fetched()
 def test_ip_target_denied(self):
  self.changed('url','https://127.0.0.1/public/receipt')
  with self.assertRaisesRegex(ValueError,'IP_LITERAL_REJECTED|HOST_POLICY'):self.fetched()
 def test_port_denied(self):
  self.changed('url','https://archive.example.org:8000/public/receipt')
  with self.assertRaisesRegex(ValueError,'HTTPS_TARGET_POLICY'):self.fetched()
 def test_changed_body(self):
  self.assertEqual(self.fetched(lambda *_:(200,{},b'altered'))['status'],'INVALID')
 def test_oversized_body(self):
  self.assertEqual(self.fetched(lambda *_:(200,{},b'a'*1025))['status'],'INVALID')
 def test_encoded_body(self):
  self.assertEqual(self.fetched(lambda *_:(200,{'Content-Encoding':'gzip'},BODY))['status'],'INVALID')
 def test_server_error(self):
  self.assertEqual(self.fetched(lambda *_:(500,{},BODY))['status'],'INVALID')
 def test_timeout(self):
  c=self.fetched(lambda *_:(_ for _ in ()).throw(socket.timeout()))
  self.assertEqual(c['status'],'REMOTE_UNAVAILABLE')
 def test_invalid_plan_pin(self):
  with self.assertRaisesRegex(ValueError,'PLAN_PIN_CHANGED'):capture(self.plan,'f'*64)
 def test_wrong_anchor(self):
  self.anchor['anchor_sha256']='b'*64
  with self.assertRaisesRegex(ValueError,'ANCHOR_CLAIM_MISMATCH'):self.check()
 def test_capture_bytes_tampered(self):
  c=self.fetched();c['body_b64']=base64.b64encode(b'wrong').decode()
  with self.assertRaisesRegex(ValueError,'CAPTURE_HASH_MISMATCH'):self.check(c)
 def test_capture_hash_tampered(self):
  c=self.fetched();c['body_sha256']='f'*64
  with self.assertRaisesRegex(ValueError,'CAPTURE_HASH_MISMATCH'):self.check(c)
 def test_hold_mutation_rejected(self):
  c=self.fetched();c['physical_act_allowed']=True
  with self.assertRaisesRegex(ValueError,'HOLD_CHANGED'):self.check(c)
 def test_boolean_byte_limit(self):
  self.changed('max_bytes',True)
  with self.assertRaisesRegex(ValueError,'BYTE_LIMIT'):self.fetched()
 def test_capture_unknown_field(self):
  c=self.fetched();c['new']='injected'
  with self.assertRaisesRegex(ValueError,'RECORD_SCHEMA'):self.check(c)
 def test_claimed_https_is_not_attestation(self):
  c=self.fetched();c['transport']='SYSTEM_CA_HTTPS'
  self.assertFalse(self.check(c)['provider_control_verified'])
 def test_full_repin_with_caller_anchor(self):
  new=b'alternate controlled evidence'
  self.changed('body_sha256',digest(new));self.changed('anchor_sha256','c'*64)
  self.anchor['anchor_sha256']='c'*64
  c=self.fetched(lambda *_:(200,{},new))
  self.assertEqual(self.check(c)['classification'],'EXACT_CAPTURE_MATCH_HOLD')
  self.assertFalse(self.check(c)['historical_finality_verified'])
 def test_quarantine(self):
  x=assess(self.plan,self.pin,{},self.anchor)
  self.assertEqual(x['classification'],'QUARANTINE_HOLD');self.assertFalse(x['physical_act_allowed'])
if __name__=='__main__':unittest.main()
