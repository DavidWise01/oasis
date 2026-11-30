import tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
import live_chain as flow
ROOT=b'{"signed":{"_type":"root"},"signatures":[]}'
TARGET=b'{"tlogs":[]}'
REKOR=b'{"signedTreeHead":"fixture"}'
NOW=datetime(2026,11,30,22,0,tzinfo=timezone.utc)
class LiveChain392(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.work=Path(temp.name);self.mode='INJECTED_TUF_CLIENT_HOLD'
  self.target=TARGET;self.response=REKOR
  self.receipt_target_sha=flow.sha(TARGET);self.receipt_target_size=len(TARGET)
  self.auth_success=True
 def mock_acquire(self,root,pin,work,updater_factory=None):
  directory=Path(work)/'targets';directory.mkdir(parents=True,exist_ok=True)
  (directory/'trusted_root.json').write_bytes(self.target)
  return {'classification':self.mode,'target_sha256':self.receipt_target_sha,
          'target_bytes':self.receipt_target_size,'bootstrap_root_sha256':flow.sha(root),
          'tuf_client_executed':self.mode=='TUF_CLIENT_VERIFIED_HOLD'}
 def mock_verify(self,target,receipt,response,date):
  self.assertEqual(target,self.target);self.assertEqual(response,self.response)
  self.assertEqual(date,'2026-11-30T22:00:00Z')
  return {'signature_valid_against_target_key':self.auth_success,'checkpoint_tree_size':77}
 def execute(self,**overrides):
  options={'online':True,'_testing_updater_factory':lambda **kw:object(),
           '_testing_rekor_fetch':lambda:self.response,'_testing_clock':lambda:NOW}
  options.update(overrides)
  with patch.object(flow.tuf_acquisition,'acquire',self.mock_acquire),patch.object(flow.trusted_rekor,'verify',self.mock_verify):
   return flow.run(ROOT,flow.sha(ROOT),self.work,**options)
 def test_no_network_default(self):
  self.assertEqual(flow.run(ROOT,flow.sha(ROOT),self.work)['classification'],'NOT_ATTEMPTED_HOLD')
  self.assertFalse((self.work/'targets').exists())
 def test_injected_flow_never_claims_live(self):
  out=self.execute()
  self.assertEqual(out['classification'],'SIMULATED_SAME_PROCESS_CHAIN_HOLD')
  self.assertFalse(out['live_client_executed']);self.assertFalse(out['independent_custody_verified'])
 def test_partial_hook_rejected(self):
  with self.assertRaisesRegex(ValueError,'INCOMPLETE_TEST_INJECTION'):self.execute(_testing_rekor_fetch=None)
 def test_target_digest_fork(self):
  self.receipt_target_sha='f'*64
  with self.assertRaisesRegex(ValueError,'TARGET_POST_ACQUISITION_FORK'):self.execute()
 def test_target_length_fork(self):
  self.receipt_target_size+=1
  with self.assertRaisesRegex(ValueError,'TARGET_POST_ACQUISITION_FORK'):self.execute()
 def test_signature_failure(self):
  self.auth_success=False
  with self.assertRaisesRegex(ValueError,'SIGNED_CHECKPOINT_REQUIRED'):self.execute()
 def test_false_success_classification(self):
  self.mode='QUARANTINE_HOLD'
  with self.assertRaisesRegex(ValueError,'TUF_ACQUISITION_NOT_VERIFIED'):self.execute()
 def test_boolean_clock_rejected(self):
  with self.assertRaisesRegex(ValueError,'CLOCK_INVALID'):self.execute(_testing_clock=lambda:True)
 def test_unaware_clock_rejected(self):
  with self.assertRaisesRegex(ValueError,'CLOCK_INVALID'):self.execute(_testing_clock=lambda:datetime(2026,11,30))
 def test_mock_receipt_not_promoted(self):
  self.mode='TUF_CLIENT_VERIFIED_HOLD';out=self.execute()
  self.assertEqual(out['classification'],'SIMULATED_SAME_PROCESS_CHAIN_HOLD')
  self.assertFalse(out['live_client_executed'])
 def test_assess_quarantines_bad_hooks(self):
  out=flow.assess(ROOT,flow.sha(ROOT),self.work,online=True,_testing_rekor_fetch=lambda:REKOR)
  self.assertEqual(out['classification'],'QUARANTINE_HOLD')
  self.assertFalse(out['physical_act_allowed'])
 def test_observed_claim_not_historical_time(self):
  out=self.execute();self.assertEqual(out['claimed_observation_utc'],'2026-11-30T22:00:00Z')
  self.assertFalse(out['trusted_timestamp_verified'])
  self.assertFalse(out['historical_finality_verified'])
if __name__=='__main__':unittest.main()
