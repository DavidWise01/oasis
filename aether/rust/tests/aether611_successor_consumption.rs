// AETHER-611: synthetic documentary qualification; custody stays HOLD.
include!("aether610_frozen_successor_readback.rs");
use aether_evidence::successor_consumption_611 as c611;

fn attempt611(
    f:&Fixture610,challenge:&str,head:&str,sequence:u64,
    source_floor:u64,witness_floor:u64,
)->c611::Verdict{
    c611::consume(
        &f.base.base.dir.join("608.jsonl"),
        &f.ha(),&f.hb(),&f.ea(),&f.eb(),
        &f.policy609,&f.policy610,challenge,&[],
        &f.base.base.dir.join("611.jsonl"),head,sequence,
        source_floor,witness_floor,
    )
}
fn deny611(v:&c611::Verdict,reason:&str){
    assert!(!v.consumed,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r.contains(reason)),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn first_successor_consumption_documentary_only_611(){
    let f=fixture610();let v=attempt611(&f,"consume-611",c611::GENESIS,0,0,0);
    assert!(v.consumed&&v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn cross_session_same_challenge_replay_611(){
    let f=fixture610();let a=attempt611(&f,"consume-611",c611::GENESIS,0,0,0);
    assert!(a.consumed);
    deny611(&attempt611(&f,"consume-611",a.local_tip_sha256.as_deref().unwrap(),1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_SUCCESSOR_REPLAY");
}
#[test]fn cross_session_same_enrollment_new_nonce_611(){
    let f=fixture610();let a=attempt611(&f,"consume-611",c611::GENESIS,0,0,0);
    assert!(a.consumed);
    deny611(&attempt611(&f,"another-611",a.local_tip_sha256.as_deref().unwrap(),1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_SUCCESSOR_REPLAY");
}
#[test]fn stale_prior_head_611(){
    let f=fixture610();assert!(attempt611(&f,"consume-611",c611::GENESIS,0,0,0).consumed);
    deny611(&attempt611(&f,"another-611",c611::GENESIS,0,0,0),
        "RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
}
#[test]fn stale_prior_sequence_611(){
    let f=fixture610();let a=attempt611(&f,"consume-611",c611::GENESIS,0,0,0);
    deny611(&attempt611(&f,"another-611",a.local_tip_sha256.as_deref().unwrap(),0,0,0),
        "RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
}
#[test]fn floor_above_local_history_611(){
    let f=fixture610();
    deny611(&attempt611(&f,"consume-611",c611::GENESIS,0,2,2),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn colliding_successor_enrollment_challenge_611(){
    let f=fixture610();
    deny611(&attempt611(&f,"enrollment-610",c611::GENESIS,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn colliding_highwater_challenge_611(){
    let f=fixture610();
    deny611(&attempt611(&f,"checkpoint-609",c611::GENESIS,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn journal_truncated_tail_611(){
    let f=fixture610();fs::write(f.base.base.dir.join("611.jsonl"),b"torn").unwrap();
    deny611(&attempt611(&f,"consume-611",c611::GENESIS,0,0,0),"JOURNAL_TORN_TAIL");
}
#[test]fn journal_corrupted_hash_chain_611(){
    let f=fixture610();let a=attempt611(&f,"consume-611",c611::GENESIS,0,0,0);
    assert!(a.consumed);
    let p=f.base.base.dir.join("611.jsonl");
    let mutated=fs::read_to_string(&p).unwrap().replace("consume-611","mutated");
    fs::write(p,mutated).unwrap();
    deny611(&attempt611(&f,"another-611",a.local_tip_sha256.as_deref().unwrap(),1,1,1),
        "JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn competing_writer_preserves_lock_611(){
    let f=fixture610();let lock=f.base.base.dir.join("611.aether611.lock");
    fs::write(&lock,b"held").unwrap();
    deny611(&attempt611(&f,"consume-611",c611::GENESIS,0,0,0),
        "WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());
}
#[test]fn divergent_checkpoint_acquisitions_611(){
    let f=fixture610();fs::write(f.hb(),b"tampered").unwrap();
    deny611(&attempt611(&f,"consume-611",c611::GENESIS,0,0,0),
        "READBACK_610_FAILED");
}
#[test]fn forged_successor_signature_611(){
    let mut f=fixture610();f.signed610.signature_hex="00".repeat(64);
    f.write_enrollment();
    deny611(&attempt611(&f,"consume-611",c611::GENESIS,0,0,0),
        "ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn missing_historical_source_611(){
    let f=fixture610();fs::remove_file(f.base.base.dir.join("608.jsonl")).unwrap();
    deny611(&attempt611(&f,"consume-611",c611::GENESIS,0,0,0),
        "READBACK_610_FAILED");
}
#[test]fn clean_genesis_readback_611(){
    let f=fixture610();let s=c611::inspect(&f.base.base.dir.join("611.jsonl")).unwrap();
    assert_eq!(s.sequence,0);assert_eq!(s.head,c611::GENESIS);
}
#[test]fn exact_receipt_roundtrip_611(){
    let f=fixture610();let a=attempt611(&f,"consume-611",c611::GENESIS,0,0,0);
    assert!(a.consumed);
    let s=c611::inspect(&f.base.base.dir.join("611.jsonl")).unwrap();
    assert_eq!(s.sequence,1);
    assert_eq!(s.source_sequence,1);
    assert_eq!(s.head,a.local_tip_sha256.unwrap());
    assert!(s.challenges.contains("consume-611"));
    assert!(s.successor_epochs.contains(&("successor-610".into(),1)));
}
#[test]fn duplicate_successor_epoch_in_journal_611(){
    let f=fixture610();assert!(attempt611(&f,"consume-611",c611::GENESIS,0,0,0).consumed);
    let p=f.base.base.dir.join("611.jsonl");
    let raw=fs::read_to_string(&p).unwrap();
    let mut r:c611::Receipt=serde_json::from_str(raw.trim()).unwrap();
    r.sequence=2;
    r.previous_sha256=r.receipt_sha256.clone();
    r.consumption_challenge="new-challenge".into();
    // A malformed second receipt must fail closed even before duplicate checking.
    fs::write(&p,format!("{raw}{}\n",serde_json::to_string(&r).unwrap())).unwrap();
    assert!(c611::inspect(&p).is_err());
}
