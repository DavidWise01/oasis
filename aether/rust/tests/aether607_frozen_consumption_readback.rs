// Synthetic AETHER-607 evidence: documentary checks only.
include!("aether606_enrollment_highwater.rs");
use aether_evidence::frozen_consumption_readback_607 as r607;

struct Frozen607 {
    base:Fixture,
    highwater:r607::SignedEnrollment,
    policy:r607::Policy,
    highwater_606:h606::SignedHighwater,
    highwater_policy:h606::Policy,
}
impl Frozen607 {
    fn checkpoint_a(&self)->std::path::PathBuf{self.base.dir.join("607-checkpoint-a")}
    fn checkpoint_b(&self)->std::path::PathBuf{self.base.dir.join("607-checkpoint-b")}
    fn enrollment_a(&self)->std::path::PathBuf{self.base.dir.join("607-enrollment-a")}
    fn enrollment_b(&self)->std::path::PathBuf{self.base.dir.join("607-enrollment-b")}
    fn write_checkpoints(&self){
        let b=serde_json::to_vec(&self.highwater_606).unwrap();
        fs::write(self.checkpoint_a(),&b).unwrap();
        fs::write(self.checkpoint_b(),&b).unwrap();
    }
    fn write_enrollments(&self){
        let b=serde_json::to_vec(&self.highwater).unwrap();
        fs::write(self.enrollment_a(),&b).unwrap();
        fs::write(self.enrollment_b(),&b).unwrap();
    }
    fn repin_enrollment(&mut self){
        self.highwater.signature_hex=sign(106,&self.highwater.record);
        self.policy.pinned_enrollment_sha256=r607::enrollment_hash(&self.highwater.record).unwrap();
        self.write_enrollments();
    }
    fn check(&self)->r607::Verdict{
        r607::assess(&self.base.dir.join("605.jsonl"),
            &self.checkpoint_a(),&self.checkpoint_b(),
            &self.enrollment_a(),&self.enrollment_b(),
            &self.highwater_policy,&self.policy)
    }
}
fn frozen607()->Frozen607{
    let (base,highwater_606,highwater_policy)=frozen();
    let bytes=serde_json::to_vec(&highwater_606).unwrap();
    let authority=jwk(106);
    let authority_sha=sha256_hex(&serde_json::to_vec(&authority).unwrap());
    let record=r607::Enrollment {
        schema:r607::SCHEMA.into(),
        custodian_id:"custodian-607".into(),
        custodian_control_root:"independent-declared-607".into(),
        custodian_key_sha256:authority_sha.clone(),
        checkpoint_bytes_sha256:sha256_hex(&bytes),
        predecessor_checkpoint_sha256:highwater_policy.pinned_predecessor_sha256.clone(),
        predecessor_enrollment_sha256:"e".repeat(64),
        enrollment_challenge:"enrollment-607".into(),
        epoch:1,
        sequence:highwater_606.record.sequence,
        witnessed_sequence:highwater_606.record.witnessed_sequence,
        historical_receipt_sha256:highwater_606.record.receipt_sha256.clone(),
    };
    let signed=r607::SignedEnrollment{signature_hex:sign(106,&record),record:record.clone()};
    let policy=r607::Policy{
        authority_key:authority,
        pinned_authority_key_sha256:authority_sha,
        pinned_enrollment_sha256:r607::enrollment_hash(&record).unwrap(),
        pinned_predecessor_enrollment_sha256:"e".repeat(64),
        pinned_checkpoint_bytes_sha256:sha256_hex(&bytes),
        expected_custodian_id:"custodian-607".into(),
        expected_custodian_control_root:"independent-declared-607".into(),
        expected_enrollment_challenge:"enrollment-607".into(),
        consumed_enrollment_challenges:vec![],
        expected_epoch:1,
        retained_minimum_sequence:1,
        retained_minimum_witnessed_sequence:1,
    };
    let f=Frozen607{base,highwater:signed,policy,highwater_606,highwater_policy};
    f.write_checkpoints();f.write_enrollments();f
}
fn reject607(f:&Frozen607,reason:&str){
    let v=f.check();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn documentary_readback_remains_hold_607(){
    let f=frozen607();let v=f.check();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.witnessed_sequence,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn missing_checkpoint_acquisition_607(){
    let f=frozen607();fs::remove_file(f.checkpoint_b()).unwrap();
    reject607(&f,"HIGHWATER_ACQUISITION_MISSING_OR_DIVERGENT");
}
#[test]fn differing_checkpoint_bytes_607(){
    let f=frozen607();fs::write(f.checkpoint_b(),b"altered").unwrap();
    reject607(&f,"HIGHWATER_ACQUISITION_MISSING_OR_DIVERGENT");
}
#[test]fn altered_checkpoint_both_sources_607(){
    let f=frozen607();fs::write(f.checkpoint_a(),b"altered").unwrap();
    fs::write(f.checkpoint_b(),b"altered").unwrap();
    reject607(&f,"HIGHWATER_EXACT_BYTES_PIN_MISMATCH");
}
#[test]fn missing_enrollment_acquisition_607(){
    let f=frozen607();fs::remove_file(f.enrollment_a()).unwrap();
    reject607(&f,"ENROLLMENT_ACQUISITION_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_enrollments_607(){
    let f=frozen607();fs::write(f.enrollment_b(),b"altered").unwrap();
    reject607(&f,"ENROLLMENT_ACQUISITION_MISSING_OR_DIVERGENT");
}
#[test]fn forged_enrollment_signature_607(){
    let mut f=frozen607();f.highwater.signature_hex="00".repeat(64);
    f.write_enrollments();reject607(&f,"ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_enrollment_key_607(){
    let mut f=frozen607();f.highwater.record.custodian_key_sha256="a".repeat(64);
    f.repin_enrollment();reject607(&f,"ENROLLED_CUSTODIAN_KEY_MISMATCH");
}
#[test]fn swapped_authority_key_pin_607(){
    let mut f=frozen607();f.policy.pinned_authority_key_sha256="b".repeat(64);
    reject607(&f,"ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION");
}
#[test]fn control_root_collision_607(){
    let mut f=frozen607();
    f.policy.expected_custodian_control_root="retainer-606-root".into();
    f.highwater.record.custodian_control_root="retainer-606-root".into();
    f.repin_enrollment();reject607(&f,"CUSTODIAN_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn wrong_predecessor_checkpoint_607(){
    let mut f=frozen607();f.highwater.record.predecessor_checkpoint_sha256="a".repeat(64);
    f.repin_enrollment();reject607(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn wrong_predecessor_enrollment_607(){
    let mut f=frozen607();f.highwater.record.predecessor_enrollment_sha256="b".repeat(64);
    f.repin_enrollment();reject607(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn replayed_enrollment_challenge_607(){
    let mut f=frozen607();f.policy.consumed_enrollment_challenges.push("enrollment-607".into());
    reject607(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn checkpoint_challenge_collision_607(){
    let mut f=frozen607();
    f.highwater.record.enrollment_challenge="checkpoint-606".into();
    f.policy.expected_enrollment_challenge="checkpoint-606".into();
    f.repin_enrollment();reject607(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn substituted_receipt_identity_607(){
    let mut f=frozen607();
    f.highwater.record.historical_receipt_sha256="c".repeat(64);
    f.repin_enrollment();reject607(&f,"ENROLLMENT_HISTORICAL_RECEIPT_MISMATCH");
}
#[test]fn stale_sequence_607(){
    let mut f=frozen607();f.highwater.record.sequence=0;
    f.repin_enrollment();reject607(&f,"ENROLLMENT_HISTORICAL_RECEIPT_MISMATCH");
}
#[test]fn rollback_below_retained_floor_607(){
    let mut f=frozen607();f.policy.retained_minimum_sequence=2;
    reject607(&f,"HIGHWATER_ROLLBACK_BELOW_RETAINED_FLOOR");
}
#[test]fn original_journal_tamper_607(){
    let f=frozen607();
    let p=f.base.dir.join("605.jsonl");
    let altered=fs::read_to_string(&p).unwrap().replace("consume-605","replaced");
    fs::write(p,altered).unwrap();
    reject607(&f,"HIGHWATER_606:HISTORY_605_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
