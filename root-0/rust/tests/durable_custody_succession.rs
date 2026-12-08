include!("custody_highwater_succession.rs");
use root0_crypto::durable_custody_succession as durable025;

struct Case025 {
    original:SuccessionCase024,
    receipts:PathBuf,
}
impl Drop for Case025 {
    fn drop(&mut self){let _=fs::remove_file(&self.receipts);}
}
fn case025()->Case025{
    let original=fixture024();
    let receipts=original.path.with_extension("custody-025.receipts");
    Case025{original,receipts}
}
impl Case025{
    fn consume(&self,ordinal:u64,tip:[u8;32],floor:u64)->durable025::Verdict {
        let p=&self.original.prior;
        let original_pin=EnrollmentPin{
            exact_signed_bytes_sha256:p.base.retained_sha,
            signer_sec1:&p.base.signer_key,
            signer_key_sha256:sha256(&p.base.signer_key),
            minimum_epoch:p.base.min_epoch,
            minimum_ordinal:p.base.min_ordinal,
            original_prefix_sha256:sha256(&p.base.base.base.base.retained_prefix),
        };
        let pa=AuthorityPin{
            authority_id:[26;32],control_domain:[28;32],
            public_key_sec1:&p.key_a,public_key_sha256:sha256(&p.key_a),
            pinned_record_sha256:p.pin_a,retained_minimum_epoch:p.floor_epoch,
            retained_minimum_ordinal:p.floor_ordinal,
        };
        let pb=AuthorityPin{
            authority_id:[27;32],control_domain:[29;32],
            public_key_sec1:&p.key_b,public_key_sha256:sha256(&p.key_b),
            pinned_record_sha256:p.pin_b,retained_minimum_epoch:p.floor_epoch,
            retained_minimum_ordinal:p.floor_ordinal,
        };
        let successor=HighwaterSuccessorPin{
            successor_id:[30;32],successor_domain:[32;32],
            successor_key:&self.original.successor_key,
            successor_key_sha256:sha256(&self.original.successor_key),
            signed_succession_sha256:self.original.pin,
            retained_minimum_epoch:self.original.floor_epoch,
            retained_minimum_ordinal:self.original.floor_ordinal,
        };
        durable025::consume(
            &self.receipts,&p.base.base.ledger,&p.base.frozen_path,
            &original_pin,&p.path_a,&pa,&p.path_b,&pb,
            &self.original.path,&successor,ordinal,tip,floor)
    }
}
fn denied025(c:&Case025,o:u64,t:[u8;32],f:u64,expected:&str){
    let verdict=c.consume(o,t,f);
    assert_eq!(verdict.reason,expected,"{:?}",verdict);
    assert!(!verdict.documentary_consistent&&!verdict.independent_custody);
    assert!(!verdict.may_recover&&!verdict.physical_act_allowed);
}
#[test]fn durable025_first_receipt_is_documentary_only(){
    let c=case025();
    let v=c.consume(0,durable025::GENESIS,3);
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
    let state=durable025::inspect(&c.receipts).unwrap();
    assert_eq!(state.ordinal,1);
    assert_eq!(state.epoch,c.original.signed.successor_epoch);
    assert!(state.consumed.contains(&sha256(&fs::read(&c.original.path).unwrap())));
}
#[test]fn durable025_duplicate_across_sessions_denied(){
    let c=case025();assert!(c.consume(0,durable025::GENESIS,3).documentary_consistent);
    let state=durable025::inspect(&c.receipts).unwrap();
    denied025(&c,state.ordinal,state.tip,3,"CUSTODY_SUCCESSOR_ALREADY_CONSUMED");
}
#[test]fn durable025_stale_tip_denied(){
    let c=case025();assert!(c.consume(0,durable025::GENESIS,3).documentary_consistent);
    denied025(&c,0,durable025::GENESIS,3,"CUSTODY_RETAINED_TIP_MISMATCH");
}
#[test]fn durable025_torn_tail_not_repaired(){
    let c=case025();assert!(c.consume(0,durable025::GENESIS,3).documentary_consistent);
    let mut data=fs::read(&c.receipts).unwrap();data.pop();
    fs::write(&c.receipts,data).unwrap();
    assert_eq!(durable025::inspect(&c.receipts).unwrap_err(),"TORN_CUSTODY_RECEIPT");
    denied025(&c,0,durable025::GENESIS,3,"TORN_CUSTODY_RECEIPT");
}
#[test]fn durable025_corrupt_receipt_denied(){
    let c=case025();assert!(c.consume(0,durable025::GENESIS,3).documentary_consistent);
    let mut data=fs::read(&c.receipts).unwrap();let last=data.len()-1;data[last]^=1;
    fs::write(&c.receipts,data).unwrap();
    assert_eq!(durable025::inspect(&c.receipts).unwrap_err(),"CUSTODY_RECEIPT_HASH_CORRUPT");
}
#[test]fn durable025_competing_writer_denied(){
    let c=case025();let lock=c.receipts.with_extension("custody.lock");
    fs::write(&lock,b"owned").unwrap();
    denied025(&c,0,durable025::GENESIS,3,"CUSTODY_WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());fs::remove_file(lock).unwrap();
}
#[test]fn durable025_successor_floor_denied(){
    let c=case025();
    denied025(&c,0,durable025::GENESIS,c.original.signed.successor_epoch+1,"CUSTODY_SUCCESSOR_EPOCH_ROLLBACK");
    assert!(!c.receipts.exists());
}
#[test]fn durable025_missing_source_denied(){
    let c=case025();fs::remove_file(&c.original.prior.base.base.ledger).unwrap();
    denied025(&c,0,durable025::GENESIS,3,"PREDECESSOR_CUSTODY_REJECTED");
}
#[test]fn durable025_forged_successor_signature_denied(){
    let mut c=case025();c.original.signed.successor_signature=[0;64];
    let bytes=c.original.signed.encode();
    c.original.pin=sha256(&bytes);
    fs::write(&c.original.path,bytes).unwrap();
    denied025(&c,0,durable025::GENESIS,3,"SUCCESSOR_SIGNATURE_INVALID");
    assert!(!c.receipts.exists());
}
#[test]fn durable025_forged_parent_signature_denied(){
    let mut c=case025();c.original.signed.predecessor_signature=[0;64];
    let bytes=c.original.signed.encode();
    c.original.pin=sha256(&bytes);
    fs::write(&c.original.path,bytes).unwrap();
    denied025(&c,0,durable025::GENESIS,3,"PREDECESSOR_SIGNATURE_INVALID");
}
#[test]fn durable025_changed_original_highwater_denied(){
    let mut c=case025();c.original.signed.original_highwater_sha256=[9;32];
    resign024(&mut c.original);
    denied025(&c,0,durable025::GENESIS,3,"SUCCESSION_ORIGINAL_HEAD_CHANGED");
}
#[test]fn durable025_changed_original_tip_denied(){
    let mut c=case025();c.original.signed.original_tip=[9;32];
    resign024(&mut c.original);
    denied025(&c,0,durable025::GENESIS,3,"SUCCESSION_ANCESTRY_MISMATCH");
}
#[test]fn durable025_missing_signed_successor_denied(){
    let c=case025();fs::remove_file(&c.original.path).unwrap();
    denied025(&c,0,durable025::GENESIS,3,"SUCCESSION_FILE_MISSING");
}
