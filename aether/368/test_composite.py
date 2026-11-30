import base64,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from composite import qualify,assess,sha,canon
from inclusion import proof,root
from consistency import consistency_proof
class Composite368(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.leaves=['%064x'%i for i in range(1,9)]
  self.history=self.leaves[5];self.index=5
  self.old=self.ck(self.leaves[:4]);self.new=self.ck(self.leaves)
  self.plan={'schema':'AETHER-368/plan-v1','log_id':'synthetic-368','log_public_pem':pem,
   'log_key_sha256':hashlib.sha256(pem.encode()).hexdigest(),
   'old_checkpoint_sha256':sha(self.old),'new_checkpoint_sha256':sha(self.new),
   'observer_ids':['witness-a','witness-b','witness-c']}
  self.pin=sha(self.plan)
  self.bundle={'schema':'AETHER-368/composition-v1','plan':self.plan,'plan_pin':self.pin,
   'old_checkpoint':self.old,'new_checkpoint':self.new,'historical_pin':sha(self.old),
   'history_digest':self.history,'leaf_index':self.index,
   'inclusion_proof':proof(self.leaves,self.index),'consistency_proof':consistency_proof(self.leaves,4),
   'observers':[{'observer_id':w,'old_checkpoint_sha256':sha(self.old),'new_checkpoint_sha256':sha(self.new),
     'history_sha256':self.history,'leaf_index':self.index} for w in self.plan['observer_ids']]}
 def ck(self,leaves):
  body={'schema':'AETHER-365/checkpoint-v1','log_id':'synthetic-368','size':len(leaves),
   'root':root(leaves).hex(),'issued_utc_claim':'2026-11-30T08:00:00Z'}
  return {**body,'signature_b64':base64.b64encode(self.key.sign(canon(body))).decode()}
 def check(self):return qualify(self.bundle,self.pin)
 def reject(self,reason):
  with self.assertRaisesRegex(ValueError,reason):self.check()
 def test_valid_composite_hold(self):
  a=self.check();self.assertTrue(a['signed_checkpoints_valid']);self.assertFalse(a['historical_finality_verified'])
  self.assertEqual(a['operational_authority'],'HOLD')
 def test_frozen_plan_changed(self):
  self.pin='f'*64;self.reject('FROZEN_PLAN_PIN_CHANGED')
 def test_historical_pin_changed(self):
  self.bundle['historical_pin']='f'*64;self.reject('HISTORICAL_CHECKPOINT_PIN_CHANGED')
 def test_old_signature_tampered(self):
  self.old['signature_b64']='!!';self.reject('HISTORICAL_CHECKPOINT_PIN_CHANGED')
 def test_old_signature_forged_and_rebound(self):
  self.old['signature_b64']=base64.b64encode(b'0'*64).decode()
  self.bundle['historical_pin']=sha(self.old);self.plan['old_checkpoint_sha256']=sha(self.old)
  self.bundle['plan_pin']=self.pin=sha(self.plan)
  for o in self.bundle['observers']:o['old_checkpoint_sha256']=sha(self.old)
  self.reject('CHECKPOINT_SIGNATURE_INVALID')
 def test_new_signature_tampered(self):
  self.new['signature_b64']='!!';self.reject('NEW_CHECKPOINT_PIN_CHANGED')
 def test_new_signature_forged_and_rebound(self):
  self.new['signature_b64']=base64.b64encode(b'0'*64).decode()
  self.plan['new_checkpoint_sha256']=sha(self.new);self.bundle['plan_pin']=self.pin=sha(self.plan)
  for o in self.bundle['observers']:o['new_checkpoint_sha256']=sha(self.new)
  self.reject('CHECKPOINT_SIGNATURE_INVALID')
 def test_inclusion_leaf_tampered(self):
  self.bundle['history_digest']='f'*64;self.reject('INCLUSION_MISMATCH')
 def test_consistency_sibling_tampered(self):
  self.bundle['consistency_proof'][0]='f'*64;self.reject('CONSISTENCY_MISMATCH')
 def test_observer_old_fork(self):
  self.bundle['observers'][0]['old_checkpoint_sha256']='f'*64;self.reject('OBSERVER_OLD_FORK')
 def test_observer_new_fork(self):
  self.bundle['observers'][0]['new_checkpoint_sha256']='f'*64;self.reject('OBSERVER_CONFLICT')
 def test_duplicate_observer(self):
  self.bundle['observers'][1]['observer_id']='witness-a';self.reject('OBSERVER_REUSE')
 def test_reversed_size(self):
  self.old['size']=99;self.reject('HISTORICAL_CHECKPOINT_PIN_CHANGED')
 def test_all_input_repin(self):
  leaves=['%064x'%i for i in range(100,108)]
  self.old=self.ck(leaves[:4]);self.new=self.ck(leaves)
  self.history=leaves[5];self.plan['old_checkpoint_sha256']=sha(self.old)
  self.plan['new_checkpoint_sha256']=sha(self.new)
  self.bundle.update(old_checkpoint=self.old,new_checkpoint=self.new,historical_pin=sha(self.old),
   history_digest=self.history,inclusion_proof=proof(leaves,5),consistency_proof=consistency_proof(leaves,4))
  self.bundle['plan_pin']=self.pin=sha(self.plan)
  for o in self.bundle['observers']:
   o['old_checkpoint_sha256']=sha(self.old);o['new_checkpoint_sha256']=sha(self.new);o['history_sha256']=self.history
  a=self.check();self.assertTrue(a['consistency_valid']);self.assertFalse(a['independent_custody_verified'])
 def test_quarantine(self):
  a=assess({},self.pin);self.assertEqual(a['classification'],'QUARANTINE_HOLD')
if __name__=='__main__':unittest.main()
