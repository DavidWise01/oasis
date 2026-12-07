// AETHER-609 synthetic documentary-only historical checkpoint regressions.
include!("aether608_custodian_consumption.rs");
use aether_evidence::custodian_highwater_609 as h609;

fn frozen609()->(Frozen607,h609::SignedHighwater,h609::Policy){
    let f=frozen607();
    let consumed=attempt608(&f,"consume-608",c608::GENESIS,0,0);
    assert!(consumed.consumed,"{:?}",consumed.reasons);
    let raw=fs::read_to_string(f.base.dir.join("608.jsonl")).unwrap();
    let r:c608::Receipt=serde_json::from_str(raw.trim()).unwrap();
    let record=h609::Highwater{
        schema:h609::SCHEMA.into(),ledger_id:"ledger-608".into(),
        sequence:r.sequence,receipt_sha256:r.receipt_sha256.clone(),
        challenge_nonce:r.challenge_nonce,
        enrollment_record_sha256:r.enrollment_record_sha256,
        signed_enrollment_bytes_sha256:r.signed_enrollment_bytes_sha256,
        highwater_bytes_sha256:r.highwater_bytes_sha256,
        predecessor_checkpoint_sha256:r.predecessor_checkpoint_sha256,
        predecessor_enrollment_sha256:r.predecessor_enrollment_sha256,
        historical_receipt_sha256:r.historical_receipt_sha256,
        witnessed_sequence:r.witnessed_sequence,custodian_id:r.custodian_id,
        custodian_epoch:r.custodian_epoch,
        predecessor_highwater_sha256:"d".repeat(64),
        signer_id:"retainer-609".into(),signer_control_root:"retainer-control-609".into(),
        checkpoint_challenge:"checkpoint-609".into(),
    };
    let signed=h609::SignedHighwater{signature_hex:sign(107,&record),record:record.clone()};
    let key=jwk(107);
    let policy=h609::Policy{
        expected_ledger_id:"ledger-608".into(),
        expected_signer_id:"retainer-609".into(),
        expected_control_root:"retainer-control-609".into(),
        originating_control_root:"origin-control".into(),
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
        pinned_signing_key:key,
        pinned_highwater_sha256:h609::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:"d".repeat(64),
        expected_checkpoint_challenge:"checkpoint-609".into(),
        consumed_checkpoint_challenges:vec![],
        retained_minimum_sequence:1,
        retained_minimum_witnessed_sequence:1,
        retained_sequence:1,retained_tip_sha256:record.receipt_sha256,
    };
    (f,signed,policy)
}
fn check609(f:&Frozen607,s:&h609::SignedHighwater,p:&h609::Policy)->h609::Verdict{
    h609::assess(&f.base.dir.join("608.jsonl"),s,p)
}
fn deny609(f:&Frozen607,s:&h609::SignedHighwater,p:&h609::Policy,reason:&str){
    let v=check609(f,s,p);
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
fn resign609(s:&mut h609::SignedHighwater,p:&mut h609::Policy){
    s.signature_hex=sign(107,&s.record);
    p.pinned_highwater_sha256=h609::highwater_hash(&s.record).unwrap();
}
#[test]fn valid_documentary_highwater_remains_hold_609(){
    let (f,s,p)=frozen609();let v=check609(&f,&s,&p);
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn forged_signature_609(){
    let(f,mut s,p)=frozen609();s.signature_hex="00".repeat(64);
    deny609(&f,&s,&p,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn changed_signer_key_pin_609(){
    let(f,s,mut p)=frozen609();p.pinned_key_sha256="a".repeat(64);
    deny609(&f,&s,&p,"HIGHWATER_SIGNING_KEY_PIN_MISMATCH");
}
#[test]fn changed_checkpoint_pin_609(){
    let(f,s,mut p)=frozen609();p.pinned_highwater_sha256="b".repeat(64);
    deny609(&f,&s,&p,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn predecessor_substitution_609(){
    let(f,mut s,mut p)=frozen609();s.record.predecessor_highwater_sha256="e".repeat(64);
    resign609(&mut s,&mut p);deny609(&f,&s,&p,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn signer_control_collision_609(){
    let(f,s,mut p)=frozen609();p.originating_control_root="retainer-control-609".into();
    deny609(&f,&s,&p,"SIGNER_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn replayed_checkpoint_challenge_609(){
    let(f,s,mut p)=frozen609();p.consumed_checkpoint_challenges.push("checkpoint-609".into());
    deny609(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn checkpoint_consumption_challenge_collision_609(){
    let(f,mut s,mut p)=frozen609();s.record.checkpoint_challenge="consume-608".into();
    p.expected_checkpoint_challenge="consume-608".into();
    resign609(&mut s,&mut p);deny609(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn replaced_signed_enrollment_digest_609(){
    let(f,mut s,mut p)=frozen609();s.record.signed_enrollment_bytes_sha256="e".repeat(64);
    resign609(&mut s,&mut p);deny609(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn replaced_historical_receipt_609(){
    let(f,mut s,mut p)=frozen609();s.record.historical_receipt_sha256="e".repeat(64);
    resign609(&mut s,&mut p);deny609(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn substituted_consumption_challenge_609(){
    let(f,mut s,mut p)=frozen609();s.record.challenge_nonce="different".into();
    resign609(&mut s,&mut p);deny609(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn corrupted_journal_609(){
    let(f,s,p)=frozen609();let path=f.base.dir.join("608.jsonl");
    let tampered=fs::read_to_string(&path).unwrap().replace("consume-608","tampered");
    fs::write(path,tampered).unwrap();
    deny609(&f,&s,&p,"HISTORY_608_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn truncated_journal_609(){
    let(f,s,p)=frozen609();fs::write(f.base.dir.join("608.jsonl"),b"torn").unwrap();
    deny609(&f,&s,&p,"HISTORY_608_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn retained_tip_conflict_609(){
    let(f,s,mut p)=frozen609();p.retained_tip_sha256="e".repeat(64);
    deny609(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn rollback_below_retained_floor_609(){
    let(f,s,mut p)=frozen609();p.retained_minimum_sequence=2;
    deny609(&f,&s,&p,"HISTORICAL_HIGHWATER_ROLLBACK");
}
#[test]fn checkpoint_ahead_of_journal_609(){
    let(f,mut s,mut p)=frozen609();s.record.sequence=2;
    resign609(&mut s,&mut p);deny609(&f,&s,&p,"CHECKPOINT_SEQUENCE_AHEAD_OF_HISTORY");
}
#[test]fn historical_journal_missing_609(){
    let(f,s,p)=frozen609();fs::remove_file(f.base.dir.join("608.jsonl")).unwrap();
    deny609(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_sequence_zero_609(){
    let(f,s,mut p)=frozen609();p.retained_sequence=0;
    deny609(&f,&s,&p,"RETAINED_JOURNAL_TIP_INVALID");
}
