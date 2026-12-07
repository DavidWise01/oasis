include!("protected_prefix.rs");
use root0_crypto::witness_highwater_succession::{
    self as witness_highwater_gate,WitnessHead,WitnessEnrollment,Retained
};

struct SuccessionFixture{
    base:ProtectedCase,
    prior:WitnessHead,
    next:WitnessHead,
    previous_key:Vec<u8>,
    successor_key:Vec<u8>,
    attested_a:bool,
    attested_b:bool,
}
fn sign_head(head:&mut WitnessHead,byte:u8){
    let signing=SigningKey::from_slice(&[byte;32]).unwrap();
    let signature:Signature=signing.sign(&head.message().unwrap());
    head.signature=signature.to_bytes().into();
}
fn succession_fixture()->SuccessionFixture{
    let base=protected_case();
    assert!(base.consume(0,prefix::GENESIS).documentary_consistent);
    let state=prefix::inspect(&base.ledger).unwrap();
    let signing_a=SigningKey::from_slice(&[17;32]).unwrap();
    let signing_b=SigningKey::from_slice(&[18;32]).unwrap();
    let previous_key=VerifyingKey::from(&signing_a).to_encoded_point(false).as_bytes().to_vec();
    let successor_key=VerifyingKey::from(&signing_b).to_encoded_point(false).as_bytes().to_vec();
    let frozen=sha256(&base.retained_prefix);
    let mut prior=WitnessHead{
        witness_id:[17;32],control_domain:[19;32],
        epoch:state.highwater,ordinal:state.ordinal,tip:state.tip,
        parent_tip:prefix::GENESIS,prefix_sha256:frozen,
        nonce:base.challenge.nonce.clone(),signature:[0;64],
    };
    let mut next=WitnessHead{
        witness_id:[18;32],control_domain:[20;32],
        epoch:state.highwater+1,ordinal:state.ordinal+1,
        tip:sha256(b"successor-witness-proposal"),
        parent_tip:state.tip,prefix_sha256:frozen,
        nonce:b"new-successor-witness-challenge".to_vec(),
        signature:[0;64],
    };
    sign_head(&mut prior,17);sign_head(&mut next,18);
    SuccessionFixture{base,prior,next,previous_key,successor_key,
        attested_a:true,attested_b:true}
}
impl SuccessionFixture {
    fn assess(&self)->witness_highwater_gate::Verdict{
        let prior_pin=WitnessEnrollment{
            witness_id:[17;32],control_domain:[19;32],
            key_sec1:&self.previous_key,key_sha256:sha256(&self.previous_key),
            independent_control_attested:self.attested_a,
        };
        let next_pin=WitnessEnrollment{
            witness_id:[18;32],control_domain:[20;32],
            key_sec1:&self.successor_key,key_sha256:sha256(&self.successor_key),
            independent_control_attested:self.attested_b,
        };
        let s=prefix::inspect(&self.base.ledger).unwrap();
        let retained=Retained{
            exact_prefix:&self.base.retained_prefix,
            exact_prefix_sha256:sha256(&self.base.retained_prefix),
            retained_witness_tip:s.tip,
            retained_witness_ordinal:s.ordinal,
            retained_highwater:s.highwater,
        };
        witness_highwater_gate::assess(&self.base.highwater.journal,&self.base.ledger,
            &self.prior,&prior_pin,&self.next,&next_pin,&retained)
    }
}
fn expect_denial(f:&SuccessionFixture,reason:&str){
    let v=f.assess();
    assert_eq!(v.reason,reason,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody);
    assert!(!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn signed_successor_witness_documentary_hold(){
    let f=succession_fixture();let v=f.assess();
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn two_identical_sessions_match(){
    let f=succession_fixture();
    assert!(f.assess().documentary_consistent);
    assert!(f.assess().documentary_consistent);
}
#[test]fn competing_parent_tip_rejected(){
    let mut f=succession_fixture();
    f.next.parent_tip=[9;32];sign_head(&mut f.next,18);
    expect_denial(&f,"WITNESS_HISTORICAL_PARENT_MISMATCH");
}
#[test]fn stale_epoch_rejected(){
    let mut f=succession_fixture();f.next.epoch=f.prior.epoch;
    sign_head(&mut f.next,18);
    expect_denial(&f,"SUCCESSOR_WITNESS_EPOCH_ROLLBACK");
}
#[test]fn previously_consumed_challenge_rejected(){
    let mut f=succession_fixture();f.next.nonce=f.prior.nonce.clone();
    sign_head(&mut f.next,18);
    expect_denial(&f,"WITNESS_SUCCESSION_NONCE_REPLAY");
}
#[test]fn forged_successor_signature_rejected(){
    let mut f=succession_fixture();f.next.signature=[0;64];
    expect_denial(&f,"WITNESS_SIGNATURE_INVALID");
}
#[test]fn forged_predecessor_signature_rejected(){
    let mut f=succession_fixture();f.prior.signature=[0;64];
    expect_denial(&f,"WITNESS_SIGNATURE_INVALID");
}
#[test]fn changed_original_history_prefix_rejected(){
    let f=succession_fixture();
    let mut b=fs::read(&f.base.highwater.journal).unwrap();b[0]^=1;
    fs::write(&f.base.highwater.journal,b).unwrap();
    expect_denial(&f,"ORIGINAL_PREFIX_REWRITTEN");
}
#[test]fn wrong_successor_prefix_rejected(){
    let mut f=succession_fixture();f.next.prefix_sha256=[8;32];
    sign_head(&mut f.next,18);
    expect_denial(&f,"FROZEN_PREFIX_MISMATCH");
}
#[test]fn missing_independent_control_attestation_rejected(){
    let mut f=succession_fixture();f.attested_b=false;
    expect_denial(&f,"INDEPENDENT_CONTROL_ATTESTATION_MISSING");
}
#[test]fn torn_witness_journal_rejected(){
    let f=succession_fixture();let mut b=fs::read(&f.base.ledger).unwrap();b.pop();
    fs::write(&f.base.ledger,b).unwrap();
    let pa=WitnessEnrollment{witness_id:[17;32],control_domain:[19;32],
        key_sec1:&f.previous_key,key_sha256:sha256(&f.previous_key),
        independent_control_attested:true};
    let pb=WitnessEnrollment{witness_id:[18;32],control_domain:[20;32],
        key_sec1:&f.successor_key,key_sha256:sha256(&f.successor_key),
        independent_control_attested:true};
    let retained=Retained{exact_prefix:&f.base.retained_prefix,
        exact_prefix_sha256:sha256(&f.base.retained_prefix),
        retained_witness_tip:f.prior.tip,
        retained_witness_ordinal:f.prior.ordinal,
        retained_highwater:f.prior.epoch};
    let v=witness_highwater_gate::assess(&f.base.highwater.journal,&f.base.ledger,
        &f.prior,&pa,&f.next,&pb,&retained);
    assert_eq!(v.reason,"WITNESS_JOURNAL_CORRUPT");
    assert!(!v.documentary_consistent);
}
