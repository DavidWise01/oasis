// Preserve AETHER-583's qualified synthetic runner fixture, while testing
// distinct independently signed enrollment documents and persistent receipts.
mod suite {
    include!("aether583_cross_runner.rs");
    use aether_evidence::runner_consumption_584::{
        self as gate, Enrollment, EnrollmentPin, SignedEnrollment,
        ENROLLMENT_SCHEMA, GENESIS as CONSUMPTION_GENESIS,
    };
    fn enroll(f:&Fixture,side:&str,seed:u8)->(SignedEnrollment,EnrollmentPin){
        let (runner,authority)=if side=="A"{(&f.a,92u8)}else{(&f.b,93u8)};
        assert_eq!(authority,seed);
        let public=key(seed);
        let record=Enrollment{
            schema:ENROLLMENT_SCHEMA.into(),
            runner_id:runner.receipt.record.runner_id.clone(),
            runner_key_sha256:sha256_hex(&serde_json::to_vec(&runner.policy.key).unwrap()),
            signing_authority_id:format!("authority-{side}"),
            declared_control_root:runner.receipt.record.control_root.clone(),
            enrollment_nonce:format!("enrollment-nonce-{side}"),
            enrollment_epoch:1,
        };
        let signature:Signature=signing(seed).sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment{
            record:record.clone(),signature_hex:hex::encode(signature.to_bytes()),
        };
        let policy=EnrollmentPin{
            signing_authority_id:record.signing_authority_id.clone(),
            authority_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
            authority_key:public,
            enrolled_record_sha256:gate::enrollment_hash(&record).unwrap(),
            expected_enrollment_nonce:record.enrollment_nonce,
            expected_epoch:1,
        };
        (signed,policy)
    }
    struct Inputs{
        a:SignedEnrollment,b:SignedEnrollment,pa:EnrollmentPin,pb:EnrollmentPin,
    }
    fn prepared(f:&Fixture)->Inputs{
        let (a,pa)=enroll(f,"A",92);
        let (b,pb)=enroll(f,"B",93);
        Inputs{a,b,pa,pb}
    }
    fn consumed_path(f:&Fixture)->PathBuf{f.dir.join("runner-584.jsonl")}
    fn call(f:&Fixture,c:&Inputs,prior:&str)->gate::Verdict{
        let a=Input{journal:&f.journal,acquired_bytes:&f.a.acquired,
            acquisition_report:&f.a.report,highwater_policy:&f.highwater_policy,
            signed_runner:&f.a.receipt,runner_policy:&f.a.policy};
        let b=Input{journal:&f.journal,acquired_bytes:&f.b.acquired,
            acquisition_report:&f.b.report,highwater_policy:&f.highwater_policy,
            signed_runner:&f.b.receipt,runner_policy:&f.b.policy};
        gate::consume(&a,&b,&f.expected,&c.a,&c.b,&c.pa,&c.pb,&consumed_path(f),prior)
    }
    fn refuse(d:gate::Verdict,reason:&str){
        assert!(!d.documentary_consistent&&!d.consumed,"{:?}",d.reasons);
        assert!(d.reasons.iter().any(|x|x.contains(reason)),"{:?}",d.reasons);
        assert!(!d.independent_historical_custody&&!d.physical_act_allowed&&!d.may_recover);
        assert_eq!(d.operational_authority,"HOLD");
    }
    #[test]fn enrolled_dual_runner_synthetic_consumption_is_hold(){
        let f=fixture();let c=prepared(&f);
        let d=call(&f,&c,CONSUMPTION_GENESIS);
        assert!(d.documentary_consistent&&d.consumed,"{:?}",d.reasons);
        assert!(!d.independent_historical_custody);
        assert_eq!(d.operational_authority,"HOLD");
        assert_eq!(gate::inspect(&consumed_path(&f)).unwrap().0,1);
    }
    #[test]fn repeated_enrollment_rejected_across_calls(){
        let f=fixture();let c=prepared(&f);
        let first=call(&f,&c,CONSUMPTION_GENESIS);
        assert!(first.consumed);
        refuse(call(&f,&c,first.receipt_sha256.as_deref().unwrap()),
            "PERSISTENT_RUNNER_OR_ENROLLMENT_REPLAY");
    }
    #[test]fn stale_prior_head_rejected(){
        let f=fixture();let c=prepared(&f);
        assert!(call(&f,&c,CONSUMPTION_GENESIS).consumed);
        refuse(call(&f,&c,CONSUMPTION_GENESIS),"PRIOR_HEAD_PIN_MISMATCH");
    }
    #[test]fn forged_authority_signature_rejected(){
        let f=fixture();let mut c=prepared(&f);
        c.a.signature_hex="00".repeat(64);
        refuse(call(&f,&c,CONSUMPTION_GENESIS),"A:ENROLLMENT_SIGNATURE_INVALID");
        assert!(!consumed_path(&f).exists());
    }
    #[test]fn substituted_enrollment_key_rejected(){
        let f=fixture();let mut c=prepared(&f);
        c.b.record.runner_key_sha256="e".repeat(64);
        refuse(call(&f,&c,CONSUMPTION_GENESIS),"B:ENROLLED_RUNNER_KEY_MISMATCH");
    }
    #[test]fn substituted_enrollment_record_pin_rejected(){
        let f=fixture();let mut c=prepared(&f);
        c.pb.enrolled_record_sha256="c".repeat(64);
        refuse(call(&f,&c,CONSUMPTION_GENESIS),"B:ENROLLMENT_RECORD_PIN_MISMATCH");
    }
    #[test]fn shared_enrollment_authority_rejected(){
        let f=fixture();let mut c=prepared(&f);
        c.pb.authority_key_sha256=c.pa.authority_key_sha256.clone();
        refuse(call(&f,&c,CONSUMPTION_GENESIS),
            "B:ENROLLMENT_AUTHORITY_KEY_PIN_FAILED");
    }
    #[test]fn shared_enrollment_nonce_rejected(){
        let f=fixture();let mut c=prepared(&f);
        c.b.record.enrollment_nonce=c.a.record.enrollment_nonce.clone();
        c.pb.expected_enrollment_nonce=c.b.record.enrollment_nonce.clone();
        c.pb.enrolled_record_sha256=gate::enrollment_hash(&c.b.record).unwrap();
        let sig:Signature=signing(93).sign(&serde_json::to_vec(&c.b.record).unwrap());
        c.b.signature_hex=hex::encode(sig.to_bytes());
        refuse(call(&f,&c,CONSUMPTION_GENESIS),
            "DECLARED_ENROLLMENT_AUTHORITY_OR_NONCE_COLLISION");
    }
    #[test]fn changed_runner_evidence_rejected(){
        let f=fixture();let c=prepared(&f);
        fs::write(&f.b.acquired,b"substituted").unwrap();
        refuse(call(&f,&c,CONSUMPTION_GENESIS),
            "CROSS_RUNNER_QUALIFICATION_FAILED");
    }
    #[test]fn source_journal_rollback_rejected(){
        let f=fixture();let c=prepared(&f);
        fs::remove_file(&f.journal).unwrap();
        refuse(call(&f,&c,CONSUMPTION_GENESIS),
            "CROSS_RUNNER_QUALIFICATION_FAILED");
    }
    #[test]fn torn_consumption_tail_rejected(){
        let f=fixture();let c=prepared(&f);
        assert!(call(&f,&c,CONSUMPTION_GENESIS).consumed);
        use std::io::Write;
        let mut output=fs::OpenOptions::new().append(true).open(consumed_path(&f)).unwrap();
        output.write_all(b"torn").unwrap();
        refuse(call(&f,&c,CONSUMPTION_GENESIS),"RECEIPT_LEDGER_TORN_TAIL");
    }
    #[test]fn tampered_receipt_chain_rejected(){
        let f=fixture();let c=prepared(&f);
        assert!(call(&f,&c,CONSUMPTION_GENESIS).consumed);
        let path=consumed_path(&f);
        let text=fs::read_to_string(&path).unwrap().replace("nonce-A","nonce-X");
        fs::write(&path,text).unwrap();
        refuse(call(&f,&c,CONSUMPTION_GENESIS),"RECEIPT_CHAIN_CORRUPTION");
    }
    #[test]fn preexisting_writer_lock_rejected(){
        let f=fixture();let c=prepared(&f);
        fs::write(consumed_path(&f).with_extension("aether584.lock"),b"other-writer").unwrap();
        refuse(call(&f,&c,CONSUMPTION_GENESIS),"CONSUMPTION_LOCK_UNAVAILABLE");
    }
}
