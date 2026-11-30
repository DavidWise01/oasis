import base64,unittest
from external_evidence import assess,sha,sha_bytes,verify
BYTES=b'AETHER-376 binary archive snapshot\x00\xff'
class ArchiveEvidence376(unittest.TestCase):
 def setUp(self):
  self.anchor={'schema':'AETHER-376/external-anchor-v1','checkpoint_sha256':sha_bytes(BYTES),
   'log_key_sha256':'b'*64,'challenge_sha256':'',
   'archive_sources':['archive-a','archive-b','archive-c'],'max_bytes':4096}
  self.challenge={'schema':'AETHER-376/challenge-v1',
   'event_utc_claim':'2026-11-20T10:00:00Z','checkpoint_sha256':sha_bytes(BYTES)}
  self.anchor['challenge_sha256']=sha(self.challenge);self.pin=sha(self.anchor)
  self.captures=[{'schema':'AETHER-376/archive-capture-v1','source_id':name,
   'url':'https://archive.example.org/snapshot','body_b64':base64.b64encode(BYTES).decode(),
   'body_sha256':sha_bytes(BYTES),'log_key_sha256':'b'*64,
   'archived_utc_claim':'2026-11-10T10:00:00Z',
   'retrieved_utc_claim':'2026-11-30T10:00:00Z',
   'receipt_sha256':f'{i+1:064x}','transport_claim':'OFFLINE_EXPORTED'}
   for i,name in enumerate(self.anchor['archive_sources'])]
 def run_it(self):return verify(self.anchor,self.pin,self.challenge,self.captures)
 def reject(self,code):
  with self.assertRaisesRegex(ValueError,code):self.run_it()
 def repin(self):self.pin=sha(self.anchor)
 def test_valid_hold(self):
  result=self.run_it();self.assertTrue(result['synthetic_body_agreement'])
  self.assertFalse(result['independent_custody_verified'])
 def test_changed_anchor_pin(self):self.pin='f'*64;self.reject('ANCHOR_REPLACED')
 def test_changed_anchor_body(self):self.anchor['checkpoint_sha256']='f'*64;self.reject('ANCHOR_REPLACED')
 def test_modified_capture_body(self):
  self.captures[0]['body_b64']=base64.b64encode(b'wrong').decode();self.reject('CHECKPOINT_BODY_MISMATCH')
 def test_modified_capture_digest(self):
  self.captures[0]['body_sha256']='f'*64;self.reject('CHECKPOINT_BODY_MISMATCH')
 def test_changed_log_key(self):self.captures[1]['log_key_sha256']='f'*64;self.reject('LOG_KEY_FORK')
 def test_duplicate_source(self):self.captures[1]['source_id']='archive-a';self.reject('SOURCE_REUSED_OR_UNKNOWN')
 def test_unknown_source(self):self.captures[1]['source_id']='outsider';self.reject('SOURCE_REUSED_OR_UNKNOWN')
 def test_missing_capture(self):self.captures.pop();self.reject('CAPTURE_COUNT')
 def test_changed_challenge(self):
  self.challenge['event_utc_claim']='2026-11-19T10:00:00Z';self.reject('CHALLENGE_BINDING')
 def test_archive_after_event(self):
  self.captures[0]['archived_utc_claim']='2026-11-21T00:00:00Z';self.reject('CLAIMED_TIME_ORDER')
 def test_archive_after_retrieval(self):
  self.captures[0]['retrieved_utc_claim']='2026-11-01T00:00:00Z';self.reject('CLAIMED_TIME_ORDER')
 def test_impossible_calendar(self):
  self.captures[0]['archived_utc_claim']='2026-02-30T01:00:00Z';self.reject('INVALID_CALENDAR_TIME')
 def test_invalid_url(self):
  self.captures[0]['url']='http://archive.example.org/snapshot';self.reject('URL_POLICY')
 def test_url_credentials(self):
  self.captures[0]['url']='https://user:pass@archive.example.org/snapshot';self.reject('URL_POLICY')
 def test_bad_receipt_digest(self):self.captures[0]['receipt_sha256']='bad';self.reject('RECEIPT_DIGEST_FORMAT')
 def test_bad_base64(self):self.captures[0]['body_b64']='!!!!';self.reject('INVALID_BASE64')
 def test_oversize(self):
  self.anchor['max_bytes']=4;self.repin();self.reject('BODY_SIZE_BOUND')
 def test_boolean_bound(self):
  self.anchor['max_bytes']=True;self.repin();self.reject('CAPTURE_BOUND')
 def test_duplicate_roster(self):
  self.anchor['archive_sources'][1]='archive-a';self.repin();self.reject('SOURCE_ROSTER')
 def test_coordinated_repin_fixed_pin(self):
  self.anchor['checkpoint_sha256']='f'*64;self.reject('ANCHOR_REPLACED')
 def test_coordinated_repin_mutable_pin(self):
  altered=b'controlled replacement'
  self.anchor['checkpoint_sha256']=sha_bytes(altered)
  self.challenge['checkpoint_sha256']=sha_bytes(altered)
  self.anchor['challenge_sha256']=sha(self.challenge)
  for record in self.captures:
   record['body_b64']=base64.b64encode(altered).decode()
   record['body_sha256']=sha_bytes(altered)
  self.repin()
  self.assertTrue(self.run_it()['synthetic_body_agreement'])
  self.assertFalse(self.run_it()['historical_finality_verified'])
 def test_quarantine(self):
  status=assess({},self.pin,self.challenge,self.captures)
  self.assertEqual(status['classification'],'QUARANTINE_HOLD')
  self.assertFalse(status['physical_act_allowed'])
if __name__=='__main__':unittest.main()
