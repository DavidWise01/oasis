import base64,copy,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"314"))
from test_versioned_cloudtrail_objects import TestAETHER314
from native_cli_validation import (capture,qualify,check_output,command,canonical,raw_hash)

class ProcessResult:
    def __init__(self,out,err=b"",code=0):
        self.stdout=out;self.stderr=err;self.returncode=code

class NativeCLI315(unittest.TestCase):
    def setUp(self):
        fixture=TestAETHER314();fixture.setUp()
        self.plan=fixture.plan
        self.bundle=fixture.bundle
        self.evidence=fixture.evidence
        self.saved314=fixture.collect()
        self.stdout=(("Validating log files for trail "+self.plan["validate_logs_trail_arn"]+"\n")
                     .encode())
        for item in self.plan["objects"]:
            label="Digest file" if item["kind"]=="digest" else "Log file"
            self.stdout+=(label+"\ts3://"+item["bucket"]+"/"+item["key"]+"\tvalid\n").encode()
        self.stdout+=b"2/2 digest files valid\n1/1 log files valid\n"
    def record(self,stdout=None,stderr=b"",exit_code=0):
        out=self.stdout if stdout is None else stdout
        return capture(self.plan,self.bundle,self.evidence,
                       runner=lambda *args,**kw: ProcessResult(out,stderr,exit_code))
    def checked(self,record=None):
        return qualify(self.plan,self.bundle,self.evidence,self.saved314,
                       self.record() if record is None else record)
    def test_matching_cli_and_local_checks(self):
        result=self.checked()
        self.assertTrue(result["cli_result_consistent_for_expected_objects"])
        self.assertTrue(result["local_crypto_and_object_parity"])
    def test_hard_hold(self):
        result=self.checked()
        self.assertEqual(result["operational_authority"],"HOLD")
        self.assertFalse(result["physical_act_allowed"])
    def test_capture_keeps_exact_output_digests(self):
        record=self.record(stderr=b"diagnostic")
        self.assertEqual(record["stdout_sha256"],raw_hash(self.stdout))
        self.assertEqual(record["stderr_sha256"],raw_hash(b"diagnostic"))
    def test_command_is_read_only_validation(self):
        argv=command(self.plan)
        self.assertEqual(argv[:3],["aws","cloudtrail","validate-logs"])
        self.assertNotIn("--no-verify-ssl",argv)
    def test_cli_nonzero_fails(self):
        report=self.checked(self.record(exit_code=17))
        self.assertIn("CLI_NONZERO_EXIT",report["problems"])
    def test_digest_invalid_fails_even_zero_exit(self):
        text=self.stdout.replace(b"\tvalid\n",b"\tINVALID: not found\n",1)
        report=self.checked(self.record(stdout=text))
        self.assertIn("CLI_REPORTED_INVALID_OBJECT",report["problems"])
    def test_log_invalid_fails_even_zero_exit(self):
        text=self.stdout.replace(b"Log file\ts3://",b"Log file\ts3://").replace(
            b"\tvalid\n2/2",b"\tINVALID: hash value doesn't match\n2/2")
        self.assertIn("CLI_REPORTED_INVALID_OBJECT",self.checked(self.record(stdout=text))["problems"])
    def test_expected_log_missing_fails(self):
        lines=self.stdout.splitlines(keepends=True)
        text=b"".join(line for line in lines if not line.startswith(b"Log file"))
        self.assertIn("EXPECTED_LOG_NOT_VALIDATED",self.checked(self.record(stdout=text))["problems"])
    def test_expected_digest_missing_fails(self):
        lines=self.stdout.splitlines(keepends=True)
        text=b"".join(line for line in lines if b"Digest file" not in line)
        self.assertIn("EXPECTED_DIGEST_NOT_VALIDATED",self.checked(self.record(stdout=text))["problems"])
    def test_summary_alone_never_succeeds(self):
        result=self.checked(self.record(stdout=b"2/2 digest files valid\n1/1 log files valid\n"))
        self.assertFalse(result["cli_result_consistent_for_expected_objects"])
    def test_backfill_not_substituted_for_primary(self):
        text=self.stdout.replace(b"Digest file",b"(backfill) Digest file")
        self.assertIn("EXPECTED_DIGEST_NOT_VALIDATED",self.checked(self.record(stdout=text))["problems"])
    def test_unknown_invalid_line_is_failure(self):
        text=self.stdout+b"Another issue INVALID: unable to verify\n"
        result=self.checked(self.record(stdout=text))
        self.assertIn("UNRECOGNIZED_INVALID_OR_MISSING_STATUS",result["problems"])
    def test_duplicate_expected_line_rejected(self):
        item=self.plan["objects"][0]
        line=("Digest file\ts3://"+item["bucket"]+"/"+item["key"]+"\tvalid\n").encode()
        result=self.checked(self.record(stdout=self.stdout+line))
        self.assertIn("EXPECTED_OBJECT_AMBIGUOUS_OR_ABSENT",result["problems"])
    def test_output_digests_tampered(self):
        record=self.record()
        record["stdout_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CLI_OUTPUT_DIGEST_CHANGED"):self.checked(record)
    def test_output_bytes_substituted(self):
        record=self.record()
        record["stdout_b64"]=base64.b64encode(b"forged").decode()
        with self.assertRaisesRegex(ValueError,"CLI_OUTPUT_DIGEST_CHANGED"):self.checked(record)
    def test_wrong_plan_sha_rejected(self):
        record=self.record();record["plan_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"CLI_COMMAND_OR_SOURCE_PIN_CHANGED"):self.checked(record)
    def test_unexpected_command_rejected(self):
        record=self.record();record["argv"]=["aws","s3","rm"]
        with self.assertRaisesRegex(ValueError,"CLI_COMMAND_OR_SOURCE_PIN_CHANGED"):self.checked(record)
    def test_wrong_314_source_rejected(self):
        self.saved314["entries"][0]["raw_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"SAVED_OBJECT_BYTES_CHANGED"):self.checked()
    def test_timeout_records_no_success(self):
        def timeout(*args,**kw):
            raise subprocess.TimeoutExpired(cmd=["aws"],timeout=120)
        with self.assertRaisesRegex(ValueError,"CLI_TIMEOUT_NO_SUCCESS_CLAIM"):
            capture(self.plan,self.bundle,self.evidence,runner=timeout)
    def test_oversized_stdout_rejected(self):
        with self.assertRaisesRegex(ValueError,"CLI_OUTPUT_TOO_LARGE"):
            self.record(stdout=b"x"*(512*1024+1))
if __name__=="__main__":unittest.main()
