// AETHER-618 synthetic documentary-only highwater regression suite.
include!("aether617_successor_custodian_consumption.rs");
use aether_evidence::successor_custodian_highwater_618 as h618;

fn fixture618()->(Fixture616,h618::SignedHighwater,h618::Policy){
    let f=fixture616();
    let v=attempt617(&f,"consume-617",c617::GENESIS,0,0,0,0,0);
    assert!(v.consumed,"{:?}",v.reasons);
    let raw=fs::read_to_string(f.root().join("617.jsonl")).unwrap();
    let r:c617::Receipt=serde_json::from_str(raw.trim()).unwrap();
    let record=h618::Highwater{
        schema:h618::SCHEMA.into(),ledger_id:"ledger-617".into(),
        ordinal:r.ordinal,receipt_sha256:r.receipt_sha256.clone(),
        consumption_challenge:r.consumption_challenge,
        enrollment_record_sha256:r.enrollment_record_sha256,
        signed_enrollment_bytes_sha256:r.signed_enrollment_bytes_sha256,
        checkpoint_bytes_sha256:r.checkpoint_bytes_sha256,
        predecessor_highwater_sha256:r.predecessor_highwater_sha256,
        predecessor_enrollment_sha256:r.predecessor_enrollment_sha256,
        predecessor_custodian_id:r.predecessor_custodian_id,
        predecessor_custodian_key_sha256:r.predecessor_custodian_key_sha256,
        historical_receipt_sha256:r.historical_receipt_sha256,
        source_ordinal:r.source_ordinal,
        source_sequence:r.source_sequence,
        original_source_sequence:r.original_source_sequence,
        witnessed_sequence:r.witnessed_sequence,
        successor_id:r.successor_id,
        successor_key_sha256:r.successor_key_sha256,
        successor_epoch:r.successor_epoch,
        predecessor_signed_highwater_sha256:"f".repeat(64),
        signer_id:"retainer-618".into(),
        signer_control_root:"retainer-root-618".into(),
        checkpoint_challenge:"checkpoint-618".into(),
    };
    let signed=h618::SignedHighwater{record:record.clone(),signature_hex:sign(116,&record)};
    let key=jwk(116);
    let policy=h618::Policy{
        expected_ledger_id:"ledger-617".into(),
        expected_signer_id:"retainer-618".into(),
        expected_control_root:"retainer-root-618".into(),
        originating_control_root:"origin-root".into(),
        pinned_signing_key:key.clone(),
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
        pinned_highwater_sha256:h618::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:"f".repeat(64),
        expected_checkpoint_challenge:"checkpoint-618".into(),
        consumed_checkpoint_challenges:vec![],
        retained_minimum_ordinal:1,
        retained_minimum_source_ordinal:1,
        retained_minimum_source_sequence:1,
        retained_minimum_original_source_sequence:1,
        retained_minimum_witnessed_sequence:1,
        retained_ordinal:1,retained_tip_sha256:record.receipt_sha256.clone(),
    };
    (f,signed,policy)
}
fn check618(f:&Fixture616,s:&h618::SignedHighwater,p:&h618::Policy)->h618::Verdict{
    h618::assess(&f.root().join("617.jsonl"),s,p)
}
fn deny618(f:&Fixture616,s:&h618::SignedHighwater,p:&h618::Policy,reason:&str){
    let v=check618(f,s,p);
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
fn resign618(s:&mut h618::SignedHighwater,p:&mut h618::Policy){
    s.signature_hex=sign(116,&s.record);
    p.pinned_highwater_sha256=h618::highwater_hash(&s.record).unwrap();
}
#[test]fn documentary_highwater_remains_hold_618(){
    let(f,s,p)=fixture618();let v=check618(&f,&s,&p);
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_ordinal,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn forged_signature_618(){
    let(f,mut s,p)=fixture618();s.signature_hex="00".repeat(64);
    deny618(&f,&s,&p,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn signer_key_pin_substitution_618(){
    let(f,s,mut p)=fixture618();p.pinned_key_sha256="a".repeat(64);
    deny618(&f,&s,&p,"HIGHWATER_SIGNING_KEY_PIN_MISMATCH");
}
#[test]fn document_pin_substitution_618(){
    let(f,s,mut p)=fixture618();p.pinned_highwater_sha256="a".repeat(64);
    deny618(&f,&s,&p,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn predecessor_highwater_substitution_618(){
    let(f,mut s,mut p)=fixture618();s.record.predecessor_signed_highwater_sha256="a".repeat(64);
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn signer_control_collision_618(){
    let(f,s,mut p)=fixture618();p.originating_control_root="retainer-root-618".into();
    deny618(&f,&s,&p,"SIGNER_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn repeated_checkpoint_challenge_618(){
    let(f,s,mut p)=fixture618();p.consumed_checkpoint_challenges.push("checkpoint-618".into());
    deny618(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn colliding_consumption_challenge_618(){
    let(f,mut s,mut p)=fixture618();
    s.record.checkpoint_challenge="consume-617".into();
    p.expected_checkpoint_challenge="consume-617".into();
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn successor_identity_substitution_618(){
    let(f,mut s,mut p)=fixture618();s.record.successor_id="other".into();
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn successor_key_substitution_618(){
    let(f,mut s,mut p)=fixture618();s.record.successor_key_sha256="a".repeat(64);
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn predecessor_custodian_substitution_618(){
    let(f,mut s,mut p)=fixture618();s.record.predecessor_custodian_id="other".into();
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn enrollment_digest_substitution_618(){
    let(f,mut s,mut p)=fixture618();s.record.enrollment_record_sha256="a".repeat(64);
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn source_ordinal_substitution_618(){
    let(f,mut s,mut p)=fixture618();s.record.source_ordinal=2;
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn corrupted_journal_618(){
    let(f,s,p)=fixture618();let path=f.root().join("617.jsonl");
    let altered=fs::read_to_string(&path).unwrap().replace("consume-617","tampered");
    fs::write(path,altered).unwrap();
    deny618(&f,&s,&p,"HISTORY_617_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn truncated_journal_618(){
    let(f,s,p)=fixture618();fs::write(f.root().join("617.jsonl"),b"torn").unwrap();
    deny618(&f,&s,&p,"HISTORY_617_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn missing_journal_618(){
    let(f,s,p)=fixture618();fs::remove_file(f.root().join("617.jsonl")).unwrap();
    deny618(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_tip_conflict_618(){
    let(f,s,mut p)=fixture618();p.retained_tip_sha256="a".repeat(64);
    deny618(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_ordinal_zero_618(){
    let(f,s,mut p)=fixture618();p.retained_ordinal=0;
    deny618(&f,&s,&p,"RETAINED_JOURNAL_TIP_INVALID");
}
#[test]fn witnessed_highwater_rollback_618(){
    let(f,s,mut p)=fixture618();p.retained_minimum_witnessed_sequence=2;
    deny618(&f,&s,&p,"HISTORICAL_HIGHWATER_ROLLBACK");
}
#[test]fn checkpoint_ahead_of_history_618(){
    let(f,mut s,mut p)=fixture618();s.record.ordinal=2;
    resign618(&mut s,&mut p);deny618(&f,&s,&p,"CHECKPOINT_ORDINAL_AHEAD_OF_HISTORY");
}
