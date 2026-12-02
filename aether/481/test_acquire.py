import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from acquire import Admission,acquire,consume_nonce
from transport import EndpointPin,Challenge,canonical

def h(s):return hashlib.sha256(s.encode()).hexdigest()

class AcquisitionQualification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory=Path(self.tmp.name)
        self.key=Ed25519PrivateKey.generate()
        self.pin=EndpointPin("https://keeper.example.org/readback","keeper.example.org",
            "keeper-a","key-a",self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),h("enroll"))
        self.challenge=Challenge(15633242795,h("original"),h("head"),"n"*32,4)
        self.admission=Admission(self.pin,self.challenge,self.directory,True)
    def response(self,**changes):
        payload={"protocol":"AETHER-479-v1","custodian":self.pin.custodian,
            "domain":self.pin.domain,"key_id":self.pin.key_id,
            "enrollment_sha256":self.pin.enrollment_sha256,
            "artifact_id":self.challenge.artifact_id,
            "original_zip_sha256":self.challenge.original_zip_sha256,
            "frozen_head_sha256":self.challenge.frozen_head_sha256,
            "nonce":self.challenge.nonce,"epoch":4}
        payload.update(changes)
        sig=self.key.sign(canonical(payload))
        return (200,{"Content-Type":"application/json"},
            json.dumps({"claim":payload,"signature_hex":sig.hex()}).encode())
    def run_case(self,admission=None,fetcher=None,expected=None):
        r=acquire(self.admission if admission is None else admission,
             fetcher=(lambda request:self.response()) if fetcher is None else fetcher)
        self.assertEqual(r["authority"],"HOLD")
        self.assertEqual(r["accepted_witnesses"],0)
        for f in ("external_storage_independently_verified",
                  "external_custodian_independently_verified",
                  "original_archive_bytes_acquired","recovery_authorized",
                  "historical_repair_authorized"):
            self.assertFalse(r[f])
        if expected:self.assertEqual(r["classification"],expected)
        return r
    def test_01_signed_success_still_hold(self):
        self.run_case(expected="SIGNED_HTTPS_READBACK_CUSTODY_UNPROVEN_HOLD")
    def test_02_network_disabled(self):
        self.run_case(admission=dataclasses.replace(self.admission,enabled=False),
            expected="NETWORK_DISABLED_HOLD")
    def test_03_replayed_nonce(self):
        self.run_case()
        self.run_case(expected="NONCE_ALREADY_CONSUMED_HOLD")
    def test_04_failed_fetch_spends_nonce(self):
        def fail(_):raise OSError("unavailable")
        self.run_case(fetcher=fail,expected="REMOTE_READBACK_FAILED_NONCE_SPENT_HOLD")
        self.run_case(expected="NONCE_ALREADY_CONSUMED_HOLD")
    def test_05_invalid_url_no_reservation(self):
        x=dataclasses.replace(self.pin,url="http://keeper.example.org/readback")
        self.run_case(admission=dataclasses.replace(self.admission,pin=x),
            expected="INVALID_ENDPOINT_OR_NONCE_HOLD")
        self.assertEqual(list(self.directory.iterdir()),[])
    def test_06_bad_nonce(self):
        ch=dataclasses.replace(self.challenge,nonce="short")
        self.run_case(admission=dataclasses.replace(self.admission,challenge=ch),
            expected="INVALID_ENDPOINT_OR_NONCE_HOLD")
    def test_07_missing_nonce_directory(self):
        x=dataclasses.replace(self.admission,receipt_directory=self.directory/"missing")
        self.run_case(admission=x,expected="NONCE_STORE_UNAVAILABLE_HOLD")
    def test_08_wrong_nonce_signed(self):
        self.run_case(fetcher=lambda req:self.response(nonce="x"*32),
            expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_09_wrong_head_signed(self):
        self.run_case(fetcher=lambda req:self.response(frozen_head_sha256=h("fork")),
            expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_10_wrong_original_signed(self):
        self.run_case(fetcher=lambda req:self.response(original_zip_sha256=h("fork")),
            expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_11_rollback_epoch(self):
        self.run_case(fetcher=lambda req:self.response(epoch=3),
            expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_12_forged_signature(self):
        def corrupt(req):
            status,headers,body=self.response()
            obj=json.loads(body)
            obj["signature_hex"]="00"*64
            return (status,headers,json.dumps(obj).encode())
        self.run_case(fetcher=corrupt,expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_13_redirect(self):
        self.run_case(fetcher=lambda req:(302,{"Location":"https://evil.example"},b""),
            expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_14_response_oversize(self):
        self.run_case(fetcher=lambda req:(200,{"Content-Type":"application/json"},b"x"*20000),
            expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_15_distinct_nonce_per_attempt(self):
        self.run_case()
        updated=dataclasses.replace(self.challenge,nonce="m"*32)
        self.run_case(admission=dataclasses.replace(self.admission,challenge=updated),
            fetcher=lambda req:self.response(nonce="m"*32),
            expected="SIGNED_HTTPS_READBACK_CUSTODY_UNPROVEN_HOLD")
    def test_16_different_custodian_replay_key(self):
        self.run_case()
        c=dataclasses.replace(self.pin,custodian="other")
        self.run_case(admission=dataclasses.replace(self.admission,pin=c),
            expected="SIGNED_READBACK_REFUSED_NONCE_SPENT_HOLD")
    def test_17_nonce_receipt_content(self):
        result=self.run_case()
        self.assertEqual((self.directory/(result["nonce_receipt_sha256"]+".spent")).read_text(),
                         result["nonce_receipt_sha256"]+"\n")
    def test_18_no_overwrite(self):
        self.run_case()
        before={p.name:p.read_bytes() for p in self.directory.iterdir()}
        self.run_case(expected="NONCE_ALREADY_CONSUMED_HOLD")
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.directory.iterdir()})
    def test_19_invalid_admission(self):
        self.assertEqual(acquire(None)["classification"],"INVALID_ADMISSION_HOLD")
    def test_20_direct_consumption_exclusive(self):
        first=consume_nonce(self.directory,"keeper-a",1,"q"*32)
        second=consume_nonce(self.directory,"keeper-a",1,"q"*32)
        self.assertIsNone(first[1])
        self.assertEqual(second[1],"NONCE_ALREADY_CONSUMED_HOLD")

if __name__=="__main__":unittest.main()
