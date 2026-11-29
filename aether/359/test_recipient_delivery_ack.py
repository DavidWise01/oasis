import base64,copy,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"358"),str(ROOT/"359")]
from test_cross_witness_gossip import CrossWitnessGossip358
from recipient_delivery_ack import verify_acks,qualify,sha,canon
class RecipientDeliveryAck359(unittest.TestCase):
 def setUp(self):
  self.f=CrossWitnessGossip358();self.f.setUp()
  f=self.f
  self.plan={"schema":"AETHER-359/recipient-ack-v1",
    "source358_plan_sha256":sha(f.plan),
    "source_gossip_sha256":sha(f.gossip),
    "ack_batch_sha256":"",
    "log_id":f.plan["log_id"],"witnesses":copy.deepcopy(f.plan["witnesses"]),
    "max_ack_lag_seconds":600,"max_ack_utc_claim":"2026-11-28T17:25:00Z",
    "initial_ack_predecessors":["a"*64,"b"*64]}
  self.acks={"schema":"AETHER-359/delivery-batch-v1","receipts":[]}
  predecessors=self.plan["initial_ack_predecessors"][:]
  sequences=[0,0]
  for message in f.gossip["messages"]:
   i=next(i for i,w in enumerate(self.plan["witnesses"]) if w["witness_id"]==message["recipient_id"])
   sequences[i]+=1
   receipt=self.make(message,i,predecessors[i],sequences[i])
   predecessors[i]=sha(receipt)
   self.acks["receipts"].append(receipt)
  self.repin()
 def make(self,message,i,previous,sequence):
  body={"schema":"AETHER-359/recipient-receipt-v1",
     "log_id":message["log_id"],"source_message_sha256":sha(message),
     "sender_id":message["origin_id"],"recipient_id":message["recipient_id"],
     "epoch":message["epoch"],"tree_size":message["tree_size"],
     "root_sha256":message["root_sha256"],"recipient_sequence":sequence,
     "previous_ack_sha256":previous,"ack_utc_claim":"2026-11-28T17:16:00Z",
     "nonce_b64":base64.b64encode(bytes([80+i])*32).decode()}
  return self.sign(body,i)
 def sign(self,body,i):
  return {**body,"signature_b64":base64.b64encode(
       self.f.f.private[i].sign(canon(body))).decode()}
 def mutate(self,index,**updates):
  item=self.acks["receipts"][index]
  body={k:v for k,v in item.items() if k!="signature_b64"}
  body.update(updates)
  recipient=body["recipient_id"]
  i=next(i for i,w in enumerate(self.plan["witnesses"]) if w["witness_id"]==recipient)
  self.acks["receipts"][index]=self.sign(body,i)
  self.repin()
 def repin(self):
  self.plan["ack_batch_sha256"]=sha(self.acks);self.pin=sha(self.plan)
 def offline(self):
  return verify_acks(self.plan,self.pin,self.f.plan,self.f.gossip,self.acks)
 def full(self):
  f=self.f;g=f.f;h=g.f;i=h.f
  return qualify(self.plan,self.pin,f.plan,g.plan,h.plan,i.plan,
      i.f.plan,i.f.bundle,i.f.capture,i.f.receipt,i.f.external,
      g.old,h.proof,g.new,g.proof,f.records,f.gossip,self.acks,
      g.external_old,g.external_new)
 def test_full_frozen_358_chain(self):
  outcome=self.full()
  self.assertTrue(outcome["frozen_358_qualified"])
  self.assertEqual(outcome["acknowledgments_checked"],4)
 def test_hold_no_real_delivery(self):
  result=self.full()
  self.assertEqual(result["operational_authority"],"HOLD")
  self.assertFalse(result["physical_act_allowed"])
  self.assertFalse(result["external_delivery_authenticated"])
  self.assertFalse(result["recipient_control_independently_verified"])
 def test_forged_recipient_signature(self):
  self.acks["receipts"][0]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  self.repin()
  with self.assertRaisesRegex(ValueError,"ACK_SIGNATURE_INVALID"):self.offline()
 def test_missing_acknowledgment(self):
  self.acks["receipts"].pop();self.repin()
  with self.assertRaisesRegex(ValueError,"EXACT_DELIVERY_COVERAGE_REQUIRED"):self.offline()
 def test_extra_acknowledgment(self):
  self.acks["receipts"].append(copy.deepcopy(self.acks["receipts"][0]))
  self.repin()
  with self.assertRaisesRegex(ValueError,"EXACT_DELIVERY_COVERAGE_REQUIRED"):self.offline()
 def test_wrong_message_digest(self):
  self.mutate(0,source_message_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"ACK_SOURCE_MESSAGE_CHANGED"):self.offline()
 def test_wrong_sender(self):
  self.mutate(0,sender_id="attacker")
  with self.assertRaisesRegex(ValueError,"ACK_SOURCE_MESSAGE_CHANGED"):self.offline()
 def test_wrong_root(self):
  self.mutate(0,root_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"ACK_SOURCE_MESSAGE_CHANGED"):self.offline()
 def test_wrong_tree_size(self):
  self.mutate(0,tree_size=999)
  with self.assertRaisesRegex(ValueError,"ACK_SOURCE_MESSAGE_CHANGED"):self.offline()
 def test_wrong_epoch(self):
  self.mutate(0,epoch="new")
  with self.assertRaisesRegex(ValueError,"ACK_SOURCE_MESSAGE_CHANGED"):self.offline()
 def test_wrong_predecessor(self):
  self.mutate(2,previous_ack_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"ACK_PREDECESSOR_FORK"):self.offline()
 def test_sequence_replay(self):
  self.mutate(2,recipient_sequence=1)
  with self.assertRaisesRegex(ValueError,"ACK_SEQUENCE_ROLLBACK"):self.offline()
 def test_noninteger_sequence(self):
  self.mutate(0,recipient_sequence=True)
  with self.assertRaisesRegex(ValueError,"ACK_SEQUENCE_ROLLBACK"):self.offline()
 def test_ack_before_message(self):
  self.mutate(0,ack_utc_claim="2026-11-28T17:14:00Z")
  with self.assertRaisesRegex(ValueError,"ACK_TIME_CLAIM_INVALID"):self.offline()
 def test_ack_after_maximum_delay(self):
  self.mutate(0,ack_utc_claim="2026-11-28T17:30:00Z")
  with self.assertRaisesRegex(ValueError,"ACK_TIME_CLAIM_INVALID"):self.offline()
 def test_replaced_witness_key(self):
  self.plan["witnesses"][1]["public_pem"]=self.plan["witnesses"][0]["public_pem"]
  self.repin()
  with self.assertRaisesRegex(ValueError,"WITNESS_TRUST_ROOT_CHANGED"):self.offline()
 def test_frozen_gossip_substituted(self):
  self.f.gossip["messages"][0]["epoch"]="new"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.offline()
 def test_changed_log_id(self):
  self.plan["log_id"]="forged-log";self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_TRUST_ROOT_CHANGED"):self.offline()
if __name__=="__main__":unittest.main()
