include!("successor_consumption.rs");
use root0_crypto::signed_successor_highwater::{self as hw,SignedHighwater,RetainedPin};

struct HighwaterCase{
    origin:SuccessionCase,
    journal:PathBuf,
    checkpoint:PathBuf,
    signed:SignedHighwater,
    signer_key:Vec<u8>,
    pinned_bytes:[u8;32],
    min_ordinal:u64,
    min_epoch:u64,
}
impl Drop for HighwaterCase{
    fn drop(&mut self){let _=fs::remove_file(&self.journal);let _=fs::remove_file(&self.checkpoint);}
}
fn resign_highwater(c:&mut HighwaterCase){
    let signer=SigningKey::from_slice(&[15u8;32]).unwrap();
    let sig:Signature=signer.sign(&c.signed.message());
    c.signed.signature=sig.to_bytes().into();
    let bytes=c.signed.encode();
    c.pinned_bytes=sha256(&bytes);
    fs::write(&c.checkpoint,bytes).unwrap();
}
fn highwater_case()->HighwaterCase{
    let origin=succession_case();
    let journal=new_journal(&origin);
    let consumed=consume_case(&origin,&journal,0,journal::GENESIS,2);
    assert!(consumed.documentary_consistent,"{:?}",consumed);
    let state=journal::inspect(&journal).unwrap();
    let frozen=fs::read(&journal).unwrap();
    let signer=SigningKey::from_slice(&[15u8;32]).unwrap();
    let signer_key=VerifyingKey::from(&signer).to_encoded_point(false).as_bytes().to_vec();
    let checkpoint=journal.with_extension("signed.checkpoint");
    let signed=SignedHighwater{
        ordinal:state.ordinal,epoch:state.highwater_epoch,tip:state.tip,
        journal_sha256:sha256(&frozen),
        original_ordinal:origin.signed.original_ordinal,
        original_highwater:origin.signed.original_highwater,
        original_tip:origin.signed.original_tip,
        original_checkpoint_sha256:origin.signed.original_checkpoint_sha256,
        signature:[0;64],
    };
    let mut c=HighwaterCase{origin,journal,checkpoint,signed,signer_key,
        pinned_bytes:[0;32],min_ordinal:1,min_epoch:2};
    resign_highwater(&mut c);
    c
}
impl HighwaterCase{
    fn assess(&self)->hw::Verdict{
        let pin=RetainedPin{
            exact_checkpoint_sha256:self.pinned_bytes,
            signer_sec1:&self.signer_key,
            signer_key_sha256:sha256(&self.signer_key),
            minimum_ordinal:self.min_ordinal,
            minimum_epoch:self.min_epoch,
            expected_original_checkpoint_sha256:self.origin.signed.original_checkpoint_sha256,
        };
        hw::assess(&self.journal,&self.checkpoint,&pin)
    }
}
fn rejected(c:&HighwaterCase,why:&str){
    let v=c.assess();assert_eq!(v.reason,why,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn signed_highwater_documentary_only(){
    let c=highwater_case();let v=c.assess();
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn cross_run_identical_readback(){
    let c=highwater_case();assert!(c.assess().documentary_consistent);
    assert!(c.assess().documentary_consistent);
}
#[test]fn reused_old_retained_pin_rejects_replaced_checkpoint(){
    let c=highwater_case();let mut b=fs::read(&c.checkpoint).unwrap();b[30]^=1;
    fs::write(&c.checkpoint,b).unwrap();rejected(&c,"SIGNED_CHECKPOINT_PIN_MISMATCH");
}
#[test]fn forged_highwater_signature_rejected(){
    let mut c=highwater_case();c.signed.signature=[0;64];
    let raw=c.signed.encode();c.pinned_bytes=sha256(&raw);fs::write(&c.checkpoint,raw).unwrap();
    rejected(&c,"INVALID_HIGHWATER_SIGNATURE");
}
#[test]fn stale_epoch_below_retained_floor_rejected(){
    let mut c=highwater_case();c.min_epoch=3;
    rejected(&c,"SIGNED_HIGHWATER_ROLLBACK");
}
#[test]fn stale_ordinal_below_retained_floor_rejected(){
    let mut c=highwater_case();c.min_ordinal=2;
    rejected(&c,"SIGNED_HIGHWATER_ROLLBACK");
}
#[test]fn signed_competing_tip_rejected(){
    let mut c=highwater_case();c.signed.tip=[9;32];resign_highwater(&mut c);
    rejected(&c,"SUCCESSOR_HIGHWATER_MISMATCH");
}
#[test]fn signed_original_ancestry_substitution_rejected(){
    let mut c=highwater_case();c.signed.original_tip=[8;32];resign_highwater(&mut c);
    rejected(&c,"ORIGINAL_ANCESTRY_MISMATCH");
}
#[test]fn signed_original_checkpoint_substitution_rejected(){
    let mut c=highwater_case();c.signed.original_checkpoint_sha256=[7;32];resign_highwater(&mut c);
    rejected(&c,"ORIGINAL_CHECKPOINT_SUBSTITUTION");
}
#[test]fn torn_successor_journal_rejected_without_repair(){
    let c=highwater_case();let mut b=fs::read(&c.journal).unwrap();b.pop();
    fs::write(&c.journal,b).unwrap();rejected(&c,"SUCCESSOR_HISTORY_CORRUPT_OR_TORN");
}
#[test]fn missing_successor_journal_rejected(){
    let c=highwater_case();fs::remove_file(&c.journal).unwrap();
    rejected(&c,"SUCCESSOR_JOURNAL_MISSING");
}
#[test]fn missing_frozen_checkpoint_rejected(){
    let c=highwater_case();fs::remove_file(&c.checkpoint).unwrap();
    rejected(&c,"SIGNED_CHECKPOINT_MISSING");
}
#[test]fn appended_successor_journal_bytes_rejected(){
    let c=highwater_case();let mut b=fs::read(&c.journal).unwrap();b.push(1);
    fs::write(&c.journal,b).unwrap();rejected(&c,"SUCCESSOR_HISTORY_CORRUPT_OR_TORN");
}
#[test]fn signed_journal_digest_substitution_rejected(){
    let mut c=highwater_case();c.signed.journal_sha256=[6;32];resign_highwater(&mut c);
    rejected(&c,"SUCCESSOR_JOURNAL_BYTES_MISMATCH");
}
