// AETHER-615 synthetic documentary qualification; independent custody HOLD.
include!("aether614_custodian_succession_consumption.rs");
use aether_evidence::custodian_succession_highwater_615 as h615;

fn fixture615()->(Fixture613,h615::SignedHighwater,h615::Policy){
    let f=fixture613();
    let v=attempt614(&f,"consume-614",c614::GENESIS,0,0,0,0);
    assert!(v.consumed,"{:?}",v.reasons);
    let raw=fs::read_to_string(f.base.base.base.dir.join("614.jsonl")).unwrap();
    let r:c614::Receipt=serde_json::from_str(raw.trim()).unwrap();
    let record=h615::Highwater{
        schema:h615::SCHEMA.into(),ledger_id:"ledger-614".into(),
        ordinal:r.ordinal,receipt_sha256:r.receipt_sha256.clone(),
        consumption_challenge:r.consumption_challenge,
        enrollment_record_sha256:r.enrollment_record_sha256,
        signed_enrollment_bytes_sha256:r.signed_enrollment_bytes_sha256,
        checkpoint_bytes_sha256:r.checkpoint_bytes_sha256,
        predecessor_checkpoint_sha256:r.predecessor_checkpoint_sha256,
        predecessor_enrollment_sha256:r.predecessor_enrollment_sha256,
        predecessor_successor_id:r.predecessor_successor_id,
        predecessor_successor_key_sha256:r.predecessor_successor_key_sha256,
        historical_receipt_sha256:r.historical_receipt_sha256,
        source_sequence:r.source_sequence,
        original_source_sequence:r.original_source_sequence,
        witnessed_sequence:r.witnessed_sequence,
        custodian_id:r.custodian_id,
        custodian_key_sha256:r.custodian_key_sha256,
        custodian_epoch:r.custodian_epoch,
        predecessor_signed_highwater_sha256:"d".repeat(64),
        signer_id:"retainer-615".into(),
        signer_control_root:"retainer-control-615".into(),
        checkpoint_challenge:"checkpoint-615".into(),
    };
    let signed=h615::SignedHighwater{record:record.clone(),signature_hex:sign(113,&record)};
    let key=jwk(113);
    let policy=h615::Policy{
        expected_ledger_id:"ledger-614".into(),
        expected_signer_id:"retainer-615".into(),
        expected_control_root:"retainer-control-615".into(),
        originating_control_root:"origin-root".into(),
        pinned_signing_key:key.clone(),
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&key).unwrap()),
        pinned_highwater_sha256:h615::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:"d".repeat(64),
        expected_checkpoint_challenge:"checkpoint-615".into(),
        consumed_checkpoint_challenges:vec![],
        retained_minimum_ordinal:1,
        retained_minimum_source_sequence:1,
        retained_minimum_original_source_sequence:1,
        retained_minimum_witnessed_sequence:1,
        retained_ordinal:1,retained_tip_sha256:record.receipt_sha256.clone(),
    };
    (f,signed,policy)
}
fn assess615(f:&Fixture613,s:&h615::SignedHighwater,p:&h615::Policy)->h615::Verdict{
    h615::assess(&f.base.base.base.dir.join("614.jsonl"),s,p)
}
fn deny615(f:&Fixture613,s:&h615::SignedHighwater,p:&h615::Policy,reason:&str){
    let v=assess615(f,s,p);
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
fn resign615(s:&mut h615::SignedHighwater,p:&mut h615::Policy){
    s.signature_hex=sign(113,&s.record);
    p.pinned_highwater_sha256=h615::highwater_hash(&s.record).unwrap();
}
#[test]fn documentary_signed_highwater_only_615(){
    let(f,s,p)=fixture615();let v=assess615(&f,&s,&p);
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_ordinal,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn forged_signature_615(){
    let(f,mut s,p)=fixture615();s.signature_hex="00".repeat(64);
    deny615(&f,&s,&p,"HIGHWATER_SIGNATURE_INVALID");
}
#[test]fn altered_signing_key_pin_615(){
    let(f,s,mut p)=fixture615();p.pinned_key_sha256="a".repeat(64);
    deny615(&f,&s,&p,"HIGHWATER_SIGNING_KEY_PIN_MISMATCH");
}
#[test]fn altered_document_pin_615(){
    let(f,s,mut p)=fixture615();p.pinned_highwater_sha256="a".repeat(64);
    deny615(&f,&s,&p,"HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test]fn substituted_predecessor_615(){
    let(f,mut s,mut p)=fixture615();
    s.record.predecessor_signed_highwater_sha256="a".repeat(64);
    resign615(&mut s,&mut p);deny615(&f,&s,&p,"HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test]fn signer_control_collision_615(){
    let(f,s,mut p)=fixture615();p.originating_control_root="retainer-control-615".into();
    deny615(&f,&s,&p,"SIGNER_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn checkpoint_replay_615(){
    let(f,s,mut p)=fixture615();p.consumed_checkpoint_challenges.push("checkpoint-615".into());
    deny615(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn checkpoint_consumption_nonce_collision_615(){
    let(f,mut s,mut p)=fixture615();
    s.record.checkpoint_challenge="consume-614".into();
    p.expected_checkpoint_challenge="consume-614".into();
    resign615(&mut s,&mut p);deny615(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");
}
#[test]fn custodian_identity_substitution_615(){
    let(f,mut s,mut p)=fixture615();s.record.custodian_id="new-custodian".into();
    resign615(&mut s,&mut p);
    deny615(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn custodian_key_substitution_615(){
    let(f,mut s,mut p)=fixture615();s.record.custodian_key_sha256="a".repeat(64);
    resign615(&mut s,&mut p);
    deny615(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn predecessor_successor_substitution_615(){
    let(f,mut s,mut p)=fixture615();s.record.predecessor_successor_id="other".into();
    resign615(&mut s,&mut p);
    deny615(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn enrollment_digest_substitution_615(){
    let(f,mut s,mut p)=fixture615();s.record.enrollment_record_sha256="a".repeat(64);
    resign615(&mut s,&mut p);
    deny615(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn original_source_ordinal_substitution_615(){
    let(f,mut s,mut p)=fixture615();s.record.original_source_sequence=2;
    resign615(&mut s,&mut p);
    deny615(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");
}
#[test]fn journal_hash_chain_corruption_615(){
    let(f,s,p)=fixture615();let path=f.base.base.base.dir.join("614.jsonl");
    let raw=fs::read_to_string(&path).unwrap().replace("consume-614","mutated");
    fs::write(path,raw).unwrap();
    deny615(&f,&s,&p,"HISTORY_614_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
#[test]fn torn_journal_615(){
    let(f,s,p)=fixture615();fs::write(f.base.base.base.dir.join("614.jsonl"),b"torn").unwrap();
    deny615(&f,&s,&p,"HISTORY_614_INVALID:JOURNAL_TORN_TAIL");
}
#[test]fn missing_journal_615(){
    let(f,s,p)=fixture615();fs::remove_file(f.base.base.base.dir.join("614.jsonl")).unwrap();
    deny615(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_tip_substitution_615(){
    let(f,s,mut p)=fixture615();p.retained_tip_sha256="a".repeat(64);
    deny615(&f,&s,&p,"RETAINED_HISTORICAL_PREFIX_CONFLICT");
}
#[test]fn retained_ordinal_zero_615(){
    let(f,s,mut p)=fixture615();p.retained_ordinal=0;
    deny615(&f,&s,&p,"RETAINED_JOURNAL_TIP_INVALID");
}
#[test]fn retained_highwater_rollback_615(){
    let(f,s,mut p)=fixture615();p.retained_minimum_witnessed_sequence=2;
    deny615(&f,&s,&p,"HISTORICAL_HIGHWATER_ROLLBACK");
}
#[test]fn checkpoint_ahead_of_history_615(){
    let(f,mut s,mut p)=fixture615();s.record.ordinal=2;
    resign615(&mut s,&mut p);
    deny615(&f,&s,&p,"CHECKPOINT_ORDINAL_AHEAD_OF_HISTORY");
}
