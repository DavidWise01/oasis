include!("retained_enrollment_highwater.rs");
use root0_crypto::dual_witness_enrollment_highwater::{
    self as dual_head,Endorsement as DualEndorsement,Enrollment as DualEnrollment
};

struct DualCase{
    base:FrozenEnrollment,
    ledger:PathBuf,
    a:DualEndorsement,
    b:DualEndorsement,
    key_a:Vec<u8>,
    key_b:Vec<u8>,
    attest_a:bool,
    attest_b:bool,
}
impl Drop for DualCase{
    fn drop(&mut self){
        let _=fs::remove_file(&self.ledger);
        let _=fs::remove_file(self.ledger.with_extension("dual.lock"));
    }
}
fn sign_dual(w:&mut DualEndorsement,secret:u8){
    let signer=SigningKey::from_slice(&[secret;32]).unwrap();
    let sig:Signature=signer.sign(&w.message().unwrap());
    w.signature=sig.to_bytes().into();
}
fn dual_case()->DualCase{
    let base=enrollment_fixture();
    let key_a=VerifyingKey::from(&SigningKey::from_slice(&[22u8;32]).unwrap())
        .to_encoded_point(false).as_bytes().to_vec();
    let key_b=VerifyingKey::from(&SigningKey::from_slice(&[23u8;32]).unwrap())
        .to_encoded_point(false).as_bytes().to_vec();
    let make=|id,domain|DualEndorsement{
        witness_id:[id;32],control_domain:[domain;32],
        head_sha256:base.retained_sha,
        epoch:base.signed.epoch,ordinal:base.signed.ordinal,
        nonce:b"root0-dual-head-oneuse-1".to_vec(),
        signature:[0;64],
    };
    let mut a=make(22,24);let mut b=make(23,25);
    sign_dual(&mut a,22);sign_dual(&mut b,23);
    let ledger=base.frozen_path.with_extension("dual.receipts");
    DualCase{base,ledger,a,b,key_a,key_b,attest_a:true,attest_b:true}
}
impl DualCase{
    fn consume(&self,ordinal:u64,tip:[u8;32],floor:u64)->dual_head::Verdict{
        let pa=DualEnrollment{
            witness_id:[22;32],control_domain:[24;32],public_key_sec1:&self.key_a,
            public_key_sha256:sha256(&self.key_a),
            independent_control_attested:self.attest_a,
        };
        let pb=DualEnrollment{
            witness_id:[23;32],control_domain:[25;32],public_key_sec1:&self.key_b,
            public_key_sha256:sha256(&self.key_b),
            independent_control_attested:self.attest_b,
        };
        let retained=EnrollmentPin{
            exact_signed_bytes_sha256:self.base.retained_sha,
            signer_sec1:&self.base.signer_key,
            signer_key_sha256:sha256(&self.base.signer_key),
            minimum_ordinal:self.base.min_ordinal,
            minimum_epoch:self.base.min_epoch,
            original_prefix_sha256:sha256(&self.base.base.base.base.retained_prefix),
        };
        dual_head::consume(&self.ledger,&self.base.base.ledger,
            &self.base.frozen_path,&retained,
            &self.a,&pa,&self.b,&pb,ordinal,tip,floor)
    }
}
fn dual_denied(c:&DualCase,ordinal:u64,tip:[u8;32],floor:u64,reason:&str){
    let verdict=c.consume(ordinal,tip,floor);
    assert_eq!(verdict.reason,reason,"{:?}",verdict);
    assert!(!verdict.documentary_consistent&&!verdict.independent_custody);
    assert!(!verdict.may_recover&&!verdict.physical_act_allowed);
}
#[test]fn dual_signed_enrollment_documentary_hold(){
    let c=dual_case();let v=c.consume(0,dual_head::GENESIS,2);
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
    let state=dual_head::inspect(&c.ledger).unwrap();
    assert_eq!(state.ordinal,1);
    assert!(state.consumed.contains(&sha256(&c.a.nonce)));
}
#[test]fn dual_cross_session_replayed_nonce_denied(){
    let c=dual_case();assert!(c.consume(0,dual_head::GENESIS,2).documentary_consistent);
    let state=dual_head::inspect(&c.ledger).unwrap();
    dual_denied(&c,state.ordinal,state.tip,2,"DURABLE_WITNESS_CHALLENGE_REPLAY");
}
#[test]fn dual_stale_prior_tip_denied(){
    let c=dual_case();assert!(c.consume(0,dual_head::GENESIS,2).documentary_consistent);
    dual_denied(&c,0,dual_head::GENESIS,2,"DUAL_RETAINED_TIP_MISMATCH");
}
#[test]fn dual_forged_a_signature_denied(){
    let mut c=dual_case();c.a.signature=[0;64];
    dual_denied(&c,0,dual_head::GENESIS,2,"INVALID_WITNESS_SIGNATURE");
    assert!(!c.ledger.exists());
}
#[test]fn dual_forged_b_signature_denied(){
    let mut c=dual_case();c.b.signature=[0;64];
    dual_denied(&c,0,dual_head::GENESIS,2,"INVALID_WITNESS_SIGNATURE");
}
#[test]fn dual_competing_signed_head_denied(){
    let mut c=dual_case();c.b.head_sha256=[9;32];sign_dual(&mut c.b,23);
    dual_denied(&c,0,dual_head::GENESIS,2,"COMPETING_SIGNED_HIGHWATER");
}
#[test]fn dual_competing_challenge_denied(){
    let mut c=dual_case();c.b.nonce=b"changed".to_vec();sign_dual(&mut c.b,23);
    dual_denied(&c,0,dual_head::GENESIS,2,"WITNESS_NONCE_DISAGREEMENT");
}
#[test]fn dual_missing_external_control_attestation_denied(){
    let mut c=dual_case();c.attest_b=false;
    dual_denied(&c,0,dual_head::GENESIS,2,"CONTROL_ATTESTATION_MISSING");
}
#[test]fn dual_retained_head_pin_substitution_denied(){
    let mut c=dual_case();c.base.retained_sha=[7;32];
    dual_denied(&c,0,dual_head::GENESIS,2,"ORIGINAL_HIGHWATER_REJECTED");
}
#[test]fn dual_stale_epoch_floor_denied(){
    let c=dual_case();dual_denied(&c,0,dual_head::GENESIS,c.a.epoch+1,"DUAL_EPOCH_ROLLBACK");
}
#[test]fn dual_torn_tail_denied(){
    let c=dual_case();assert!(c.consume(0,dual_head::GENESIS,2).documentary_consistent);
    let mut bytes=fs::read(&c.ledger).unwrap();bytes.pop();
    fs::write(&c.ledger,bytes).unwrap();
    assert_eq!(dual_head::inspect(&c.ledger).unwrap_err(),"TORN_DUAL_WITNESS_TAIL");
    dual_denied(&c,0,dual_head::GENESIS,2,"TORN_DUAL_WITNESS_TAIL");
}
#[test]fn dual_corrupted_receipt_hash_denied(){
    let c=dual_case();assert!(c.consume(0,dual_head::GENESIS,2).documentary_consistent);
    let mut b=fs::read(&c.ledger).unwrap();let i=b.len()-1;b[i]^=1;
    fs::write(&c.ledger,b).unwrap();
    assert_eq!(dual_head::inspect(&c.ledger).unwrap_err(),"DUAL_LEDGER_HASH_CORRUPT");
}
#[test]fn dual_competing_writer_denied(){
    let c=dual_case();let lock=c.ledger.with_extension("dual.lock");
    fs::write(&lock,b"held").unwrap();
    dual_denied(&c,0,dual_head::GENESIS,2,"DUAL_WITNESS_WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());
}
#[test]fn dual_missing_original_enrollment_denied(){
    let c=dual_case();fs::remove_file(&c.base.base.ledger).unwrap();
    dual_denied(&c,0,dual_head::GENESIS,2,"ORIGINAL_HIGHWATER_REJECTED");
}
