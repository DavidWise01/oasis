include!("witness_succession.rs");
use root0_crypto::successor_consumption as journal;

fn new_journal(c:&SuccessionCase)->PathBuf{
    c.base.journal.with_extension("successor.journal")
}
fn consume_case(c:&SuccessionCase,path:&std::path::Path,ordinal:u64,
    tip:[u8;32],floor:u64)->journal::Verdict{
    let a=WitnessPin{witness_id:[1;32],control_domain:[3;32],
        independently_attested:true,key_sec1:&c.base.key_a,
        key_sha256:sha256(&c.base.key_a)};
    let b=WitnessPin{witness_id:[2;32],control_domain:[4;32],
        independently_attested:true,key_sec1:&c.base.key_b,
        key_sha256:sha256(&c.base.key_b)};
    let next=SuccessorPin{expected_id:[5;32],expected_domain:[6;32],
        independently_attested:c.attested,key_sec1:&c.successor_key,
        key_sha256:sha256(&c.successor_key),
        minimum_successor_epoch:c.floor,consumed_challenges:&c.consumed};
    journal::consume(path,&c.base.journal,&c.base.checkpoint,c.base.frozen_pin,
        &c.base.a,&a,&c.base.b,&b,&c.signed,&next,ordinal,tip,floor)
}
fn deny_journal(v:journal::Verdict,reason:&str){
    assert_eq!(v.reason,reason,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn durable_consumption_success_stays_hold(){
    let c=succession_case();let path=new_journal(&c);
    let v=consume_case(&c,&path,0,journal::GENESIS,2);
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
    let state=journal::inspect(&path).unwrap();
    assert_eq!(state.ordinal,1);
    assert_eq!(state.highwater_epoch,2);
    assert!(state.consumed.contains(&c.signed.challenge));
    fs::remove_file(path).unwrap();
}
#[test]fn consumed_challenge_rejected_after_cross_session_inspection(){
    let c=succession_case();let path=new_journal(&c);
    assert!(consume_case(&c,&path,0,journal::GENESIS,2).documentary_consistent);
    let prior=journal::inspect(&path).unwrap();
    deny_journal(consume_case(&c,&path,prior.ordinal,prior.tip,2),"SUCCESSOR_ONE_USE_REPLAY");
    fs::remove_file(path).unwrap();
}
#[test]fn retained_prior_tip_mismatch_denied(){
    let c=succession_case();let path=new_journal(&c);
    assert!(consume_case(&c,&path,0,journal::GENESIS,2).documentary_consistent);
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"SUCCESSOR_RETAINED_TIP_MISMATCH");
    fs::remove_file(path).unwrap();
}
#[test]fn missing_original_source_denied_without_append(){
    let c=succession_case();let path=new_journal(&c);
    fs::remove_file(&c.base.journal).unwrap();
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"PREDECESSOR_WITNESS_REVIEW_FAILED");
    assert!(!path.exists());
}
#[test]fn original_frozen_checkpoint_substitution_denied(){
    let c=succession_case();let path=new_journal(&c);
    fs::write(&c.base.checkpoint,b"changed").unwrap();
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"PREDECESSOR_WITNESS_REVIEW_FAILED");
    assert!(!path.exists());
}
#[test]fn torn_tail_denied_without_repair(){
    let c=succession_case();let path=new_journal(&c);
    assert!(consume_case(&c,&path,0,journal::GENESIS,2).documentary_consistent);
    let original=fs::read(&path).unwrap();
    fs::write(&path,&original[..original.len()-4]).unwrap();
    assert_eq!(journal::inspect(&path).unwrap_err(),"TORN_SUCCESSOR_TAIL");
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"TORN_SUCCESSOR_TAIL");
    fs::remove_file(path).unwrap();
}
#[test]fn corrupted_hash_denied(){
    let c=succession_case();let path=new_journal(&c);
    assert!(consume_case(&c,&path,0,journal::GENESIS,2).documentary_consistent);
    let mut data=fs::read(&path).unwrap();
    let last=data.len()-1;data[last]^=1;
    fs::write(&path,data).unwrap();
    assert_eq!(journal::inspect(&path).unwrap_err(),"SUCCESSOR_HASH_CORRUPTION");
    fs::remove_file(path).unwrap();
}
#[test]fn journal_magic_substitution_denied(){
    let c=succession_case();let path=new_journal(&c);
    fs::write(&path,b"bad").unwrap();
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"SUCCESSOR_JOURNAL_MAGIC");
    fs::remove_file(path).unwrap();
}
#[test]fn concurrent_writer_lock_denied(){
    let c=succession_case();let path=new_journal(&c);
    let lock=path.with_extension("successor.lock");
    fs::write(&lock,b"held").unwrap();
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"SUCCESSOR_WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());
    fs::remove_file(lock).unwrap();
}
#[test]fn epoch_floor_above_proposed_denied(){
    let c=succession_case();let path=new_journal(&c);
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,3),"SUCCESSOR_EPOCH_ROLLBACK");
    assert!(!path.exists());
}
#[test]fn unsigned_successor_denied_without_append(){
    let mut c=succession_case();let path=new_journal(&c);
    c.signed.successor_signature=[0;64];
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"SUCCESSOR_SIGNATURE_INVALID");
    assert!(!path.exists());
}
#[test]fn retained_history_replacement_denied_without_append(){
    let mut c=succession_case();let path=new_journal(&c);
    c.signed.original_tip=[2;32];sign_succession(&mut c);
    deny_journal(consume_case(&c,&path,0,journal::GENESIS,2),"HISTORICAL_ANCESTRY_CHANGED");
    assert!(!path.exists());
}
