//! AETHER-570: independent deletion-state attestation and fail-closed reconciliation.
//! These tests use synthetic claims. Cryptographic and external-custody authority is NOT inferred.
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Claim { Present, Deleted }

#[derive(Clone, Debug, PartialEq, Eq)]
struct Observation {
    fragment: String,
    custodian: String,
    observer: String,
    epoch: u64,
    claim: Claim,
    bytes: Option<Vec<u8>>,
    signature_authenticated: bool,
    observer_independent: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
enum Decision {
    Present,
    DeletedClaimOnly,
    Conflicted,
    Unknown,
}

#[derive(Debug, PartialEq, Eq)]
struct Assessment {
    states: BTreeMap<String, Decision>,
    recoverable_fragments: usize,
    retirement_authorized: bool,
    authority: &'static str,
}

/// Evaluates claims without trusting deletion assertions as proof of physical erasure.
/// Only independently acquired, authenticated exact-byte reads count for availability.
/// Contradictions are retained and force HOLD. No claim is destructively removed.
fn assess(
    observations: &[Observation],
    manifest: &BTreeMap<String, [u8; 32]>,
    required: usize,
    additional_failures: usize,
) -> Assessment {
    let mut states = BTreeMap::new();
    let mut available = 0;
    for (fragment, expected) in manifest {
        let relevant: Vec<_> = observations.iter().filter(|o| &o.fragment == fragment).collect();
        let mut valid_present = false;
        let mut deletion_claim = false;
        let mut invalid_or_stale = false;
        let mut observer_ids = BTreeSet::new();
        for o in relevant {
            if !o.signature_authenticated || !o.observer_independent || o.epoch == 0 {
                invalid_or_stale = true;
                continue;
            }
            // Repeated observations from one observer are retained as evidence,
            // but do not create a second independent witness.
            observer_ids.insert(o.observer.as_str());
            match o.claim {
                Claim::Present => match &o.bytes {
                    Some(bytes) if Sha256::digest(bytes).as_slice() == expected => valid_present = true,
                    _ => invalid_or_stale = true,
                },
                Claim::Deleted => {
                    if o.bytes.is_some() { invalid_or_stale = true; }
                    deletion_claim = true;
                }
            }
        }
        let state = if (valid_present && deletion_claim) || invalid_or_stale {
            Decision::Conflicted
        } else if valid_present && !observer_ids.is_empty() {
            Decision::Present
        } else if deletion_claim {
            Decision::DeletedClaimOnly
        } else {
            Decision::Unknown
        };
        // A conflicting observation does not erase genuine bytes, but blocks
        // authority and is not counted for retirement authorization.
        if state == Decision::Present { available += 1; }
        states.insert(fragment.clone(), state);
    }
    let all_resolved = states.values().all(|s| *s == Decision::Present);
    let retirement_authorized = all_resolved && available >= required.saturating_add(additional_failures);
    Assessment {
        states,
        recoverable_fragments: available,
        retirement_authorized,
        authority: "HOLD", // external custody and durable receipts not established by this module
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn fixture() -> (BTreeMap<String,[u8;32]>,Vec<Observation>) {
        let mut m=BTreeMap::new(); let mut observations=Vec::new();
        for i in 0..5 {
            let id=format!("frag-{i}");
            let bytes=format!("fragment-data-{i}").into_bytes();
            m.insert(id.clone(),Sha256::digest(&bytes).into());
            observations.push(Observation {
                fragment:id, custodian:format!("custodian-{i}"),
                observer:format!("independent-observer-{i}"), epoch:1,
                claim:Claim::Present, bytes:Some(bytes),
                signature_authenticated:true, observer_independent:true
            });
        }
        (m,observations)
    }
    #[test] fn intact_fragments_are_eligible_but_authority_holds() {
        let (m,o)=fixture(); let a=assess(&o,&m,3,1);
        assert_eq!(a.recoverable_fragments,5);
        assert!(a.retirement_authorized);
        assert_eq!(a.authority,"HOLD");
    }
    #[test] fn deleted_claim_cannot_prove_physical_erasure() {
        let (m,mut o)=fixture(); o[0].claim=Claim::Deleted; o[0].bytes=None;
        let a=assess(&o,&m,3,1);
        assert_eq!(a.states["frag-0"],Decision::DeletedClaimOnly);
        assert!(!a.retirement_authorized);
    }
    #[test] fn contradictory_claims_remain_conflicted() {
        let (m,mut o)=fixture(); let mut deletion=o[0].clone();
        deletion.claim=Claim::Deleted; deletion.bytes=None; deletion.observer="other-observer".into();
        o.push(deletion); let a=assess(&o,&m,3,1);
        assert_eq!(a.states["frag-0"],Decision::Conflicted);
        assert_eq!(a.authority,"HOLD");
    }
    #[test] fn substituted_bytes_fail_closed() {
        let (m,mut o)=fixture(); o[1].bytes=Some(b"substitution".to_vec());
        let a=assess(&o,&m,3,1);
        assert_eq!(a.states["frag-1"],Decision::Conflicted);
    }
    #[test] fn unauthenticated_observation_fails_closed() {
        let (m,mut o)=fixture(); o[2].signature_authenticated=false;
        assert_eq!(assess(&o,&m,3,1).states["frag-2"],Decision::Conflicted);
    }
    #[test] fn custodian_self_report_fails_closed() {
        let (m,mut o)=fixture(); o[2].observer_independent=false;
        assert_eq!(assess(&o,&m,3,1).states["frag-2"],Decision::Conflicted);
    }
    #[test] fn missing_fragment_is_unknown() {
        let (m,mut o)=fixture(); o.retain(|x| x.fragment!="frag-3");
        assert_eq!(assess(&o,&m,3,1).states["frag-3"],Decision::Unknown);
    }
    #[test] fn stale_epoch_fails_closed() {
        let (m,mut o)=fixture(); o[0].epoch=0;
        assert_eq!(assess(&o,&m,3,1).states["frag-0"],Decision::Conflicted);
    }
    #[test] fn no_double_counting_duplicate_observation() {
        let (m,mut o)=fixture(); o.push(o[0].clone());
        assert_eq!(assess(&o,&m,3,1).recoverable_fragments,5);
    }
}
