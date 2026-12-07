//! Root 0: signed witness succession with exact frozen historical inheritance.
//! Source review and two separately pinned predecessor witness checks remain
//! documentary evidence; distinct keys do not establish separate custody.
use crate::{sha256,witness_domains::{self,SignedWitness,WitnessPin}};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::path::Path;

const DOMAIN:&[u8]=b"ROOT0-WITNESS-SUCCESSION-V1\0";
pub const MAX_CHALLENGE:usize=256;
#[derive(Clone,Debug)]
pub struct SignedSuccession{
    pub predecessor_id:[u8;32],
    pub successor_id:[u8;32],
    pub successor_control_domain:[u8;32],
    pub successor_key_sha256:[u8;32],
    pub predecessor_witness_sha256:[u8;32],
    pub predecessor_epoch:u64,
    pub successor_epoch:u64,
    pub original_ordinal:u64,
    pub original_highwater:u64,
    pub original_tip:[u8;32],
    pub original_checkpoint_sha256:[u8;32],
    pub challenge:Vec<u8>,
    pub predecessor_signature:[u8;64],
    pub successor_signature:[u8;64],
}
pub struct SuccessorPin<'a>{
    pub expected_id:[u8;32],
    pub expected_domain:[u8;32],
    pub independently_attested:bool,
    pub key_sec1:&'a [u8],
    pub key_sha256:[u8;32],
    pub minimum_successor_epoch:u64,
    pub consumed_challenges:&'a [Vec<u8>],
}
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn deny(reason:&'static str)->Verdict{
    Verdict{documentary_consistent:false,reason,
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
pub fn predecessor_digest(previous:&SignedWitness)->Result<[u8;32],&'static str>{
    let mut bytes=witness_domains::witness_message(previous)?;
    bytes.extend_from_slice(&previous.signature);
    Ok(sha256(&bytes))
}
pub fn succession_message(s:&SignedSuccession)->Result<Vec<u8>,&'static str>{
    if s.challenge.is_empty()||s.challenge.len()>MAX_CHALLENGE{
        return Err("INVALID_SUCCESSION_CHALLENGE");
    }
    let mut bytes=Vec::new();
    bytes.extend_from_slice(DOMAIN);
    bytes.extend_from_slice(&s.predecessor_id);
    bytes.extend_from_slice(&s.successor_id);
    bytes.extend_from_slice(&s.successor_control_domain);
    bytes.extend_from_slice(&s.successor_key_sha256);
    bytes.extend_from_slice(&s.predecessor_witness_sha256);
    bytes.extend_from_slice(&s.predecessor_epoch.to_be_bytes());
    bytes.extend_from_slice(&s.successor_epoch.to_be_bytes());
    bytes.extend_from_slice(&s.original_ordinal.to_be_bytes());
    bytes.extend_from_slice(&s.original_highwater.to_be_bytes());
    bytes.extend_from_slice(&s.original_tip);
    bytes.extend_from_slice(&s.original_checkpoint_sha256);
    bytes.extend_from_slice(&(s.challenge.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&s.challenge);
    Ok(bytes)
}
fn signature_valid(key_bytes:&[u8],signature:&[u8;64],message:&[u8])->bool{
    let Ok(key)=VerifyingKey::from_sec1_bytes(key_bytes) else{return false};
    let Ok(sig)=Signature::from_slice(signature) else{return false};
    key.verify(message,&sig).is_ok()
}
/// No mutation, no release. Prior witness pairs must pass AETHER-like
/// exact-source review before successor enrollment can be assessed.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    journal:&Path,external:&Path,pinned_external_sha256:[u8;32],
    previous_a:&SignedWitness,pin_a:&WitnessPin<'_>,
    previous_b:&SignedWitness,pin_b:&WitnessPin<'_>,
    succession:&SignedSuccession,successor:&SuccessorPin<'_>,
)->Verdict{
    if !witness_domains::assess(journal,external,pinned_external_sha256,
        previous_a,pin_a,previous_b,pin_b).documentary_consistent{
        return deny("PREDECESSOR_WITNESS_REVIEW_FAILED");
    }
    if succession.predecessor_id!=previous_a.witness_id||
       succession.predecessor_witness_sha256!=
          predecessor_digest(previous_a).unwrap_or([0;32]){
        return deny("PREDECESSOR_COMMITMENT_MISMATCH");
    }
    if succession.successor_id==[0;32]||
       succession.successor_id!=successor.expected_id||
       succession.successor_control_domain!=successor.expected_domain||
       succession.successor_id==pin_a.witness_id||
       succession.successor_id==pin_b.witness_id||
       succession.successor_control_domain==pin_a.control_domain||
       succession.successor_control_domain==pin_b.control_domain||
       successor.key_sha256==pin_a.key_sha256||
       successor.key_sha256==pin_b.key_sha256{
        return deny("SUCCESSOR_IDENTITY_OR_DOMAIN_COLLISION");
    }
    if !successor.independently_attested{return deny("SUCCESSOR_CONTROL_ATTESTATION_MISSING");}
    if sha256(successor.key_sec1)!=successor.key_sha256||
       succession.successor_key_sha256!=successor.key_sha256{
        return deny("SUCCESSOR_KEY_PIN_MISMATCH");
    }
    if succession.predecessor_epoch==0||
       succession.successor_epoch<=succession.predecessor_epoch||
       succession.successor_epoch<successor.minimum_successor_epoch{
        return deny("SUCCESSOR_EPOCH_ROLLBACK");
    }
    if succession.original_ordinal!=previous_a.ordinal||
       succession.original_highwater!=previous_a.highwater||
       succession.original_tip!=previous_a.tip||
       succession.original_checkpoint_sha256!=previous_a.checkpoint_sha256||
       succession.original_checkpoint_sha256!=pinned_external_sha256{
        return deny("HISTORICAL_ANCESTRY_CHANGED");
    }
    if successor.consumed_challenges.contains(&succession.challenge)||
       succession.challenge==previous_a.challenge||
       succession.challenge==previous_b.challenge{
        return deny("SUCCESSION_CHALLENGE_REPLAY");
    }
    let message=match succession_message(succession){
        Ok(m)=>m,Err(e)=>return deny(e),
    };
    if !signature_valid(pin_a.key_sec1,&succession.predecessor_signature,&message){
        return deny("PREDECESSOR_SUCCESSION_SIGNATURE_INVALID");
    }
    if !signature_valid(successor.key_sec1,&succession.successor_signature,&message){
        return deny("SUCCESSOR_SIGNATURE_INVALID");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
