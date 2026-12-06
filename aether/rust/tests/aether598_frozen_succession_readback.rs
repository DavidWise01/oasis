// AETHER-598 regressions: locally materialized files and synthetic P-256 keys.
// A documentary PASS is never evidence of independently administered custody.
mod frozen_598 {
    include!("aether597_succession_highwater.rs");
    use aether_evidence::frozen_succession_readback_598::{
        self as readback_598, CustodianEnrollment, SignedEnrollment,
        Policy as EnrollmentPolicy, SCHEMA as ENROLLMENT_SCHEMA,
    };
    fn authority() -> SigningKey {
        SigningKey::from_slice(&[98u8;32]).unwrap()
    }
    fn authority_jwk() -> PublicJwk {
        let s=authority();
        let point=s.verifying_key().to_encoded_point(false);
        let b=point.as_bytes();
        PublicJwk {
            kty:"EC".into(),crv:"P-256".into(),
            x:URL_SAFE_NO_PAD.encode(&b[1..33]),
            y:URL_SAFE_NO_PAD.encode(&b[33..65]),
        }
    }
    struct Inputs {
        ha:PathBuf,hb:PathBuf,ea:PathBuf,eb:PathBuf,
        signed:SignedEnrollment,policy:EnrollmentPolicy,
    }
    fn setup_598(f:&Fixture) -> Inputs {
        let ha=f.dir.join("598-highwater-a.json");
        let hb=f.dir.join("598-highwater-b.json");
        let ea=f.dir.join("598-enrollment-a.json");
        let eb=f.dir.join("598-enrollment-b.json");
        let raw=serde_json::to_vec(&f.signed).unwrap();
        fs::write(&ha,&raw).unwrap();
        fs::write(&hb,&raw).unwrap();
        let record=CustodianEnrollment {
            schema:ENROLLMENT_SCHEMA.into(),
            custodian_id:f.policy.expected_custodian_id.clone(),
            custodian_control_root:f.policy.expected_control_root.clone(),
            custodian_key_sha256:f.policy.pinned_key_sha256.clone(),
            highwater_bytes_sha256:sha256_hex(&raw),
            predecessor_enrollment_sha256:"a".repeat(64),
            enrollment_nonce:"enrollment-598".into(),
            enrollment_epoch:1,
        };
        let sig:Signature=authority().sign(&serde_json::to_vec(&record).unwrap());
        let signed=SignedEnrollment {
            record:record.clone(),signature_hex:hex::encode(sig.to_bytes()),
        };
        let enroll_raw=serde_json::to_vec(&signed).unwrap();
        fs::write(&ea,&enroll_raw).unwrap();
        fs::write(&eb,&enroll_raw).unwrap();
        let authority_key=authority_jwk();
        let policy=EnrollmentPolicy {
            pinned_authority_key_sha256:
                sha256_hex(&serde_json::to_vec(&authority_key).unwrap()),
            authority_key,
            pinned_enrollment_sha256:
                readback_598::enrollment_hash(&record).unwrap(),
            pinned_predecessor_enrollment_sha256:
                record.predecessor_enrollment_sha256,
            expected_nonce:record.enrollment_nonce,
            consumed_enrollment_nonces:vec![],
            expected_epoch:record.enrollment_epoch,
            pinned_highwater_bytes_sha256:sha256_hex(&raw),
        };
        Inputs{ha,hb,ea,eb,signed,policy}
    }
    fn republish_598(d:&mut Inputs) {
        let sig:Signature=authority().sign(
            &serde_json::to_vec(&d.signed.record).unwrap()
        );
        d.signed.signature_hex=hex::encode(sig.to_bytes());
        d.policy.pinned_enrollment_sha256=
            readback_598::enrollment_hash(&d.signed.record).unwrap();
        let raw=serde_json::to_vec(&d.signed).unwrap();
        fs::write(&d.ea,&raw).unwrap();
        fs::write(&d.eb,&raw).unwrap();
    }
    fn check_598(f:&Fixture,d:&Inputs)->readback_598::Verdict {
        readback_598::assess(
            &f.journal,&d.ha,&d.hb,&d.ea,&d.eb,&f.policy,&d.policy,
        )
    }
    fn reject_598(v:readback_598::Verdict,reason:&str) {
        assert!(!v.documentary_consistent,"{:?}",v.reasons);
        assert!(v.reasons.iter().any(|r|r.contains(reason)),"{:?}",v.reasons);
        assert!(!v.independently_authenticated_custody);
        assert!(!v.external_historical_retention_proven);
        assert_eq!(v.operational_authority,"HOLD");
        assert!(!v.physical_act_allowed&&!v.may_recover);
    }
    #[test] fn exact_frozen_readback_is_documentary_only_598() {
        let f=fixture();let d=setup_598(&f);
        let v=check_598(&f,&d);
        assert!(v.documentary_consistent,"{:?}",v.reasons);
        assert!(!v.independently_authenticated_custody);
        assert!(!v.external_historical_retention_proven);
        assert_eq!(v.operational_authority,"HOLD");
    }
    #[test] fn altered_highwater_copy_rejected_598() {
        let f=fixture();let d=setup_598(&f);
        fs::write(&d.hb,b"forged").unwrap();
        reject_598(check_598(&f,&d),"FROZEN_HIGHWATER_BYTES_DIVERGENCE");
    }
    #[test] fn altered_enrollment_copy_rejected_598() {
        let f=fixture();let d=setup_598(&f);
        fs::write(&d.eb,b"forged").unwrap();
        reject_598(check_598(&f,&d),"FROZEN_ENROLLMENT_BYTES_DIVERGENCE");
    }
    #[test] fn wrong_highwater_bytes_pin_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.policy.pinned_highwater_bytes_sha256="b".repeat(64);
        reject_598(check_598(&f,&d),"FROZEN_HIGHWATER_BYTE_PIN_MISMATCH");
    }
    #[test] fn forged_enrollment_signature_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.signed.signature_hex="00".repeat(64);
        let raw=serde_json::to_vec(&d.signed).unwrap();
        fs::write(&d.ea,&raw).unwrap();fs::write(&d.eb,&raw).unwrap();
        reject_598(check_598(&f,&d),"ENROLLMENT_SIGNATURE_INVALID");
    }
    #[test] fn substituted_authority_key_pin_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.policy.pinned_authority_key_sha256="c".repeat(64);
        reject_598(check_598(&f,&d),"ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION");
    }
    #[test] fn substituted_custodian_key_binding_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.signed.record.custodian_key_sha256="d".repeat(64);
        republish_598(&mut d);
        reject_598(check_598(&f,&d),"ENROLLED_CUSTODIAN_KEY_MISMATCH");
    }
    #[test] fn substituted_highwater_binding_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.signed.record.highwater_bytes_sha256="e".repeat(64);
        republish_598(&mut d);
        reject_598(check_598(&f,&d),"ENROLLED_HIGHWATER_BYTE_BINDING_MISMATCH");
    }
    #[test] fn substituted_predecessor_enrollment_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.signed.record.predecessor_enrollment_sha256="f".repeat(64);
        republish_598(&mut d);
        reject_598(check_598(&f,&d),"ENROLLMENT_PREDECESSOR_MISMATCH");
    }
    #[test] fn consumed_enrollment_nonce_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.policy.consumed_enrollment_nonces.push(d.policy.expected_nonce.clone());
        reject_598(check_598(&f,&d),"ENROLLMENT_NONCE_REPLAY_OR_EPOCH");
    }
    #[test] fn wrong_enrollment_epoch_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.signed.record.enrollment_epoch=2;
        republish_598(&mut d);
        reject_598(check_598(&f,&d),"ENROLLMENT_NONCE_REPLAY_OR_EPOCH");
    }
    #[test] fn switched_custodian_identity_rejected_598() {
        let f=fixture();let mut d=setup_598(&f);
        d.signed.record.custodian_id="wrong-custodian".into();
        republish_598(&mut d);
        reject_598(check_598(&f,&d),"ENROLLED_CUSTODIAN_IDENTITY_MISMATCH");
    }
    #[test] fn historical_596_rollback_rejected_598() {
        let f=fixture();let d=setup_598(&f);
        fs::remove_file(&f.journal).unwrap();
        reject_598(check_598(&f,&d),
            "HIGHWATER_597:SUCCESSION_ROLLBACK_BELOW_HIGHWATER");
    }
    #[test] fn forged_signed_highwater_rejected_598() {
        let mut f=fixture();
        f.signed.signature_hex="00".repeat(64);
        let d=setup_598(&f);
        reject_598(check_598(&f,&d),
            "HIGHWATER_597:HIGHWATER_SIGNATURE_INVALID");
    }
    #[test] fn missing_enrollment_rejected_598() {
        let f=fixture();let d=setup_598(&f);
        fs::remove_file(&d.ea).unwrap();
        reject_598(check_598(&f,&d),"FROZEN_ENROLLMENT_BYTES_DIVERGENCE");
    }
    #[test] fn missing_highwater_rejected_598() {
        let f=fixture();let d=setup_598(&f);
        fs::remove_file(&d.ha).unwrap();
        reject_598(check_598(&f,&d),"FROZEN_HIGHWATER_BYTES_DIVERGENCE");
    }
}
