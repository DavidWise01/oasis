import dataclasses,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from convergence import Custodian,TipReceipt,canonical,qualify,ZERO
from journal import digest,Ticket

def h(v):return hashlib.sha256(v.encode()).hexdigest()
ZIP=h("original-archive");FROZEN=h("frozen-history")
def journal(orphan=False):
    ticket=Ticket("challenge-000000001",ZIP,FROZEN,h("signed-receipt"))
    previous=ZERO
    rows=[]
    for kind in (["PREPARE"] if orphan else ["PREPARE","COMMIT"]):
        body={"index":len(rows),"previous":previous,"kind":kind,"ticket":ticket.payload()}
        row=dict(body,digest=digest(body))
        rows.append(row);previous=row["digest"]
    return b"".join(canonical(row)+b"\n" for row in rows),previous

class ConvergenceTests(unittest.TestCase):
    def setUp(self):
        self.raw,self.tip=journal()
        self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
        self.custodians=[];self.challenges={}
        for i,key in enumerate(self.keys):
            c=Custodian("keeper-"+str(i),"custody-"+str(i)+".example","key-"+str(i),
              key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
            self.custodians.append(dataclasses.replace(c,enrollment_sha256=c.enrollment()))
            self.challenges[c.identity]={
              "session-A-"+str(i)+"-12345":"nonce-A-"+str(i)+"-abcdefghijklmnopqrst",
              "session-B-"+str(i)+"-12345":"nonce-B-"+str(i)+"-abcdefghijklmnopqrst"}
        self.receipts=[self.receipt(i,s,n) for i in range(2)
            for s,n in self.challenges["keeper-"+str(i)].items()]
    def receipt(self,i,session,nonce,**changes):
        c=self.custodians[i]
        r=TipReceipt(c.identity,c.domain,c.key_id,15633242795,ZIP,FROZEN,
           self.tip,2,1,session,nonce,b"")
        r=dataclasses.replace(r,**changes)
        return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
    def check(self,code="DUAL_SIGNED_TIP_PARITY_CUSTODY_UNPROVEN_HOLD",
              raw=None,custodians=None,challenges=None,receipts=None,**kwargs):
        result=qualify(self.raw if raw is None else raw,
          self.custodians if custodians is None else custodians,
          self.challenges if challenges is None else challenges,
          self.receipts if receipts is None else receipts,
          artifact_id=15633242795,original_zip_sha256=ZIP,
          frozen_head_sha256=FROZEN,**kwargs)
        self.assertEqual(result["classification"],code)
        self.assertEqual(result["authority"],"HOLD")
        self.assertEqual(result["accepted_witnesses"],0)
        self.assertEqual(result["actual_independent_custodians"],0)
        self.assertFalse(result["external_receipt_readback_verified"])
        self.assertFalse(result["recovery_authorized"])
        self.assertFalse(result["historical_repair_authorized"])
        return result
    def test_01_four_signed_receipts(self):self.assertEqual(self.check()["verified_receipts"],4)
    def test_02_local_tip_preserved(self):self.assertEqual(self.check()["local_tip"],self.tip)
    def test_03_claimed_prior_tip_match(self):self.check(claimed_prior_tip=self.tip)
    def test_04_claimed_prior_tip_fork(self):
        self.check("EXTERNALLY_CLAIMED_PRIOR_TIP_FORK_HOLD",claimed_prior_tip=h("other"))
    def test_05_orphaned_prepare_quarantine(self):
        raw,_=journal(orphan=True)
        self.check("ORPHANED_PREPARE_RECOVERY_REFUSED_HOLD",raw=raw)
    def test_06_truncated_line(self):
        self.check("LOCAL_INTERRUPTED_LINE_QUARANTINE_HOLD",raw=self.raw[:-2])
    def test_07_deleted_history_with_pinned_tip(self):
        self.check("EXTERNALLY_CLAIMED_PRIOR_TIP_FORK_HOLD",raw=b"",claimed_prior_tip=self.tip)
    def test_08_deleted_history_without_pin_still_split(self):
        self.check("SIGNED_SPLIT_HISTORY_QUARANTINE_HOLD",raw=b"")
    def test_09_corrupt_json(self):
        self.check("LOCAL_MALFORMED_RECORD_QUARANTINE_HOLD",raw=b"{bad}\n")
    def test_10_missing_keeper(self):
        self.check("TWO_CUSTODIANS_REQUIRED_HOLD",custodians=self.custodians[:1])
    def test_11_cloned_public_key(self):
        c=dataclasses.replace(self.custodians[1],
            public_key=self.custodians[0].public_key,enrollment_sha256="")
        c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
        self.check("CLONED_CUSTODIAN_OR_KEY_HOLD",custodians=[self.custodians[0],c])
    def test_12_cloned_domain(self):
        c=dataclasses.replace(self.custodians[1],
            domain=self.custodians[0].domain,enrollment_sha256="")
        c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
        self.check("CLONED_CUSTODIAN_OR_KEY_HOLD",custodians=[self.custodians[0],c])
    def test_13_bad_enrollment(self):
        c=dataclasses.replace(self.custodians[0],enrollment_sha256=h("invalid"))
        self.check("INVALID_CUSTODIAN_ENROLLMENT_HOLD",custodians=[c,self.custodians[1]])
    def test_14_missing_challenge_session(self):
        c={k:dict(v) for k,v in self.challenges.items()}
        c["keeper-0"].pop(next(iter(c["keeper-0"])))
        self.check("TWO_SESSIONS_PER_CUSTODIAN_REQUIRED_HOLD",challenges=c)
    def test_15_reused_nonce(self):
        c={k:dict(v) for k,v in self.challenges.items()}
        first=next(iter(c["keeper-0"].values()))
        second=next(iter(c["keeper-1"]))
        c["keeper-1"][second]=first
        self.check("CHALLENGE_REPLAY_OR_INVALID_NONCE_HOLD",challenges=c)
    def test_16_missing_signed_response(self):
        self.check("MISSING_SIGNED_SESSIONS_HOLD",receipts=self.receipts[:-1])
    def test_17_duplicate_signed_session(self):
        self.check("DUPLICATE_SIGNED_SESSION_HOLD",receipts=[*self.receipts,self.receipts[0]])
    def test_18_forged_signature(self):
        r=dataclasses.replace(self.receipts[0],signature=b"fake")
        self.check("INVALID_SIGNATURE_HOLD",receipts=[r,*self.receipts[1:]])
    def test_19_original_archive_substituted(self):
        r=self.receipt(0,*next(iter(self.challenges["keeper-0"].items())),
                       original_zip_sha256=h("fork"))
        self.check("ORIGINAL_ARCHIVE_ANCESTRY_FORK_HOLD",receipts=[r,*self.receipts[1:]])
    def test_20_frozen_head_substituted(self):
        r=self.receipt(0,*next(iter(self.challenges["keeper-0"].items())),
                       frozen_head_sha256=h("fork"))
        self.check("ORIGINAL_ARCHIVE_ANCESTRY_FORK_HOLD",receipts=[r,*self.receipts[1:]])
    def test_21_signed_tip_conflict(self):
        r=self.receipt(1,*list(self.challenges["keeper-1"].items())[1],journal_tip=h("fork"))
        result=self.check("SIGNED_SPLIT_HISTORY_QUARANTINE_HOLD",
             receipts=[*self.receipts[:3],r])
        self.assertTrue(result["conflicts"])
    def test_22_signed_order_conflict(self):
        r=self.receipt(1,*list(self.challenges["keeper-1"].items())[1],commits=2)
        self.check("SIGNED_SPLIT_HISTORY_QUARANTINE_HOLD",receipts=[*self.receipts[:3],r])
    def test_23_old_nonce_replay(self):
        r=self.receipt(1,*list(self.challenges["keeper-1"].items())[1],nonce="old-nonce-abcdefghijklmnop")
        self.check("STALE_SESSION_OR_NONCE_HOLD",receipts=[*self.receipts[:3],r])
    def test_24_wrong_key_id(self):
        r=self.receipt(1,*list(self.challenges["keeper-1"].items())[1],key_id="unrecognized")
        self.check("SIGNER_IDENTITY_SUBSTITUTION_HOLD",receipts=[*self.receipts[:3],r])
    def test_25_deterministic(self):self.assertEqual(self.check(),self.check())
    def test_26_bad_original_id(self):
        with self.assertRaises(ValueError):
            qualify(self.raw,self.custodians,self.challenges,self.receipts,
              artifact_id=0,original_zip_sha256=ZIP,frozen_head_sha256=FROZEN)
if __name__=="__main__":unittest.main()
