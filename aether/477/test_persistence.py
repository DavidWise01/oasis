import dataclasses
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from persistence import Head, canonical, save_once, readback, challenge_branches

def h(s):
    return hashlib.sha256(s.encode()).hexdigest()

BASE=Head(15633242795,h("original"),5,h("ledger"),h("retired"),h("conflict"))
FORK=dataclasses.replace(BASE,event_head_sha256=h("fork"))
LONG=dataclasses.replace(BASE,event_count=6,event_head_sha256=h("successor"))
OTHER=dataclasses.replace(BASE,artifact_id=99)

class PersistTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"head.json"
    def assert_hold(self,result,status):
        self.assertEqual(result["classification"],status)
        self.assertEqual(result["authority"],"HOLD")
        self.assertEqual(result["accepted_witnesses"],0)
        for k in ("external_readback_verified","independently_anchored",
                  "cross_session_independent_custody","recovery_authorized",
                  "historical_repair_authorized"):
            self.assertFalse(result[k])
    def init(self):
        self.assert_hold(save_once(self.path,BASE),"LOCAL_FROZEN_HEAD_CREATED_CUSTODY_UNPROVEN_HOLD")
    def test_create_and_readback(self):
        self.init()
        self.assert_hold(readback(self.path,BASE),"PERSISTED_HEAD_PARITY_CUSTODY_UNPROVEN_HOLD")
    def test_cross_session_readback(self):
        self.init()
        proc=subprocess.run([sys.executable,"-c",
            "import sys; from persistence import *; from pathlib import Path; "
            "x=Head(15633242795,sys.argv[2],int(sys.argv[3]),*sys.argv[4:]); "
            "print(readback(Path(sys.argv[1]),x)['classification'])",
            str(self.path),BASE.original_sha256,str(BASE.event_count),
            BASE.event_head_sha256,BASE.retirement_sha256,BASE.conflicts_sha256],
            cwd=str(Path(__file__).parent),capture_output=True,text=True)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertIn("PERSISTED_HEAD_PARITY_CUSTODY_UNPROVEN_HOLD",proc.stdout)
    def test_duplicate_create_refused(self):
        self.init()
        self.assert_hold(save_once(self.path,BASE),"FROZEN_HEAD_ALREADY_EXISTS_HOLD")
    def test_substitution_write_refused(self):
        self.init()
        self.assert_hold(save_once(self.path,FORK),"FROZEN_HEAD_ALREADY_EXISTS_HOLD")
    def test_substituted_expected_head(self):
        self.init()
        self.assert_hold(readback(self.path,FORK),"FROZEN_HEAD_SUBSTITUTION_OR_SPLIT_HISTORY_HOLD")
    def test_missing_local_receipt(self):
        self.assert_hold(readback(self.path,BASE),"FROZEN_HEAD_UNAVAILABLE_HOLD")
    def test_bad_creation_head(self):
        self.assert_hold(save_once(self.path,dataclasses.replace(BASE,event_count=0)),"INVALID_HEAD_HOLD")
    def test_mutated_stored_digest(self):
        self.init()
        d=json.loads(self.path.read_text())
        d["commitment_sha256"]="0"*64
        self.path.write_text(json.dumps(d))
        self.assert_hold(readback(self.path,BASE),"LOCAL_RECEIPT_MUTATED_HOLD")
    def test_corrupt_json(self):
        self.path.write_text("{garbled")
        self.assert_hold(readback(self.path,BASE),"MALFORMED_PERSISTED_RECEIPT_HOLD")
    def test_extra_envelope_field(self):
        self.init()
        d=json.loads(self.path.read_text()); d["injected"]=True
        self.path.write_text(json.dumps(d))
        self.assert_hold(readback(self.path,BASE),"MALFORMED_PERSISTED_RECEIPT_HOLD")
    def test_oversized_receipt(self):
        self.path.write_bytes(b"x"*4097)
        self.assert_hold(readback(self.path,BASE),"RECEIPT_SIZE_INVALID_HOLD")
    def test_asserted_external_head_fork(self):
        self.init()
        self.assert_hold(readback(self.path,BASE,independently_retained_digest=h("wrong")),"EXTERNAL_HEAD_FORK_HOLD")
    def test_matching_asserted_external_head_is_not_proof(self):
        self.init()
        self.assert_hold(readback(self.path,BASE,independently_retained_digest=BASE.digest()),"PERSISTED_HEAD_PARITY_CUSTODY_UNPROVEN_HOLD")
    def test_invalid_asserted_head(self):
        self.init()
        self.assert_hold(readback(self.path,BASE,independently_retained_digest="bad"),"EXTERNAL_HEAD_FORK_HOLD")
    def test_split_equal_height(self):
        self.assert_hold(challenge_branches(BASE,BASE,FORK),"FROZEN_PREFIX_FORK_HOLD")
    def test_competing_successor_heads(self):
        right=dataclasses.replace(LONG,event_head_sha256=h("different successor"))
        self.assert_hold(challenge_branches(BASE,LONG,right),"SPLIT_HISTORY_CONFLICT_HOLD")
    def test_rollback(self):
        short=dataclasses.replace(BASE,event_count=4)
        self.assert_hold(challenge_branches(BASE,short,LONG),"ROLLBACK_BEFORE_FROZEN_HEAD_HOLD")
    def test_wrong_original(self):
        self.assert_hold(challenge_branches(BASE,OTHER,BASE),"ORIGINAL_HISTORY_SUBSTITUTION_HOLD")
    def test_matching_successor_not_full_proof(self):
        self.assert_hold(challenge_branches(BASE,LONG,LONG),"HEAD_COMPARISON_ONLY_ANCESTRY_UNVERIFIED_HOLD")
    def test_matching_frozen_head_not_authority(self):
        self.assert_hold(challenge_branches(BASE,BASE,BASE),"HEAD_COMPARISON_ONLY_ANCESTRY_UNVERIFIED_HOLD")
    def test_malformed_branch(self):
        self.assert_hold(challenge_branches(BASE,BASE,dataclasses.replace(BASE,event_count=-1)),"INVALID_HEAD_HOLD")
    def test_local_rewrite_both_is_not_independent(self):
        self.init()
        forged=FORK
        envelope={"head":forged.payload(),"commitment_sha256":forged.digest()}
        self.path.write_bytes(canonical(envelope)+b"\n")
        self.assert_hold(readback(self.path,BASE),"FROZEN_HEAD_SUBSTITUTION_OR_SPLIT_HISTORY_HOLD")
        self.assert_hold(readback(self.path,forged),"PERSISTED_HEAD_PARITY_CUSTODY_UNPROVEN_HOLD")
    def test_immutability_local_under_write_once_interface(self):
        self.init()
        original=self.path.read_bytes()
        save_once(self.path,BASE)
        self.assertEqual(self.path.read_bytes(),original)
    def test_unwritable_parent(self):
        self.assert_hold(save_once(self.path/"missing"/"head",BASE),"PERSISTENCE_UNAVAILABLE_HOLD")

if __name__=="__main__":
    unittest.main()
