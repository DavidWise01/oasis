// The AETHER-604 synthetic fixture is reused to test persistent 605 ingestion.
// Both fixtures remain documentary-only and untrusted as independent custody.
include!("aether604_frozen_witness_readback.rs");

use aether_evidence::enrollment_consumption_605 as consume605;
fn attempt(f:&Fixture,nonce:&str,prior:&str,seq:u64,highwater:u64)->consume605::Verdict{
    consume605::consume(&f.journal,&f.ca,&f.cb,&f.ea,&f.eb,
        &f.hp,&f.ep,nonce,&[],&f.dir.join("605.jsonl"),prior,seq,highwater)
}
fn denied(v:&consume605::Verdict,reason:&str){
    assert!(!v.consumed,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r.contains(reason)),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn first_consume_is_documentary_only_605(){
    let f=fixture();let v=attempt(&f,"consume-605",consume605::GENESIS,0,0);
    assert!(v.documentary_consistent&&v.consumed,"{:?}",v.reasons);
    assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn replay_same_challenge_cross_session_605(){
    let f=fixture();let a=attempt(&f,"consume-605",consume605::GENESIS,0,0);
    assert!(a.consumed,"{:?}",a.reasons);
    denied(&attempt(&f,"consume-605",a.local_tip_sha256.as_deref().unwrap(),1,1),
        "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
}
#[test]fn replay_enrollment_new_challenge_605(){
    let f=fixture();let a=attempt(&f,"consume-605",consume605::GENESIS,0,0);
    denied(&attempt(&f,"different-605",a.local_tip_sha256.as_deref().unwrap(),1,1),
        "PERSISTENT_CHALLENGE_OR_ENROLLMENT_REPLAY");
}
#[test]fn stale_prior_head_605(){
    let f=fixture();let a=attempt(&f,"consume-605",consume605::GENESIS,0,0);
    assert!(a.consumed);
    denied(&attempt(&f,"another-605",consume605::GENESIS,0,1),
        "RETAINED_PRIOR_HEAD_OR_SEQUENCE_MISMATCH");
}
#[test]fn retained_highwater_exceeds_observation_605(){
    let f=fixture();
    denied(&attempt(&f,"consume-605",consume605::GENESIS,0,2),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn enrollment_nonce_collision_605(){
    let f=fixture();
    denied(&attempt(&f,"enrollment-604",consume605::GENESIS,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn damaged_journal_tail_605(){
    let f=fixture();fs::write(f.dir.join("605.jsonl"),b"torn").unwrap();
    denied(&attempt(&f,"consume-605",consume605::GENESIS,0,0),
        "JOURNAL_TORN_TAIL");
}
#[test]fn corrupted_receipt_chain_605(){
    let f=fixture();let a=attempt(&f,"consume-605",consume605::GENESIS,0,0);
    let p=f.dir.join("605.jsonl");
    let s=fs::read_to_string(&p).unwrap().replace("consume-605","changed");
    fs::write(&p,s).unwrap();
    denied(&attempt(&f,"next-605",a.local_tip_sha256.as_deref().unwrap(),1,1),
        "JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn competing_writer_lock_605(){
    let f=fixture();let lock=f.dir.join("605.aether605.lock");
    fs::write(&lock,b"held").unwrap();
    denied(&attempt(&f,"consume-605",consume605::GENESIS,0,0),
        "WRITER_LOCK_UNAVAILABLE");
}
#[test]fn substituted_enrollment_readback_605(){
    let f=fixture();fs::write(&f.eb,b"substituted").unwrap();
    denied(&attempt(&f,"consume-605",consume605::GENESIS,0,0),
        "READBACK_604_FAILED");
}
