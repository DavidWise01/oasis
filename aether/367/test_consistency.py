import unittest
from consistency import root,sha,consistency_proof,verify_consistency,verify_bound,assess
class Consistency367(unittest.TestCase):
 def setUp(self):
  self.leaves=['%064x'%i for i in range(1,8)]
  self.old={'size':3,'root':root(self.leaves[:3]).hex(),'log_id':'synthetic-log'}
  self.new={'size':7,'root':root(self.leaves).hex(),'log_id':'synthetic-log'}
  self.ext=sha(self.old)
  self.plan={'schema':'AETHER-367/consistency-v1','old_checkpoint_sha256':self.ext,
             'new_checkpoint_sha256':sha(self.new),'observer_ids':['witness-a','witness-b','witness-c']}
  self.pin=sha(self.plan);self.proof=consistency_proof(self.leaves,3)
  self.obs=[{'observer_id':i,'old_checkpoint_sha256':self.ext,
             'new_checkpoint_sha256':sha(self.new)} for i in self.plan['observer_ids']]
 def check(self):return verify_bound(self.plan,self.pin,self.old,self.new,self.ext,self.proof,self.obs)
 def reject(self,code):
  with self.assertRaisesRegex(ValueError,code):self.check()
 def test_valid_still_hold(self):
  a=self.check();self.assertTrue(a['compact_consistency_valid'])
  self.assertFalse(a['independent_custody_verified']);self.assertEqual(a['operational_authority'],'HOLD')
 def test_all_2080_size_pairs(self):
  for n in range(1,65):
   leaves=['%064x'%i for i in range(n)]
   for m in range(1,n+1):
    self.assertTrue(verify_consistency(m,n,root(leaves[:m]).hex(),root(leaves).hex(),consistency_proof(leaves,m)))
 def test_old_root_tampering(self):
  self.old['root']='f'*64;self.reject('EXTERNAL_PIN_CHANGED')
 def test_new_root_tampering(self):
  self.new['root']='f'*64;self.reject('NEW_CHECKPOINT_CHANGED')
 def test_corrupted_proof(self):
  self.proof[0]='f'*64;self.reject('CONSISTENCY_MISMATCH')
 def test_missing_proof_node(self):
  self.proof.pop();self.reject('TRUNCATED_PROOF|CONSISTENCY_MISMATCH')
 def test_extra_proof_node(self):
  self.proof.append('f'*64);self.reject('EXTRA_PROOF_NODE|CONSISTENCY_MISMATCH')
 def test_external_pin_replaced(self):
  self.ext='f'*64;self.reject('EXTERNAL_PIN_CHANGED')
 def test_successor_pin_replaced(self):
  self.plan['new_checkpoint_sha256']='f'*64;self.pin=sha(self.plan);self.reject('NEW_CHECKPOINT_CHANGED')
 def test_plan_pin_replaced(self):
  self.pin='f'*64;self.reject('PLAN_PIN_CHANGED')
 def test_log_id_fork(self):
  self.new['log_id']='different-log';self.reject('LOG_ID_CHANGED')
 def test_observer_fork(self):
  self.obs[0]['new_checkpoint_sha256']='f'*64;self.reject('OBSERVER_FORK')
 def test_duplicate_observer(self):
  self.obs[1]['observer_id']='witness-a';self.reject('OBSERVER_ID_CONFLICT')
 def test_missing_observer(self):
  self.obs.pop();self.reject('OBSERVER_COUNT')
 def test_boolean_size_rejected(self):
  with self.assertRaisesRegex(ValueError,'TREE_SIZE_BOUND'):
   verify_consistency(True,7,self.old['root'],self.new['root'],self.proof)
 def test_rollback_rejected(self):
  with self.assertRaisesRegex(ValueError,'TREE_SIZE_BOUND'):
   verify_consistency(8,7,self.old['root'],self.new['root'],self.proof)
 def test_equal_size_fork_rejected(self):
  with self.assertRaisesRegex(ValueError,'EQUAL_SIZE_CONFLICT'):
   verify_consistency(3,3,self.old['root'],self.new['root'],[])
 def test_invalid_root_format(self):
  with self.assertRaisesRegex(ValueError,'ROOT_FORMAT'):
   verify_consistency(3,7,'bad',self.new['root'],self.proof)
 def test_whole_controller_repin_counterexample(self):
  old_pin=self.ext
  xs=['%064x'%i for i in range(100,107)]
  self.old['root']=root(xs[:3]).hex();self.new['root']=root(xs).hex()
  self.ext=sha(self.old);self.plan['old_checkpoint_sha256']=self.ext
  self.plan['new_checkpoint_sha256']=sha(self.new);self.pin=sha(self.plan)
  self.proof=consistency_proof(xs,3)
  for o in self.obs:o['old_checkpoint_sha256']=self.ext;o['new_checkpoint_sha256']=sha(self.new)
  self.assertNotEqual(old_pin,self.ext)
  a=self.check();self.assertTrue(a['compact_consistency_valid']);self.assertFalse(a['historical_finality_verified'])
 def test_quarantine_hold(self):
  a=assess({},self.pin,self.old,self.new,self.ext,self.proof,self.obs)
  self.assertEqual(a['classification'],'QUARANTINE_HOLD');self.assertFalse(a['physical_act_allowed'])
if __name__=='__main__':unittest.main()
