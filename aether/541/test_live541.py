import dataclasses
import hashlib
import json
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "540"))
from acquisition540 import Observation, Quarantine, immutable_url
from live541 import (COMMIT, OWNER, REPO, PATHS, TransportLedger,
                     check_acquisition, frozen_git_bytes, frozen_targets,
                     replay_journal, run_live, status, ZERO, canonical)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def race(ledger, receipts, nonce, head, q):
    q.put(ledger.consume(receipts, nonce, expected_head=head)["classification"])

class Live541Tests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = Path(t.name) / "receipts.jsonl"
        self.ledger = TransportLedger(self.path)
        self.raw = {PATHS[0]: b"IMMUTABLE SOURCE README\n",
                    PATHS[1]: b"IMMUTABLE SOURCE PYTHON\n"}
        self.targets = [
            {"path": p, "url": immutable_url(OWNER, REPO, COMMIT, p),
             "sha256": sha(self.raw[p]), "length": len(self.raw[p])}
            for p in PATHS
        ]
        self.obs = [
            Observation(t["url"],t["sha256"],t["length"],
                        sha(b"synthetic TLS leaf"),"TLSv1.3",200,True)
            for t in self.targets
        ]
        self.receipts = [
            check_acquisition(t,o,self.raw[t["path"]])
            for t,o in zip(self.targets,self.obs)
        ]
        self.nonce = "541-nonce-abcdefghijklmnopqrstuvwxyz-001"

    def assert_hold(self,result):
        self.assertEqual(result["authority"],"HOLD")
        self.assertFalse(result["historical_external_publication_verified"])
        self.assertEqual(result["independent_acquisition_witnesses"],0)
        self.assertFalse(result["original_444_zip_observed"])
        self.assertEqual(result["accepted_witnesses"],0)
        self.assertFalse(result["recovery_authorized"])
        self.assertFalse(result["historical_repair_authorized"])
        self.assertEqual(len(result["unresolved_evidence_gaps"]),5)

    def append(self, nonce=None, receipts=None, head=None):
        return self.ledger.consume(
            self.receipts if receipts is None else receipts,
            self.nonce if nonce is None else nonce,
            expected_head=self.ledger.inspect()["head"] if head is None else head
        )

    def test_01_empty(self):
        self.assertEqual(self.ledger.inspect()["classification"],"LOCAL_541_REPLAY_HOLD")

    def test_02_local_receipt_is_hold(self):
        r=self.append()
        self.assertEqual(r["classification"],"LIVE_TLS_SOURCE_PARITY_NOT_CUSTODY_HOLD")
        self.assert_hold(r)
        self.assertEqual(r["live_tls_transport_readbacks"],0)

    def test_03_replay_after_restart(self):
        self.append()
        self.assertEqual(TransportLedger(self.path).inspect()["records"],1)

    def test_04_duplicate_challenge(self):
        self.append()
        self.assertEqual(self.append()["classification"],"REPLAYED_541_NONCE_HOLD")

    def test_05_new_challenge(self):
        self.append()
        self.assertEqual(self.append(self.nonce+"-2")["records"],2)

    def test_06_stale_challenge_head(self):
        self.append()
        self.assertEqual(self.append(self.nonce+"-2",head=ZERO)["classification"],
                         "STALE_541_EXPECTED_HEAD_HOLD")

    def test_07_expected_head_mandatory(self):
        r=self.ledger.consume(self.receipts,self.nonce,expected_head=None)
        self.assertEqual(r["classification"],"541_EXPECTED_HEAD_REQUIRED_HOLD")

    def test_08_duplicate_source_rejected(self):
        self.assertEqual(self.append(receipts=[self.receipts[0],self.receipts[0]])["classification"],
                         "541_SOURCE_ALIAS_OR_MISSING_HOLD")

    def test_09_bad_source_length(self):
        rec=dict(self.receipts[0]);rec["source_length"]=0
        self.assertEqual(self.append(receipts=[rec,self.receipts[1]])["classification"],
                         "541_INVALID_TRANSPORT_RECEIPT_HOLD")

    def test_10_forged_transport_flag(self):
        rec=dict(self.receipts[0]);rec["transport_verified"]=False
        self.assertEqual(self.append(receipts=[rec,self.receipts[1]])["classification"],
                         "541_INVALID_TRANSPORT_RECEIPT_HOLD")

    def test_11_extra_field_rejected(self):
        rec=dict(self.receipts[0]);rec["authority"]="PASS"
        self.assertEqual(self.append(receipts=[rec,self.receipts[1]])["classification"],
                         "541_INVALID_TRANSPORT_RECEIPT_HOLD")

    def test_12_source_byte_fork(self):
        with self.assertRaisesRegex(Quarantine,"541_NETWORK_GIT_BYTE_FORK"):
            check_acquisition(self.targets[0],self.obs[0],b"DIFFERENT BYTES")

    def test_13_tls_proof_missing(self):
        o=dataclasses.replace(self.obs[0],transport_verified=False)
        with self.assertRaisesRegex(Quarantine,"541_UNVERIFIED_TLS_OBSERVATION"):
            check_acquisition(self.targets[0],o,self.raw[PATHS[0]])

    def test_14_tls_leaf_missing(self):
        o=dataclasses.replace(self.obs[0],leaf_der_sha256="")
        with self.assertRaises(Quarantine):
            check_acquisition(self.targets[0],o,self.raw[PATHS[0]])

    def test_15_wrong_url(self):
        o=dataclasses.replace(self.obs[0],url=self.obs[1].url)
        with self.assertRaises(Quarantine):
            check_acquisition(self.targets[0],o,self.raw[PATHS[0]])

    def test_16_missing_git_source(self):
        with patch("live541.subprocess.run",side_effect=OSError("missing git")):
            with self.assertRaisesRegex(Quarantine,"541_FROZEN_GIT_SOURCE_UNOBSERVED"):
                frozen_git_bytes("/missing",PATHS[0])

    def test_17_bad_git_path(self):
        with self.assertRaises(Quarantine):
            frozen_git_bytes(".", "../aether/540/README.md")

    def test_18_frozen_inputs_before_network(self):
        with patch("live541.frozen_git_bytes", side_effect=lambda repo,p:self.raw[p]):
            result=frozen_targets(".")
        self.assertEqual(result,self.targets)

    def test_19_run_acquires_actual_bytes_mocked(self):
        def mocked_acquire(url,expected_sha256,**kwargs):
            ix=[t["url"] for t in self.targets].index(url)
            self.assertEqual(expected_sha256,self.targets[ix]["sha256"])
            return self.obs[ix],self.raw[PATHS[ix]]
        with patch("live541.frozen_targets",return_value=self.targets):
            with patch("live541.acquire",side_effect=mocked_acquire):
                r=run_live(".",self.path)
        self.assertEqual(r["classification"],"LIVE_TLS_SOURCE_PARITY_NOT_CUSTODY_HOLD")
        self.assert_hold(r)
        self.assertEqual(len(r["observations"]),2)
        self.assertEqual(self.ledger.inspect()["records"],1)

    def test_20_live_network_failure_keeps_hold(self):
        with patch("live541.frozen_targets",return_value=self.targets):
            with patch("live541.acquire",side_effect=Quarantine("540_TLS_OR_NETWORK_UNOBSERVED_HOLD")):
                r=run_live(".",self.path)
        self.assertEqual(r["classification"],"540_TLS_OR_NETWORK_UNOBSERVED_HOLD")
        self.assert_hold(r)
        self.assertEqual(self.ledger.inspect()["records"],0)

    def test_21_second_readback_fork_nonconsuming(self):
        def mocked_acquire(url,expected_sha256,**kwargs):
            i=[t["url"] for t in self.targets].index(url)
            if i==1:
                return self.obs[i],b"FORKED BYTES"
            return self.obs[i],self.raw[PATHS[i]]
        with patch("live541.frozen_targets",return_value=self.targets):
            with patch("live541.acquire",side_effect=mocked_acquire):
                r=run_live(".",self.path)
        self.assertEqual(r["classification"],"541_NETWORK_GIT_BYTE_FORK_HOLD")
        self.assertEqual(self.ledger.inspect()["records"],0)

    def test_22_truncated_journal(self):
        self.append()
        self.path.write_bytes(self.path.read_bytes()[:-1])
        self.assertEqual(self.ledger.inspect()["classification"],"TRUNCATED_541_RECEIPT_JOURNAL_HOLD")

    def test_23_corrupted_journal(self):
        self.path.write_bytes(b"bad\n")
        self.assertEqual(self.ledger.inspect()["classification"],"CORRUPTED_541_RECEIPT_JOURNAL_HOLD")

    def test_24_tampered_digest(self):
        self.append()
        row=json.loads(self.path.read_text());row["digest"]=sha(b"tamper")
        self.path.write_bytes(canonical(row)+b"\n")
        self.assertEqual(self.ledger.inspect()["classification"],"541_DIGEST_FORK_HOLD")

    def test_25_nonrepair(self):
        self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
        r=self.append()
        self.assertEqual(r["classification"],"CORRUPTED_541_RECEIPT_JOURNAL_HOLD")
        self.assertEqual(self.path.read_bytes(),before)

    def test_26_missing_storage(self):
        x=TransportLedger(self.path.parent/"missing"/"receipt.jsonl")
        self.assertEqual(x.inspect()["classification"],"541_STORAGE_OR_INPUT_HOLD")

    def test_27_deterministic_restart(self):
        self.append()
        self.assertEqual(self.ledger.inspect(),TransportLedger(self.path).inspect())

    def test_28_two_process_one_use(self):
        ctx=multiprocessing.get_context("fork");q=ctx.Queue()
        h0=self.ledger.inspect()["head"]
        a=ctx.Process(target=race,args=(self.ledger,self.receipts,self.nonce,h0,q))
        b=ctx.Process(target=race,args=(self.ledger,self.receipts,self.nonce,h0,q))
        a.start();b.start();a.join(10);b.join(10)
        self.assertEqual((a.exitcode,b.exitcode),(0,0))
        self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
                         {"LIVE_TLS_SOURCE_PARITY_NOT_CUSTODY_HOLD","STALE_541_EXPECTED_HEAD_HOLD"})
        self.assertEqual(self.ledger.inspect()["records"],1)

    def test_29_rollback_detected_with_expected_head(self):
        first=self.append()
        self.path.write_bytes(b"")
        self.assertEqual(self.ledger.inspect(expected_head=first["head"])["classification"],
                         "STALE_541_EXPECTED_HEAD_HOLD")

    def test_30_local_consistent_rollback_not_prevented(self):
        self.append()
        self.path.write_bytes(b"")
        self.assertEqual(self.ledger.inspect()["classification"],"LOCAL_541_REPLAY_HOLD")
        self.assert_hold(self.ledger.inspect())

if __name__ == "__main__":
    unittest.main()
