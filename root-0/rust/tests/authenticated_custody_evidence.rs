include!("retained_enrollment_highwater.rs");
use root0_crypto::authenticated_custody_evidence::{
    self as custody,CustodyRecord,AuthorityPin
};

struct EvidenceCase{
    base:FrozenEnrollment,
    path_a:PathBuf,path_b:PathBuf,
    record_a:CustodyRecord,record_b:CustodyRecord,
    key_a:Vec<u8>,key_b:Vec<u8>,
    pin_a:[u8;32],pin_b:[u8;32],
    floor_epoch:u64,floor_ordinal:u64,
}
impl Drop for EvidenceCase{
    fn drop(&mut self){
        let _=fs::remove_file(&self.path_a);
        let _=fs::remove_file(&self.path_b);
    }
}
fn sign_custody(r:&mut CustodyRecord,byte:u8){
    let key=SigningKey::from_slice(&[byte;32]).unwrap();
    let enroll:Signature=key.sign(&r.enrollment_message());
    let checkpoint:Signature=key.sign(&r.checkpoint_message());
    r.enrollment_signature=enroll.to_bytes().into();
    r.checkpoint_signature=checkpoint.to_bytes().into();
}
fn reissue_custody(c:&mut EvidenceCase,which:usize){
    if which==0{
        sign_custody(&mut c.record_a,26);
        let raw=c.record_a.encode();
        c.pin_a=sha256(&raw);
        fs::write(&c.path_a,raw).unwrap();
    }else{
        sign_custody(&mut c.record_b,27);
        let raw=c.record_b.encode();
        c.pin_b=sha256(&raw);
        fs::write(&c.path_b,raw).unwrap();
    }
}
fn evidence_case()->EvidenceCase{
    let base=enrollment_fixture();
    let s=durable_gate::inspect(&base.base.ledger).unwrap();
    let key_a=VerifyingKey::from(&SigningKey::from_slice(&[26u8;32]).unwrap())
        .to_encoded_point(false).as_bytes().to_vec();
    let key_b=VerifyingKey::from(&SigningKey::from_slice(&[27u8;32]).unwrap())
        .to_encoded_point(false).as_bytes().to_vec();
    let frozen_head_sha=base.retained_sha;
    let make=|id,domain|CustodyRecord{
        authority_id:[id;32],control_domain:[domain;32],
        enrollment_epoch:1,retained_ordinal:s.ordinal,
        retained_epoch:s.highwater_epoch,retained_tip:s.tip,
        historical_head_sha256:frozen_head_sha,
        enrollment_signature:[0;64],checkpoint_signature:[0;64],
    };
    let path_a=base.frozen_path.with_extension("custody-a");
    let path_b=base.frozen_path.with_extension("custody-b");
    let mut c=EvidenceCase{
        base,path_a,path_b,record_a:make(26,28),record_b:make(27,29),
        key_a,key_b,pin_a:[0;32],pin_b:[0;32],
        floor_epoch:2,floor_ordinal:1,
    };
    reissue_custody(&mut c,0);reissue_custody(&mut c,1);
    c
}
impl EvidenceCase{
    fn review(&self)->custody::Verdict{
        let pin=EnrollmentPin{
            exact_signed_bytes_sha256:self.base.retained_sha,
            signer_sec1:&self.base.signer_key,
            signer_key_sha256:sha256(&self.base.signer_key),
            minimum_epoch:self.base.min_epoch,
            minimum_ordinal:self.base.min_ordinal,
            original_prefix_sha256:sha256(&self.base.base.base.base.retained_prefix),
        };
        let a=AuthorityPin{
            authority_id:[26;32],control_domain:[28;32],
            public_key_sec1:&self.key_a,public_key_sha256:sha256(&self.key_a),
            pinned_record_sha256:self.pin_a,
            retained_minimum_epoch:self.floor_epoch,
            retained_minimum_ordinal:self.floor_ordinal,
        };
        let b=AuthorityPin{
            authority_id:[27;32],control_domain:[29;32],
            public_key_sec1:&self.key_b,public_key_sha256:sha256(&self.key_b),
            pinned_record_sha256:self.pin_b,
            retained_minimum_epoch:self.floor_epoch,
            retained_minimum_ordinal:self.floor_ordinal,
        };
        custody::assess(&self.base.base.ledger,&self.base.frozen_path,
            &pin,&self.path_a,&a,&self.path_b,&b)
    }
}
fn custody_reject(c:&EvidenceCase,expected:&str){
    let v=c.review();
    assert_eq!(v.reason,expected,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody);
    assert!(!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn custody_signed_evidence_documentary_hold(){
    let c=evidence_case();let v=c.review();
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn custody_cross_session_same_history(){
    let c=evidence_case();assert!(c.review().documentary_consistent);
    assert!(c.review().documentary_consistent);
}
#[test]fn custody_missing_enrollment_record_denied(){
    let c=evidence_case();fs::remove_file(&c.path_b).unwrap();
    custody_reject(&c,"CUSTODY_RECORD_MISSING");
}
#[test]fn custody_replaced_record_rejected_by_external_pin(){
    let c=evidence_case();let mut raw=fs::read(&c.path_a).unwrap();raw[4]^=1;
    fs::write(&c.path_a,raw).unwrap();
    custody_reject(&c,"CUSTODY_RECORD_PIN_MISMATCH");
}
#[test]fn custody_forged_enrollment_signature_denied(){
    let mut c=evidence_case();
    c.record_a.enrollment_signature=[0;64];
    let raw=c.record_a.encode();c.pin_a=sha256(&raw);fs::write(&c.path_a,raw).unwrap();
    custody_reject(&c,"CUSTODY_ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn custody_forged_checkpoint_signature_denied(){
    let mut c=evidence_case();
    c.record_b.checkpoint_signature=[0;64];
    let raw=c.record_b.encode();c.pin_b=sha256(&raw);fs::write(&c.path_b,raw).unwrap();
    custody_reject(&c,"CUSTODY_CHECKPOINT_SIGNATURE_INVALID");
}
#[test]fn custody_competing_valid_historical_tips_denied(){
    let mut c=evidence_case();c.record_b.retained_tip=[9;32];reissue_custody(&mut c,1);
    custody_reject(&c,"COMPETING_CUSTODY_HISTORIES");
}
#[test]fn custody_competing_valid_epochs_denied(){
    let mut c=evidence_case();c.record_b.retained_epoch+=1;reissue_custody(&mut c,1);
    custody_reject(&c,"COMPETING_CUSTODY_HISTORIES");
}
#[test]fn custody_retained_highwater_floor_denied(){
    let mut c=evidence_case();c.floor_epoch=c.record_a.retained_epoch+1;
    custody_reject(&c,"CUSTODY_RETAINED_ROLLBACK");
}
#[test]fn custody_rewritten_original_signed_checkpoint_denied(){
    let mut c=evidence_case();
    c.record_a.historical_head_sha256=[5;32];c.record_b.historical_head_sha256=[5;32];
    reissue_custody(&mut c,0);reissue_custody(&mut c,1);
    custody_reject(&c,"CUSTODY_ORIGINAL_HEAD_MISMATCH");
}
#[test]fn custody_torn_record_denied(){
    let mut c=evidence_case();
    let mut raw=fs::read(&c.path_b).unwrap();raw.pop();
    c.pin_b=sha256(&raw);fs::write(&c.path_b,raw).unwrap();
    custody_reject(&c,"CUSTODY_RECORD_SCHEMA_OR_LENGTH");
}
#[test]fn custody_original_journal_torn_denied(){
    let c=evidence_case();
    let mut raw=fs::read(&c.base.base.ledger).unwrap();raw.pop();
    fs::write(&c.base.base.ledger,raw).unwrap();
    custody_reject(&c,"ORIGINAL_HIGHWATER_REJECTED");
}
#[test]fn custody_substituted_authority_identity_denied(){
    let mut c=evidence_case();c.record_a.authority_id=[31;32];reissue_custody(&mut c,0);
    custody_reject(&c,"CUSTODY_IDENTITY_MISMATCH");
}
