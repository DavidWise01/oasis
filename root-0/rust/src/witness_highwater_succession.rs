//! Root 0: signed cross-session witness highwater succession.
//!
//! A read-only qualification boundary: it reads an already-consumed
//! original witness journal, checks exact retained prefix bytes and both
//! P-256 witness signatures over a domain-separated successor commitment.
//! Separate custody, attestation, and external retention remain unverified.
use crate::{protected_prefix,sha256};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{fs,path::Path};

const DOMAIN:&[u8]=b"ROOT0-WITNESS-HIGHWATER-SUCCESSION-V1\0";
const MAX_NONCE:usize=256;

#[derive(Clone,Debug)]
pub struct WitnessHead {
    pub witness_id:[u8;32],
    pub control_domain:[u8;32],
    pub epoch:u64,
    pub ordinal:u64,
    pub tip:[u8;32],
    pub parent_tip:[u8;32],
    pub prefix_sha256:[u8;32],
    pub nonce:Vec<u8>,
    pub signature:[u8;64],
}
impl WitnessHead {
    pub fn message(&self)->Result<Vec<u8>,&'static str>{
        if self.nonce.is_empty()||self.nonce.len()>MAX_NONCE {
            return Err("INVALID_SUCCESSION_NONCE");
        }
        let mut out=DOMAIN.to_vec();
        out.extend_from_slice(&self.witness_id);
        out.extend_from_slice(&self.control_domain);
        out.extend_from_slice(&self.epoch.to_be_bytes());
        out.extend_from_slice(&self.ordinal.to_be_bytes());
        out.extend_from_slice(&self.tip);
        out.extend_from_slice(&self.parent_tip);
        out.extend_from_slice(&self.prefix_sha256);
        out.extend_from_slice(&(self.nonce.len() as u16).to_be_bytes());
        out.extend_from_slice(&self.nonce);
        Ok(out)
    }
}
pub struct WitnessEnrollment<'a>{
    pub witness_id:[u8;32],
    pub control_domain:[u8;32],
    pub key_sec1:&'a [u8],
    pub key_sha256:[u8;32],
    /// Externally supplied assertion, not proof of independent custody.
    pub independent_control_attested:bool,
}
pub struct Retained<'a>{
    pub exact_prefix:&'a [u8],
    pub exact_prefix_sha256:[u8;32],
    pub retained_witness_tip:[u8;32],
    pub retained_witness_ordinal:u64,
    pub retained_highwater:u64,
}
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct Verdict{
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn deny(reason:&'static str)->Verdict {
    Verdict{documentary_consistent:false,reason,independent_custody:false,
        may_recover:false,physical_act_allowed:false}
}
fn check_signature(w:&WitnessHead,p:&WitnessEnrollment<'_>)->Result<(),&'static str>{
    if w.witness_id!=p.witness_id||w.control_domain!=p.control_domain||
       w.witness_id==[0;32]||w.control_domain==[0;32]{
        return Err("WITNESS_ENROLLMENT_MISMATCH");
    }
    if !p.independent_control_attested{
        return Err("INDEPENDENT_CONTROL_ATTESTATION_MISSING");
    }
    if sha256(p.key_sec1)!=p.key_sha256{
        return Err("WITNESS_PUBLIC_KEY_PIN_MISMATCH");
    }
    let key=VerifyingKey::from_sec1_bytes(p.key_sec1)
        .map_err(|_|"WITNESS_PUBLIC_KEY_INVALID")?;
    let sig=Signature::from_slice(&w.signature)
        .map_err(|_|"WITNESS_SIGNATURE_INVALID")?;
    let msg=w.message()?;
    key.verify(&msg,&sig).map_err(|_|"WITNESS_SIGNATURE_INVALID")
}
/// Checks a successor's authorization without consuming its challenge.
/// Durable one-use enrollment remains unqualified; never grant recovery.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    original_journal:&Path,
    witness_journal:&Path,
    prior:&WitnessHead,
    prior_pin:&WitnessEnrollment<'_>,
    next:&WitnessHead,
    next_pin:&WitnessEnrollment<'_>,
    retained:&Retained<'_>,
)->Verdict {
    if prior_pin.witness_id==next_pin.witness_id||
       prior_pin.control_domain==next_pin.control_domain||
       prior_pin.key_sha256==next_pin.key_sha256{
        return deny("WITNESS_TRUST_DOMAIN_COLLISION");
    }
    if let Err(e)=check_signature(prior,prior_pin){return deny(e);}
    if let Err(e)=check_signature(next,next_pin){return deny(e);}
    if next.epoch<=prior.epoch||next.epoch<=retained.retained_highwater{
        return deny("SUCCESSOR_WITNESS_EPOCH_ROLLBACK");
    }
    if prior.tip!=retained.retained_witness_tip||
       prior.ordinal!=retained.retained_witness_ordinal||
       prior.epoch!=retained.retained_highwater||
       next.parent_tip!=prior.tip||
       next.ordinal!=prior.ordinal+1{
        return deny("WITNESS_HISTORICAL_PARENT_MISMATCH");
    }
    if next.nonce==prior.nonce{
        return deny("WITNESS_SUCCESSION_NONCE_REPLAY");
    }
    if retained.exact_prefix.is_empty()||
       sha256(retained.exact_prefix)!=retained.exact_prefix_sha256||
       prior.prefix_sha256!=retained.exact_prefix_sha256||
       next.prefix_sha256!=retained.exact_prefix_sha256{
        return deny("FROZEN_PREFIX_MISMATCH");
    }
    let original=match fs::read(original_journal){
        Ok(v)=>v,Err(_)=>return deny("ORIGINAL_JOURNAL_UNAVAILABLE"),
    };
    if !original.starts_with(retained.exact_prefix){
        return deny("ORIGINAL_PREFIX_REWRITTEN");
    }
    let observed=match protected_prefix::inspect(witness_journal){
        Ok(v)=>v,Err(_)=>return deny("WITNESS_JOURNAL_CORRUPT"),
    };
    if observed.ordinal!=retained.retained_witness_ordinal||
       observed.tip!=retained.retained_witness_tip||
       observed.highwater!=retained.retained_highwater{
        return deny("RETAINED_WITNESS_HIGHWATER_MISMATCH");
    }
    if observed.consumed.contains(&sha256(&next.nonce)){
        return deny("WITNESS_SUCCESSION_NONCE_REPLAY");
    }
    let after=match fs::read(original_journal){
        Ok(v)=>v,Err(_)=>return deny("ORIGINAL_JOURNAL_UNAVAILABLE"),
    };
    if original!=after{return deny("ORIGINAL_SOURCE_CHANGED");}
    let second=match protected_prefix::inspect(witness_journal){
        Ok(v)=>v,Err(_)=>return deny("WITNESS_JOURNAL_CORRUPT"),
    };
    if second.tip!=observed.tip||second.ordinal!=observed.ordinal{
        return deny("WITNESS_JOURNAL_CHANGED");
    }
    Verdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
