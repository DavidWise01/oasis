import base64, unittest
from archived_evidence import verify, assess, sha, digest

B = b'AETHER-375 canonical synthetic checkpoint\x00\x01'
def b64(data): return base64.b64encode(data).decode()

class Archive375(unittest.TestCase):
    def setUp(self):
        self.plan = {'schema': 'AETHER-375/archive-v1', 'checkpoint_body_sha256': digest(B),
            'challenge_sha256': '0'*64, 'archives': ['archive-a','archive-b','archive-c'],
            'max_body_bytes': 4096}
        self.challenge = {'schema': 'AETHER-375/challenge-v1', 'event_id':'synthetic-event',
            'event_utc_claim':'2026-11-20T10:00:00Z', 'checkpoint_body_sha256': digest(B)}
        self.plan['challenge_sha256'] = sha(self.challenge)
        self.pin = sha(self.plan)
        self.ck = {'schema':'AETHER-375/checkpoint-v1','body_b64':b64(B),
                   'body_sha256':digest(B),'published_utc_claim':'2026-11-10T10:00:00Z'}
        self.records = [{'schema':'AETHER-375/archive-capture-v1','archive_id':name,
            'body_b64':b64(B),'body_sha256':digest(B),'retrieved_utc_claim':'2026-11-15T10:00:00Z',
            'receipt_sha256':'%064x'%(i+1),'operator_claim':'synthetic-'+name}
            for i,name in enumerate(self.plan['archives'])]
    def check(self): return verify(self.plan,self.pin,self.ck,self.records,self.challenge)
    def reject(self,why):
        with self.assertRaisesRegex(ValueError,why): self.check()
    def repin(self): self.pin=sha(self.plan)
    def test_valid_hold(self):
        x=self.check();self.assertEqual(x['matching_archives'],3)
        self.assertFalse(x['independent_custody_verified'])
    def test_changed_frozen_pin(self): self.pin='f'*64;self.reject('FROZEN_PLAN_CHANGED')
    def test_checkpoint_tamper(self): self.ck['body_b64']=b64(b'wrong');self.reject('CHECKPOINT_BYTES_CHANGED')
    def test_archive_tamper(self): self.records[0]['body_b64']=b64(b'wrong');self.reject('ARCHIVE_BYTES_FORK')
    def test_archive_hash_fork(self): self.records[1]['body_sha256']='f'*64;self.reject('ARCHIVE_BYTES_FORK')
    def test_receipt_hash(self): self.records[1]['receipt_sha256']='broken';self.reject('RECEIPT_HASH_FORMAT')
    def test_missing_archive(self): self.records.pop();self.reject('ARCHIVE_COUNT')
    def test_duplicate_archive(self): self.records[1]['archive_id']='archive-a';self.reject('ARCHIVE_ID_REUSED_OR_UNKNOWN')
    def test_unknown_archive(self): self.records[1]['archive_id']='surprise';self.reject('ARCHIVE_ID_REUSED_OR_UNKNOWN')
    def test_invalid_calendar(self): self.ck['published_utc_claim']='2026-02-30T10:00:00Z';self.reject('TIME_INVALID')
    def test_publication_after_event(self): self.ck['published_utc_claim']='2026-11-21T10:00:00Z';self.reject('PUBLICATION_NOT_PRE_EVENT')
    def test_publication_at_event(self): self.ck['published_utc_claim']=self.challenge['event_utc_claim'];self.reject('PUBLICATION_NOT_PRE_EVENT')
    def test_archive_before_publication(self): self.records[0]['retrieved_utc_claim']='2026-11-09T00:00:00Z';self.reject('ARCHIVE_NOT_PRE_EVENT')
    def test_archive_after_event(self): self.records[0]['retrieved_utc_claim']='2026-11-21T00:00:00Z';self.reject('ARCHIVE_NOT_PRE_EVENT')
    def test_challenge_pin(self): self.challenge['event_utc_claim']='2026-11-19T10:00:00Z';self.reject('CHALLENGE_PIN_CHANGED')
    def test_challenge_binding(self):
        self.challenge['checkpoint_body_sha256']='f'*64
        self.plan['challenge_sha256']=sha(self.challenge);self.repin()
        self.reject('CHALLENGE_BINDING')
    def test_boolean_byte_ceiling(self): self.plan['max_body_bytes']=True;self.repin();self.reject('BYTE_LIMIT')
    def test_oversize(self): self.plan['max_body_bytes']=3;self.repin();self.reject('BASE64_BOUND')
    def test_malformed_base64(self): self.records[0]['body_b64']='!!!!';self.reject('BASE64_INVALID')
    def test_duplicate_roster(self):
        self.plan['archives'][1]='archive-a';self.repin();self.reject('ARCHIVE_ROSTER')
    def test_all_input_repin_counterexample(self):
        altered=b'controller replacement'
        self.plan['checkpoint_body_sha256']=digest(altered)
        self.ck['body_b64']=b64(altered);self.ck['body_sha256']=digest(altered)
        self.challenge['checkpoint_body_sha256']=digest(altered)
        self.plan['challenge_sha256']=sha(self.challenge)
        for rec in self.records:
            rec['body_b64']=b64(altered);rec['body_sha256']=digest(altered)
        self.repin()
        self.assertTrue(self.check()['synthetic_byte_agreement'])
        self.assertFalse(self.check()['historical_finality_verified'])
    def test_fixed_pin_blocks_repin(self):
        self.plan['checkpoint_body_sha256']='f'*64;self.reject('FROZEN_PLAN_CHANGED')
    def test_quarantine(self):
        result=assess({},self.pin,self.ck,self.records,self.challenge)
        self.assertEqual(result['classification'],'QUARANTINE_HOLD')
        self.assertFalse(result['physical_act_allowed'])

if __name__=='__main__': unittest.main()
