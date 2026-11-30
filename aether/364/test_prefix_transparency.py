import copy,unittest
from prefix_transparency import sha,node,verify,assess
class Prefix364(unittest.TestCase):
 def setUp(self):
  self.old=["%064x"%i for i in range(1,4)]
  self.new=self.old+["%064x"%i for i in range(4,7)]
  self.history=self.new[4]
  self.plan={"schema":"AETHER-364/prefix-v1","old_size":3,
   "old_root":node(self.old),"new_root":node(self.new),
   "history_sha256":self.history,"observers":["observer-a","observer-b","observer-c"]}
  self.pin=sha(self.plan)
  self.observers=[{"observer":name,"old_root":node(self.old),
   "new_root":node(self.new),"old_size":3,"new_size":6,
   "retrieved_utc_claim":"2026-11-30T07:00:00Z"} for name in self.plan["observers"]]
 def go(self):return verify(self.plan,self.pin,self.old,self.new,self.observers,self.history)
 def rejection(self,code):
  with self.assertRaisesRegex(ValueError,code):self.go()
 def test_valid_offline_still_hold(self):
  result=self.go();self.assertTrue(result["synthetic_prefix_valid"])
  self.assertEqual(result["operational_authority"],"HOLD")
  self.assertFalse(result["historical_finality_verified"])
 def test_merkle_single_leaf(self):
  self.assertEqual(len(node(self.old[:1])),64)
 def test_distinct_tree_shapes(self):
  self.assertNotEqual(node(self.old),node(self.old[:2]))
 def test_old_prefix_change(self):
  self.old[0]="f"*64;self.rejection("APPEND_ONLY_PREFIX_CHANGED")
 def test_old_pin_change(self):
  self.plan["old_root"]="f"*64;self.pin=sha(self.plan);self.rejection("FROZEN_OLD_ROOT_MISMATCH")
 def test_new_pin_change(self):
  self.plan["new_root"]="f"*64;self.pin=sha(self.plan);self.rejection("NEW_ROOT_MISMATCH")
 def test_plan_pin_change(self):
  self.pin="0"*64;self.rejection("PLAN_PIN_CHANGED")
 def test_missing_history(self):
  self.history="e"*64;self.plan["history_sha256"]=self.history;self.pin=sha(self.plan)
  self.rejection("HISTORY_NOT_INCLUDED")
 def test_observer_fork(self):
  self.observers[2]["new_root"]="b"*64;self.rejection("CROSS_OBSERVER_FORK")
 def test_observer_old_root_fork(self):
  self.observers[1]["old_root"]="d"*64;self.rejection("CROSS_OBSERVER_FORK")
 def test_duplicate_observer(self):
  self.observers[1]["observer"]="observer-a";self.rejection("DUPLICATE_OR_UNKNOWN_OBSERVER")
 def test_missing_observer(self):
  self.observers.pop();self.rejection("THREE_OBSERVATIONS_REQUIRED")
 def test_bad_time_claim(self):
  self.observers[0]["retrieved_utc_claim"]="yesterday";self.rejection("OBSERVATION_TIME_FORMAT")
 def test_old_size_boolean(self):
  self.plan["old_size"]=True;self.pin=sha(self.plan);self.rejection("OLD_SIZE_BOUND")
 def test_new_size_rollback(self):
  self.observers[0]["new_size"]=2;self.rejection("OBSERVER_SIZE_MISMATCH")
 def test_invalid_digest(self):
  self.new[0]="bad";self.rejection("APPEND_ONLY_PREFIX_CHANGED")
 def test_over_capacity(self):
  with self.assertRaisesRegex(ValueError,"LEAF_COUNT_BOUND"):
   node(["%064x"%i for i in range(65)])
 def test_full_controller_repin_counterexample(self):
  other=["%064x"%i for i in range(21,27)]
  new_history=other[4]
  newplan={"schema":"AETHER-364/prefix-v1","old_size":3,
   "old_root":node(other[:3]),"new_root":node(other),
   "history_sha256":new_history,"observers":self.plan["observers"]}
  obs=[{**o,"old_root":newplan["old_root"],"new_root":newplan["new_root"]}
       for o in self.observers]
  result=verify(newplan,sha(newplan),other[:3],other,obs,new_history)
  self.assertTrue(result["synthetic_prefix_valid"])
  self.assertFalse(result["independent_publication_verified"])
 def test_quarantine_hold(self):
  result=assess({},self.pin,self.old,self.new,self.observers,self.history)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
  self.assertFalse(result["physical_act_allowed"])
if __name__=="__main__":unittest.main()
