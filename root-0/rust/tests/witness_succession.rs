include!("witness_domains.rs");
use root0_crypto::witness_succession::{self as succession,SignedSuccession,SuccessorPin};

struct SuccessionCase{
    base:Fixture,
    signed:SignedSuccession,
    successor_key:Vec<u8>,
    consumed:Vec<Vec<u8>>,
    attested:bool,
    floor:u64,
}
fn sign_succession(case:&mut SuccessionCase){
    let message=succession::succession_message(&case.signed).unwrap();
    let predecessor=SigningKey::from_slice(&[11u8;32]).unwrap();
    let next=SigningKey::from_slice(&[13u8;32]).unwrap();
    let p:Signature=predecessor.sign(&message);
    let s:Signature=next.sign(&message);
    case.signed.predecessor_signature=p.to_bytes().into();
    case.signed.successor_signature=s.to_bytes().into();
}
fn succession_case()->SuccessionCase{
    let base=fixture();
    let successor=SigningKey::from_slice(&[13u8;32]).unwrap();
    let successor_key=VerifyingKey::from(&successor)
        .to_encoded_point(false).as_bytes().to_vec();
    let signed=SignedSuccession{
        predecessor_id:base.a.witness_id,
        successor_id:[5;32],
        successor_control_domain:[6;32],
        successor_key_sha256:sha256(&successor_key),
        predecessor_witness_sha256:succession::predecessor_digest(&base.a).unwrap(),
        predecessor_epoch:1,
        successor_epoch:2,
        original_ordinal:base.a.ordinal,
        original_highwater:base.a.highwater,
        original_tip:base.a.tip,
        original_checkpoint_sha256:base.a.checkpoint_sha256,
        challenge:b"root0-successor-epoch-2".to_vec(),
        predecessor_signature:[0;64],
        successor_signature:[0;64],
    };
    let mut c=SuccessionCase{base,signed,successor_key,
        consumed:vec![],attested:true,floor:2};
    sign_succession(&mut c);
    c
}
impl SuccessionCase{
    fn review(&self)->succession::Verdict{
        let a=WitnessPin{witness_id:[1;32],control_domain:[3;32],
            independently_attested:true,key_sec1:&self.base.key_a,
            key_sha256:sha256(&self.base.key_a)};
        let b=WitnessPin{witness_id:[2;32],control_domain:[4;32],
            independently_attested:true,key_sec1:&self.base.key_b,
            key_sha256:sha256(&self.base.key_b)};
        let s=SuccessorPin{expected_id:[5;32],expected_domain:[6;32],
            independently_attested:self.attested,
            key_sec1:&self.successor_key,key_sha256:sha256(&self.successor_key),
            minimum_successor_epoch:self.floor,
            consumed_challenges:&self.consumed};
        succession::assess(&self.base.journal,&self.base.checkpoint,
            self.base.frozen_pin,&self.base.a,&a,&self.base.b,&b,
            &self.signed,&s)
    }
}
fn deny_succession(c:&SuccessionCase,reason:&str){
    let v=c.review();
    assert_eq!(v.reason,reason,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody&&
        !v.may_recover&&!v.physical_act_allowed);
}
#[test]fn signed_successor_consistent_but_custody_hold(){
    let c=succession_case();let v=c.review();
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn successor_epoch_rollback_denied(){
    let mut c=succession_case();c.signed.successor_epoch=1;sign_succession(&mut c);
    deny_succession(&c,"SUCCESSOR_EPOCH_ROLLBACK");
}
#[test]fn successor_retained_floor_denied(){
    let mut c=succession_case();c.floor=3;
    deny_succession(&c,"SUCCESSOR_EPOCH_ROLLBACK");
}
#[test]fn historical_tip_replacement_denied(){
    let mut c=succession_case();c.signed.original_tip=[9;32];sign_succession(&mut c);
    deny_succession(&c,"HISTORICAL_ANCESTRY_CHANGED");
}
#[test]fn historical_highwater_replacement_denied(){
    let mut c=succession_case();c.signed.original_highwater+=1;sign_succession(&mut c);
    deny_succession(&c,"HISTORICAL_ANCESTRY_CHANGED");
}
#[test]fn historical_ordinal_replacement_denied(){
    let mut c=succession_case();c.signed.original_ordinal+=1;sign_succession(&mut c);
    deny_succession(&c,"HISTORICAL_ANCESTRY_CHANGED");
}
#[test]fn predecessor_commitment_substitution_denied(){
    let mut c=succession_case();c.signed.predecessor_witness_sha256=[7;32];
    sign_succession(&mut c);deny_succession(&c,"PREDECESSOR_COMMITMENT_MISMATCH");
}
#[test]fn missing_predecessor_signature_denied(){
    let mut c=succession_case();c.signed.predecessor_signature=[0;64];
    deny_succession(&c,"PREDECESSOR_SUCCESSION_SIGNATURE_INVALID");
}
#[test]fn missing_successor_signature_denied(){
    let mut c=succession_case();c.signed.successor_signature=[0;64];
    deny_succession(&c,"SUCCESSOR_SIGNATURE_INVALID");
}
#[test]fn successor_shared_custody_domain_denied(){
    let mut c=succession_case();c.signed.successor_control_domain=[3;32];
    sign_succession(&mut c);deny_succession(&c,"SUCCESSOR_IDENTITY_OR_DOMAIN_COLLISION");
}
#[test]fn successor_id_collision_denied(){
    let mut c=succession_case();c.signed.successor_id=[1;32];
    sign_succession(&mut c);deny_succession(&c,"SUCCESSOR_IDENTITY_OR_DOMAIN_COLLISION");
}
#[test]fn successor_challenge_replayed_denied(){
    let mut c=succession_case();c.consumed.push(c.signed.challenge.clone());
    deny_succession(&c,"SUCCESSION_CHALLENGE_REPLAY");
}
#[test]fn successor_control_attestation_missing_denied(){
    let mut c=succession_case();c.attested=false;
    deny_succession(&c,"SUCCESSOR_CONTROL_ATTESTATION_MISSING");
}
#[test]fn predecessor_original_corruption_denied(){
    let c=succession_case();let mut raw=fs::read(&c.base.journal).unwrap();raw.pop();
    fs::write(&c.base.journal,raw).unwrap();
    deny_succession(&c,"PREDECESSOR_WITNESS_REVIEW_FAILED");
}
#[test]fn wrong_successor_key_denied(){
    let mut c=succession_case();
    let signing=SigningKey::from_slice(&[14u8;32]).unwrap();
    c.successor_key=VerifyingKey::from(&signing).to_encoded_point(false).as_bytes().to_vec();
    deny_succession(&c,"SUCCESSOR_KEY_PIN_MISMATCH");
}
