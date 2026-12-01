import json,tempfile,unittest
from pathlib import Path
import diagnose_frozen_checks as m

class FrozenChecks403(unittest.TestCase):
 def setUp(self):
  self.calls=[]
 def all_pass(self,cmd):
  self.calls.append(tuple(cmd))
  return {"exit_code":0,"timed_out":False,"excerpt":"passed","output_sha256_truncated":"a"*64}
 def one_fail(self,index):
  def run(cmd):
   i=len(self.calls);self.calls.append(tuple(cmd))
   return {"exit_code":1 if i==index else 0,"timed_out":False,
    "excerpt":"detected", "output_sha256_truncated":"a"*64}
  return run
 def test_all_six_success_hold(self):
  r=m.inspect(self.all_pass)
  self.assertEqual(r["classification"],"FROZEN_CHECKS_EXECUTED_HOLD")
  self.assertEqual(len(r["checks"]),6)
  self.assertFalse(r["independent_custody_verified"])
 def test_first_tuf_failure(self):
  self.assertEqual(m.inspect(self.one_fail(0))["first_nonpassing_check"],"tuf_published_chain")
 def test_rekor_failure(self):
  self.assertEqual(m.inspect(self.one_fail(1))["first_nonpassing_check"],"rekor_signed_checkpoint")
 def test_tuf_suite_failure(self):
  self.assertEqual(m.inspect(self.one_fail(2))["first_nonpassing_check"],"tuf_adversarial_suite")
 def test_rekor_suite_failure(self):
  self.assertEqual(m.inspect(self.one_fail(3))["first_nonpassing_check"],"rekor_adversarial_suite")
 def test_unified_suite_failure(self):
  self.assertEqual(m.inspect(self.one_fail(4))["first_nonpassing_check"],"unified_adversarial_suite")
 def test_unified_real_failure(self):
  self.assertEqual(m.inspect(self.one_fail(5))["first_nonpassing_check"],"unified_real_evidence")
 def test_command_count(self):
  m.inspect(self.all_pass)
  self.assertEqual(self.calls,[cmd for _,cmd in m.CHECKS])
 def test_runner_exception_quarantine(self):
  def boom(_):raise OSError("failed")
  r=m.inspect(boom)
  self.assertEqual(r["classification"],"FROZEN_CHECK_FAILURE_OR_UNKNOWN_HOLD")
  self.assertEqual(r["checks"][0]["exit_code"],None)
 def test_timeout_not_success(self):
  def timed(_):
   return {"exit_code":None,"timed_out":True,"excerpt":"timeout",
    "output_sha256_truncated":"a"*64}
  self.assertEqual(m.inspect(timed)["first_nonpassing_check"],"tuf_published_chain")
 def test_runner_false_schema(self):
  with self.assertRaisesRegex(ValueError,"RUNNER_RESULT_SCHEMA"):
   m.inspect(lambda _:{"exit_code":0})
 def test_runner_boolean_exit_code(self):
  with self.assertRaisesRegex(ValueError,"EXIT_CODE_SCHEMA"):
   m.inspect(lambda _:{"exit_code":True,"timed_out":False,"excerpt":"",
      "output_sha256_truncated":"a"*64})
 def test_runner_oversized_excerpt(self):
  with self.assertRaisesRegex(ValueError,"RUNNER_BOUND"):
   m.inspect(lambda _:{"exit_code":0,"timed_out":False,"excerpt":"x"*4097,
      "output_sha256_truncated":"a"*64})
 def test_identity_is_claim(self):
  r=m.inspect(self.all_pass,{"run_id":12345,"sha":"a"*40})
  self.assertEqual(r["runner_claim"]["run_id"],"12345")
  self.assertFalse(r["trusted_timestamp_verified"])
 def test_redact_authorization(self):
  self.assertNotIn("BEARERSECRET",m.redact(b"Authorization: BEARERSECRET\nhello"))
 def test_redact_token(self):
  self.assertNotIn("GH_TOKEN",m.redact(b"GH_TOKEN = GH_TOKEN\nhello"))
 def test_unapproved_command(self):
  with self.assertRaisesRegex(ValueError,"UNAPPROVED_COMMAND"):
   m.command_runner(("sh","-c","echo hi"))
 def test_success_report_write_once(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"report.json"
   h=m.save(m.inspect(self.all_pass),p)
   self.assertEqual(h,m.sha(p.read_bytes()))
   with self.assertRaises(FileExistsError):m.save(m.inspect(self.all_pass),p)
 def test_report_authority_forgery(self):
  with tempfile.TemporaryDirectory() as t:
   x=m.inspect(self.all_pass);x["operational_authority"]="PASS"
   with self.assertRaisesRegex(ValueError,"AUTHORITY_FORGERY"):
    m.save(x,Path(t)/"out.json")
 def test_report_symlink(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"output.json";target=Path(t)/"target";target.write_text("before")
   p.symlink_to(target)
   with self.assertRaisesRegex(ValueError,"OUTPUT_SYMLINK"):
    m.save(m.inspect(self.all_pass),p)
 def test_determinism(self):
  self.assertEqual(m.canon(m.inspect(self.all_pass)),m.canon(m.inspect(self.all_pass)))
 def test_nonzero_result_never_authorizes(self):
  r=m.inspect(self.one_fail(3))
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["historical_finality_verified"])
if __name__=="__main__":unittest.main()
