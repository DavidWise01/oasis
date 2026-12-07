// AETHER-619 documentary-only P-256 successor-custodian enrollment regressions.
include!("aether618_successor_custodian_highwater.rs");
use aether_evidence::frozen_custodian_enrollment_619 as e619;
struct Fixture619{
    base:Fixture616,
    signed618:h618::SignedHighwater,
    policy618:h618::Policy,
    signed619:e619::SignedEnrollment,
    policy619:e619::Policy,
}
impl Fixture619{
    fn root(&self)->&std::path::Path{self.base.root()}
    fn ca(&self)->std::path::PathBuf{self.root().join("619-checkpoint-a")}
    fn cb(&self)->std::path::PathBuf{self.root().join("619-checkpoint-b")}
    fn ea(&self)->std::path::PathBuf{self.root().join("619-enrollment-a")}
    fn eb(&self)->std::path::PathBuf{self.root().join("619-enrollment-b")}
    fn write_checkpoint(&self){
        let bytes=serde_json::to_vec(&self.signed618).unwrap();
        fs::write(self.ca(),&bytes).unwrap();fs::write(self.cb(),&bytes).unwrap();
    }
    fn write_enrollment(&self){
        let bytes=serde_json::to_vec(&self.signed619).unwrap();
        fs::write(self.ea(),&bytes).unwrap();fs::write(self.eb(),&bytes).unwrap();
    }
    fn resign(&mut self){
        self.signed619.signature_hex=sign(118,&self.signed619.record);
        self.policy619.pinned_enrollment_sha256=e619::enrollment_hash(&self.signed619.record).unwrap();
        self.write_enrollment();
    }
    fn assess(&self)->e619::Verdict{
        e619::assess(&self.root().join("617.jsonl"),
            &self.ca(),&self.cb(),&self.ea(),&self.eb(),
            &self.policy618,&self.policy619)
    }
}
fn fixture619()->Fixture619{
    let (base,signed618,policy618)=fixture618();
    let bytes=serde_json::to_vec(&signed618).unwrap();
    let custodian=jwk(117);let authority=jwk(118);
    let custodian_sha=sha256_hex(&serde_json::to_vec(&custodian).unwrap());
    let authority_sha=sha256_hex(&serde_json::to_vec(&authority).unwrap());
    let record=e619::Enrollment{
        schema:e619::SCHEMA.into(),
        custodian_id:"custodian-619".into(),control_root:"custodian-root-619".into(),
        custodian_key_sha256:custodian_sha.clone(),
        checkpoint_bytes_sha256:sha256_hex(&bytes),
        predecessor_highwater_sha256:policy618.pinned_predecessor_sha256.clone(),
        predecessor_enrollment_sha256:"c".repeat(64),
        predecessor_successor_id:signed618.record.successor_id.clone(),
        predecessor_successor_key_sha256:signed618.record.successor_key_sha256.clone(),
        historical_receipt_sha256:signed618.record.receipt_sha256.clone(),
        ordinal:signed618.record.ordinal,
        source_ordinal:signed618.record.source_ordinal,
        source_sequence:signed618.record.source_sequence,
        original_source_sequence:signed618.record.original_source_sequence,
        witnessed_sequence:signed618.record.witnessed_sequence,
        epoch:1,challenge_nonce:"enrollment-619".into(),
    };
    let signed619=e619::SignedEnrollment{record:record.clone(),signature_hex:sign(118,&record)};
    let policy619=e619::Policy{
        authority_key:authority,pinned_authority_key_sha256:authority_sha,
        custodian_key:custodian,pinned_custodian_key_sha256:custodian_sha,
        pinned_enrollment_sha256:e619::enrollment_hash(&record).unwrap(),
        pinned_predecessor_enrollment_sha256:"c".repeat(64),
        pinned_checkpoint_bytes_sha256:sha256_hex(&bytes),
        expected_custodian_id:"custodian-619".into(),
        expected_control_root:"custodian-root-619".into(),
        expected_challenge_nonce:"enrollment-619".into(),
        consumed_challenge_nonces:vec![],expected_epoch:1,
        retained_minimum_ordinal:1,retained_minimum_source_ordinal:1,
        retained_minimum_source_sequence:1,
        retained_minimum_original_source_sequence:1,
        retained_minimum_witnessed_sequence:1,
    };
    let f=Fixture619{base,signed618,policy618,signed619,policy619};
    f.write_checkpoint();f.write_enrollment();f
}
fn reject619(f:&Fixture619,reason:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn documentary_enrollment_remains_hold_619(){
    let f=fixture619();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.ordinal,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn missing_checkpoint_a_619(){
    let f=fixture619();fs::remove_file(f.ca()).unwrap();
    reject619(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn missing_checkpoint_b_619(){
    let f=fixture619();fs::remove_file(f.cb()).unwrap();
    reject619(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_checkpoint_619(){
    let f=fixture619();fs::write(f.cb(),b"changed").unwrap();
    reject619(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn coordinated_checkpoint_substitution_619(){
    let f=fixture619();fs::write(f.ca(),b"changed").unwrap();fs::write(f.cb(),b"changed").unwrap();
    reject619(&f,"CHECKPOINT_EXACT_BYTES_PIN_MISMATCH");
}
#[test]fn missing_enrollment_619(){
    let f=fixture619();fs::remove_file(f.ea()).unwrap();
    reject619(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_enrollment_619(){
    let f=fixture619();fs::write(f.eb(),b"changed").unwrap();
    reject619(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn forged_signature_619(){
    let mut f=fixture619();f.signed619.signature_hex="00".repeat(64);f.write_enrollment();
    reject619(&f,"ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_authority_pin_619(){
    let mut f=fixture619();f.policy619.pinned_authority_key_sha256="a".repeat(64);
    reject619(&f,"AUTHORITY_SIGNING_KEY_PIN_OR_COLLISION");
}
#[test]fn substituted_custodian_key_619(){
    let mut f=fixture619();f.signed619.record.custodian_key_sha256="a".repeat(64);
    f.resign();reject619(&f,"CUSTODIAN_KEY_SUBSTITUTION_OR_COLLISION");
}
#[test]fn predecessor_retainer_identity_collision_619(){
    let mut f=fixture619();f.signed619.record.custodian_id="retainer-618".into();
    f.policy619.expected_custodian_id="retainer-618".into();
    f.resign();reject619(&f,"CUSTODIAN_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn control_root_collision_619(){
    let mut f=fixture619();f.signed619.record.control_root="retainer-root-618".into();
    f.policy619.expected_control_root="retainer-root-618".into();
    f.resign();reject619(&f,"CUSTODIAN_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn predecessor_highwater_replaced_619(){
    let mut f=fixture619();f.signed619.record.predecessor_highwater_sha256="a".repeat(64);
    f.resign();reject619(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn predecessor_enrollment_replaced_619(){
    let mut f=fixture619();f.signed619.record.predecessor_enrollment_sha256="a".repeat(64);
    f.resign();reject619(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn consumed_challenge_replay_619(){
    let mut f=fixture619();f.policy619.consumed_challenge_nonces.push("enrollment-619".into());
    reject619(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn checkpoint_challenge_collision_619(){
    let mut f=fixture619();f.signed619.record.challenge_nonce="checkpoint-618".into();
    f.policy619.expected_challenge_nonce="checkpoint-618".into();
    f.resign();reject619(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn historical_receipt_substituted_619(){
    let mut f=fixture619();f.signed619.record.historical_receipt_sha256="a".repeat(64);
    f.resign();reject619(&f,"ENROLLMENT_HISTORICAL_SUCCESSION_MISMATCH");
}
#[test]fn successor_identity_substituted_619(){
    let mut f=fixture619();f.signed619.record.predecessor_successor_id="different".into();
    f.resign();reject619(&f,"ENROLLMENT_HISTORICAL_SUCCESSION_MISMATCH");
}
#[test]fn retained_floor_rollback_619(){
    let mut f=fixture619();f.policy619.retained_minimum_ordinal=2;
    reject619(&f,"CHECKPOINT_ROLLBACK_BELOW_RETAINED_FLOOR");
}
#[test]fn historical_journal_corrupted_619(){
    let f=fixture619();let path=f.root().join("617.jsonl");
    let tampered=fs::read_to_string(&path).unwrap().replace("consume-617","tampered");
    fs::write(path,tampered).unwrap();
    reject619(&f,"HIGHWATER_618:HISTORY_617_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
