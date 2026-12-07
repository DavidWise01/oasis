//! Root 0 — externally retained checkpoint readback, fail-closed.
//! This code never writes or repairs the original journal or its external pin.
//! A caller-supplied SHA-256 pin is not evidence of independent administration.
use crate::sha256;
use crate::one_use_highwater::inspect;
use std::{fs, path::Path};

const DOMAIN: &[u8]=b"ROOT0-EXTERNAL-CHECKPOINT-V1\0";
pub const CHECKPOINT_BYTES:usize=DOMAIN.len()+8+8+32+32;
pub const MAX_JOURNAL:u64=1_048_576;

#[derive(Clone,Debug,PartialEq,Eq)]
pub struct FrozenCheckpoint{
    pub ordinal:u64,
    pub highwater:u64,
    pub tip:[u8;32],
    pub journal_sha256:[u8;32],
}
impl FrozenCheckpoint{
    /// Canonical frozen external checkpoint. Actual custody is external.
    pub fn encode(&self)->Vec<u8>{
        let mut bytes=Vec::with_capacity(CHECKPOINT_BYTES);
        bytes.extend_from_slice(DOMAIN);
        bytes.extend_from_slice(&self.ordinal.to_be_bytes());
        bytes.extend_from_slice(&self.highwater.to_be_bytes());
        bytes.extend_from_slice(&self.tip);
        bytes.extend_from_slice(&self.journal_sha256);
        bytes
    }
    pub fn decode(bytes:&[u8])->Result<Self,&'static str>{
        if bytes.len()!=CHECKPOINT_BYTES || !bytes.starts_with(DOMAIN){
            return Err("EXTERNAL_CHECKPOINT_SCHEMA_OR_LENGTH");
        }
        let mut i=DOMAIN.len();
        let ordinal=u64::from_be_bytes(bytes[i..i+8].try_into().map_err(|_|"EXTERNAL_CHECKPOINT_LENGTH")?);
        i+=8;
        let highwater=u64::from_be_bytes(bytes[i..i+8].try_into().map_err(|_|"EXTERNAL_CHECKPOINT_LENGTH")?);
        i+=8;
        let mut tip=[0u8;32];
        tip.copy_from_slice(&bytes[i..i+32]);i+=32;
        let mut journal_sha256=[0u8;32];
        journal_sha256.copy_from_slice(&bytes[i..i+32]);
        Ok(Self{ordinal,highwater,tip,journal_sha256})
    }
}
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct RecoveryVerdict{
    pub documentary_consistent:bool,
    pub reason:&'static str,
    pub independent_custody:bool,
    pub may_recover:bool,
    pub physical_act_allowed:bool,
}
fn hold(reason:&'static str)->RecoveryVerdict{
    RecoveryVerdict{documentary_consistent:false,reason,
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
/// The anchor hash must come from a separately trusted source.
/// A journal controlled together with this anchor remains rollback-vulnerable.
pub fn assess(
    journal:&Path,
    external_checkpoint:&Path,
    pinned_external_sha256:[u8;32],
)->RecoveryVerdict{
    // Require the external document to exist, remain byte-identical across
    // two acquisitions, and match the separately supplied exact SHA-256 pin.
    let first=match fs::read(external_checkpoint){
        Ok(v)=>v,Err(_)=>return hold("EXTERNAL_CHECKPOINT_UNAVAILABLE")
    };
    let second=match fs::read(external_checkpoint){
        Ok(v)=>v,Err(_)=>return hold("EXTERNAL_CHECKPOINT_UNAVAILABLE")
    };
    if first!=second{return hold("EXTERNAL_CHECKPOINT_CHANGED");}
    if sha256(&first)!=pinned_external_sha256{
        return hold("EXTERNAL_CHECKPOINT_PIN_MISMATCH");
    }
    let checkpoint=match FrozenCheckpoint::decode(&first){
        Ok(c)=>c,Err(e)=>return hold(e),
    };
    // Missing source is never a valid genesis recovery; fail closed.
    let bytes=match fs::read(journal){
        Ok(v)=>v,Err(_)=>return hold("ORIGINAL_JOURNAL_UNAVAILABLE")
    };
    if bytes.is_empty() || bytes.len() as u64>MAX_JOURNAL{
        return hold("ORIGINAL_JOURNAL_EMPTY_OR_OVERSIZE");
    }
    let state=match inspect(journal){
        Ok(v)=>v,Err(_)=>return hold("ORIGINAL_JOURNAL_CORRUPT_OR_INTERRUPTED"),
    };
    let after=match fs::read(journal){
        Ok(v)=>v,Err(_)=>return hold("ORIGINAL_JOURNAL_UNAVAILABLE")
    };
    if bytes!=after{return hold("ORIGINAL_JOURNAL_CHANGED_DURING_READBACK");}
    if sha256(&bytes)!=checkpoint.journal_sha256{
        return hold("ORIGINAL_JOURNAL_BYTES_DIVERGE");
    }
    if state.ordinal!=checkpoint.ordinal{
        return hold("RETAINED_ORDINAL_MISMATCH");
    }
    if state.highwater!=checkpoint.highwater{
        return hold("RETAINED_HIGHWATER_MISMATCH");
    }
    if state.tip!=checkpoint.tip{
        return hold("RETAINED_TIP_MISMATCH");
    }
    RecoveryVerdict{documentary_consistent:true,reason:"DOCUMENTARY_ONLY",
        independent_custody:false,may_recover:false,physical_act_allowed:false}
}
