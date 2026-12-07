// Synthetic-only AETHER-608 qualification. No operational release.
include!("aether607_frozen_consumption_readback.rs");
use aether_evidence::custodian_consumption_608 as c608;

fn attempt608(
    f:&Frozen607,challenge:&str,head:&str,sequence:u64,floor:u64,
)->c608::Verdict{
    c608::consume(
        &f.base.dir.join("605.jsonl"),
        &f.checkpoint_a(),&f.checkpoint_b(),
        &f.enrollment_a(),&f.enrollment_b(),
        &f.highwater_policy,&f.policy,
        challenge,&[],&f.base.dir.join("608.jsonl"),
        head,sequence,floor,
    )
}
fn reject608(v:&c608::Verdict,reason:&str){
    assert!(!v.consumed,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r.contains(reason)),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn append_exact_receipt_documentary_only_608(){
    let f=frozen607();
    let v=attempt608(&f,"consume-608",c608::GENESIS,0,0);
    assert!(v.consumed&&v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn cross_session_replay_challenge_608(){
    let f=frozen607();
    let a=attempt608(&f,"consume-608",c608::GENESIS,0,0);assert!(a.consumed);
    reject608(&attempt608(&f,"consume-608",a.local_tip_sha256.as_deref().unwrap(),1,1),
        "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
}
#[test]fn cross_session_replay_enrollment_608(){
    let f=frozen607();
    let a=attempt608(&f,"consume-608",c608::GENESIS,0,0);assert!(a.consumed);
    reject608(&attempt608(&f,"another-consume-608",a.local_tip_sha256.as_deref().unwrap(),1,1),
        "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
}
#[test]fn prior_head_stale_608(){
    let f=frozen607();
    assert!(attempt608(&f,"consume-608",c608::GENESIS,0,0).consumed);
    reject608(&attempt608(&f,"second-608",c608::GENESIS,0,0),
        "RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
}
#[test]fn prior_sequence_stale_608(){
    let f=frozen607();
    let a=attempt608(&f,"consume-608",c608::GENESIS,0,0);
    reject608(&attempt608(&f,"second-608",a.local_tip_sha256.as_deref().unwrap(),0,0),
        "RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
}
#[test]fn retained_floor_above_local_journal_608(){
    let f=frozen607();
    reject608(&attempt608(&f,"consume-608",c608::GENESIS,0,2),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn colliding_enrollment_challenge_608(){
    let f=frozen607();
    reject608(&attempt608(&f,"enrollment-607",c608::GENESIS,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn colliding_checkpoint_challenge_608(){
    let f=frozen607();
    reject608(&attempt608(&f,"checkpoint-606",c608::GENESIS,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn journal_torn_tail_608(){
    let f=frozen607();fs::write(f.base.dir.join("608.jsonl"),b"torn").unwrap();
    reject608(&attempt608(&f,"consume-608",c608::GENESIS,0,0),"JOURNAL_TORN_TAIL");
}
#[test]fn journal_corrupted_hash_608(){
    let f=frozen607();
    let a=attempt608(&f,"consume-608",c608::GENESIS,0,0);assert!(a.consumed);
    let path=f.base.dir.join("608.jsonl");
    let altered=fs::read_to_string(&path).unwrap().replace("consume-608","mutated");
    fs::write(path,altered).unwrap();
    reject608(&attempt608(&f,"next-608",a.local_tip_sha256.as_deref().unwrap(),1,1),
        "JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn competing_writer_lock_608(){
    let f=frozen607();let lock=f.base.dir.join("608.aether608.lock");
    fs::write(&lock,b"claimed").unwrap();
    reject608(&attempt608(&f,"consume-608",c608::GENESIS,0,0),
        "WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists(),"must not delete a conflicting writer's lock");
}
#[test]fn substituted_enrollment_acquisition_608(){
    let f=frozen607();fs::write(f.enrollment_b(),b"bad").unwrap();
    reject608(&attempt608(&f,"consume-608",c608::GENESIS,0,0),
        "READBACK_607_FAILED");
}
#[test]fn forged_custodian_enrollment_608(){
    let mut f=frozen607();
    f.highwater.signature_hex="00".repeat(64);f.write_enrollments();
    reject608(&attempt608(&f,"consume-608",c608::GENESIS,0,0),
        "ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn missing_historical_605_608(){
    let f=frozen607();fs::remove_file(f.base.dir.join("605.jsonl")).unwrap();
    reject608(&attempt608(&f,"consume-608",c608::GENESIS,0,0),
        "READBACK_607_FAILED");
}
#[test]fn inspect_clean_genesis_608(){
    let f=frozen607();let state=c608::inspect(&f.base.dir.join("608.jsonl")).unwrap();
    assert_eq!(state.sequence,0);assert_eq!(state.head,c608::GENESIS);
}
#[test]fn inspect_receipt_roundtrip_608(){
    let f=frozen607();
    let v=attempt608(&f,"consume-608",c608::GENESIS,0,0);assert!(v.consumed);
    let state=c608::inspect(&f.base.dir.join("608.jsonl")).unwrap();
    assert_eq!(state.sequence,1);
    assert_eq!(state.head,v.local_tip_sha256.unwrap());
    assert!(state.used_challenges.contains("consume-608"));
}
