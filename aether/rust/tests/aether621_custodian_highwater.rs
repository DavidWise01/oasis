// AETHER-621 synthetic documentary-only highwater regression suite.
include!("aether620_custodian_consumption.rs");
use aether_evidence::custodian_highwater_621 as h621;

fn fixture621()->(Fixture619,h621::SignedHighwater,h621::Policy){
    let f=fixture619();
    let v=attempt620(&f,"consume-620",c620::GENESIS,0,0,0,0,0);
    assert!(v.consumed,"{:?}",v.reasons);
    let raw=fs::read_to_string(f.root().join("620.jsonl")).unwrap();
    let r:c620::Receipt=serde_json::from_str(raw.trim()).unwrap();
    let record=h621::Highwater{
        schema:h621::SCHEMA.into(),ledger_id:"ledger-620".into(),
        ordinal:r.ordinal,receipt_sha256:r.receipt_sha256.clone(),
        consumption_challenge:r.consumption_challenge,
        enrollment_record_sha256:r.enrollment_record_sha256,
        signed_enrollment_bytes_sha256:r.signed_enrollment_bytes_sha256,
        checkpoint_bytes_sha256:r.checkpoint_bytes_sha256,
        predecessor_highwater_sha256:r.predecessor_highwater_sha256,
        predecessor_enrollment_sha256:r.predecessor_enrollment_sha256,
        predecessor_successor_id:r.predecessor_successor_id,
        predecessor_successor_key_sha256:r.predecessor_successor_key_sha256,
        historical_receipt_sha256:r.historical_receipt_sha256,
        source_ordinal:r.source_ordinal,
        source_sequence:r.source_sequence,
        original_source_sequence:r.original_source_sequence,
        witnessed_sequence:r.witnessed_sequence,
        custodian_id:r.custodian_id,
        custodian_key_sha256:r.custodian_key_sha256,
        custodian_epoch:r.custodian_epoch,
        predecessor_signed_highwater_sha256:"f".repeat(64),
        signer_id:"retainer-621".into(),
        signer_control_root:"retainer-root-621".into(),
        checkpoint_challenge:"checkpoint-621".into(),
    };
    let signed=h621::SignedHighwater{record:record.clone(),signature_hex:sign(119,&record)};
    let key=jwk(119);
    let policy=h621::Policy{
        expected_ledger_id:"ledger-620".into(),
        expected_signer_id:"retainer-621".into(),
        expected_control_root:"retainer-root-621".into(),
        originating_control_root:"origin-root".into(),
        pinned_signing_key:key.clone(),
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
        pinned_highwater_sha256:h621::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:"f".repeat(64),
        expected_checkpoint_challenge:"checkpoint-621".into(),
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
fn check621(f:&Fixture619,s:&h621::SignedHighwater,p:&h621::Policy)->h621::Verdict{
    h621::assess(&f.root().join("620.jsonl"),s,p)
}
fn deny621(f:&Fixture619,s:&h621::SignedHighwater,p:&h621::Policy,reason:&str){
    let v=check621(f,s,p);
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
fn resign621(s:&mut h621::SignedHighwater,p:&mut h621::Policy){
    s.signature_hex=sign(119,&s.record);
    p.pinned_highwater_sha256=h621::highwater_hash(&s.record).unwrap();
}
#[test]fn documentary_highwater_remains_hold_621(){
    let(f,s,p)=fixture621();let v=check621(&f,&s,&p);
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_ordinal,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn forged_signature_621(){
    let(f,mut s,p)=fixture621();s.signature_hex="00".repeat(64);
    deny621(&f,&s,&p,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn signer_key_pin_substitution_621(){
    let(f,s,mut p)=fixture621();p.pinned_key_sha256="a".repeat(64);
    deny621(&f,&s,&p,"HIGHWATER_SIGNING_KEY_PIN_MISMATCH");
}
#[test]fn document_pin_substitution_621(){
    let(f,s,mut p)=fixture621();p.pinned_highwater_sha256="a".repeat(64);
    deny621(&f,&s,&p,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn predecessor_highwater_substitution_621(){
    let(f,mut s,mut p)=fixture621();s.record.predecessor_signed_highwater_sha256="a".repeat(64);
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn signer_control_collision_621(){
    let(f,s,mut p)=fixture621();p.originating_control_root="retainer-root-621".into();
    deny621(&f,&s,&p,"SIGNER_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn repeated_checkpoint_challenge_621(){
    let(f,s,mut p)=fixture621();p.consumed_checkpoint_challenges.push("checkpoint-621".into());
    deny621(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn colliding_consumption_challenge_621(){
    let(f,mut s,mut p)=fixture621();
    s.record.checkpoint_challenge="consume-620".into();
    p.expected_checkpoint_challenge="consume-620".into();
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn custodian_identity_substitution_621(){
    let(f,mut s,mut p)=fixture621();s.record.custodian_id="other".into();
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn successor_key_substitution_621(){
    let(f,mut s,mut p)=fixture621();s.record.custodian_key_sha256="a".repeat(64);
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn predecessor_custodian_substitution_621(){
    let(f,mut s,mut p)=fixture621();s.record.predecessor_successor_id="other".into();
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn enrollment_digest_substitution_621(){
    let(f,mut s,mut p)=fixture621();s.record.enrollment_record_sha256="a".repeat(64);
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn source_ordinal_substitution_621(){
    let(f,mut s,mut p)=fixture621();s.record.source_ordinal=2;
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn corrupted_journal_621(){
    let(f,s,p)=fixture621();let path=f.root().join("620.jsonl");
    let altered=fs::read_to_string(&path).unwrap().replace("consume-620","tampered");
    fs::write(path,altered).unwrap();
    deny621(&f,&s,&p,"HISTORY_620_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn truncated_journal_621(){
    let(f,s,p)=fixture621();fs::write(f.root().join("620.jsonl"),b"torn").unwrap();
    deny621(&f,&s,&p,"HISTORY_620_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn missing_journal_621(){
    let(f,s,p)=fixture621();fs::remove_file(f.root().join("620.jsonl")).unwrap();
    deny621(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_tip_conflict_621(){
    let(f,s,mut p)=fixture621();p.retained_tip_sha256="a".repeat(64);
    deny621(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_ordinal_zero_621(){
    let(f,s,mut p)=fixture621();p.retained_ordinal=0;
    deny621(&f,&s,&p,"RETAINED_JOURNAL_TIP_INVALID");
}
#[test]fn witnessed_highwater_rollback_621(){
    let(f,s,mut p)=fixture621();p.retained_minimum_witnessed_sequence=2;
    deny621(&f,&s,&p,"HISTORICAL_HIGHWATER_ROLLBACK");
}
#[test]fn checkpoint_ahead_of_history_621(){
    let(f,mut s,mut p)=fixture621();s.record.ordinal=2;
    resign621(&mut s,&mut p);deny621(&f,&s,&p,"CHECKPOINT_ORDINAL_AHEAD_OF_HISTORY");
}
