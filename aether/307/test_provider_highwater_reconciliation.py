import base64,json,sqlite3,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from provider_highwater_reconciliation import qualify,record,audit,canon,sha,digest
from owner_bound_ledger import snapshot,targets
from remote_witness_acquisition import HIGHWATER

class Phase307(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.db=Path(t.name)/"journal.sqlite"
        self.version="v-307"
        self.owner="123456789012"
        self.until="2031-02-01T00:00:00Z"
        self.scope={"schema":"AETHER-307/provider-scope-v1","region":"us-east-1",
                    "bucket":"archive-vault","key":"immutable/head.json","version":self.version,
                    "expected_owner":self.owner,"source_head_sha256":"a"*64,
                    "witness_head_sha256":"b"*64,"witness_seq":1,
                    "highwater_raw_sha256":"c"*64,
                    "minimum_retain_until":"2030-01-01T00:00:00Z"}
        self.mapping={}
        for kind,method,path,query in targets(self.scope["bucket"],self.scope["key"],self.version):
            name=path+"?"+"&".join(k+"="+v for k,v in sorted(query.items()))
            if kind=="HEAD":
                value=b"";headers={"x-amz-version-id":self.version,
                    "x-amz-object-lock-mode":"COMPLIANCE",
                    "x-amz-object-lock-retain-until-date":self.until}
            elif kind=="RETENTION":
                value=("<Retention><Mode>COMPLIANCE</Mode><RetainUntilDate>"+
                       self.until+"</RetainUntilDate></Retention>").encode();headers={}
            elif kind=="VERSIONING":
                value=b"<VersioningConfiguration><Status>Enabled</Status></VersioningConfiguration>";headers={}
            else:
                value=b"<ObjectLockConfiguration><ObjectLockEnabled>Enabled</ObjectLockEnabled></ObjectLockConfiguration>";headers={}
            self.mapping[(method,name)]=(200,headers,value)
        self.first=self.snapshot()
        self.second=self.snapshot()
        key=Ed25519PrivateKey.generate()
        pub=key.public_key().public_bytes(serialization.Encoding.PEM,
                         serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.packet={"challenge":{"nonce":"challenge-307-unique",
                    "source_head_sha256":self.scope["source_head_sha256"]}}
        self.config={"expected_witness_head":self.scope["witness_head_sha256"],
                     "expected_witness_seq":1,
                     "highwater_key":{"controller_id":"provider-archive-307","public_key_pem":pub}}
        self.claim={"schema":HIGHWATER,"controller_id":"provider-archive-307",
                    "witness_sequence":1,"witness_head_sha256":self.scope["witness_head_sha256"],
                    "packet_sha256":sha(self.packet),"challenge_nonce":"challenge-307-unique",
                    "source_head_sha256":self.scope["source_head_sha256"],
                    "receipt_nonce":"receipt-highwater-307"}
        self.claim["signature_b64"]=base64.b64encode(key.sign(canon(self.claim))).decode()
        self.raw=canon(self.claim)
        self.config["highwater_receipt_sha256"]=digest(self.raw)
        self.scope["highwater_raw_sha256"]=digest(self.raw)
    def snapshot(self):
        return snapshot(self.scope["region"],self.scope["bucket"],self.scope["key"],
                        self.version,self.owner,"AKIDTEST","SECRETTEST","",
                        "20261128T143000Z",lambda method,host,path,headers:self.mapping[(method,path)])
    def commit(self,nonce="capture-307-first"):
        return record(self.db,self.scope,self.first,self.second,self.raw,self.config,self.packet,nonce)
    def test_owner_bound_provider_and_highwater(self):
        result=self.commit()
        self.assertTrue(result["metadata_consistent"])
        self.assertFalse(result["independent_external_custody_verified"])
    def test_read_only_audit(self):
        self.commit()
        self.assertEqual(audit(self.db)["records"],1)
    def test_two_commits(self):
        self.commit();self.commit("capture-307-second")
        self.assertEqual(audit(self.db)["records"],2)
    def test_replay(self):
        self.commit()
        with self.assertRaisesRegex(ValueError,"NONCE_REPLAY"):self.commit()
    def test_owner_substitution(self):
        self.scope["expected_owner"]="000000000000"
        with self.assertRaisesRegex(ValueError,"PROVIDER_SCOPE_DIVERGENCE"):self.commit()
    def test_version_substitution(self):
        self.scope["version"]="v-substituted"
        with self.assertRaisesRegex(ValueError,"PROVIDER_SCOPE_DIVERGENCE"):self.commit()
    def test_object_key_substitution(self):
        self.scope["key"]="other"
        with self.assertRaisesRegex(ValueError,"PROVIDER_KEY_SUBSTITUTED"):self.commit()
    def test_highwater_modified(self):
        self.raw=b"replaced"
        with self.assertRaisesRegex(ValueError,"HIGHWATER_RAW_PIN_CONFLICT"):self.commit()
    def test_witness_head_changed(self):
        self.scope["witness_head_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"HIGHWATER_WITNESS_HEAD_CONFLICT"):self.commit()
    def test_early_retention_rejected(self):
        self.scope["minimum_retain_until"]="2035-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"RETENTION_BELOW_MINIMUM"):self.commit()
    def test_retention_header_conflict(self):
        self.second["records"][2]["parsed"]["mode"]="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"PROVIDER_METADATA_SUBSTITUTED"):self.commit()
    def test_provider_raw_body_corruption(self):
        self.first["records"][1]["response_raw_b64"]=base64.b64encode(b"tamper").decode()
        with self.assertRaisesRegex(ValueError,"PROVIDER_RAW_BODY_SUBSTITUTED"):self.commit()
    def test_provider_dangerous_header(self):
        self.first["records"][0]["response_headers"]["authorization"]="BAD"
        with self.assertRaisesRegex(ValueError,"UNSAFE_RESPONSE_HEADER"):self.commit()
    def test_provider_second_window_changed(self):
        self.second["records"][2]["parsed"]["until"]="2040-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"PROVIDER_METADATA_SUBSTITUTED"):self.commit()
    def test_historical_pin_mismatch(self):
        self.commit()
        self.assertIn("EXTERNAL_HIGHWATER_REWRITTEN",
                      audit(self.db,1,"f"*64)["reasons"])
    def test_historical_row_removed(self):
        head=self.commit()["head_sha256"]
        with sqlite3.connect(self.db) as db:db.execute("DELETE FROM qualification")
        self.assertIn("EXTERNAL_HIGHWATER_REMOVED",
                      audit(self.db,1,head)["reasons"])
    def test_historical_head_tamper(self):
        self.commit()
        with sqlite3.connect(self.db) as db:db.execute("UPDATE qualification SET head=?",("f"*64,))
        self.assertIn("MANIFEST_CHANGED",audit(self.db)["reasons"])
    def test_no_physical_act(self):
        self.assertFalse(self.commit()["physical_act_allowed"])
if __name__=="__main__":unittest.main()
