// AETHER-601: synthetic P-256 fixture, two local readback copies.
// Passing proves documentary consistency only; custody/authority HOLD.
mod readback_601_tests {
    include!("aether600_acquisition_highwater.rs");
    use aether_evidence::frozen_acquisition_readback_601::{
        self as readback_601, Enrollment, SignedEnrollment,
        Policy as EnrollmentPolicy, SCHEMA as ENROLLMENT_SCHEMA,
    };
    fn authority_601()->SigningKey {
        SigningKey::from_slice(&[101u8;32]).unwrap()
    }
    fn authority_jwk_601()->PublicJwk {
        let signer=authority_601();
        let point=signer.verifying_key().to_encoded_point(false);
        let b=point.as_bytes();
        PublicJwk{kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),
            y:URL_SAFE_NO_PAD.encode(&b[33..65])}
    }
    struct Frozen601 {
        ha:PathBuf,hb:PathBuf,ea:PathBuf,eb:PathBuf,
        signed:SignedEnrollment,policy:EnrollmentPolicy,
    }
    fn prepared_601(f:&Fixture)->Frozen601 {
        let ha=f.dir.join("601-highwater-a.json");
        let hb=f.dir.join("601-highwater-b.json");
        let ea=f.dir.join("601-enrollment-a.json");
        let eb=f.dir.join("601-enrollment-b.json");
        let highwater=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ha,&highwater).unwrap();
        fs::write(&hb,&highwater).unwrap();
        let record=Enrollment {
            schema:ENROLLMENT_SCHEMA.into(),
            witness_id:f.policy.expected_witness_id.clone(),
            witness_control_root:f.policy.expected_witness_control_root.clone(),
            witness_key_sha256:f.policy.pinned_witness_key_sha256.clone(),
            highwater_bytes_sha256:sha256_hex(&highwater),
            predecessor_enrollment_sha256:"a".repeat(64),
            nonce:"frozen-enrollment-nonce-601".into(),epoch:1,
        };
        let sig:Signature=authority_601().sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment{
            record:record.clone(),signature_hex:hex::encode(sig.to_bytes())};
        let raw=serde_json::to_vec(&signed).unwrap();
        fs::write(&ea,&raw).unwrap();
        fs::write(&eb,&raw).unwrap();
        let authority_key=authority_jwk_601();
        let policy=EnrollmentPolicy {
            pinned_authority_key_sha256:
                sha256_hex(&serde_json::to_vec(&authority_key).unwrap()),
            authority_key,
            pinned_enrollment_sha256:readback_601::enrollment_hash(&record).unwrap(),
            pinned_predecessor_enrollment_sha256:record.predecessor_enrollment_sha256,
            pinned_highwater_bytes_sha256:sha256_hex(&highwater),
            expected_nonce:record.nonce,consumed_nonces:vec![],
            expected_epoch:1,
        };
        Frozen601{ha,hb,ea,eb,signed,policy}
    }
    fn republish_601(d:&mut Frozen601) {
        let signature:Signature=authority_601()
            .sign(&serde_json::to_vec(&d.signed.record).unwrap());
        d.signed.signature_hex=hex::encode(signature.to_bytes());
        d.policy.pinned_enrollment_sha256=
            readback_601::enrollment_hash(&d.signed.record).unwrap();
        let raw=serde_json::to_vec(&d.signed).unwrap();
        fs::write(&d.ea,&raw).unwrap();
        fs::write(&d.eb,&raw).unwrap();
    }
    fn check_601(f:&Fixture,d:&Frozen601)->readback_601::Verdict {
        readback_601::assess(&f.journal,&d.ha,&d.hb,&d.ea,&d.eb,&f.policy,&d.policy)
    }
    fn reject_601(v:readback_601::Verdict,reason:&str) {
        assert!(!v.documentary_consistent,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(reason)),"{:?}",v.reasons);
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.physical_act_allowed&&!v.may_recover);
    }
    #[test]fn frozen_readback_is_documentary_only_601(){
        let f=fixture();let d=prepared_601(&f);let v=check_601(&f,&d);
        assert!(v.documentary_consistent,"{:?}",v.reasons);
        assert!(v.observed_highwater_bytes_sha256.is_some());
        assert!(!v.independent_historical_custody);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test]fn mismatched_highwater_copies_refused_601(){
        let f=fixture();let d=prepared_601(&f);
        fs::write(&d.hb,b"replaced").unwrap();
        reject_601(check_601(&f,&d),"HIGHWATER_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn mismatched_enrollment_copies_refused_601(){
        let f=fixture();let d=prepared_601(&f);
        fs::write(&d.eb,b"replaced").unwrap();
        reject_601(check_601(&f,&d),"ENROLLMENT_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn missing_highwater_refused_601(){
        let f=fixture();let d=prepared_601(&f);
        fs::remove_file(&d.ha).unwrap();
        reject_601(check_601(&f,&d),"HIGHWATER_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn missing_enrollment_refused_601(){
        let f=fixture();let d=prepared_601(&f);
        fs::remove_file(&d.ea).unwrap();
        reject_601(check_601(&f,&d),"ENROLLMENT_READBACK_MISSING_OR_DIVERGENT");
    }
    #[test]fn highwater_bytes_pin_replaced_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.policy.pinned_highwater_bytes_sha256="b".repeat(64);
        reject_601(check_601(&f,&d),"FROZEN_HIGHWATER_BYTES_PIN_MISMATCH");
    }
    #[test]fn forged_enrollment_signature_refused_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.signature_hex="00".repeat(64);
        let raw=serde_json::to_vec(&d.signed).unwrap();
        fs::write(&d.ea,&raw).unwrap();fs::write(&d.eb,&raw).unwrap();
        reject_601(check_601(&f,&d),"ENROLLMENT_SIGNATURE_INVALID");
    }
    #[test]fn authority_key_pin_replaced_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.policy.pinned_authority_key_sha256="c".repeat(64);
        reject_601(check_601(&f,&d),"ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION");
    }
    #[test]fn witness_identity_substituted_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.record.witness_id="other-witness".into();
        republish_601(&mut d);
        reject_601(check_601(&f,&d),"WITNESS_ENROLLMENT_IDENTITY_MISMATCH");
    }
    #[test]fn witness_control_root_substituted_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.record.witness_control_root="other-root".into();
        republish_601(&mut d);
        reject_601(check_601(&f,&d),"WITNESS_ENROLLMENT_IDENTITY_MISMATCH");
    }
    #[test]fn enrolled_witness_key_substituted_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.record.witness_key_sha256="d".repeat(64);
        republish_601(&mut d);
        reject_601(check_601(&f,&d),"ENROLLED_WITNESS_KEY_MISMATCH");
    }
    #[test]fn inherited_bytes_substituted_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.record.highwater_bytes_sha256="e".repeat(64);
        republish_601(&mut d);
        reject_601(check_601(&f,&d),"ENROLLMENT_HIGHWATER_BINDING_MISMATCH");
    }
    #[test]fn predecessor_commitment_substituted_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.record.predecessor_enrollment_sha256="f".repeat(64);
        republish_601(&mut d);
        reject_601(check_601(&f,&d),"ENROLLMENT_PREDECESSOR_MISMATCH");
    }
    #[test]fn repeated_enrollment_nonce_refused_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.policy.consumed_nonces.push(d.policy.expected_nonce.clone());
        reject_601(check_601(&f,&d),"ENROLLMENT_NONCE_REPLAY_OR_EPOCH_MISMATCH");
    }
    #[test]fn epoch_substitution_refused_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.record.epoch=2;
        republish_601(&mut d);
        reject_601(check_601(&f,&d),"ENROLLMENT_NONCE_REPLAY_OR_EPOCH_MISMATCH");
    }
    #[test]fn enrollment_and_checkpoint_nonce_collision_601(){
        let f=fixture();let mut d=prepared_601(&f);
        d.signed.record.nonce=f.policy.expected_witness_nonce.clone();
        d.policy.expected_nonce=d.signed.record.nonce.clone();
        republish_601(&mut d);
        reject_601(check_601(&f,&d),"ENROLLMENT_NONCE_REPLAY_OR_EPOCH_MISMATCH");
    }
    #[test]fn historical_journal_rollback_refused_601(){
        let f=fixture();let d=prepared_601(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_601(check_601(&f,&d),
            "HIGHWATER_600:ACQUISITION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test]fn signed_highwater_forgery_refused_601(){
        let mut f=fixture();f.signed.signature_hex="00".repeat(64);
        let d=prepared_601(&f);
        reject_601(check_601(&f,&d),"HIGHWATER_600:HIGHWATER_SIGNATURE_INVALID");
    }
}
