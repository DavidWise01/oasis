// AETHER-614 synthetic documentary-only persistent succession qualification.
include!("aether613_frozen_custodian_succession.rs");
use aether_evidence::custodian_succession_consumption_614 as c614;

fn attempt614(f:&Fixture613,nonce:&str,tip:&str,ordinal:u64,
    source_floor:u64,original_floor:u64,witness_floor:u64)->c614::Verdict{
    c614::consume(&f.base.base.base.dir.join("611.jsonl"),
        &f.ca(),&f.cb(),&f.ea(),&f.eb(),&f.policy612,&f.policy613,
        nonce,&[],&f.base.base.base.dir.join("614.jsonl"),tip,ordinal,
        source_floor,original_floor,witness_floor)
}
fn deny614(v:&c614::Verdict,needle:&str){
    assert!(!v.consumed,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r.contains(needle)),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn documentary_single_consumption_holds_614(){
    let f=fixture613();let v=attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0);
    assert!(v.consumed&&v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.source_sequence,Some(1));
    assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn cross_session_same_challenge_replayed_614(){
    let f=fixture613();let v=attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0);
    assert!(v.consumed);
    deny614(&attempt614(&f,"consume-614",v.local_tip_sha256.as_deref().unwrap(),1,1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_CUSTODIAN_REPLAY");
}
#[test]fn cross_session_same_enrollment_different_challenge_614(){
    let f=fixture613();let v=attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0);
    assert!(v.consumed);
    deny614(&attempt614(&f,"new-consume-614",v.local_tip_sha256.as_deref().unwrap(),1,1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_CUSTODIAN_REPLAY");
}
#[test]fn stale_prior_tip_614(){
    let f=fixture613();assert!(attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0).consumed);
    deny614(&attempt614(&f,"new-consume-614",c614::GENESIS,0,0,0,0),
        "RETAINED_PRIOR_HEAD_OR_ORDINAL_MISMATCH");
}
#[test]fn stale_prior_ordinal_614(){
    let f=fixture613();let v=attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0);
    deny614(&attempt614(&f,"new-consume-614",v.local_tip_sha256.as_deref().unwrap(),0,0,0,0),
        "RETAINED_PRIOR_HEAD_OR_ORDINAL_MISMATCH");
}
#[test]fn retained_source_floor_exceeds_journal_614(){
    let f=fixture613();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,2,0,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn retained_original_floor_exceeds_journal_614(){
    let f=fixture613();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,2,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn retained_witness_floor_exceeds_journal_614(){
    let f=fixture613();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,2),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn enrollment_challenge_collision_614(){
    let f=fixture613();
    deny614(&attempt614(&f,"enrollment-613",c614::GENESIS,0,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn highwater_challenge_collision_614(){
    let f=fixture613();
    deny614(&attempt614(&f,"checkpoint-612",c614::GENESIS,0,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn torn_journal_tail_614(){
    let f=fixture613();
    fs::write(f.base.base.base.dir.join("614.jsonl"),b"torn").unwrap();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0),"JOURNAL_TORN_TAIL");
}
#[test]fn hash_chain_corruption_614(){
    let f=fixture613();let a=attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0);
    assert!(a.consumed);
    let p=f.base.base.base.dir.join("614.jsonl");
    let mutated=fs::read_to_string(&p).unwrap().replace("consume-614","changed");
    fs::write(&p,mutated).unwrap();
    deny614(&attempt614(&f,"next-614",a.local_tip_sha256.as_deref().unwrap(),1,1,1,1),
        "JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn competing_writer_lock_preserved_614(){
    let f=fixture613();let lock=f.base.base.base.dir.join("614.aether614.lock");
    fs::write(&lock,b"held").unwrap();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0),
        "WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());
}
#[test]fn divergent_checkpoint_reads_614(){
    let f=fixture613();fs::write(f.cb(),b"divergent").unwrap();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0),
        "READBACK_613_FAILED");
}
#[test]fn divergent_enrollment_reads_614(){
    let f=fixture613();fs::write(f.eb(),b"divergent").unwrap();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0),
        "READBACK_613_FAILED");
}
#[test]fn forged_custodian_signature_614(){
    let mut f=fixture613();f.signed613.signature_hex="00".repeat(64);
    f.write_enrollment();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0),
        "ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_custodian_key_614(){
    let mut f=fixture613();
    f.signed613.record.custodian_key_sha256="c".repeat(64);
    f.resign();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0),
        "CUSTODIAN_KEY_SUBSTITUTION_OR_COLLISION");
}
#[test]fn source_journal_removed_614(){
    let f=fixture613();fs::remove_file(f.base.base.base.dir.join("611.jsonl")).unwrap();
    deny614(&attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0),
        "READBACK_613_FAILED");
}
#[test]fn inspect_clean_genesis_614(){
    let f=fixture613();
    let s=c614::inspect(&f.base.base.base.dir.join("614.jsonl")).unwrap();
    assert_eq!(s.ordinal,0);assert_eq!(s.head,c614::GENESIS);
}
#[test]fn exact_receipt_roundtrip_614(){
    let f=fixture613();let v=attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0);
    assert!(v.consumed);
    let s=c614::inspect(&f.base.base.base.dir.join("614.jsonl")).unwrap();
    assert_eq!(s.ordinal,1);assert_eq!(s.source_sequence,1);
    assert_eq!(s.original_source_sequence,1);
    assert_eq!(s.head,v.local_tip_sha256.unwrap());
    assert!(s.challenges.contains("consume-614"));
    assert!(s.custodian_epochs.contains(&("custodian-613".into(),1)));
}
