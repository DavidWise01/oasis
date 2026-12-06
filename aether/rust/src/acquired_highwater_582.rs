//! AETHER-582: AETHER-581 acquisition evidence bound to AETHER-580 signed highwater.
//! This is documentary qualification only. The acquisition report itself is not a
//! remote attestation, and a caller-held policy is not an independent trust anchor.
use crate::{sha256_hex, highwater_checkpoint_580::{self, Policy, SignedHighwater}};
use serde::{Deserialize, Serialize};
use std::{fs, path::Path};

pub const SCHEMA: &str = "AETHER-581/external-highwater-readback-v1";
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Acquisition {
    pub schema: String,
    pub documentary_consistent: bool,
    pub externally_acquired_bytes: bool,
    pub historical_signature_verified: bool,
    pub independent_administration_verified: bool,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
    pub observed_sha256: Option<String>,
    pub observed_bytes: Option<u64>,
    pub source_host: Option<String>,
    pub reasons: Vec<String>,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Verdict {
    pub documentary_consistent: bool,
    pub reasons: Vec<String>,
    pub acquired_sha256: Option<String>,
    pub signed_highwater_verified: bool,
    pub independently_authenticated_custody: bool,
    pub operational_authority: String,
    pub physical_act_allowed: bool,
    pub may_recover: bool,
}
fn failure(reason: impl Into<String>) -> Verdict {
    Verdict { documentary_consistent:false,reasons:vec![reason.into()],
        acquired_sha256:None,signed_highwater_verified:false,
        independently_authenticated_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false }
}
/// Requires the acquired byte digest to agree with an independent caller pin,
/// and checks the signed highwater against the exact local historical prefix.
/// The origin, custody and authenticity of the acquisition report are NOT proven.
pub fn assess(
    journal: &Path,
    readback_file: &Path,
    acquisition_file: &Path,
    independently_pinned_readback_sha256: &str,
    highwater_policy: &Policy,
) -> Verdict {
    let raw = match fs::read(readback_file) {
        Ok(v)=>v,Err(_)=>return failure("ACQUIRED_HIGHWATER_MISSING"),
    };
    if raw.is_empty() || raw.len() > 1024*1024 {
        return failure("ACQUIRED_HIGHWATER_SIZE_INVALID");
    }
    let acquisition: Acquisition=match fs::read(acquisition_file).ok()
        .and_then(|raw| serde_json::from_slice(&raw).ok()) {
        Some(v)=>v,None=>return failure("ACQUISITION_REPORT_MISSING_OR_INVALID"),
    };
    if acquisition.schema != SCHEMA || !acquisition.documentary_consistent ||
       !acquisition.externally_acquired_bytes || !acquisition.reasons.is_empty() ||
       acquisition.operational_authority != "HOLD" ||
       acquisition.historical_signature_verified || acquisition.independent_administration_verified ||
       acquisition.independently_authenticated_custody ||
       acquisition.physical_act_allowed || acquisition.may_recover {
        return failure("ACQUISITION_REPORT_CLAIMS_INVALID");
    }
    let source = acquisition.source_host.as_deref().unwrap_or("");
    if source.is_empty() || source.contains("github") || source.contains("localhost") ||
       source.contains("internal") || source.contains("127.0.0.1") {
        return failure("ACQUISITION_SOURCE_NOT_EXTERNAL");
    }
    let digest=sha256_hex(&raw);
    if independently_pinned_readback_sha256.len()!=64 ||
       !independently_pinned_readback_sha256.bytes().all(|b| b.is_ascii_hexdigit()) ||
       independently_pinned_readback_sha256 != digest ||
       acquisition.observed_sha256.as_deref()!=Some(digest.as_str()) ||
       acquisition.observed_bytes != Some(raw.len() as u64) {
        return failure("EXTERNAL_HIGHWATER_BYTES_OR_PIN_MISMATCH");
    }
    let signed: SignedHighwater=match serde_json::from_slice(&raw) {
        Ok(v)=>v,Err(_)=>return failure("SIGNED_HIGHWATER_INVALID_JSON"),
    };
    let check=highwater_checkpoint_580::assess(journal,&signed,highwater_policy);
    if !check.documentary_consistent {
        return Verdict {documentary_consistent:false,reasons:check.reasons,
            acquired_sha256:Some(digest),signed_highwater_verified:false,
            independently_authenticated_custody:false,operational_authority:"HOLD".into(),
            physical_act_allowed:false,may_recover:false};
    }
    Verdict {documentary_consistent:true,reasons:vec![],
        acquired_sha256:Some(digest),signed_highwater_verified:true,
        independently_authenticated_custody:false,operational_authority:"HOLD".into(),
        physical_act_allowed:false,may_recover:false}
}
