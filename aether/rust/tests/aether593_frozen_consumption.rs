// Synthetic historical receipts and signing keys. Local persistence is not custody.
mod consumption_tests {
    include!("aether591_runner_highwater.rs");
    use aether_evidence::{
        frozen_consumption_593::{self as consume_gate, GENESIS as LOCAL_GENESIS},
        frozen_custodian_592::{
            Enrollment, SignedEnrollment, Policy as EnrollmentPolicy, SCHEMA as ENROLL_SCHEMA,
        },
    };
    fn enrollment_signer()->SigningKey{SigningKey::from_slice(&[92u8;32]).unwrap()}
    fn enrollment_jwk()->PublicJwk {
        let s=enrollment_signer();let p=s.verifying_key().to_encoded_point(false);
        let b=p.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    struct Pair {
        ha:PathBuf,hb:PathBuf,ea:PathBuf,eb:PathBuf,
        policy:EnrollmentPolicy,journal:PathBuf,
    }
    fn prepared(f:&Fixture)->Pair {
        let ha=f.dir.join("593-highwater-a.json");
        let hb=f.dir.join("593-highwater-b.json");
        let ea=f.dir.join("593-enrollment-a.json");
        let eb=f.dir.join("593-enrollment-b.json");
        let journal=f.dir.join("593-consumption.jsonl");
        let signed_highwater=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ha,&signed_highwater).unwrap();
        fs::write(&hb,&signed_highwater).unwrap();
        let record=Enrollment{
            schema:ENROLL_SCHEMA.into(),
            custodian_id:f.policy.expected_custodian_id.clone(),
            custodian_control_root:f.policy.expected_custodian_control_root.clone(),
            custodian_key_sha256:f.policy.pinned_custodian_key_sha256.clone(),
            frozen_highwater_bytes_sha256:sha256_hex(&signed_highwater),
            previous_enrollment_sha256:"b".repeat(64),
            epoch:1,enrollment_nonce:"enrollment-593".into(),
        };
        let sig:Signature=enrollment_signer().sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment{
            record:record.clone(),signature_hex:hex::encode(sig.to_bytes()),
        };
        let enrollment=serde_json::to_vec(&signed).unwrap();
        fs::write(&ea,&enrollment).unwrap();
        fs::write(&eb,&enrollment).unwrap();
        let authority=enrollment_jwk();
        let policy=EnrollmentPolicy{
            pinned_authority_key_sha256:sha256_hex(&serde_json::to_vec(&authority).unwrap()),
            authority_key:authority,
            pinned_enrollment_sha256:aether_evidence::frozen_custodian_592::enrollment_hash(&record).unwrap(),
            pinned_previous_enrollment_sha256:record.previous_enrollment_sha256,
            expected_epoch:1,expected_nonce:record.enrollment_nonce,
            consumed_nonces:vec![],
            pinned_highwater_bytes_sha256:sha256_hex(&signed_highwater),
        };
        Pair{ha,hb,ea,eb,policy,journal}
    }
    fn consume_593(f:&Fixture,d:&Pair,nonce:&str,prior:&str,used:&[String])->consume_gate::Verdict{
        consume_gate::consume(&f.journal,&d.ha,&d.hb,&d.ea,&d.eb,&f.policy,
            &d.policy,nonce,used,&d.journal,prior)
    }
    fn reject_593(v:consume_gate::Verdict,needle:&str){
        assert!(!v.documentary_consistent&&!v.consumed,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(needle)),"{:?}",v.reasons);
        assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn verified_frozen_readback_consumes_once_and_stays_hold(){
        let f=fixture();let d=prepared(&f);
        let v=consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]);
        assert!(v.documentary_consistent&&v.consumed,"{:?}",v.reasons);
        assert_eq!(consume_gate::inspect(&d.journal).unwrap().0,1);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn second_session_challenge_replay_refused_593(){
        let f=fixture();let d=prepared(&f);
        let first=consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]);
        assert!(first.consumed);
        reject_593(consume_593(&f,&d,"fresh-challenge-593",
            first.local_tip_sha256.as_deref().unwrap(),&[]),
            "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    #[test]fn second_session_enrollment_replay_refused_593(){
        let f=fixture();let d=prepared(&f);
        let first=consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]);
        assert!(first.consumed);
        reject_593(consume_593(&f,&d,"new-challenge-593",
            first.local_tip_sha256.as_deref().unwrap(),&[]),
            "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    #[test]fn stale_predecessor_refused_593(){
        let f=fixture();let d=prepared(&f);
        assert!(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]).consumed);
        reject_593(consume_593(&f,&d,"new-challenge",LOCAL_GENESIS,&[]),
            "PRIOR_TIP_MISMATCH");
    }
    #[test]fn external_consumed_nonce_refused_593(){
        let f=fixture();let d=prepared(&f);
        reject_593(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,
            &["fresh-challenge-593".into()]),"CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    #[test]fn enrollment_nonce_collision_refused_593(){
        let f=fixture();let d=prepared(&f);
        reject_593(consume_593(&f,&d,&d.policy.expected_nonce,LOCAL_GENESIS,&[]),
            "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
    }
    #[test]fn altered_second_highwater_copy_refused_593(){
        let f=fixture();let d=prepared(&f);
        fs::write(&d.hb,b"altered").unwrap();
        reject_593(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]),
            "FROZEN_592_FAILED:FROZEN_HIGHWATER_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn forged_second_enrollment_copy_refused_593(){
        let f=fixture();let d=prepared(&f);
        fs::write(&d.eb,b"altered").unwrap();
        reject_593(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]),
            "FROZEN_592_FAILED:FROZEN_ENROLLMENT_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn historical_journal_rollback_refused_593(){
        let f=fixture();let d=prepared(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_593(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]),
            "FROZEN_592_FAILED:HIGHWATER_591:CROSS_RUNNER_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn torn_local_journal_refused_593(){
        let f=fixture();let d=prepared(&f);
        assert!(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]).consumed);
        use std::io::Write;
        let mut file=fs::OpenOptions::new().append(true).open(&d.journal).unwrap();
        file.write_all(b"torn").unwrap();
        reject_593(consume_593(&f,&d,"new-challenge",LOCAL_GENESIS,&[]),
            "JOURNAL_TORN_TAIL");
    }
    #[test]fn corrupt_hash_chain_refused_593(){
        let f=fixture();let d=prepared(&f);
        assert!(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]).consumed);
        let altered=fs::read_to_string(&d.journal).unwrap()
            .replace("fresh-challenge-593","forged-challenge-593");
        fs::write(&d.journal,altered).unwrap();
        reject_593(consume_593(&f,&d,"new-challenge",LOCAL_GENESIS,&[]),
            "JOURNAL_CHAIN_CORRUPTION");
    }
    #[test]fn competing_writer_lock_refused_593(){
        let f=fixture();let d=prepared(&f);
        fs::write(d.journal.with_extension("aether593.lock"),b"another-writer").unwrap();
        reject_593(consume_593(&f,&d,"fresh-challenge-593",LOCAL_GENESIS,&[]),
            "WRITER_LOCK_UNAVAILABLE");
    }
    #[test]fn wrong_initial_tip_refused_593(){
        let f=fixture();let d=prepared(&f);
        reject_593(consume_593(&f,&d,"fresh-challenge-593",&"f".repeat(64),&[]),
            "PRIOR_TIP_MISMATCH");
        assert!(!d.journal.exists());
    }
}
