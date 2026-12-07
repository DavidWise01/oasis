include!("durable_witness_enrollment.rs");
use root0_crypto::retained_enrollment_highwater::{
    self as retained_enrollment,RetainedPin as EnrollmentPin,SignedHead as EnrollmentHead
};

struct FrozenEnrollment {
    base:DurableCase,
    signed:EnrollmentHead,
    frozen_path:PathBuf,
    signer_key:Vec<u8>,
    retained_sha:[u8;32],
    min_epoch:u64,
    min_ordinal:u64,
}
impl Drop for FrozenEnrollment {
    fn drop(&mut self){let _=fs::remove_file(&self.frozen_path);}
}
fn resign_enrollment(c:&mut FrozenEnrollment) {
    let signer=SigningKey::from_slice(&[21u8;32]).unwrap();
    let sig:Signature=signer.sign(&c.signed.message());
    c.signed.signature=sig.to_bytes().into();
    let bytes=c.signed.encode();
    c.retained_sha=sha256(&bytes);
    fs::write(&c.frozen_path,bytes).unwrap();
}
fn enrollment_fixture()->FrozenEnrollment {
    let base=durable_case();
    assert!(consume_durable(&base,0,durable_gate::GENESIS,2).documentary_consistent);
    let state=durable_gate::inspect(&base.ledger).unwrap();
    let exact=fs::read(&base.ledger).unwrap();
    let signer=SigningKey::from_slice(&[21u8;32]).unwrap();
    let signer_key=VerifyingKey::from(&signer).to_encoded_point(false).as_bytes().to_vec();
    let signed=EnrollmentHead{
        ordinal:state.ordinal,
        epoch:state.highwater_epoch,
        tip:state.tip,
        journal_sha256:sha256(&exact),
        historical_prefix_sha256:state.original_prefix_sha256.unwrap(),
        signature:[0;64],
    };
    let frozen_path=base.ledger.with_extension("signed.enrollment.head");
    let mut c=FrozenEnrollment{base,signed,frozen_path,signer_key,
        retained_sha:[0;32],min_epoch:2,min_ordinal:1};
    resign_enrollment(&mut c);
    c
}
impl FrozenEnrollment {
    fn review(&self)->retained_enrollment::Verdict {
        let pin=EnrollmentPin{
            exact_signed_bytes_sha256:self.retained_sha,
            signer_sec1:&self.signer_key,
            signer_key_sha256:sha256(&self.signer_key),
            minimum_ordinal:self.min_ordinal,
            minimum_epoch:self.min_epoch,
            original_prefix_sha256:sha256(&self.base.base.base.retained_prefix),
        };
        retained_enrollment::assess(&self.base.ledger,&self.frozen_path,&pin)
    }
}
fn denied_enrollment(c:&FrozenEnrollment,expected:&str){
    let v=c.review();assert_eq!(v.reason,expected,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody&&
        !v.may_recover&&!v.physical_act_allowed);
}
#[test]fn retained_enrollment_documentary_only(){
    let c=enrollment_fixture();let v=c.review();
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn retained_enrollment_cross_session_identical(){
    let c=enrollment_fixture();assert!(c.review().documentary_consistent);
    assert!(c.review().documentary_consistent);
}
#[test]fn retained_enrollment_signed_pin_substitution_rejected(){
    let c=enrollment_fixture();let mut b=fs::read(&c.frozen_path).unwrap();
    b[12]^=1;fs::write(&c.frozen_path,b).unwrap();
    denied_enrollment(&c,"RETAINED_SIGNED_BYTES_MISMATCH");
}
#[test]fn retained_enrollment_forged_signature_rejected(){
    let mut c=enrollment_fixture();c.signed.signature=[0;64];
    let bytes=c.signed.encode();c.retained_sha=sha256(&bytes);
    fs::write(&c.frozen_path,bytes).unwrap();
    denied_enrollment(&c,"INVALID_HIGHWATER_SIGNATURE");
}
#[test]fn retained_enrollment_stale_epoch_rejected(){
    let mut c=enrollment_fixture();c.min_epoch=c.signed.epoch+1;
    denied_enrollment(&c,"RETAINED_HIGHWATER_ROLLBACK");
}
#[test]fn retained_enrollment_stale_ordinal_rejected(){
    let mut c=enrollment_fixture();c.min_ordinal=c.signed.ordinal+1;
    denied_enrollment(&c,"RETAINED_HIGHWATER_ROLLBACK");
}
#[test]fn retained_enrollment_competing_signed_tip_rejected(){
    let mut c=enrollment_fixture();c.signed.tip=[9;32];
    resign_enrollment(&mut c);
    denied_enrollment(&c,"ENROLLMENT_HIGHWATER_DIVERGENCE");
}
#[test]fn retained_enrollment_changed_prefix_rejected(){
    let mut c=enrollment_fixture();c.signed.historical_prefix_sha256=[8;32];
    resign_enrollment(&mut c);
    denied_enrollment(&c,"ORIGINAL_PREFIX_SUBSTITUTION");
}
#[test]fn retained_enrollment_missing_original_rejected(){
    let c=enrollment_fixture();fs::remove_file(&c.base.ledger).unwrap();
    denied_enrollment(&c,"ORIGINAL_ENROLLMENT_JOURNAL_MISSING");
}
#[test]fn retained_enrollment_torn_original_rejected(){
    let c=enrollment_fixture();let mut b=fs::read(&c.base.ledger).unwrap();
    b.pop();fs::write(&c.base.ledger,b).unwrap();
    denied_enrollment(&c,"ENROLLMENT_JOURNAL_CORRUPT_OR_TORN");
}
#[test]fn retained_enrollment_missing_head_rejected(){
    let c=enrollment_fixture();fs::remove_file(&c.frozen_path).unwrap();
    denied_enrollment(&c,"SIGNED_HIGHWATER_MISSING");
}
#[test]fn retained_enrollment_digest_substitution_rejected(){
    let mut c=enrollment_fixture();c.signed.journal_sha256=[4;32];
    resign_enrollment(&mut c);
    denied_enrollment(&c,"ENROLLMENT_SOURCE_BYTES_MISMATCH");
}
