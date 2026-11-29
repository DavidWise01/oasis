import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"357"),str(ROOT/"358")]
from test_split_view_witness import SplitView357
from cross_witness_gossip import compare,qualify,sha,canon
class CrossWitnessGossip358(unittest.TestCase):
 def setUp(self):
  f=SplitView357();f.setUp();self.f=f
  self.plan={"schema":"AETHER-358/gossip-v1",
    "source357_plan_sha256":sha(f.plan),
    "gossip_sha256":"","log_id":f.plan["log_id"],
    "max_message_count":16,
    "max_utc_claim":"2026-11-28T17:30:00Z",
    "witnesses":copy.deepcopy(f.plan["witnesses"])}
  self.gossip={"schema":"AETHER-358/batch-v1",
    "initial_predecessors":{"old":["a"*64,"b"*64],
      "new":["c"*64,"d"*64]},"messages":[]}
  for epoch in ("old","new"):
   for i in (0,1):
    self.gossip["messages"].append(self.make(epoch,i))
  self.repin()
 def make(self,epoch,i,sequence=12):
  f=self.f
  head=f.old if epoch=="old" else f.new
  witness=self.plan["witnesses"][i]
  prior=self.gossip["initial_predecessors"][epoch][i]
  body={"schema":"AETHER-358/message-v1",
    "origin_id":witness["witness_id"],
    "recipient_id":self.plan["witnesses"][1-i]["witness_id"],
    "log_id":self.plan["log_id"],"epoch":epoch,
    "source_head_sha256":sha(head),
    "tree_size":head["tree_size"],"root_sha256":head["root_sha256"],
    "sequence":sequence,"previous_message_sha256":prior,
    "observed_utc_claim":"2026-11-28T17:15:00Z",
    "nonce_b64":base64.b64encode(bytes([70+i])*32).decode()}
  return self.signed(body,i)
 def signed(self,body,i):
  return {**body,"signature_b64":base64.b64encode(
     self.f.private[i].sign(canon(body))).decode()}
 def mutate(self,index,**change):
  original=self.gossip["messages"][index]
  body={k:v for k,v in original.items() if k!="signature_b64"}
  body.update(change)
  self.gossip["messages"][index]=self.signed(body,index%2)
  self.repin()
 def repin(self):
  self.plan["gossip_sha256"]=sha(self.gossip)
  self.pin=sha(self.plan)
 def offline(self):
  f=self.f
  return compare(self.plan,self.pin,f.plan,f.old,f.new,f.records,self.gossip)
 def full(self):
  f=self.f;b=f.f;old=b.f
  return qualify(self.plan,self.pin,f.plan,b.plan,old.plan,old.f.plan,
    old.f.bundle,old.f.capture,old.f.receipt,old.f.external,
    b.old,old.proof,b.new,b.proof,f.records,self.gossip,
    b.external_old,b.external_new)
 def test_full_357_chain_with_gossip(self):
  out=self.full();self.assertTrue(out["frozen_357_qualified"])
  self.assertTrue(out["gossip_signature_chain_valid"])
  self.assertEqual(out["gossip_messages_checked"],4)
 def test_hold_and_external_unverified(self):
  r=self.full()
  self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["outside_transport_authenticated"])
  self.assertFalse(r["independent_external_custody_verified"])
 def test_signed_split_view_old(self):
  self.mutate(0,root_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"SIGNED_SPLIT_VIEW:old"):self.offline()
 def test_signed_split_view_new(self):
  self.mutate(2,root_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"SIGNED_SPLIT_VIEW:new"):self.offline()
 def test_bad_signature(self):
  self.gossip["messages"][0]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  self.repin()
  with self.assertRaisesRegex(ValueError,"GOSSIP_SIGNATURE_INVALID"):self.offline()
 def test_replay_frozen_observation(self):
  self.mutate(1,sequence=10)
  with self.assertRaisesRegex(ValueError,"GOSSIP_REPLAY_OF_FROZEN_OBSERVATION"):self.offline()
 def test_wrong_predecessor(self):
  self.mutate(2,previous_message_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"GOSSIP_PREDECESSOR_FORK"):self.offline()
 def test_wrong_head_ancestry(self):
  self.mutate(0,source_head_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"GOSSIP_HEAD_ANCESTRY_CHANGED"):self.offline()
 def test_wrong_recipient(self):
  self.mutate(0,recipient_id="another-observer")
  with self.assertRaisesRegex(ValueError,"GOSSIP_RECIPIENT_OR_EPOCH_INVALID"):self.offline()
 def test_wrong_sender(self):
  self.mutate(0,origin_id="outsider")
  with self.assertRaisesRegex(ValueError,"UNKNOWN_GOSSIP_WITNESS"):self.offline()
 def test_wrong_log(self):
  self.mutate(0,log_id="another-log")
  with self.assertRaisesRegex(ValueError,"GOSSIP_ORIGIN_CHANGED"):self.offline()
 def test_noninteger_sequence(self):
  self.mutate(0,sequence=True)
  with self.assertRaisesRegex(ValueError,"GOSSIP_SEQUENCE_INVALID"):self.offline()
 def test_claimed_time_after_cutoff(self):
  self.mutate(0,observed_utc_claim="2026-11-29T00:00:00Z")
  with self.assertRaisesRegex(ValueError,"GOSSIP_TIME_CLAIM_AFTER_CUTOFF"):self.offline()
 def test_missing_gossip_message(self):
  self.gossip["messages"].pop();self.repin()
  with self.assertRaisesRegex(ValueError,"GOSSIP_MESSAGE_COUNT_INVALID"):self.offline()
 def test_duplicate_gossip_message_replay(self):
  self.gossip["messages"].append(copy.deepcopy(self.gossip["messages"][0]))
  self.repin()
  with self.assertRaisesRegex(ValueError,"GOSSIP_REPLAY_OR_TIME_ROLLBACK"):self.offline()
 def test_previous_witness_key_swapped(self):
  self.plan["witnesses"][1]["public_pem"]=self.plan["witnesses"][0]["public_pem"]
  self.repin()
  with self.assertRaisesRegex(ValueError,"WITNESS_TRUST_ROOT_REPLACED"):self.offline()
 def test_bundle_pin_mutation(self):
  self.f.plan["source356_plan_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.offline()
 def test_missing_batch(self):
  self.gossip["messages"]=[];self.repin()
  with self.assertRaisesRegex(ValueError,"GOSSIP_MESSAGE_COUNT_INVALID"):self.offline()
if __name__=="__main__":unittest.main()
