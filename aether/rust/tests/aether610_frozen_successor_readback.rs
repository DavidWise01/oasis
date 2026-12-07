// AETHER-610 synthetic documentary-only successor succession tests.
include!("aether609_custodian_highwater.rs");
use aether_evidence::frozen_successor_readback_610 as g610;
struct Fixture610{
    base:Frozen607,
    signed609:h609::SignedHighwater,
    policy609:h609::Policy,
    signed610:g610::SignedEnrollment,
    policy610:g610::Policy,
}
impl Fixture610{
    fn ha(&self)->std::path::PathBuf{self.base.base.dir.join("610-highwater-a")}
    fn hb(&self)->std::path::PathBuf{self.base.base.dir.join("610-highwater-b")}
    fn ea(&self)->std::path::PathBuf{self.base.base.dir.join("610-enrollment-a")}
    fn eb(&self)->std::path::PathBuf{self.base.base.dir.join("610-enrollment-b")}
    fn write_checkpoint(&self){
        let b=serde_json::to_vec(&self.signed609).unwrap();
        fs::write(self.ha(),&b).unwrap();fs::write(self.hb(),&b).unwrap();
    }
    fn write_enrollment(&self){
        let b=serde_json::to_vec(&self.signed610).unwrap();
        fs::write(self.ea(),&b).unwrap();fs::write(self.eb(),&b).unwrap();
    }
    fn resign(&mut self){
        self.signed610.signature_hex=sign(109,&self.signed610.record);
        self.policy610.pinned_enrollment_sha256=g610::enrollment_hash(&self.signed610.record).unwrap();
        self.write_enrollment();
    }
    fn assess(&self)->g610::Verdict{
        g610::assess(&self.base.base.dir.join("608.jsonl"),
            &self.ha(),&self.hb(),&self.ea(),&self.eb(),&self.policy609,&self.policy610)
    }
}
fn fixture610()->Fixture610{
    let (base,signed609,policy609)=frozen609();
    let bytes=serde_json::to_vec(&signed609).unwrap();
    let successor=jwk(108);
    let authority=jwk(109);
    let successor_sha=sha256_hex(&serde_json::to_vec(&successor).unwrap());
    let authority_sha=sha256_hex(&serde_json::to_vec(&authority).unwrap());
    let record=g610::Enrollment{
        schema:g610::SCHEMA.into(),
        successor_id:"successor-610".into(),
        successor_control_root:"successor-root-610".into(),
        successor_key_sha256:successor_sha.clone(),
        source_checkpoint_bytes_sha256:sha256_hex(&bytes),
        predecessor_highwater_sha256:policy609.pinned_predecessor_sha256.clone(),
        predecessor_enrollment_sha256:"f".repeat(64),
        predecessor_custodian_id:signed609.record.custodian_id.clone(),
        receipt_sha256:signed609.record.receipt_sha256.clone(),
        sequence:signed609.record.sequence,
        witnessed_sequence:signed609.record.witnessed_sequence,
        epoch:1,challenge_nonce:"enrollment-610".into(),
    };
    let signed610=g610::SignedEnrollment{signature_hex:sign(109,&record),record:record.clone()};
    let policy610=g610::Policy{
        pinned_authority_key:authority,
        pinned_authority_key_sha256:authority_sha,
        pinned_successor_key:successor,
        pinned_successor_key_sha256:successor_sha,
        pinned_enrollment_sha256:g610::enrollment_hash(&record).unwrap(),
        pinned_predecessor_enrollment_sha256:"f".repeat(64),
        pinned_checkpoint_bytes_sha256:sha256_hex(&bytes),
        expected_successor_id:"successor-610".into(),
        expected_successor_control_root:"successor-root-610".into(),
        expected_challenge_nonce:"enrollment-610".into(),
        consumed_challenge_nonces:vec![],expected_epoch:1,
        retained_minimum_sequence:1,retained_minimum_witnessed_sequence:1,
    };
    let f=Fixture610{base,signed609,policy609,signed610,policy610};
    f.write_checkpoint();f.write_enrollment();f
}
fn reject610(f:&Fixture610,reason:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
    assert_eq!(v.operational_authority,"HOLD");
}
#[test]fn valid_documentary_successor_is_hold_610(){
    let f=fixture610();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.sequence,Some(1));assert!(!v.independent_historical_custody);
    assert!(!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn missing_checkpoint_a_610(){
    let f=fixture610();fs::remove_file(f.ha()).unwrap();
    reject610(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn missing_checkpoint_b_610(){
    let f=fixture610();fs::remove_file(f.hb()).unwrap();
    reject610(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_checkpoint_610(){
    let f=fixture610();fs::write(f.hb(),b"tamper").unwrap();
    reject610(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn paired_substituted_checkpoint_610(){
    let f=fixture610();fs::write(f.ha(),b"tamper").unwrap();
    fs::write(f.hb(),b"tamper").unwrap();
    reject610(&f,"CHECKPOINT_EXACT_BYTES_PIN_MISMATCH");
}
#[test]fn missing_enrollment_610(){
    let f=fixture610();fs::remove_file(f.eb()).unwrap();
    reject610(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_enrollment_610(){
    let f=fixture610();fs::write(f.ea(),b"tamper").unwrap();
    reject610(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn forged_enrollment_signature_610(){
    let mut f=fixture610();f.signed610.signature_hex="00".repeat(64);
    f.write_enrollment();reject610(&f,"ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn substituted_successor_key_610(){
    let mut f=fixture610();f.signed610.record.successor_key_sha256="a".repeat(64);
    f.resign();reject610(&f,"SUCCESSOR_KEY_SUBSTITUTION_OR_COLLISION");
}
#[test]fn replaced_authority_pin_610(){
    let mut f=fixture610();f.policy610.pinned_authority_key_sha256="a".repeat(64);
    reject610(&f,"ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION");
}
#[test]fn duplicate_successor_identity_610(){
    let mut f=fixture610();f.signed610.record.successor_id="retainer-609".into();
    f.policy610.expected_successor_id="retainer-609".into();
    f.resign();reject610(&f,"SUCCESSOR_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn successor_control_collision_610(){
    let mut f=fixture610();f.signed610.record.successor_control_root="retainer-control-609".into();
    f.policy610.expected_successor_control_root="retainer-control-609".into();
    f.resign();reject610(&f,"SUCCESSOR_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn predecessor_checkpoint_changed_610(){
    let mut f=fixture610();f.signed610.record.predecessor_highwater_sha256="e".repeat(64);
    f.resign();reject610(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn predecessor_enrollment_changed_610(){
    let mut f=fixture610();f.signed610.record.predecessor_enrollment_sha256="e".repeat(64);
    f.resign();reject610(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn repeated_enrollment_challenge_610(){
    let mut f=fixture610();f.policy610.consumed_challenge_nonces.push("enrollment-610".into());
    reject610(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn checkpoint_challenge_collision_610(){
    let mut f=fixture610();f.signed610.record.challenge_nonce="checkpoint-609".into();
    f.policy610.expected_challenge_nonce="checkpoint-609".into();f.resign();
    reject610(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn changed_historical_receipt_610(){
    let mut f=fixture610();f.signed610.record.receipt_sha256="b".repeat(64);
    f.resign();reject610(&f,"ENROLLMENT_HISTORICAL_RECEIPT_MISMATCH");
}
#[test]fn stale_successor_sequence_610(){
    let mut f=fixture610();f.signed610.record.sequence=0;
    f.resign();reject610(&f,"ENROLLMENT_HISTORICAL_RECEIPT_MISMATCH");
}
#[test]fn below_retained_floor_610(){
    let mut f=fixture610();f.policy610.retained_minimum_sequence=2;
    reject610(&f,"CHECKPOINT_ROLLBACK_BELOW_RETAINED_FLOOR");
}
#[test]fn damaged_original_journal_610(){
    let f=fixture610();let p=f.base.base.dir.join("608.jsonl");
    let altered=fs::read_to_string(&p).unwrap().replace("consume-608","altered");
    fs::write(p,altered).unwrap();
    reject610(&f,"HIGHWATER_609:HISTORY_608_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
