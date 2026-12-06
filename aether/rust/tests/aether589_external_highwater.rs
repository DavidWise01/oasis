// AETHER-589: exercised with actual synthetic P-256 signatures and a valid
// AETHER-588 receipt chain. This cannot demonstrate external custody.
mod frozen_enrollment_tests {
    include!("aether588_acquisition_highwater.rs");
    use aether_evidence::external_highwater_589::{
        self as gate, Enrollment, SignedEnrollment, Policy as EnrollmentPolicy,
        SCHEMA as ENROLLMENT_SCHEMA,
    };
    fn authority() -> SigningKey {
        SigningKey::from_slice(&[109; 32]).unwrap()
    }
    fn authority_jwk() -> PublicJwk {
        let signer=authority();
        let point=signer.verifying_key().to_encoded_point(false);
        let bytes=point.as_bytes();
        PublicJwk { kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&bytes[1..33]),
            y:URL_SAFE_NO_PAD.encode(&bytes[33..65]) }
    }
    struct EnrollmentFixture {
        acquired:PathBuf,
        enrollment_file:PathBuf,
        signed:SignedEnrollment,
        pin:EnrollmentPolicy,
    }
    fn enrollment_fixture(f:&Fixture)->EnrollmentFixture {
        let acquired=f.dir.join("acquired-588.json");
        let enrollment_file=f.dir.join("enrolled-589.json");
        let raw=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&acquired,&raw).unwrap();
        let record=Enrollment {
            schema:ENROLLMENT_SCHEMA.into(),
            witness_id:f.policy.expected_witness_id.clone(),
            witness_control_root:f.policy.expected_witness_control_root.clone(),
            witness_key_sha256:f.policy.pinned_witness_key_sha256.clone(),
            frozen_highwater_sha256:sha256_hex(&raw),
            previous_enrollment_sha256:"b".repeat(64),
            enrollment_nonce:"enrollment-589-nonce".into(),
            enrollment_epoch:1,
        };
        let sig:Signature=authority().sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment {
            record:record.clone(),signature_hex:hex::encode(sig.to_bytes()),
        };
        fs::write(&enrollment_file,serde_json::to_vec(&signed).unwrap()).unwrap();
        let key=authority_jwk();
        let pin=EnrollmentPolicy {
            pinned_authority_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
            authority_key:key,
            pinned_enrollment_sha256:gate::enrollment_hash(&record).unwrap(),
            pinned_previous_enrollment_sha256:record.previous_enrollment_sha256.clone(),
            expected_enrollment_nonce:record.enrollment_nonce.clone(),
            consumed_enrollment_nonces:vec![],
            expected_enrollment_epoch:record.enrollment_epoch,
            expected_acquired_bytes_sha256:sha256_hex(&raw),
        };
        EnrollmentFixture {acquired,enrollment_file,signed,pin}
    }
    fn republish(e:&mut EnrollmentFixture) {
        let sig:Signature=authority().sign(&serde_json::to_vec(&e.signed.record).unwrap());
        e.signed.signature_hex=hex::encode(sig.to_bytes());
        e.pin.pinned_enrollment_sha256=gate::enrollment_hash(&e.signed.record).unwrap();
        fs::write(&e.enrollment_file,serde_json::to_vec(&e.signed).unwrap()).unwrap();
    }
    fn check(f:&Fixture,e:&EnrollmentFixture)->gate::Verdict {
        gate::assess(&f.journal,&e.acquired,&e.enrollment_file,&f.policy,&e.pin)
    }
    fn reject_589(v:gate::Verdict,reason:&str){
        assert!(!v.documentary_consistent,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
        assert!(!v.independent_historical_custody&&!v.external_historical_retention_proven);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.physical_act_allowed&&!v.may_recover);
    }
    #[test]fn exact_signed_frozen_enrollment_is_documentary_only(){
        let f=fixture();let e=enrollment_fixture(&f);
        let v=check(&f,&e);
        assert!(v.documentary_consistent,"{:?}",v.reasons);
        assert!(!v.independent_historical_custody&&!v.external_historical_retention_proven);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn changed_acquired_highwater_bytes_refused(){
        let f=fixture();let e=enrollment_fixture(&f);
        fs::write(&e.acquired,b"substituted").unwrap();
        reject_589(check(&f,&e),"ACQUIRED_HIGHWATER_MISSING_OR_INVALID");
    }
    #[test]fn wrong_acquired_digest_pin_refused(){
        let f=fixture();let mut e=enrollment_fixture(&f);
        e.pin.expected_acquired_bytes_sha256="c".repeat(64);
        reject_589(check(&f,&e),"ACQUIRED_HIGHWATER_BYTES_PIN_MISMATCH");
    }
    #[test]fn forged_enrollment_signature_refused(){
        let f=fixture();let mut e=enrollment_fixture(&f);
        e.signed.signature_hex="00".repeat(64);
        fs::write(&e.enrollment_file,serde_json::to_vec(&e.signed).unwrap()).unwrap();
        reject_589(check(&f,&e),"ENROLLMENT_SIGNATURE_INVALID");
    }
    #[test]fn substituted_authority_key_pin_refused(){
        let f=fixture();let mut e=enrollment_fixture(&f);
        e.pin.pinned_authority_key_sha256="d".repeat(64);
        reject_589(check(&f,&e),"ENROLLMENT_AUTHORITY_KEY_PIN_OR_SEPARATION_FAILED");
    }
    #[test]fn substituted_enrolled_witness_key_refused(){
        let f=fixture();let mut e=enrollment_fixture(&f);
        e.signed.record.witness_key_sha256="e".repeat(64);
        republish(&mut e);
        reject_589(check(&f,&e),"ENROLLED_WITNESS_KEY_MISMATCH");
    }
    #[test]fn substituted_frozen_highwater_refused(){
        let f=fixture();let mut e=enrollment_fixture(&f);
        e.signed.record.frozen_highwater_sha256="e".repeat(64);
        republish(&mut e);
        reject_589(check(&f,&e),"ENROLLMENT_HIGHWATER_BYTE_BINDING_MISMATCH");
    }
    #[test]fn consumed_enrollment_nonce_refused(){
        let f=fixture();let mut e=enrollment_fixture(&f);
        e.pin.consumed_enrollment_nonces.push(e.pin.expected_enrollment_nonce.clone());
        reject_589(check(&f,&e),"ENROLLMENT_NONCE_REPLAY_OR_EPOCH_MISMATCH");
    }
    #[test]fn substituted_predecessor_refused(){
        let f=fixture();let mut e=enrollment_fixture(&f);
        e.signed.record.previous_enrollment_sha256="a".repeat(64);
        republish(&mut e);
        reject_589(check(&f,&e),"ENROLLMENT_PREDECESSOR_MISMATCH");
    }
    #[test]fn rolled_back_acquisition_journal_refused(){
        let f=fixture();let e=enrollment_fixture(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_589(check(&f,&e),"HIGHWATER_588:ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn historical_highwater_signature_refused(){
        let mut f=fixture();f.signed.signature_hex="00".repeat(64);
        let e=enrollment_fixture(&f);
        reject_589(check(&f,&e),"HIGHWATER_588:HIGHWATER_SIGNATURE_INVALID");
    }
    #[test]fn missing_enrollment_file_refused(){
        let f=fixture();let e=enrollment_fixture(&f);
        fs::remove_file(&e.enrollment_file).unwrap();
        reject_589(check(&f,&e),"FROZEN_ENROLLMENT_MISSING_OR_INVALID");
    }
}
