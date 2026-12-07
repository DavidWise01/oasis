// AETHER-622 synthetic documentary successor enrollment qualification.
include!("aether621_custodian_highwater.rs");
use aether_evidence::frozen_successor_enrollment_622 as f622;

struct Fixture622{
    base:Fixture619,
    signed621:h621::SignedHighwater,
    policy621:h621::Policy,
    signed616:f622::SignedEnrollment,
    policy616:f622::Policy,
}
impl Fixture622{
    fn root(&self)->&std::path::Path{&self.base.base.base.base.dir}
    fn ca(&self)->std::path::PathBuf{self.root().join("622-checkpoint-a")}
    fn cb(&self)->std::path::PathBuf{self.root().join("622-checkpoint-b")}
    fn ea(&self)->std::path::PathBuf{self.root().join("622-enrollment-a")}
    fn eb(&self)->std::path::PathBuf{self.root().join("622-enrollment-b")}
    fn write_checkpoint(&self){
        let b=serde_json::to_vec(&self.signed621).unwrap();
        fs::write(self.ca(),&b).unwrap();fs::write(self.cb(),&b).unwrap();
    }
    fn write_enrollment(&self){
        let b=serde_json::to_vec(&self.signed616).unwrap();
        fs::write(self.ea(),&b).unwrap();fs::write(self.eb(),&b).unwrap();
    }
    fn resign(&mut self){
        self.signed616.signature_hex=sign(121,&self.signed616.record);
        self.policy616.pinned_enrollment_sha256=f622::enrollment_hash(&self.signed616.record).unwrap();
        self.write_enrollment();
    }
    fn assess(&self)->f622::Verdict{
        f622::assess(&self.root().join("620.jsonl"),
            &self.ca(),&self.cb(),&self.ea(),&self.eb(),
            &self.policy621,&self.policy616)
    }
}
fn fixture622()->Fixture622{
    let (base,signed621,policy621)=fixture621();
    let checkpoint_bytes=serde_json::to_vec(&signed621).unwrap();
    let successor=jwk(120);let authority=jwk(121);
    let successor_sha=sha256_hex(&serde_json::to_vec(&successor).unwrap());
    let authority_sha=sha256_hex(&serde_json::to_vec(&authority).unwrap());
    let record=f622::Enrollment{
        schema:f622::SCHEMA.into(),
        successor_id:"successor-622".into(),
        successor_control_root:"successor-root-622".into(),
        successor_key_sha256:successor_sha.clone(),
        checkpoint_bytes_sha256:sha256_hex(&checkpoint_bytes),
        predecessor_highwater_sha256:policy621.pinned_predecessor_sha256.clone(),
        predecessor_enrollment_sha256:"e".repeat(64),
        predecessor_custodian_id:signed621.record.custodian_id.clone(),
        predecessor_custodian_key_sha256:signed621.record.custodian_key_sha256.clone(),
        historical_receipt_sha256:signed621.record.receipt_sha256.clone(),
        ordinal:signed621.record.ordinal,
        source_ordinal:signed621.record.source_ordinal,
        source_sequence:signed621.record.source_sequence,
        original_source_sequence:signed621.record.original_source_sequence,
        witnessed_sequence:signed621.record.witnessed_sequence,
        epoch:1,challenge_nonce:"enrollment-622".into(),
    };
    let signed616=f622::SignedEnrollment{record:record.clone(),signature_hex:sign(121,&record)};
    let policy616=f622::Policy{
        authority_key:authority,pinned_authority_key_sha256:authority_sha,
        successor_key:successor,pinned_successor_key_sha256:successor_sha,
        pinned_enrollment_sha256:f622::enrollment_hash(&record).unwrap(),
        pinned_predecessor_enrollment_sha256:"e".repeat(64),
        pinned_checkpoint_bytes_sha256:sha256_hex(&checkpoint_bytes),
        expected_successor_id:"successor-622".into(),
        expected_control_root:"successor-root-622".into(),
        expected_challenge_nonce:"enrollment-622".into(),
        consumed_challenge_nonces:vec![],expected_epoch:1,
        retained_minimum_ordinal:1,retained_minimum_source_ordinal:1,
        retained_minimum_source_sequence:1,
        retained_minimum_original_source_sequence:1,
        retained_minimum_witnessed_sequence:1,
    };
    let f=Fixture622{base,signed621,policy621,signed616,policy616};
    f.write_checkpoint();f.write_enrollment();f
}
fn reject622(f:&Fixture622,reason:&str){
    let v=f.assess();
    assert!(!v.documentary_consistent,"{:?}",v.reasons);
    assert!(v.reasons.iter().any(|r|r==reason),"{:?}",v.reasons);
    assert_eq!(v.operational_authority,"HOLD");
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn documentary_successor_enrollment_remains_hold_622(){
    let f=fixture622();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v.reasons);
    assert_eq!(v.ordinal,Some(1));
    assert!(!v.independent_historical_custody&&!v.physical_act_allowed&&!v.may_recover);
}
#[test]fn missing_checkpoint_a_622(){
    let f=fixture622();fs::remove_file(f.ca()).unwrap();
    reject622(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn missing_checkpoint_b_622(){
    let f=fixture622();fs::remove_file(f.cb()).unwrap();
    reject622(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn divergent_checkpoint_bytes_622(){
    let f=fixture622();fs::write(f.cb(),b"different").unwrap();
    reject622(&f,"CHECKPOINT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn both_acquisitions_substituted_622(){
    let f=fixture622();fs::write(f.ca(),b"different").unwrap();
    fs::write(f.cb(),b"different").unwrap();
    reject622(&f,"CHECKPOINT_EXACT_BYTES_PIN_MISMATCH");
}
#[test]fn missing_enrollment_622(){
    let f=fixture622();fs::remove_file(f.ea()).unwrap();
    reject622(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn enrollment_bytes_diverge_622(){
    let f=fixture622();fs::write(f.eb(),b"different").unwrap();
    reject622(&f,"ENROLLMENT_ACQUISITIONS_MISSING_OR_DIVERGENT");
}
#[test]fn forged_successor_signature_622(){
    let mut f=fixture622();f.signed616.signature_hex="00".repeat(64);
    f.write_enrollment();reject622(&f,"ENROLLMENT_SIGNATURE_INVALID");
}
#[test]fn replaced_authority_key_pin_622(){
    let mut f=fixture622();f.policy616.pinned_authority_key_sha256="a".repeat(64);
    reject622(&f,"ENROLLMENT_AUTHORITY_KEY_PIN_OR_COLLISION");
}
#[test]fn substituted_successor_key_622(){
    let mut f=fixture622();f.signed616.record.successor_key_sha256="a".repeat(64);
    f.resign();reject622(&f,"SUCCESSOR_KEY_SUBSTITUTION_OR_COLLISION");
}
#[test]fn duplicate_retainer_identity_622(){
    let mut f=fixture622();f.signed616.record.successor_id="retainer-621".into();
    f.policy616.expected_successor_id="retainer-621".into();
    f.resign();reject622(&f,"SUCCESSOR_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn duplicate_control_root_622(){
    let mut f=fixture622();f.signed616.record.successor_control_root="retainer-root-621".into();
    f.policy616.expected_control_root="retainer-root-621".into();
    f.resign();reject622(&f,"SUCCESSOR_IDENTITY_OR_CONTROL_COLLISION");
}
#[test]fn replaced_predecessor_highwater_622(){
    let mut f=fixture622();f.signed616.record.predecessor_highwater_sha256="a".repeat(64);
    f.resign();reject622(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn replaced_predecessor_enrollment_622(){
    let mut f=fixture622();f.signed616.record.predecessor_enrollment_sha256="a".repeat(64);
    f.resign();reject622(&f,"ENROLLMENT_PREDECESSOR_ANCESTRY_MISMATCH");
}
#[test]fn repeated_enrollment_challenge_622(){
    let mut f=fixture622();f.policy616.consumed_challenge_nonces.push("enrollment-622".into());
    reject622(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn checkpoint_challenge_collision_622(){
    let mut f=fixture622();f.signed616.record.challenge_nonce="checkpoint-621".into();
    f.policy616.expected_challenge_nonce="checkpoint-621".into();
    f.resign();reject622(&f,"ENROLLMENT_CHALLENGE_REPLAY_OR_EPOCH_MISMATCH");
}
#[test]fn historical_receipt_substitution_622(){
    let mut f=fixture622();f.signed616.record.historical_receipt_sha256="a".repeat(64);
    f.resign();reject622(&f,"ENROLLMENT_HISTORICAL_SUCCESSION_MISMATCH");
}
#[test]fn predecessor_custodian_substitution_622(){
    let mut f=fixture622();f.signed616.record.predecessor_custodian_id="other".into();
    f.resign();reject622(&f,"ENROLLMENT_HISTORICAL_SUCCESSION_MISMATCH");
}
#[test]fn below_retained_ordinal_622(){
    let mut f=fixture622();f.policy616.retained_minimum_ordinal=2;
    reject622(&f,"CHECKPOINT_ROLLBACK_BELOW_RETAINED_FLOOR");
}
#[test]fn original_614_journal_corruption_622(){
    let f=fixture622();let p=f.root().join("620.jsonl");
    let altered=fs::read_to_string(&p).unwrap().replace("consume-620","tampered");
    fs::write(p,altered).unwrap();
    reject622(&f,"HIGHWATER_621:HISTORY_620_INVALID:JOURNAL_CHAIN_CORRUPTION");
}
