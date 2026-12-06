// AETHER-599: synthetic P-256 fixtures, locally materialized readback.
// Documentary success is not independent custody.
mod acquisition_599_tests {
    include!("aether597_succession_highwater.rs");
    use aether_evidence::{
        frozen_succession_readback_598::{
            self as readback_598, CustodianEnrollment, SignedEnrollment,
            Policy as EnrollmentPolicy, SCHEMA as ENROLLMENT_SCHEMA,
        },
        frozen_acquisition_599::{self as acquisition_599, GENESIS as LOCAL_GENESIS},
    };
    fn enrollment_signer_599()->SigningKey {
        SigningKey::from_slice(&[98u8;32]).unwrap()
    }
    fn enrollment_key_599()->PublicJwk {
        let signer=enrollment_signer_599();
        let point=signer.verifying_key().to_encoded_point(false);
        let b=point.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),
            y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    struct Inputs599 {
        ha:PathBuf,hb:PathBuf,ea:PathBuf,eb:PathBuf,
        policy:EnrollmentPolicy,journal:PathBuf,
    }
    fn prepared_599(f:&Fixture)->Inputs599 {
        let ha=f.dir.join("599-highwater-a.json");
        let hb=f.dir.join("599-highwater-b.json");
        let ea=f.dir.join("599-enrollment-a.json");
        let eb=f.dir.join("599-enrollment-b.json");
        let journal=f.dir.join("599-acquisition.jsonl");
        let highwater=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ha,&highwater).unwrap();
        fs::write(&hb,&highwater).unwrap();
        let record=CustodianEnrollment{
            schema:ENROLLMENT_SCHEMA.into(),
            custodian_id:f.policy.expected_custodian_id.clone(),
            custodian_control_root:f.policy.expected_control_root.clone(),
            custodian_key_sha256:f.policy.pinned_key_sha256.clone(),
            highwater_bytes_sha256:sha256_hex(&highwater),
            predecessor_enrollment_sha256:"a".repeat(64),
            enrollment_nonce:"enrollment-nonce-599".into(),enrollment_epoch:1,
        };
        let signature:Signature=enrollment_signer_599()
            .sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment {
            record:record.clone(),signature_hex:hex::encode(signature.to_bytes())};
        let enrollment=serde_json::to_vec(&signed).unwrap();
        fs::write(&ea,&enrollment).unwrap();
        fs::write(&eb,&enrollment).unwrap();
        let key=enrollment_key_599();
        let policy=EnrollmentPolicy{
            pinned_authority_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
            authority_key:key,
            pinned_enrollment_sha256:readback_598::enrollment_hash(&record).unwrap(),
            pinned_predecessor_enrollment_sha256:record.predecessor_enrollment_sha256,
            expected_nonce:record.enrollment_nonce,
            consumed_enrollment_nonces:vec![],
            expected_epoch:record.enrollment_epoch,
            pinned_highwater_bytes_sha256:sha256_hex(&highwater),
        };
        Inputs599{ha,hb,ea,eb,policy,journal}
    }
    fn consume_599(f:&Fixture,i:&Inputs599,nonce:&str,head:&str,
        used:&[String])->acquisition_599::Verdict {
        acquisition_599::consume(
            &f.journal,&i.ha,&i.hb,&i.ea,&i.eb,&f.policy,&i.policy,
            nonce,used,&i.journal,head)
    }
    fn reject_599(v:acquisition_599::Verdict,reason:&str) {
        assert!(!v.documentary_consistent && !v.consumed,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(reason)),"{:?}",v.reasons);
        assert!(!v.independently_authenticated_custody);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.physical_act_allowed && !v.may_recover);
    }
    #[test] fn valid_acquisition_consumed_once_documentary_only_599() {
        let f=fixture();let i=prepared_599(&f);
        let v=consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]);
        assert!(v.documentary_consistent && v.consumed,"{:?}",v.reasons);
        assert_eq!(acquisition_599::inspect(&i.journal).unwrap().0,1);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.independently_authenticated_custody);
    }
    #[test] fn persistent_challenge_replay_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        let first=consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]);
        assert!(first.consumed);
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",
            first.retained_local_head.as_deref().unwrap(),&[]),
            "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    #[test] fn enrollment_replay_with_new_challenge_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        let first=consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]);
        assert!(first.consumed);
        reject_599(consume_599(&f,&i,"new-acquisition-599",
            first.retained_local_head.as_deref().unwrap(),&[]),
            "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
    }
    #[test] fn stale_prior_head_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        assert!(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]).consumed);
        reject_599(consume_599(&f,&i,"new-acquisition-599",LOCAL_GENESIS,&[]),
            "ACQUISITION_PRIOR_HEAD_MISMATCH");
    }
    #[test] fn externally_replayed_nonce_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,
            &["fresh-acquisition-599".into()]),
            "ACQUISITION_CHALLENGE_REPLAY_OR_COLLISION");
    }
    #[test] fn enrollment_challenge_collision_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        reject_599(consume_599(&f,&i,&i.policy.expected_nonce,LOCAL_GENESIS,&[]),
            "ACQUISITION_CHALLENGE_REPLAY_OR_COLLISION");
    }
    #[test] fn frozen_highwater_divergence_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        fs::write(&i.hb,b"altered").unwrap();
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]),
            "FROZEN_598_FAILED:FROZEN_HIGHWATER_BYTES_DIVERGENCE");
    }
    #[test] fn frozen_enrollment_divergence_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        fs::write(&i.eb,b"altered").unwrap();
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]),
            "FROZEN_598_FAILED:FROZEN_ENROLLMENT_BYTES_DIVERGENCE");
    }
    #[test] fn historical_succession_rollback_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]),
            "FROZEN_598_FAILED:HIGHWATER_597:SUCCESSION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test] fn torn_consumption_journal_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        assert!(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]).consumed);
        use std::io::Write;
        let mut file=fs::OpenOptions::new().append(true).open(&i.journal).unwrap();
        file.write_all(b"torn").unwrap();
        reject_599(consume_599(&f,&i,"next-acquisition",LOCAL_GENESIS,&[]),
            "ACQUISITION_JOURNAL_TORN_TAIL");
    }
    #[test] fn tampered_consumption_journal_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        assert!(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]).consumed);
        let altered=fs::read_to_string(&i.journal).unwrap()
            .replace("fresh-acquisition-599","mutated-acquisition");
        fs::write(&i.journal,altered).unwrap();
        reject_599(consume_599(&f,&i,"next-acquisition",LOCAL_GENESIS,&[]),
            "ACQUISITION_JOURNAL_CHAIN_CORRUPTION");
    }
    #[test] fn competing_writer_lock_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        fs::write(i.journal.with_extension("aether599.lock"),b"other-writer").unwrap();
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]),
            "ACQUISITION_LOCK_UNAVAILABLE");
    }
    #[test] fn oversized_local_journal_refused_599() {
        let f=fixture();let i=prepared_599(&f);
        fs::write(&i.journal,vec![b'x';1_048_577]).unwrap();
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",LOCAL_GENESIS,&[]),
            "ACQUISITION_JOURNAL_CAPACITY_EXCEEDED");
    }
    #[test] fn incorrect_initial_head_refused_without_write_599() {
        let f=fixture();let i=prepared_599(&f);
        reject_599(consume_599(&f,&i,"fresh-acquisition-599",&"f".repeat(64),&[]),
            "ACQUISITION_PRIOR_HEAD_MISMATCH");
        assert!(!i.journal.exists());
    }
}
