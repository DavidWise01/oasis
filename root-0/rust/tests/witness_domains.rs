use p256::ecdsa::{signature::Signer,Signature,SigningKey,VerifyingKey};
use root0_crypto::{canonical_bytes,sha256,signature_message,Pins,Receipt,SignedCheckpoint};
use root0_crypto::one_use_highwater::{consume,inspect,GENESIS};
use root0_crypto::external_recovery::FrozenCheckpoint;
use root0_crypto::witness_domains::{assess,witness_message,SignedWitness,WitnessPin};
use std::{collections::HashSet,fs,path::PathBuf,sync::atomic::{AtomicU64,Ordering}};
static COUNTER:AtomicU64=AtomicU64::new(1);
struct Fixture{
    journal:PathBuf,checkpoint:PathBuf,
    frozen_pin:[u8;32],
    a:SignedWitness,b:SignedWitness,
    key_a:Vec<u8>,key_b:Vec<u8>,
}
impl Drop for Fixture{
    fn drop(&mut self){let _=fs::remove_file(&self.journal);let _=fs::remove_file(&self.checkpoint);}
}
fn sign_witness(w:&mut SignedWitness,signer_byte:u8){
    let signer=SigningKey::from_slice(&[signer_byte;32]).unwrap();
    let signature:Signature=signer.sign(&witness_message(w).unwrap());
    w.signature=signature.to_bytes().into();
}
fn fixture()->Fixture{
    let n=COUNTER.fetch_add(1,Ordering::Relaxed);
    let root=std::env::temp_dir();
    let journal=root.join(format!("r0-witness-{}-{n}.journal",std::process::id()));
    let checkpoint=root.join(format!("r0-witness-{}-{n}.checkpoint",std::process::id()));
    let records=vec![Receipt{ordinal:1,source:0,target:1,amount:1,
        before:[-1,0,1],after:[-2,1,1]}];
    let retained=canonical_bytes(&records).unwrap();
    let digest=sha256(&retained);
    let signing=SigningKey::from_slice(&[7u8;32]).unwrap();
    let key=VerifyingKey::from(&signing).to_encoded_point(false);
    let challenge=b"root0-witness-original".to_vec();
    let sig:Signature=signing.sign(&signature_message(&digest,2,&challenge).unwrap());
    let checkpoint_signed=SignedCheckpoint{
        digest,epoch:2,challenge,signature:sig.to_bytes().into()};
    let consumed=HashSet::new();
    let pins=Pins{retained_bytes:&retained,key_sha256:sha256(key.as_bytes()),
        minimum_epoch:1,consumed_challenges:&consumed};
    assert!(consume(&journal,&records,&checkpoint_signed,key.as_bytes(),
        &pins,0,GENESIS,0).consistent);
    let state=inspect(&journal).unwrap();
    let original_bytes=fs::read(&journal).unwrap();
    let frozen=FrozenCheckpoint{ordinal:state.ordinal,highwater:state.highwater,
        tip:state.tip,journal_sha256:sha256(&original_bytes)}.encode();
    fs::write(&checkpoint,&frozen).unwrap();
    let frozen_pin=sha256(&frozen);
    let signer_a=SigningKey::from_slice(&[11u8;32]).unwrap();
    let signer_b=SigningKey::from_slice(&[12u8;32]).unwrap();
    let key_a=VerifyingKey::from(&signer_a).to_encoded_point(false).as_bytes().to_vec();
    let key_b=VerifyingKey::from(&signer_b).to_encoded_point(false).as_bytes().to_vec();
    let mut a=SignedWitness{witness_id:[1;32],control_domain:[3;32],
        ordinal:state.ordinal,highwater:state.highwater,tip:state.tip,
        checkpoint_sha256:frozen_pin,challenge:b"witness-a-challenge".to_vec(),signature:[0;64]};
    let mut b=SignedWitness{witness_id:[2;32],control_domain:[4;32],
        ordinal:state.ordinal,highwater:state.highwater,tip:state.tip,
        checkpoint_sha256:frozen_pin,challenge:b"witness-b-challenge".to_vec(),signature:[0;64]};
    sign_witness(&mut a,11);sign_witness(&mut b,12);
    Fixture{journal,checkpoint,frozen_pin,a,b,key_a,key_b}
}
impl Fixture{
    fn review(&self,attest_a:bool,attest_b:bool)->root0_crypto::witness_domains::WitnessVerdict{
        let pa=WitnessPin{witness_id:[1;32],control_domain:[3;32],key_sec1:&self.key_a,
            key_sha256:sha256(&self.key_a),independently_attested:attest_a};
        let pb=WitnessPin{witness_id:[2;32],control_domain:[4;32],key_sec1:&self.key_b,
            key_sha256:sha256(&self.key_b),independently_attested:attest_b};
        assess(&self.journal,&self.checkpoint,self.frozen_pin,&self.a,&pa,&self.b,&pb)
    }
}
fn denied(f:&Fixture,reason:&str){
    let v=f.review(true,true);
    assert_eq!(v.reason,reason,"{:?}",v);
    assert!(!v.documentary_consistent&&!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn dual_signed_witnesses_documentary_only(){
    let f=fixture();let v=f.review(true,true);
    assert!(v.documentary_consistent,"{:?}",v);
    assert!(!v.independent_custody&&!v.may_recover&&!v.physical_act_allowed);
}
#[test]fn untrusted_first_domain_denied(){
    let f=fixture();assert_eq!(f.review(false,true).reason,"CONTROL_ATTESTATION_MISSING");
}
#[test]fn untrusted_second_domain_denied(){
    let f=fixture();assert_eq!(f.review(true,false).reason,"CONTROL_ATTESTATION_MISSING");
}
#[test]fn forged_witness_signature_denied(){
    let mut f=fixture();f.a.signature=[0;64];denied(&f,"INVALID_WITNESS_SIGNATURE");
}
#[test]fn competing_valid_tips_denied(){
    let mut f=fixture();f.b.tip=[9;32];sign_witness(&mut f.b,12);
    denied(&f,"COMPETING_HISTORICAL_CHECKPOINTS");
}
#[test]fn competing_valid_ordinals_denied(){
    let mut f=fixture();f.b.ordinal+=1;sign_witness(&mut f.b,12);
    denied(&f,"COMPETING_HISTORICAL_CHECKPOINTS");
}
#[test]fn competing_valid_highwater_denied(){
    let mut f=fixture();f.b.highwater+=1;sign_witness(&mut f.b,12);
    denied(&f,"COMPETING_HISTORICAL_CHECKPOINTS");
}
#[test]fn shared_challenge_denied(){
    let mut f=fixture();f.b.challenge=f.a.challenge.clone();sign_witness(&mut f.b,12);
    denied(&f,"COMPETING_WITNESS_CHALLENGE");
}
#[test]fn substituted_domain_denied(){
    let mut f=fixture();f.a.control_domain=[4;32];sign_witness(&mut f.a,11);
    denied(&f,"WITNESS_ID_OR_DOMAIN_MISMATCH");
}
#[test]fn original_journal_corruption_denied(){
    let f=fixture();let mut raw=fs::read(&f.journal).unwrap();raw.pop();
    fs::write(&f.journal,raw).unwrap();denied(&f,"ORIGINAL_CHECKPOINT_REJECTED");
}
#[test]fn retained_checkpoint_substitution_denied(){
    let f=fixture();let mut raw=fs::read(&f.checkpoint).unwrap();raw[10]^=1;
    fs::write(&f.checkpoint,raw).unwrap();denied(&f,"ORIGINAL_CHECKPOINT_REJECTED");
}
#[test]fn forged_second_signature_denied(){
    let mut f=fixture();f.b.signature=[0;64];denied(&f,"INVALID_WITNESS_SIGNATURE");
}
#[test]fn witness_matching_each_other_but_not_original_denied(){
    let mut f=fixture();
    f.a.tip=[7;32];f.b.tip=[7;32];
    sign_witness(&mut f.a,11);sign_witness(&mut f.b,12);
    denied(&f,"WITNESS_ORIGINAL_HISTORY_MISMATCH");
}
