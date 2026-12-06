// Synthetic signed custodian enrollment and frozen checkpoint bytes.
// Distinct materialized files do not certify independent custody.
mod frozen_suite {
    include!("aether591_runner_highwater.rs");
    use aether_evidence::frozen_custodian_592::{
        self as frozen, Enrollment, SignedEnrollment, Policy as EnrollmentPolicy,
        SCHEMA as ENROLL_SCHEMA,
    };
    fn authority()->SigningKey { SigningKey::from_slice(&[92u8;32]).unwrap() }
    fn authority_jwk()->PublicJwk {
        let s=authority();
        let point=s.verifying_key().to_encoded_point(false);
        let b=point.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),
            y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    struct Frozen {
        ah:PathBuf,bh:PathBuf,ae:PathBuf,be:PathBuf,
        signed:SignedEnrollment,policy:EnrollmentPolicy,
    }
    fn setup(f:&Fixture)->Frozen {
        let ah=f.dir.join("highwater-a.json");
        let bh=f.dir.join("highwater-b.json");
        let ae=f.dir.join("enrollment-a.json");
        let be=f.dir.join("enrollment-b.json");
        let checkpoint=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ah,&checkpoint).unwrap();
        fs::write(&bh,&checkpoint).unwrap();
        let record=Enrollment {
            schema:ENROLL_SCHEMA.into(),
            custodian_id:f.policy.expected_custodian_id.clone(),
            custodian_control_root:f.policy.expected_custodian_control_root.clone(),
            custodian_key_sha256:f.policy.pinned_custodian_key_sha256.clone(),
            frozen_highwater_bytes_sha256:sha256_hex(&checkpoint),
            previous_enrollment_sha256:"b".repeat(64),
            epoch:1,enrollment_nonce:"fresh-enrollment-592".into(),
        };
        let sig:Signature=authority().sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment{record:record.clone(),
            signature_hex:hex::encode(sig.to_bytes())};
        let enrollment=serde_json::to_vec(&signed).unwrap();
        fs::write(&ae,&enrollment).unwrap();
        fs::write(&be,&enrollment).unwrap();
        let public=authority_jwk();
        let policy=EnrollmentPolicy {
            pinned_authority_key_sha256:sha256_hex(&serde_json::to_vec(&public).unwrap()),
            authority_key:public,
            pinned_enrollment_sha256:frozen::enrollment_hash(&record).unwrap(),
            pinned_previous_enrollment_sha256:record.previous_enrollment_sha256,
            expected_epoch:record.epoch,
            expected_nonce:record.enrollment_nonce,
            consumed_nonces:vec![],
            pinned_highwater_bytes_sha256:sha256_hex(&checkpoint),
        };
        Frozen{ah,bh,ae,be,signed,policy}
    }
    fn republish(d:&mut Frozen){
        let sig:Signature=authority().sign(&serde_json::to_vec(&d.signed.record).unwrap());
        d.signed.signature_hex=hex::encode(sig.to_bytes());
        d.policy.pinned_enrollment_sha256=frozen::enrollment_hash(&d.signed.record).unwrap();
        let raw=serde_json::to_vec(&d.signed).unwrap();
        fs::write(&d.ae,&raw).unwrap();
        fs::write(&d.be,&raw).unwrap();
    }
    fn check(f:&Fixture,d:&Frozen)->frozen::Verdict{
        frozen::assess(&f.journal,&d.ah,&d.bh,&d.ae,&d.be,&f.policy,&d.policy)
    }
    fn reject_592(v:frozen::Verdict,needle:&str){
        assert!(!v.documentary_consistent,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(needle)),"{:?}",v.reasons);
        assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn valid_frozen_synthetic_pair_is_documentary_only(){
        let f=fixture();let d=setup(&f);let v=check(&f,&d);
        assert!(v.documentary_consistent,"{:?}",v.reasons);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn divergent_highwater_copy_refused(){
        let f=fixture();let d=setup(&f);
        fs::write(&d.bh,b"substituted").unwrap();
        reject_592(check(&f,&d),"FROZEN_HIGHWATER_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn divergent_enrollment_copy_refused(){
        let f=fixture();let d=setup(&f);
        fs::write(&d.be,b"substituted").unwrap();
        reject_592(check(&f,&d),"FROZEN_ENROLLMENT_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn wrong_acquired_byte_pin_refused(){
        let f=fixture();let mut d=setup(&f);d.policy.pinned_highwater_bytes_sha256="c".repeat(64);
        reject_592(check(&f,&d),"FROZEN_HIGHWATER_BYTE_PIN_MISMATCH");
    }
    #[test]fn forged_enrollment_signature_refused(){
        let f=fixture();let mut d=setup(&f);
        d.signed.signature_hex="00".repeat(64);
        let raw=serde_json::to_vec(&d.signed).unwrap();
        fs::write(&d.ae,&raw).unwrap();fs::write(&d.be,&raw).unwrap();
        reject_592(check(&f,&d),"ENROLLMENT_SIGNATURE_INVALID");
    }
    #[test]fn authority_pin_substitution_refused(){
        let f=fixture();let mut d=setup(&f);
        d.policy.pinned_authority_key_sha256="d".repeat(64);
        reject_592(check(&f,&d),"ENROLLMENT_AUTHORITY_KEY_PIN_OR_SEPARATION_FAILED");
    }
    #[test]fn custodian_key_substitution_refused(){
        let f=fixture();let mut d=setup(&f);
        d.signed.record.custodian_key_sha256="e".repeat(64);
        republish(&mut d);
        reject_592(check(&f,&d),"ENROLLED_CUSTODIAN_KEY_MISMATCH");
    }
    #[test]fn altered_frozen_binding_refused(){
        let f=fixture();let mut d=setup(&f);
        d.signed.record.frozen_highwater_bytes_sha256="f".repeat(64);
        republish(&mut d);
        reject_592(check(&f,&d),"ENROLLED_HIGHWATER_BYTE_BINDING_MISMATCH");
    }
    #[test]fn frozen_enrollment_predecessor_substitution_refused(){
        let f=fixture();let mut d=setup(&f);
        d.signed.record.previous_enrollment_sha256="a".repeat(64);
        republish(&mut d);
        reject_592(check(&f,&d),"FROZEN_ENROLLMENT_PREDECESSOR_MISMATCH");
    }
    #[test]fn consumed_enrollment_nonce_refused(){
        let f=fixture();let mut d=setup(&f);
        d.policy.consumed_nonces.push(d.policy.expected_nonce.clone());
        reject_592(check(&f,&d),"ENROLLMENT_EPOCH_OR_NONCE_REPLAY");
    }
    #[test]fn historical_journal_rollback_refused(){
        let f=fixture();let d=setup(&f);fs::remove_file(&f.journal).unwrap();
        reject_592(check(&f,&d),"HIGHWATER_591:CROSS_RUNNER_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn forged_highwater_signature_refused(){
        let mut f=fixture();f.signed.signature_hex="00".repeat(64);
        let d=setup(&f);
        reject_592(check(&f,&d),"HIGHWATER_591:HIGHWATER_SIGNATURE_INVALID");
    }
    #[test]fn missing_enrollment_refused(){
        let f=fixture();let d=setup(&f);fs::remove_file(&d.ae).unwrap();
        reject_592(check(&f,&d),"FROZEN_ENROLLMENT_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn missing_checkpoint_refused(){
        let f=fixture();let d=setup(&f);fs::remove_file(&d.ah).unwrap();
        reject_592(check(&f,&d),"FROZEN_HIGHWATER_READBACK_MISSING_OR_DIVERGENT");
    }
}
