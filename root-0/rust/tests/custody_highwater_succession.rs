include!("authenticated_custody_evidence.rs");
use root0_crypto::custody_highwater_succession::{
    self as succession_gate,SignedSuccession as HighwaterSuccession,
    SuccessorPin as HighwaterSuccessorPin
};
struct SuccessionCase024{
    prior:EvidenceCase,
    path:PathBuf,
    signed:HighwaterSuccession,
    successor_key:Vec<u8>,
    pin:[u8;32],
    floor_epoch:u64,
    floor_ordinal:u64,
}
impl Drop for SuccessionCase024{
    fn drop(&mut self){let _=fs::remove_file(&self.path);}
}
fn resign024(c:&mut SuccessionCase024){
    let message=c.signed.message();
    let a=SigningKey::from_slice(&[26u8;32]).unwrap();
    let b=SigningKey::from_slice(&[30u8;32]).unwrap();
    let sa:Signature=a.sign(&message);
    let sb:Signature=b.sign(&message);
    c.signed.predecessor_signature=sa.to_bytes().into();
    c.signed.successor_signature=sb.to_bytes().into();
    let bytes=c.signed.encode();c.pin=sha256(&bytes);
    fs::write(&c.path,bytes).unwrap();
}
fn fixture024()->SuccessionCase024{
    let prior=evidence_case();
    let successor=SigningKey::from_slice(&[30u8;32]).unwrap();
    let successor_key=VerifyingKey::from(&successor).to_encoded_point(false).as_bytes().to_vec();
    let signed=HighwaterSuccession{
        predecessor_id:prior.record_a.authority_id,
        successor_id:[30;32],successor_control_domain:[32;32],
        predecessor_record_sha256:prior.pin_a,
        original_highwater_sha256:prior.base.retained_sha,
        original_tip:prior.record_a.retained_tip,
        predecessor_epoch:prior.record_a.retained_epoch,
        successor_epoch:prior.record_a.retained_epoch+1,
        retained_ordinal:prior.record_a.retained_ordinal,
        predecessor_signature:[0;64],successor_signature:[0;64],
    };
    let path=prior.base.frozen_path.with_extension("custody-succession-024");
    let floor_epoch=signed.successor_epoch;
    let floor_ordinal=signed.retained_ordinal;
    let mut c=SuccessionCase024{prior,path,signed,successor_key,
        pin:[0;32],floor_epoch,floor_ordinal};
    resign024(&mut c);c
}
impl SuccessionCase024 {
    fn review(&self)->succession_gate::Verdict{
        let original=EnrollmentPin{
            exact_signed_bytes_sha256:self.prior.base.retained_sha,
            signer_sec1:&self.prior.base.signer_key,
            signer_key_sha256:sha256(&self.prior.base.signer_key),
            minimum_epoch:self.prior.base.min_epoch,
            minimum_ordinal:self.prior.base.min_ordinal,
            original_prefix_sha256:sha256(&self.prior.base.base.base.base.retained_prefix),
        };
        let pa=AuthorityPin{
            authority_id:[26;32],control_domain:[28;32],
            public_key_sec1:&self.prior.key_a,
            public_key_sha256:sha256(&self.prior.key_a),
            pinned_record_sha256:self.prior.pin_a,
            retained_minimum_epoch:self.prior.floor_epoch,
            retained_minimum_ordinal:self.prior.floor_ordinal,
        };
        let pb=AuthorityPin{
            authority_id:[27;32],control_domain:[29;32],
            public_key_sec1:&self.prior.key_b,
            public_key_sha256:sha256(&self.prior.key_b),
            pinned_record_sha256:self.prior.pin_b,
            retained_minimum_epoch:self.prior.floor_epoch,
            retained_minimum_ordinal:self.prior.floor_ordinal,
        };
        let successor=HighwaterSuccessorPin{
            successor_id:[30;32],successor_domain:[32;32],
            successor_key:&self.successor_key,
            successor_key_sha256:sha256(&self.successor_key),
            signed_succession_sha256:self.pin,
            retained_minimum_epoch:self.floor_epoch,
            retained_minimum_ordinal:self.floor_ordinal,
        };
        succession_gate::assess(&self.prior.base.base.ledger,
            &self.prior.base.frozen_path,&original,
            &self.prior.path_a,&pa,&self.prior.path_b,&pb,
            &self.path,&successor)
    }
}
fn reject024(c:&SuccessionCase024,reason:&str){
    let v=c.review();assert_eq!(v.reason,reason,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody&&
        !v.may_recover&&!v.physical_act_allowed);
}
#[test]fn succession024_valid_documentary_only(){
    let c=fixture024();let v=c.review();
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn succession024_cross_session_exact_replay(){
    let c=fixture024();assert!(c.review().documentary_consistent);
    assert!(c.review().documentary_consistent);
}
#[test]fn succession024_rollback_epoch_denied(){
    let mut c=fixture024();c.signed.successor_epoch=c.signed.predecessor_epoch;
    resign024(&mut c);reject024(&c,"SUCCESSION_ROLLBACK");
}
#[test]fn succession024_external_floor_denied(){
    let mut c=fixture024();c.floor_epoch=c.signed.successor_epoch+1;
    reject024(&c,"SUCCESSION_ROLLBACK");
}
#[test]fn succession024_rewritten_historical_tip_denied(){
    let mut c=fixture024();c.signed.original_tip=[9;32];resign024(&mut c);
    reject024(&c,"SUCCESSION_ANCESTRY_MISMATCH");
}
#[test]fn succession024_parent_record_substitution_denied(){
    let mut c=fixture024();c.signed.predecessor_record_sha256=[9;32];
    resign024(&mut c);reject024(&c,"SUCCESSION_PARENT_CHANGED");
}
#[test]fn succession024_original_signed_head_substitution_denied(){
    let mut c=fixture024();c.signed.original_highwater_sha256=[9;32];
    resign024(&mut c);reject024(&c,"SUCCESSION_ORIGINAL_HEAD_CHANGED");
}
#[test]fn succession024_forged_predecessor_signature_denied(){
    let mut c=fixture024();c.signed.predecessor_signature=[0;64];
    let raw=c.signed.encode();c.pin=sha256(&raw);fs::write(&c.path,raw).unwrap();
    reject024(&c,"PREDECESSOR_SIGNATURE_INVALID");
}
#[test]fn succession024_forged_successor_signature_denied(){
    let mut c=fixture024();c.signed.successor_signature=[0;64];
    let raw=c.signed.encode();c.pin=sha256(&raw);fs::write(&c.path,raw).unwrap();
    reject024(&c,"SUCCESSOR_SIGNATURE_INVALID");
}
#[test]fn succession024_torn_frozen_bytes_denied(){
    let mut c=fixture024();let mut raw=fs::read(&c.path).unwrap();raw.pop();
    c.pin=sha256(&raw);fs::write(&c.path,raw).unwrap();
    reject024(&c,"SUCCESSION_SCHEMA_OR_LENGTH");
}
#[test]fn succession024_old_exact_pin_denied(){
    let c=fixture024();let mut raw=fs::read(&c.path).unwrap();raw[20]^=1;
    fs::write(&c.path,raw).unwrap();reject024(&c,"SUCCESSION_PIN_MISMATCH");
}
#[test]fn succession024_missing_source_denied(){
    let c=fixture024();fs::remove_file(&c.prior.base.base.ledger).unwrap();
    reject024(&c,"PREDECESSOR_CUSTODY_REJECTED");
}
#[test]fn succession024_missing_successor_record_denied(){
    let c=fixture024();fs::remove_file(&c.path).unwrap();
    reject024(&c,"SUCCESSION_FILE_MISSING");
}
