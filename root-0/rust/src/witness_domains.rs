//! Root 0 — competing historical checkpoints across two witness domains.
//! Documentary-only: separately pinned keys and IDs are not independent custody.
//! No file writes, recovery, or physical authority.
use crate::{sha256, external_recovery::{assess as assess_original,FrozenCheckpoint},
    one_use_highwater::inspect};
use p256::ecdsa::{signature::Verifier,Signature,VerifyingKey};
use std::{fs,path::Path};

const DOMAIN:&[u8]=b"ROOT0-WITNESS-DOMAINS-V1\0";
pub const MAX_CHALLENGE:usize=256;

#[derive(Clone,Debug)]
pub struct SignedWitness{
    pub witness_id:[u8;32],
    pub control_domain:[u8;32],
    pub ordinal:u64,
    pub highwater:u64,
    pub tip:[u8;32],
    pub checkpoint_sha256:[u8;32],
    pub challenge:Vec<u8>,
    pub signature:[u8;64],
}
pub struct WitnessPin<'a>{
    pub witness_id:[u8;32],
    pub control_domain:[u8;32],
    pub independently_attested:bool,
    pub key_sec1:&'a [u8],
    pub key_sha256:[u8;32],
}
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct WitnessVerdict{
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn deny(reason:&'static str)->WitnessVerdict{
    WitnessVerdict{documentary_consistent:false,reason,independent_custody:false,
        may_recover:false,physical_act_allowed:false}
}
/// Fixed encoding, domain separated, binds all fields except the signature.
pub fn witness_message(w:&SignedWitness)->Result<Vec<u8>,&'static str>{
    if w.challenge.is_empty()||w.challenge.len()>MAX_CHALLENGE{
        return Err("INVALID_WITNESS_CHALLENGE");
    }
    let mut b=Vec::with_capacity(DOMAIN.len()+32*4+8*2+4+w.challenge.len());
    b.extend_from_slice(DOMAIN);
    b.extend_from_slice(&w.witness_id);
    b.extend_from_slice(&w.control_domain);
    b.extend_from_slice(&w.ordinal.to_be_bytes());
    b.extend_from_slice(&w.highwater.to_be_bytes());
    b.extend_from_slice(&w.tip);
    b.extend_from_slice(&w.checkpoint_sha256);
    b.extend_from_slice(&(w.challenge.len() as u32).to_be_bytes());
    b.extend_from_slice(&w.challenge);
    Ok(b)
}
fn verify_one(w:&SignedWitness,p:&WitnessPin<'_>)->Result<(),&'static str>{
    if w.witness_id==[0;32]||w.control_domain==[0;32]||
       w.witness_id!=p.witness_id||w.control_domain!=p.control_domain{
        return Err("WITNESS_ID_OR_DOMAIN_MISMATCH");
    }
    if !p.independently_attested{return Err("CONTROL_ATTESTATION_MISSING");}
    if sha256(p.key_sec1)!=p.key_sha256{return Err("WITNESS_KEY_PIN_MISMATCH");}
    let key=VerifyingKey::from_sec1_bytes(p.key_sec1)
        .map_err(|_|"INVALID_WITNESS_KEY")?;
    let sig=Signature::from_slice(&w.signature).map_err(|_|"INVALID_WITNESS_SIGNATURE")?;
    let bytes=witness_message(w)?;
    key.verify(&bytes,&sig).map_err(|_|"INVALID_WITNESS_SIGNATURE")
}
/// Verifies two separately pinned cryptographic witnesses against the exact
/// original local journal and an externally pinned frozen checkpoint.
/// Independent ownership, protected attestation and independent transport
/// remain externally unverified, so custody and recovery always stay HOLD.
#[allow(clippy::too_many_arguments)]
pub fn assess(
    journal:&Path,
    checkpoint_file:&Path,
    pinned_external_sha256:[u8;32],
    a:&SignedWitness,pa:&WitnessPin<'_>,
    b:&SignedWitness,pb:&WitnessPin<'_>,
)->WitnessVerdict{
    let original=assess_original(journal,checkpoint_file,pinned_external_sha256);
    if !original.documentary_consistent{return deny("ORIGINAL_CHECKPOINT_REJECTED");}
    if pa.witness_id==pb.witness_id||pa.control_domain==pb.control_domain||
       pa.key_sha256==pb.key_sha256{
        return deny("WITNESSES_NOT_SEPARATELY_ENROLLED");
    }
    if a.challenge==b.challenge{return deny("COMPETING_WITNESS_CHALLENGE");}
    if let Err(e)=verify_one(a,pa){return deny(e);}
    if let Err(e)=verify_one(b,pb){return deny(e);}
    if a.ordinal!=b.ordinal||a.highwater!=b.highwater||a.tip!=b.tip||
       a.checkpoint_sha256!=b.checkpoint_sha256{
        return deny("COMPETING_HISTORICAL_CHECKPOINTS");
    }
    let bytes=match fs::read(checkpoint_file){Ok(v)=>v,Err(_)=>return deny("CHECKPOINT_UNAVAILABLE")};
    if sha256(&bytes)!=pinned_external_sha256{return deny("CHECKPOINT_PIN_CHANGED");}
    let frozen=match FrozenCheckpoint::decode(&bytes){
        Ok(v)=>v,Err(_)=>return deny("INVALID_FROZEN_CHECKPOINT")
    };
    let state=match inspect(journal){Ok(s)=>s,Err(_)=>return deny("ORIGINAL_HISTORY_CHANGED")};
    if a.ordinal!=frozen.ordinal||a.highwater!=frozen.highwater||
       a.tip!=frozen.tip||a.checkpoint_sha256!=pinned_external_sha256||
       a.ordinal!=state.ordinal||a.highwater!=state.highwater||a.tip!=state.tip{
        return deny("WITNESS_ORIGINAL_HISTORY_MISMATCH");
    }
    let after=assess_original(journal,checkpoint_file,pinned_external_sha256);
    if !after.documentary_consistent{return deny("HISTORY_CHANGED_DURING_WITNESS_REVIEW");}
    WitnessVerdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
