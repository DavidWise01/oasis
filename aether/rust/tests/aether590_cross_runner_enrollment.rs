// Synthetic P-256 signers and local readback fixtures; no external custody.
mod tests {
    include!("aether588_acquisition_highwater.rs");
    use aether_evidence::{
        cross_runner_enrollment_590::{self as gate, Input, RunnerClaim, SignedRunner, SCHEMA as RUNNER_SCHEMA, GENESIS as LOCAL_GENESIS},
        external_highwater_589::{self, Enrollment, SignedEnrollment, Policy as EnrollmentPolicy, SCHEMA as ENROLLMENT_SCHEMA},
    };
    fn signing_key(seed:u8)->SigningKey{SigningKey::from_slice(&[seed;32]).unwrap()}
    fn key(seed:u8)->PublicJwk{
        let s=signing_key(seed);let point=s.verifying_key().to_encoded_point(false);
        let b=point.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    fn signed_runner(r:&RunnerClaim,seed:u8)->SignedRunner{
        let sig:Signature=signing_key(seed).sign(&serde_json::to_vec(r).unwrap());
        SignedRunner{record:r.clone(),signature_hex:hex::encode(sig.to_bytes())}
    }
    struct Runner {
        acquired:PathBuf,enrollment:PathBuf,
        claim:SignedRunner,public:PublicJwk,pin:String,
    }
    struct Pair {
        enrollment_policy:EnrollmentPolicy, a:Runner,b:Runner,commit:String,ledger:PathBuf,
    }
    fn pair(f:&Fixture)->Pair{
        let raw=serde_json::to_vec(&f.signed).unwrap();
        let highwater_sha=sha256_hex(&raw);
        let authority=key(109);
        let enrollment=Enrollment {
            schema:ENROLLMENT_SCHEMA.into(),
            witness_id:f.policy.expected_witness_id.clone(),
            witness_control_root:f.policy.expected_witness_control_root.clone(),
            witness_key_sha256:f.policy.pinned_witness_key_sha256.clone(),
            frozen_highwater_sha256:highwater_sha.clone(),
            previous_enrollment_sha256:"b".repeat(64),
            enrollment_nonce:"enroll-frozen-590".into(),enrollment_epoch:1,
        };
        let sig:Signature=signing_key(109)
            .sign(&serde_json::to_vec(&enrollment).unwrap());
        let signed=SignedEnrollment{
            record:enrollment.clone(),signature_hex:hex::encode(sig.to_bytes())};
        let enrollment_raw=serde_json::to_vec(&signed).unwrap();
        let policy=EnrollmentPolicy{
            pinned_authority_key_sha256:sha256_hex(&serde_json::to_vec(&authority).unwrap()),
            authority_key:authority,
            pinned_enrollment_sha256:external_highwater_589::enrollment_hash(&enrollment).unwrap(),
            pinned_previous_enrollment_sha256:enrollment.previous_enrollment_sha256,
            expected_enrollment_nonce:enrollment.enrollment_nonce,
            consumed_enrollment_nonces:vec![],
            expected_enrollment_epoch:1,
            expected_acquired_bytes_sha256:highwater_sha.clone(),
        };
        let commit="035aaefd43882f919b8dfe8b68e6a5728164fcdb".to_string();
        let runner=|side:&str,seed:u8|{
            let acquired=f.dir.join(format!("highwater-{side}.json"));
            let enrollment_file=f.dir.join(format!("enrollment-{side}.json"));
            fs::write(&acquired,&raw).unwrap();
            fs::write(&enrollment_file,&enrollment_raw).unwrap();
            let public=key(seed);
            let pin=sha256_hex(&serde_json::to_vec(&public).unwrap());
            let claim=RunnerClaim{
                schema:RUNNER_SCHEMA.into(),runner_id:format!("runner-{side}"),
                declared_control_root:format!("root-{side}"),
                challenge_nonce:format!("challenge-{side}-590"),
                source_commit:commit.clone(),
                highwater_bytes_sha256:highwater_sha.clone(),
                enrollment_bytes_sha256:sha256_hex(&enrollment_raw),
            };
            Runner{acquired,enrollment:enrollment_file,
                claim:signed_runner(&claim,seed),public,pin}
        };
        Pair{
            enrollment_policy:policy,
            a:runner("A",112),b:runner("B",113),commit,
            ledger:f.dir.join("cross-runner-590.jsonl"),
        }
    }
    fn evaluate(f:&Fixture,p:&Pair,head:&str)->gate::Verdict{
        let a=Input{acquired_highwater:&p.a.acquired,enrollment_file:&p.a.enrollment,
            signed_runner:&p.a.claim,runner_key:&p.a.public,
            pinned_runner_key_sha256:&p.a.pin,expected_runner_id:"runner-A",
            expected_nonce:"challenge-A-590"};
        let b=Input{acquired_highwater:&p.b.acquired,enrollment_file:&p.b.enrollment,
            signed_runner:&p.b.claim,runner_key:&p.b.public,
            pinned_runner_key_sha256:&p.b.pin,expected_runner_id:"runner-B",
            expected_nonce:"challenge-B-590"};
        gate::consume(&f.journal,&a,&b,&f.policy,&p.enrollment_policy,
            &p.commit,head,&p.ledger)
    }
    fn reject_590(v:gate::Verdict,needle:&str){
        assert!(!v.documentary_consistent&&!v.consumed,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(needle)),"{:?}",v.reasons);
        assert!(!v.independent_custody&&!v.physical_act_allowed&&!v.may_recover);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn matching_two_runner_bytes_and_enrollment_still_hold(){
        let f=fixture();let p=pair(&f);
        let v=evaluate(&f,&p,LOCAL_GENESIS);
        assert!(v.documentary_consistent&&v.consumed,"{:?}",v.reasons);
        assert!(!v.independent_custody);
        assert_eq!(v.operational_authority,"HOLD");
        assert_eq!(gate::inspect(&p.ledger).unwrap().0,1);
    }
    #[test]fn second_consumption_rejects_replayed_challenges(){
        let f=fixture();let p=pair(&f);
        let first=evaluate(&f,&p,LOCAL_GENESIS);
        assert!(first.consumed,"{:?}",first.reasons);
        reject_590(evaluate(&f,&p,first.receipt_sha256.as_deref().unwrap()),
            "CROSS_RUNNER_PERSISTENT_CHALLENGE_REPLAY");
    }
    #[test]fn stale_predecessor_refused(){
        let f=fixture();let p=pair(&f);
        assert!(evaluate(&f,&p,LOCAL_GENESIS).consumed);
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"CROSS_RUNNER_PRIOR_HEAD_MISMATCH");
    }
    #[test]fn divergent_highwater_readback_refused(){
        let f=fixture();let p=pair(&f);
        fs::write(&p.b.acquired,b"substitute").unwrap();
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"CROSS_RUNNER_FROZEN_BYTES_DIVERGENCE");
    }
    #[test]fn divergent_enrollment_readback_refused(){
        let f=fixture();let p=pair(&f);
        fs::write(&p.b.enrollment,b"substitute").unwrap();
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"CROSS_RUNNER_FROZEN_BYTES_DIVERGENCE");
    }
    #[test]fn forged_runner_signature_refused(){
        let f=fixture();let mut p=pair(&f);
        p.a.claim.signature_hex="00".repeat(64);
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"A:RUNNER_SIGNATURE_INVALID");
    }
    #[test]fn forged_runner_key_pin_refused(){
        let f=fixture();let mut p=pair(&f);
        p.b.pin="c".repeat(64);
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"B:RUNNER_KEY_PIN_MISMATCH");
    }
    #[test]fn colliding_runner_control_root_refused(){
        let f=fixture();let mut p=pair(&f);
        p.b.claim.record.declared_control_root=p.a.claim.record.declared_control_root.clone();
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),
            "RUNNER_IDENTITY_CONTROL_OR_CHALLENGE_COLLISION");
    }
    #[test]fn historical_journal_rollback_refused(){
        let f=fixture();let p=pair(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),
            "A:ENROLLMENT_589_FAILED:HIGHWATER_588:ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn tampered_consumption_history_refused(){
        let f=fixture();let p=pair(&f);
        assert!(evaluate(&f,&p,LOCAL_GENESIS).consumed);
        let damaged=fs::read_to_string(&p.ledger).unwrap()
            .replace("challenge-A-590","tampered-A-590");
        fs::write(&p.ledger,damaged).unwrap();
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"CROSS_RUNNER_CHAIN_CORRUPTION");
    }
    #[test]fn torn_local_journal_tail_refused(){
        let f=fixture();let p=pair(&f);
        assert!(evaluate(&f,&p,LOCAL_GENESIS).consumed);
        use std::io::Write;
        let mut file=fs::OpenOptions::new().append(true).open(&p.ledger).unwrap();
        file.write_all(b"torn").unwrap();
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"CROSS_RUNNER_TORN_TAIL");
    }
    #[test]fn local_writer_conflict_refused(){
        let f=fixture();let p=pair(&f);
        fs::write(p.ledger.with_extension("aether590.lock"),b"other").unwrap();
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"CROSS_RUNNER_LOCK_UNAVAILABLE");
    }
    #[test]fn wrong_commit_pin_refused(){
        let f=fixture();let mut p=pair(&f);
        p.commit="a".repeat(40);
        reject_590(evaluate(&f,&p,LOCAL_GENESIS),"A:RUNNER_IDENTITY_OR_NONCE_MISMATCH");
    }
}
