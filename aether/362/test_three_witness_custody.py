import base64,copy,hashlib,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
sys.path.insert(0,str(Path(__file__).resolve().parent))
from three_witness_custody import sha,digest,canon,inspect,coordinated_repin

class Witness362(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
  def w(i):
   pem=self.keys[i].public_key().public_bytes(serialization.Encoding.PEM,
      serialization.PublicFormat.SubjectPublicKeyInfo).decode()
   return {"id":"witness-"+str(i),"public_pem":pem,"key_sha256":digest(pem.encode())}
  self.roster={"schema":"AETHER-362/roster-v1","quorum":2,
      "witnesses":[w(i) for i in range(3)]}
  self.pin=sha(self.roster);self.history="a"*64;self.alternate="b"*64;self.epoch=11
  self.receipts=[self.make(i,self.history) for i in range(3)]
 def make(self,i,history,epoch=None):
  body={"schema":"AETHER-362/witness-v1","witness_id":"witness-"+str(i),
     "history_sha256":history,"epoch":self.epoch if epoch is None else epoch,
     "observed_utc_claim":"2026-11-29T18:00:00Z"}
  return {**body,"signature_b64":base64.b64encode(self.keys[i].sign(canon(body))).decode()}
 def inspect(self,rs=None,roster=None,pin=None,history=None):
  return inspect(self.roster if roster is None else roster,
    self.pin if pin is None else pin,self.history if history is None else history,
    self.epoch,self.receipts if rs is None else rs)
 def test_three_valid_receipts(self):
  a=self.inspect();self.assertTrue(a["quorum_synthetic"]);self.assertEqual(a["operational_authority"],"HOLD")
 def test_two_of_three(self):
  self.assertTrue(self.inspect(self.receipts[:2])["quorum_synthetic"])
 def test_one_of_three(self):
  self.assertFalse(self.inspect(self.receipts[:1])["quorum_synthetic"])
 def test_empty(self):
  self.assertFalse(self.inspect([])["quorum_synthetic"])
 def test_unknown_witness(self):
  r=copy.deepcopy(self.receipts);r[0]["witness_id"]="outsider"
  self.assertFalse(self.inspect(r)["quorum_synthetic"])
 def test_tampered_signature(self):
  r=copy.deepcopy(self.receipts);r[0]["signature_b64"]="AA=="
  self.assertEqual(len(self.inspect(r)["invalid_receipts"]),1)
 def test_conflicting_signed_history(self):
  r=[self.make(0,self.history),self.make(1,self.alternate),self.make(2,self.alternate)]
  a=self.inspect(r);self.assertTrue(a["conflicting_history_detected"]);self.assertFalse(a["quorum_synthetic"])
 def test_same_witness_equivocation(self):
  r=self.receipts+[self.make(0,self.alternate)]
  a=self.inspect(r);self.assertTrue(a["fork_detected"]);self.assertFalse(a["quorum_synthetic"])
 def test_reused_key_blocked(self):
  roster=copy.deepcopy(self.roster);roster["witnesses"][1]["public_pem"]=roster["witnesses"][0]["public_pem"]
  roster["witnesses"][1]["key_sha256"]=roster["witnesses"][0]["key_sha256"]
  with self.assertRaisesRegex(ValueError,"REUSED_WITNESS_KEY"):self.inspect(roster=roster,pin=sha(roster))
 def test_reused_label_blocked(self):
  roster=copy.deepcopy(self.roster);roster["witnesses"][1]["id"]="witness-0"
  with self.assertRaisesRegex(ValueError,"REUSED_WITNESS_ID"):self.inspect(roster=roster,pin=sha(roster))
 def test_roster_repin_blocked(self):
  roster=copy.deepcopy(self.roster);roster["witnesses"][0]["id"]="renamed-0"
  with self.assertRaisesRegex(ValueError,"FROZEN_ROSTER_PIN_CHANGED"):self.inspect(roster=roster)
 def test_wrong_epoch(self):
  r=[self.make(0,self.history,12),self.receipts[1],self.receipts[2]]
  self.assertEqual(len(self.inspect(r)["invalid_receipts"]),1)
 def test_coordinated_rewrite_against_fixed_witnesses(self):
  a=coordinated_repin(self.roster,self.pin,self.history,self.alternate,self.epoch,self.receipts)
  self.assertTrue(a["fixed_roster_detected_rewrite"])
 def test_attacker_controls_all_witnesses_and_roster(self):
  rs=[self.make(i,self.alternate) for i in range(3)]
  a=self.inspect(rs,history=self.alternate)
  self.assertTrue(a["quorum_synthetic"])
  self.assertFalse(a["independent_custody_verified"])
 def test_reject_non_sha(self):
  with self.assertRaisesRegex(ValueError,"HISTORY_OR_EPOCH"):self.inspect(history="oops")
 def test_batch_capacity(self):
  with self.assertRaisesRegex(ValueError,"RECEIPT_BATCH_BOUND"):self.inspect(self.receipts*5)
 def test_no_operational_authority_even_with_quorum(self):
  a=self.inspect()
  self.assertFalse(a["physical_act_allowed"]);self.assertEqual(a["physical_qualification_percent"],0)
if __name__=="__main__":unittest.main()
