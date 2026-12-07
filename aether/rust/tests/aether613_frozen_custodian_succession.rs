// AETHER-613 synthetic documentary-only succession test fixtures.
include!("aether612_successor_highwater.rs");
use aether_evidence::frozen_custodian_succession_613 as g613;
struct Fixture613{
    base:Fixture610,
    signed612:h612::SignedHighwater,
    policy612:h612::Policy,
    signed613:g613::SignedEnrollment,
    policy613:g613::Policy,
}
impl Fixture613{
    fn ca(&self)->std::path::PathBuf{self.base.base.base.dir.join("613-checkpoint-a")}
    fn cb(&self)->std::path::PathBuf{self.base.base.base.dir.join("613-checkpoint-b")}
    fn ea(&self)->std::path::PathBuf{self.base.base.base.dir.join("613-enrollment-a")}
    fn eb(&self)->std::path::PathBuf{self.base.base.base.dir.join("613-enrollment-b")}
    fn write_checkpoint(&self){
        let b=serde_json::to_vec(&self.signed612).unwrap();
        fs::write(self.ca(),&b).unwrap();fs::write(self.cb(),&b).unwrap();
    }
    fn write_enrollment(&self){
        let b=serde_json::to_vec(&self.signed613).unwrap();
        fs::write(self.ea(),&b).unwrap();fs::write(self.eb(),&b).unwrap();
    }
    fn resign(&mut self){
        self.signed613.signature_hex=sign(112,&self.signed613.record);
        self.policy613.pinned_enrollment_sha256=g613::enrollment_hash(&self.signed613.record).unwrap();
        self.write_enrollment();
    }
    fn assess(&self)->g613::Verdict{
        g613::assess(&self.base.base.base.dir.join("611.jsonl"),
            &self.ca(),&self.cb(),&self.ea(),&self.eb(),
            &self.policy612,&self.policy613)
    }
}
fn fixture613()->Fixture613{
    let (base,signed612,policy612)=frozen612();
    let checkpoint_bytes=serde_json::to_vec(&signed612).unwrap();
    let custodian=jwk(111);let authority=jwk(112);
    let custodian_sha=sha256_hex(&serde_json::to_vec(&custodian).unwrap());
    let authority_sha=sha256_hex(&serde_json::to_vec(&authority).unwrap());
    let record=g613::Enrollment{
        schema:g613::SCHEMA.into(),
        custodian_id:"custodian-613".into(),
        custodian_control_root:"custodian-root-613".into(),
        custodian_key_sha256:custodian_sha.clone(),
        checkpoint_bytes_sha256:sha256_hex(&checkpoint_bytes),
        predecessor_checkpoint_sha256:policy612.pinned_predecessor_sha256.clone(),
        predecessor_enrollment_sha256:"b".repeat(64),
        predecessor_successor_id:signed612.record.successor_id.clone(),
        predecessor_successor_key_sha256:signed612.record.successor_key_sha256.clone(),
        historical_receipt_sha256:signed612.record.receipt_sha256.clone(),
        sequence:signed612.record.sequence,
        source_sequence:signed612.record.source_sequence,
        witnessed_sequence:signed612.record.witnessed_sequence,
        epoch:1,challenge_nonce:"enrollment-613".into(),
    };
    let signed613=g613::SignedEnrollment{record:record.clone(),signature_hex:sign(112,&record)};
    let policy613=g613::Policy{
        authority_key:authority,pinned_authority_key_sha256:authority_sha,
        custodian_key:custodian,pinned_custodian_key_sha256:custodian_sha,
        pinned_enrollment_sha256:g613::enrollment_hash(&record).unwrap(),
        pinned_predecessor_enrollment_sha256:"b".repeat(64),
        pinned_checkpoint_bytes_sha256:sha256_hex(&checkpoint_bytes),
        expected_custodian_id:"custodian-613".into(),
        expected_control_root:"custodian-root-613".into(),
        expected_challenge_nonce:"enrollment-613".into(),
        consumed_challenge_nonces:vec![],expected_epoch:1,
        retained_minimum_sequence:1,retained_minimum_source_sequence:1,
        retained_minimum_witnessed_sequence:1,
    };
    let f=Fixture613{base,signed612,policy612,signed613,policy613};
    f.write_checkpoint();f.write_enrollment();f
}
fn reject613(f:&Fixture613,reason:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn documentary_succession_remains_hold_613(){
    let f=fixture613();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn missing_checkpoint_a_613(){
    let f=fixture613();fs::remove_file(f.ca()).unwrap();
    reject613(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn missing_checkpoint_b_613(){
    let f=fixture613();fs::remove_file(f.cb()).unwrap();
    reject613(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_checkpoint_613(){
    let f=fixture613();fs::write(f.cb(),b"modified").unwrap();
    reject613(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn substituted_both_checkpoint_bytes_613(){
    let f=fixture613();fs::write(f.ca(),b"modified").unwrap();
    fs::write(f.cb(),b"modified").unwrap();
    reject613(&f,"CHECKPOINT_EXACT_BYTES_PIN_MISMATCH");
}
#[test]fn missing_enrollment_613(){
    let f=fixture613();fs::remove_file(f.ea()).unwrap();
    reject613(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_enrollment_613(){
    let f=fixture613();fs::write(f.eb(),b"modified").unwrap();
    reject613(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn forged_enrollment_signature_613(){
    let mut f=fixture613();f.signed613.signature_hex="00".repeat(64);
    f.write_enrollment();reject613(&f,"ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_custodian_key_613(){
    let mut f=fixture613();f.signed613.record.custodian_key_sha256="c".repeat(64);
    f.resign();reject613(&f,"CUSTODIAN_KEY_SUBSTITUTION_OR_COLLISION");
}
#[test]fn replaced_authority_pin_613(){
    let mut f=fixture613();f.policy613.pinned_authority_key_sha256="c".repeat(64);
    reject613(&f,"ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION");
}
#[test]fn duplicate_custodian_identity_613(){
    let mut f=fixture613();f.signed613.record.custodian_id="retainer-612".into();
    f.policy613.expected_custodian_id="retainer-612".into();
    f.resign();reject613(&f,"CUSTODIAN_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn control_root_collision_613(){
    let mut f=fixture613();f.signed613.record.custodian_control_root="retainer-control-612".into();
    f.policy613.expected_control_root="retainer-control-612".into();
    f.resign();reject613(&f,"CUSTODIAN_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn predecessor_checkpoint_changed_613(){
    let mut f=fixture613();f.signed613.record.predecessor_checkpoint_sha256="c".repeat(64);
    f.resign();reject613(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn predecessor_enrollment_changed_613(){
    let mut f=fixture613();f.signed613.record.predecessor_enrollment_sha256="c".repeat(64);
    f.resign();reject613(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn repeated_enrollment_challenge_613(){
    let mut f=fixture613();f.policy613.consumed_challenge_nonces.push("enrollment-613".into());
    reject613(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn checkpoint_nonce_collision_613(){
    let mut f=fixture613();f.signed613.record.challenge_nonce="checkpoint-612".into();
    f.policy613.expected_challenge_nonce="checkpoint-612".into();
    f.resign();reject613(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn altered_historical_receipt_613(){
    let mut f=fixture613();f.signed613.record.historical_receipt_sha256="c".repeat(64);
    f.resign();reject613(&f,"ENROLLMENT_HISTORICAL_SUCCESSION_MISMATCH");
}
#[test]fn substituted_predecessor_successor_613(){
    let mut f=fixture613();f.signed613.record.predecessor_successor_id="different".into();
    f.resign();reject613(&f,"ENROLLMENT_HISTORICAL_SUCCESSION_MISMATCH");
}
#[test]fn rollback_floor_613(){
    let mut f=fixture613();f.policy613.retained_minimum_sequence=2;
    reject613(&f,"CHECKPOINT_ROLLBACK_BELOW_RETAINED_FLOOR");
}
#[test]fn original_journal_corruption_613(){
    let f=fixture613();let p=f.base.base.base.dir.join("611.jsonl");
    let altered=fs::read_to_string(&p).unwrap().replace("consume-611","tamper");
    fs::write(p,altered).unwrap();
    reject613(&f,"HIGHWATER_612:HISTORY_611_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
