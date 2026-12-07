// AETHER-612 synthetic qualification: no proof of independent custody.
include!("aether611_successor_consumption.rs");
use aether_evidence::successor_highwater_612 as h612;

fn frozen612()->(Fixture610,h612::SignedHighwater,h612::Policy){
    let f=fixture610();
    let consumed=attempt611(&f,"consume-611",c611::GENESIS,0,0,0);
    assert!(consumed.consumed,"{:?}",consumed.reasons);
    let raw=fs::read_to_string(f.base.base.dir.join("611.jsonl")).unwrap();
    let r:c611::Receipt=serde_json::from_str(raw.trim()).unwrap();
    let record=h612::Highwater{
        schema:h612::SCHEMA.into(),ledger_id:"ledger-611".into(),
        sequence:r.sequence,receipt_sha256:r.receipt_sha256.clone(),
        consumption_challenge:r.consumption_challenge,
        enrollment_record_sha256:r.enrollment_record_sha256,
        signed_enrollment_bytes_sha256:r.signed_enrollment_bytes_sha256,
        checkpoint_bytes_sha256:r.checkpoint_bytes_sha256,
        predecessor_highwater_sha256:r.predecessor_highwater_sha256,
        predecessor_enrollment_sha256:r.predecessor_enrollment_sha256,
        historical_receipt_sha256:r.historical_receipt_sha256,
        source_sequence:r.source_sequence,witnessed_sequence:r.witnessed_sequence,
        successor_id:r.successor_id,successor_key_sha256:r.successor_key_sha256,
        successor_epoch:r.successor_epoch,
        predecessor_signed_highwater_sha256:"a".repeat(64),
        signer_id:"retainer-612".into(),
        signer_control_root:"retainer-control-612".into(),
        checkpoint_challenge:"checkpoint-612".into(),
    };
    let signed=h612::SignedHighwater{signature_hex:sign(110,&record),record:record.clone()};
    let key=jwk(110);
    let policy=h612::Policy{
        expected_ledger_id:"ledger-611".into(),
        expected_signer_id:"retainer-612".into(),
        expected_control_root:"retainer-control-612".into(),
        originating_control_root:"origin-control".into(),
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
        pinned_signing_key:key,
        pinned_highwater_sha256:h612::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:"a".repeat(64),
        expected_checkpoint_challenge:"checkpoint-612".into(),
        consumed_checkpoint_challenges:vec![],
        retained_minimum_sequence:1,retained_minimum_source_sequence:1,
        retained_minimum_witnessed_sequence:1,
        retained_sequence:1,retained_tip_sha256:record.receipt_sha256,
    };
    (f,signed,policy)
}
fn check612(f:&Fixture610,s:&h612::SignedHighwater,p:&h612::Policy)->h612::Verdict{
    h612::assess(&f.base.base.dir.join("611.jsonl"),s,p)
}
fn deny612(f:&Fixture610,s:&h612::SignedHighwater,p:&h612::Policy,reason:&str){
    let v=check612(f,s,p);
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
fn resign612(s:&mut h612::SignedHighwater,p:&mut h612::Policy){
    s.signature_hex=sign(110,&s.record);
    p.pinned_highwater_sha256=h612::highwater_hash(&s.record).unwrap();
}
#[test]fn documentary_highwater_stays_hold_612(){
    let(f,s,p)=frozen612();let v=check612(&f,&s,&p);
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_sequence,Some(1));assert_eq!(v.checkpoint_sequence,1);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn forged_signature_612(){
    let(f,mut s,p)=frozen612();s.signature_hex="00".repeat(64);
    deny612(&f,&s,&p,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn substituted_signing_key_pin_612(){
    let(f,s,mut p)=frozen612();p.pinned_key_sha256="b".repeat(64);
    deny612(&f,&s,&p,"HIGHWATER_SIGNING_KEY_PIN_MISMATCH");
}
#[test]fn substituted_document_pin_612(){
    let(f,s,mut p)=frozen612();p.pinned_highwater_sha256="b".repeat(64);
    deny612(&f,&s,&p,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn predecessor_substitution_612(){
    let(f,mut s,mut p)=frozen612();s.record.predecessor_signed_highwater_sha256="b".repeat(64);
    resign612(&mut s,&mut p);deny612(&f,&s,&p,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn signer_control_root_collision_612(){
    let(f,s,mut p)=frozen612();p.originating_control_root="retainer-control-612".into();
    deny612(&f,&s,&p,"SIGNER_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn replayed_checkpoint_challenge_612(){
    let(f,s,mut p)=frozen612();p.consumed_checkpoint_challenges.push("checkpoint-612".into());
    deny612(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn collision_with_consumption_challenge_612(){
    let(f,mut s,mut p)=frozen612();s.record.checkpoint_challenge="consume-611".into();
    p.expected_checkpoint_challenge="consume-611".into();
    resign612(&mut s,&mut p);deny612(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn substituted_successor_identity_612(){
    let(f,mut s,mut p)=frozen612();s.record.successor_id="other-successor".into();
    resign612(&mut s,&mut p);
    deny612(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn substituted_successor_key_612(){
    let(f,mut s,mut p)=frozen612();s.record.successor_key_sha256="b".repeat(64);
    resign612(&mut s,&mut p);
    deny612(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn substituted_historical_receipt_612(){
    let(f,mut s,mut p)=frozen612();s.record.historical_receipt_sha256="b".repeat(64);
    resign612(&mut s,&mut p);
    deny612(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn substituted_enrollment_record_612(){
    let(f,mut s,mut p)=frozen612();s.record.enrollment_record_sha256="b".repeat(64);
    resign612(&mut s,&mut p);
    deny612(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn corrupted_consumption_journal_612(){
    let(f,s,p)=frozen612();let path=f.base.base.dir.join("611.jsonl");
    let altered=fs::read_to_string(&path).unwrap().replace("consume-611","tampered");
    fs::write(path,altered).unwrap();
    deny612(&f,&s,&p,"HISTORY_611_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn torn_consumption_journal_612(){
    let(f,s,p)=frozen612();fs::write(f.base.base.dir.join("611.jsonl"),b"torn").unwrap();
    deny612(&f,&s,&p,"HISTORY_611_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn missing_history_612(){
    let(f,s,p)=frozen612();fs::remove_file(f.base.base.dir.join("611.jsonl")).unwrap();
    deny612(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_tip_substitution_612(){
    let(f,s,mut p)=frozen612();p.retained_tip_sha256="b".repeat(64);
    deny612(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_ordinal_zero_612(){
    let(f,s,mut p)=frozen612();p.retained_sequence=0;
    deny612(&f,&s,&p,"RETAINED_JOURNAL_TIP_INVALID");
}
#[test]fn rollback_below_retained_floor_612(){
    let(f,s,mut p)=frozen612();p.retained_minimum_sequence=2;
    deny612(&f,&s,&p,"HISTORICAL_HIGHWATER_ROLLBACK");
}
#[test]fn checkpoint_ahead_of_journal_612(){
    let(f,mut s,mut p)=frozen612();s.record.sequence=2;
    resign612(&mut s,&mut p);deny612(&f,&s,&p,"CHECKPOINT_SEQUENCE_AHEAD_OF_HISTORY");
}
#[test]fn wrong_source_sequence_612(){
    let(f,mut s,mut p)=frozen612();s.record.source_sequence=2;
    resign612(&mut s,&mut p);deny612(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
