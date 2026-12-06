// AETHER-602: synthetic P-256 fixture and durable local journal qualification.
mod witness_602_tests {
    include!("aether600_acquisition_highwater.rs");
    use aether_evidence::{
        frozen_acquisition_readback_601::{
            self as readback_601, Enrollment, SignedEnrollment,
            Policy as EnrollmentPolicy, SCHEMA as ENROLLMENT_SCHEMA,
        },
        witness_consumption_602::{self as consumption_602, GENESIS as LOCAL_GENESIS},
    };
    fn enrollment_signer_602()->SigningKey{
        SigningKey::from_slice(&[101u8;32]).unwrap()
    }
    fn enrollment_key_602()->PublicJwk{
        let s=enrollment_signer_602();let p=s.verifying_key().to_encoded_point(false);
        let b=p.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),
            y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    struct Inputs602 {
        ha:PathBuf,hb:PathBuf,ea:PathBuf,eb:PathBuf,
        policy:EnrollmentPolicy,journal:PathBuf,
    }
    fn prepared_602(f:&Fixture)->Inputs602 {
        let ha=f.dir.join("602-highwater-a.json");
        let hb=f.dir.join("602-highwater-b.json");
        let ea=f.dir.join("602-enrollment-a.json");
        let eb=f.dir.join("602-enrollment-b.json");
        let journal=f.dir.join("602-consumption.jsonl");
        let highwater=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ha,&highwater).unwrap();
        fs::write(&hb,&highwater).unwrap();
        let record=Enrollment{
            schema:ENROLLMENT_SCHEMA.into(),
            witness_id:f.policy.expected_witness_id.clone(),
            witness_control_root:f.policy.expected_witness_control_root.clone(),
            witness_key_sha256:f.policy.pinned_witness_key_sha256.clone(),
            highwater_bytes_sha256:sha256_hex(&highwater),
            predecessor_enrollment_sha256:"a".repeat(64),
            nonce:"enrollment-602".into(),epoch:1,
        };
        let sig:Signature=enrollment_signer_602()
            .sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment{record:record.clone(),
            signature_hex:hex::encode(sig.to_bytes())};
        let enrollment=serde_json::to_vec(&signed).unwrap();
        fs::write(&ea,&enrollment).unwrap();
        fs::write(&eb,&enrollment).unwrap();
        let key=enrollment_key_602();
        let policy=EnrollmentPolicy{
            pinned_authority_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
            authority_key:key,
            pinned_enrollment_sha256:readback_601::enrollment_hash(&record).unwrap(),
            pinned_predecessor_enrollment_sha256:record.predecessor_enrollment_sha256,
            pinned_highwater_bytes_sha256:sha256_hex(&highwater),
            expected_nonce:record.nonce,consumed_nonces:vec![],expected_epoch:1,
        };
        Inputs602{ha,hb,ea,eb,policy,journal}
    }
    fn consume_602(f:&Fixture,i:&Inputs602,nonce:&str,prior:&str,
        used:&[String])->consumption_602::Verdict{
        consumption_602::consume(&f.journal,&i.ha,&i.hb,&i.ea,&i.eb,
            &f.policy,&i.policy,nonce,used,&i.journal,prior)
    }
    fn refuse_602(v:consumption_602::Verdict,reason:&str){
        assert!(!v.documentary_consistent&&!v.consumed,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(reason)),"{:?}",v.reasons);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.physical_act_allowed&&!v.may_recover);
    }
    #[test]fn first_consumption_documentary_only_602(){
        let f=fixture();let i=prepared_602(&f);
        let v=consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]);
        assert!(v.documentary_consistent&&v.consumed,"{:?}",v.reasons);
        assert_eq!(consumption_602::inspect(&i.journal).unwrap().0,1);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn repeated_challenge_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        let first=consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]);
        assert!(first.consumed);
        refuse_602(consume_602(&f,&i,"challenge-602",
            first.local_tip_sha256.as_deref().unwrap(),&[]),
            "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    #[test]fn repeated_enrollment_with_fresh_challenge_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        let first=consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]);
        assert!(first.consumed);
        refuse_602(consume_602(&f,&i,"fresh-602",
            first.local_tip_sha256.as_deref().unwrap(),&[]),
            "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    #[test]fn stale_predecessor_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        assert!(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]).consumed);
        refuse_602(consume_602(&f,&i,"fresh-602",LOCAL_GENESIS,&[]),
            "PRIOR_HEAD_MISMATCH");
    }
    #[test]fn externally_consumed_challenge_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        refuse_602(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,
            &["challenge-602".into()]),"CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    #[test]fn enrollment_nonce_collision_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        refuse_602(consume_602(&f,&i,&i.policy.expected_nonce,LOCAL_GENESIS,&[]),
            "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    #[test]fn second_highwater_copy_substitution_refused_602(){
        let f=fixture();let i=prepared_602(&f);fs::write(&i.hb,b"altered").unwrap();
        refuse_602(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]),
            "READBACK_601_FAILED:HIGHWATER_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn second_enrollment_copy_substitution_refused_602(){
        let f=fixture();let i=prepared_602(&f);fs::write(&i.eb,b"altered").unwrap();
        refuse_602(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]),
            "READBACK_601_FAILED:ENROLLMENT_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn historical_acquisition_rollback_refused_602(){
        let f=fixture();let i=prepared_602(&f);fs::remove_file(&f.journal).unwrap();
        refuse_602(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]),
            "READBACK_601_FAILED:HIGHWATER_600:ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn torn_local_journal_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        assert!(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]).consumed);
        use std::io::Write;
        let mut out=fs::OpenOptions::new().append(true).open(&i.journal).unwrap();
        out.write_all(b"torn").unwrap();
        refuse_602(consume_602(&f,&i,"fresh-602",LOCAL_GENESIS,&[]),"JOURNAL_TORN_TAIL");
    }
    #[test]fn corrupted_local_history_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        assert!(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]).consumed);
        let modified=fs::read_to_string(&i.journal).unwrap()
            .replace("challenge-602","forged-602");
        fs::write(&i.journal,modified).unwrap();
        refuse_602(consume_602(&f,&i,"fresh-602",LOCAL_GENESIS,&[]),
            "JOURNAL_CHAIN_CORRUPTION");
    }
    #[test]fn competing_writer_lock_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        fs::write(i.journal.with_extension("aether602.lock"),b"locked").unwrap();
        refuse_602(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]),
            "WRITER_LOCK_UNAVAILABLE");
    }
    #[test]fn overcapacity_journal_refused_602(){
        let f=fixture();let i=prepared_602(&f);
        fs::write(&i.journal,vec![b'x';1_048_577]).unwrap();
        refuse_602(consume_602(&f,&i,"challenge-602",LOCAL_GENESIS,&[]),
            "JOURNAL_CAPACITY_EXCEEDED");
    }
    #[test]fn wrong_initial_tip_refused_without_write_602(){
        let f=fixture();let i=prepared_602(&f);
        refuse_602(consume_602(&f,&i,"challenge-602",&"f".repeat(64),&[]),
            "PRIOR_HEAD_MISMATCH");
        assert!(!i.journal.exists());
    }
}
