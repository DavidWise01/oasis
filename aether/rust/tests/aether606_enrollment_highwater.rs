// AETHER-606: synthetic documentary qualification, not independent custody.
include!("aether605_enrollment_consumption.rs");
use aether_evidence::enrollment_highwater_606 as h606;
fn frozen()->(Fixture,h606::SignedHighwater,h606::Policy){
    let f=fixture();
    let consumed=attempt(&f,"consume-605",consume605::GENESIS,0,0);
    assert!(consumed.consumed,"{:?}",consumed.reasons);
    let line=fs::read_to_string(f.dir.join("605.jsonl")).unwrap();
    let r:consume605::Receipt=serde_json::from_str(line.trim()).unwrap();
    let record=h606::Highwater{
        schema:h606::SCHEMA.into(),ledger_id:"ledger-605".into(),
        sequence:r.sequence,receipt_sha256:r.receipt_sha256.clone(),
        receipt_challenge_nonce:r.challenge_nonce,enrollment_record_sha256:r.enrollment_record_sha256,
        checkpoint_bytes_sha256:r.checkpoint_bytes_sha256,
        witnessed_sequence:r.witnessed_sequence,custodian_id:r.custodian_id,
        custodian_epoch:r.custodian_epoch,
        predecessor_highwater_sha256:"d".repeat(64),
        signer_id:"retainer-606".into(),signer_control_root:"retainer-606-root".into(),
        checkpoint_challenge:"checkpoint-606".into(),
    };
    let signed=h606::SignedHighwater{signature_hex:sign(105,&record),record:record.clone()};
    let signer=jwk(105);
    let policy=h606::Policy{
        expected_ledger_id:"ledger-605".into(),
        expected_signer_id:"retainer-606".into(),
        expected_control_root:"retainer-606-root".into(),
        originating_control_root:"origin-root".into(),
        pinned_key_sha256:sha256_hex(&serde_json::to_vec(&signer).unwrap()),
        pinned_signing_key:signer,
        pinned_highwater_sha256:h606::highwater_hash(&record).unwrap(),
        pinned_predecessor_sha256:"d".repeat(64),
        expected_checkpoint_challenge:"checkpoint-606".into(),
        consumed_checkpoint_challenges:vec![],
        retained_minimum_sequence:1,retained_minimum_witnessed_sequence:1,
        retained_sequence:1,retained_tip_sha256:record.receipt_sha256,
    };
    (f,signed,policy)
}
fn assess606(f:&Fixture,s:&h606::SignedHighwater,p:&h606::Policy)->h606::Verdict{
    h606::assess(&f.dir.join("605.jsonl"),s,p)
}
fn deny606(f:&Fixture,s:&h606::SignedHighwater,p:&h606::Policy,reason:&str){
    let v=assess606(f,s,p);
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
fn resign606(s:&mut h606::SignedHighwater,p:&mut h606::Policy){
    s.signature_hex=sign(105,&s.record);
    p.pinned_highwater_sha256=h606::highwater_hash(&s.record).unwrap();
}
#[test]fn signed_highwater_documentary_only_606(){
    let (f,s,p)=frozen();let v=assess606(&f,&s,&p);
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.observed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn forged_signature_606(){let(f,mut s,p)=frozen();s.signature_hex="00".repeat(64);deny606(&f,&s,&p,"HIGHWATER_SIGNATURE_INVALID");}
#[test]fn substituted_signing_key_pin_606(){let(f,s,mut p)=frozen();p.pinned_key_sha256="b".repeat(64);deny606(&f,&s,&p,"HIGHWATER_SIGNING_KEY_PIN_MISMATCH");}
#[test]fn substituted_document_pin_606(){let(f,s,mut p)=frozen();p.pinned_highwater_sha256="a".repeat(64);deny606(&f,&s,&p,"HIGHWATER_DOCUMENT_PIN_MISMATCH");}
#[test]fn replayed_checkpoint_nonce_606(){let(f,s,mut p)=frozen();p.consumed_checkpoint_challenges.push("checkpoint-606".into());deny606(&f,&s,&p,"CHECKPOINT_CHALLENGE_REPLAY");}
#[test]fn replaced_predecessor_606(){let(f,mut s,mut p)=frozen();s.record.predecessor_highwater_sha256="c".repeat(64);resign606(&mut s,&mut p);deny606(&f,&s,&p,"HIGHWATER_PREDECESSOR_MISMATCH");}
#[test]fn colliding_control_roots_606(){let(f,s,mut p)=frozen();p.originating_control_root="retainer-606-root".into();deny606(&f,&s,&p,"SIGNER_IDENTITY_OR_CONTROL_COLLISION");}
#[test]fn substituted_enrollment_ancestry_606(){let(f,mut s,mut p)=frozen();s.record.enrollment_record_sha256="a".repeat(64);resign606(&mut s,&mut p);deny606(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");}
#[test]fn substituted_checkpoint_digest_606(){let(f,mut s,mut p)=frozen();s.record.checkpoint_bytes_sha256="a".repeat(64);resign606(&mut s,&mut p);deny606(&f,&s,&p,"HISTORICAL_RECEIPT_ANCESTRY_DIVERGENCE");}
#[test]fn consumed_receipt_tamper_606(){let(f,s,p)=frozen();let path=f.dir.join("605.jsonl");let raw=fs::read_to_string(&path).unwrap().replace("consume-605","tampered");fs::write(path,raw).unwrap();deny606(&f,&s,&p,"HISTORY_605_INVALID:JOURNAL_CHAIN_CORRUPTION");}
#[test]fn truncated_journal_606(){let(f,s,p)=frozen();fs::write(f.dir.join("605.jsonl"),b"torn").unwrap();deny606(&f,&s,&p,"HISTORY_605_INVALID:JOURNAL_TORN_TAIL");}
#[test]fn highwater_rollback_floor_606(){let(f,s,mut p)=frozen();p.retained_minimum_sequence=2;deny606(&f,&s,&p,"HISTORICAL_HIGHWATER_ROLLBACK");}
#[test]fn retained_tip_substitution_606(){let(f,s,mut p)=frozen();p.retained_tip_sha256="c".repeat(64);deny606(&f,&s,&p,"RETAINED_JOURNAL_TIP_CONFLICT");}
#[test]fn checkpoint_ahead_of_history_606(){let(f,mut s,mut p)=frozen();s.record.sequence=2;resign606(&mut s,&mut p);deny606(&f,&s,&p,"CHECKPOINT_SEQUENCE_AHEAD_OF_HISTORY");}
#[test]fn missing_history_606(){let(f,s,p)=frozen();fs::remove_file(f.dir.join("605.jsonl")).unwrap();deny606(&f,&s,&p,"RETAINED_JOURNAL_TIP_CONFLICT");}
