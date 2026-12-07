// AETHER-620 documentary-only, synthetic cross-session qualification.
include!("aether619_frozen_custodian_enrollment.rs");
use aether_evidence::custodian_consumption_620 as c620;

fn attempt620(f:&Fixture619,nonce:&str,tip:&str,ordinal:u64,
    source_floor:u64,sequence_floor:u64,original_floor:u64,witness_floor:u64)->c620::Verdict{
    c620::consume(&f.root().join("617.jsonl"),
        &f.ca(),&f.cb(),&f.ea(),&f.eb(),
        &f.policy618,&f.policy619,nonce,&[],
        &f.root().join("620.jsonl"),tip,ordinal,
        source_floor,sequence_floor,original_floor,witness_floor)
}
fn deny620(v:&c620::Verdict,needle:&str){
    assert!(!v.consumed,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r.contains(needle)),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn first_consumption_documentary_only_620(){
    let f=fixture619();let v=attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0);
    assert!(v.consumed&&v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.source_ordinal,Some(1));assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn persistent_same_challenge_replay_620(){
    let f=fixture619();let a=attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0);
    assert!(a.consumed);
    deny620(&attempt620(&f,"consume-620",a.local_tip_sha256.as_deref().unwrap(),1,1,1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_CUSTODIAN_REPLAY");
}
#[test]fn persistent_same_enrollment_new_challenge_620(){
    let f=fixture619();let a=attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0);
    assert!(a.consumed);
    deny620(&attempt620(&f,"another-consume-620",a.local_tip_sha256.as_deref().unwrap(),1,1,1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_CUSTODIAN_REPLAY");
}
#[test]fn stale_head_620(){
    let f=fixture619();assert!(attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0).consumed);
    deny620(&attempt620(&f,"other-617",c620::GENESIS,0,0,0,0,0),
        "RETAINED_PRIOR_HEAD_OR_ORDINAL_MISMATCH");
}
#[test]fn stale_ordinal_620(){
    let f=fixture619();let a=attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0);
    deny620(&attempt620(&f,"other-617",a.local_tip_sha256.as_deref().unwrap(),0,0,0,0,0),
        "RETAINED_PRIOR_HEAD_OR_ORDINAL_MISMATCH");
}
#[test]fn source_floor_above_journal_620(){
    let f=fixture619();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,2,0,0,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn sequence_floor_above_journal_620(){
    let f=fixture619();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,2,0,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn original_floor_above_journal_620(){
    let f=fixture619();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,2,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn witness_floor_above_journal_620(){
    let f=fixture619();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,2),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn enrollment_challenge_collision_620(){
    let f=fixture619();
    deny620(&attempt620(&f,"enrollment-619",c620::GENESIS,0,0,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn highwater_challenge_collision_620(){
    let f=fixture619();
    deny620(&attempt620(&f,"checkpoint-618",c620::GENESIS,0,0,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn torn_journal_620(){
    let f=fixture619();fs::write(f.root().join("620.jsonl"),b"torn").unwrap();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0),
        "JOURNAL_TORN_TAIL");
}
#[test]fn corrupted_receipt_620(){
    let f=fixture619();let a=attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0);
    assert!(a.consumed);
    let p=f.root().join("620.jsonl");
    let altered=fs::read_to_string(&p).unwrap().replace("consume-620","altered");
    fs::write(&p,altered).unwrap();
    deny620(&attempt620(&f,"other-617",a.local_tip_sha256.as_deref().unwrap(),1,1,1,1,1),
        "JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn competing_writer_lock_preserved_620(){
    let f=fixture619();let lock=f.root().join("620.aether620.lock");
    fs::write(&lock,b"busy").unwrap();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0),
        "WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());
}
#[test]fn missing_checkpoint_source_620(){
    let f=fixture619();fs::remove_file(f.ca()).unwrap();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0),
        "SOURCE_ACQUISITION_MISSING");
}
#[test]fn divergent_checkpoint_620(){
    let f=fixture619();fs::write(f.cb(),b"substituted").unwrap();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0),
        "READBACK_619_FAILED");
}
#[test]fn forged_enrollment_signature_620(){
    let mut f=fixture619();f.signed619.signature_hex="00".repeat(64);
    f.write_enrollment();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0),
        "ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_custodian_key_620(){
    let mut f=fixture619();f.signed619.record.custodian_key_sha256="a".repeat(64);
    f.resign();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0),
        "CUSTODIAN_KEY_SUBSTITUTION_OR_COLLISION");
}
#[test]fn missing_original_617_journal_620(){
    let f=fixture619();fs::remove_file(f.root().join("617.jsonl")).unwrap();
    deny620(&attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0),
        "READBACK_619_FAILED");
}
#[test]fn roundtrip_and_immutable_hold_620(){
    let f=fixture619();let v=attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0);
    assert!(v.consumed);
    let s=c620::inspect(&f.root().join("620.jsonl")).unwrap();
    assert_eq!(s.ordinal,1);assert_eq!(s.head,v.local_tip_sha256.unwrap());
    assert_eq!(s.source_ordinal,1);assert_eq!(s.original_source_sequence,1);
    assert!(s.challenges.contains("consume-620"));
    assert!(s.custodian_epochs.contains(&("custodian-619".into(),1)));
}
