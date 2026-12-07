// AETHER-617 documentary-only, synthetic cross-session qualification.
include!("aether616_frozen_successor_enrollment.rs");
use aether_evidence::successor_custodian_consumption_617 as c617;

fn attempt617(f:&Fixture616,nonce:&str,tip:&str,ordinal:u64,
    source_floor:u64,sequence_floor:u64,original_floor:u64,witness_floor:u64)->c617::Verdict{
    c617::consume(&f.root().join("614.jsonl"),
        &f.ca(),&f.cb(),&f.ea(),&f.eb(),
        &f.policy615,&f.policy616,nonce,&[],
        &f.root().join("617.jsonl"),tip,ordinal,
        source_floor,sequence_floor,original_floor,witness_floor)
}
fn deny617(v:&c617::Verdict,needle:&str){
    assert!(!v.consumed,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r.contains(needle)),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn first_consumption_documentary_only_617(){
    let f=fixture616();let v=attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0);
    assert!(v.consumed&&v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.source_ordinal,Some(1));assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn persistent_same_challenge_replay_617(){
    let f=fixture616();let a=attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0);
    assert!(a.consumed);
    deny617(&attempt617(&f,"consume-617",a.local_tip_sha256.as_deref().unwrap(),1,1,1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_SUCCESSOR_REPLAY");
}
#[test]fn persistent_same_enrollment_new_challenge_617(){
    let f=fixture616();let a=attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0);
    assert!(a.consumed);
    deny617(&attempt617(&f,"another-consume-617",a.local_tip_sha256.as_deref().unwrap(),1,1,1,1,1),
        "PERSISTENT_CHALLENGE_ENROLLMENT_OR_SUCCESSOR_REPLAY");
}
#[test]fn stale_head_617(){
    let f=fixture616();assert!(attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0).consumed);
    deny617(&attempt617(&f,"other-617",c617::GENESIS,0,0,0,0,0),
        "RETAINED_PRIOR_HEAD_OR_ORDINAL_MISMATCH");
}
#[test]fn stale_ordinal_617(){
    let f=fixture616();let a=attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0);
    deny617(&attempt617(&f,"other-617",a.local_tip_sha256.as_deref().unwrap(),0,0,0,0,0),
        "RETAINED_PRIOR_HEAD_OR_ORDINAL_MISMATCH");
}
#[test]fn source_floor_above_journal_617(){
    let f=fixture616();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,2,0,0,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn sequence_floor_above_journal_617(){
    let f=fixture616();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,2,0,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn original_floor_above_journal_617(){
    let f=fixture616();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,2,0),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn witness_floor_above_journal_617(){
    let f=fixture616();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,2),
        "JOURNAL_BELOW_RETAINED_HIGHWATER");
}
#[test]fn enrollment_challenge_collision_617(){
    let f=fixture616();
    deny617(&attempt617(&f,"enrollment-616",c617::GENESIS,0,0,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn highwater_challenge_collision_617(){
    let f=fixture616();
    deny617(&attempt617(&f,"checkpoint-615",c617::GENESIS,0,0,0,0,0),
        "CHALLENGE_NONCE_REPLAY_OR_COLLISION");
}
#[test]fn torn_journal_617(){
    let f=fixture616();fs::write(f.root().join("617.jsonl"),b"torn").unwrap();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0),
        "JOURNAL_TORN_TAIL");
}
#[test]fn corrupted_receipt_617(){
    let f=fixture616();let a=attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0);
    assert!(a.consumed);
    let p=f.root().join("617.jsonl");
    let altered=fs::read_to_string(&p).unwrap().replace("consume-617","altered");
    fs::write(&p,altered).unwrap();
    deny617(&attempt617(&f,"other-617",a.local_tip_sha256.as_deref().unwrap(),1,1,1,1,1),
        "JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn competing_writer_lock_preserved_617(){
    let f=fixture616();let lock=f.root().join("617.aether617.lock");
    fs::write(&lock,b"busy").unwrap();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0),
        "WRITER_LOCK_UNAVAILABLE");
    assert!(lock.exists());
}
#[test]fn missing_checkpoint_source_617(){
    let f=fixture616();fs::remove_file(f.ca()).unwrap();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0),
        "SOURCE_ACQUISITION_MISSING");
}
#[test]fn divergent_checkpoint_617(){
    let f=fixture616();fs::write(f.cb(),b"substituted").unwrap();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0),
        "READBACK_616_FAILED");
}
#[test]fn forged_enrollment_signature_617(){
    let mut f=fixture616();f.signed616.signature_hex="00".repeat(64);
    f.write_enrollment();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0),
        "ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_successor_key_617(){
    let mut f=fixture616();f.signed616.record.successor_key_sha256="a".repeat(64);
    f.resign();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0),
        "SUCCESSOR_KEY_SUBSTITUTION_OR_COLLISION");
}
#[test]fn missing_original_614_journal_617(){
    let f=fixture616();fs::remove_file(f.root().join("614.jsonl")).unwrap();
    deny617(&attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0),
        "READBACK_616_FAILED");
}
#[test]fn roundtrip_and_immutable_hold_617(){
    let f=fixture616();let v=attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0);
    assert!(v.consumed);
    let s=c617::inspect(&f.root().join("617.jsonl")).unwrap();
    assert_eq!(s.ordinal,1);assert_eq!(s.head,v.local_tip_sha256.unwrap());
    assert_eq!(s.source_ordinal,1);assert_eq!(s.original_source_sequence,1);
    assert!(s.challenges.contains("consume-617"));
    assert!(s.successor_epochs.contains(&("successor-616".into(),1)));
}
