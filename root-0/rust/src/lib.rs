//! Root 0 canonical receipt serialization and fail-closed P-256 verification.
//! Documentary only: no independent custody or physical-world claim.
use p256::ecdsa::{signature::Verifier, Signature, VerifyingKey};
use sha2::{Digest, Sha256};
use std::collections::HashSet;

const RECORD_DOMAIN: &[u8] = b"ROOT0-RECEIPTS-V1\0";
const SIGN_DOMAIN: &[u8] = b"ROOT0-CHECKPOINT-V1\0";
pub const MAX_RECORDS: usize = 4096;
pub const MAX_CHALLENGE_BYTES: usize = 256;
pub const INITIAL: [i64; 3] = [-1, 0, 1];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Receipt {
    pub ordinal: u64,
    pub source: u8,
    pub target: u8,
    pub amount: i64,
    pub before: [i64; 3],
    pub after: [i64; 3],
}
#[derive(Debug, Clone)]
pub struct SignedCheckpoint {
    pub digest: [u8; 32],
    pub epoch: u64,
    pub challenge: Vec<u8>,
    pub signature: [u8; 64],
}
pub struct Pins<'a> {
    /// Independently retained raw canonical receipt bytes, not a digest alone.
    pub retained_bytes: &'a [u8],
    /// Independently pinned SHA-256 of uncompressed SEC1 P-256 public key.
    pub key_sha256: [u8; 32],
    pub minimum_epoch: u64,
    pub consumed_challenges: &'a HashSet<Vec<u8>>,
}
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Verdict {
    pub consistent: bool,
    pub reason: &'static str,
    pub independent_custody: bool,
    pub physical_act_allowed: bool,
}
fn hold(reason: &'static str) -> Verdict {
    Verdict {
        consistent: false,
        reason,
        independent_custody: false,
        physical_act_allowed: false,
    }
}
pub fn sha256(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}
fn append_i64(out: &mut Vec<u8>, n: i64) {
    out.extend_from_slice(&n.to_be_bytes());
}
pub fn canonical_bytes(records: &[Receipt]) -> Result<Vec<u8>, &'static str> {
    if records.len() > MAX_RECORDS {
        return Err("CAPACITY_EXCEEDED");
    }
    let mut out = Vec::with_capacity(RECORD_DOMAIN.len() + 4 + records.len() * 82);
    out.extend_from_slice(RECORD_DOMAIN);
    out.extend_from_slice(&(records.len() as u32).to_be_bytes());
    for (index, receipt) in records.iter().enumerate() {
        let ordinal = u64::try_from(index + 1).map_err(|_| "ORDINAL_OVERFLOW")?;
        if receipt.ordinal != ordinal {
            return Err("ORDINAL_MISMATCH");
        }
        out.extend_from_slice(&receipt.ordinal.to_be_bytes());
        out.push(receipt.source);
        out.push(receipt.target);
        append_i64(&mut out, receipt.amount);
        for value in receipt.before {
            append_i64(&mut out, value);
        }
        for value in receipt.after {
            append_i64(&mut out, value);
        }
    }
    Ok(out)
}
pub fn replay(records: &[Receipt]) -> Result<[i64; 3], &'static str> {
    if records.len() > MAX_RECORDS {
        return Err("CAPACITY_EXCEEDED");
    }
    let mut state = INITIAL;
    for (index, receipt) in records.iter().enumerate() {
        if receipt.ordinal != (index as u64) + 1 {
            return Err("ORDINAL_MISMATCH");
        }
        let (src, dst) = (usize::from(receipt.source), usize::from(receipt.target));
        if src >= 3 || dst >= 3 {
            return Err("INVALID_BODY");
        }
        if receipt.before != state {
            return Err("BEFORE_STATE_DIVERGENCE");
        }
        let mut next = state;
        // Equal endpoints are a no-op by the mathematical transfer definition.
        if src != dst {
            next[src] = next[src].checked_sub(receipt.amount).ok_or("OVERFLOW")?;
            next[dst] = next[dst].checked_add(receipt.amount).ok_or("OVERFLOW")?;
        }
        if next != receipt.after {
            return Err("AFTER_STATE_DIVERGENCE");
        }
        state = next;
    }
    Ok(state)
}
pub fn signature_message(
    digest: &[u8; 32],
    epoch: u64,
    challenge: &[u8],
) -> Result<Vec<u8>, &'static str> {
    if challenge.is_empty() || challenge.len() > MAX_CHALLENGE_BYTES {
        return Err("INVALID_CHALLENGE");
    }
    let mut out = Vec::with_capacity(SIGN_DOMAIN.len() + 32 + 8 + 4 + challenge.len());
    out.extend_from_slice(SIGN_DOMAIN);
    out.extend_from_slice(digest);
    out.extend_from_slice(&epoch.to_be_bytes());
    out.extend_from_slice(&(challenge.len() as u32).to_be_bytes());
    out.extend_from_slice(challenge);
    Ok(out)
}
/// Verify actual SHA-256 and raw fixed-width ECDSA P-256 signature.
/// The caller is responsible for acquiring retained bytes and key pin
/// from an independent, trustworthy administrator.
pub fn verify(
    records: &[Receipt],
    checkpoint: &SignedCheckpoint,
    public_sec1: &[u8],
    pins: &Pins<'_>,
) -> Verdict {
    if let Err(e) = replay(records) {
        return hold(e);
    }
    let bytes = match canonical_bytes(records) {
        Ok(b) => b,
        Err(e) => return hold(e),
    };
    if bytes != pins.retained_bytes {
        return hold("RETAINED_BYTES_MISMATCH");
    }
    let digest = sha256(&bytes);
    if digest != checkpoint.digest {
        return hold("DIGEST_MISMATCH");
    }
    if checkpoint.epoch < pins.minimum_epoch {
        return hold("STALE_EPOCH");
    }
    if pins.consumed_challenges.contains(&checkpoint.challenge) {
        return hold("CHALLENGE_REPLAY");
    }
    if sha256(public_sec1) != pins.key_sha256 {
        return hold("KEY_PIN_MISMATCH");
    }
    let msg = match signature_message(
        &checkpoint.digest,
        checkpoint.epoch,
        &checkpoint.challenge,
    ) {
        Ok(b) => b,
        Err(e) => return hold(e),
    };
    let key = match VerifyingKey::from_sec1_bytes(public_sec1) {
        Ok(k) => k,
        Err(_) => return hold("INVALID_PUBLIC_KEY"),
    };
    let signature = match Signature::from_slice(&checkpoint.signature) {
        Ok(s) => s,
        Err(_) => return hold("INVALID_SIGNATURE"),
    };
    if key.verify(&msg, &signature).is_err() {
        return hold("INVALID_SIGNATURE");
    }
    Verdict {
        consistent: true,
        reason: "DOCUMENTARY_ONLY",
        independent_custody: false,
        physical_act_allowed: false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use p256::ecdsa::{signature::Signer, SigningKey};

    fn fixture() -> (Vec<Receipt>, SignedCheckpoint, Vec<u8>, Vec<u8>) {
        let records = vec![
            Receipt { ordinal: 1, source: 0, target: 1, amount: 1,
                before: [-1, 0, 1], after: [-2, 1, 1] },
            Receipt { ordinal: 2, source: 1, target: 2, amount: 1,
                before: [-2, 1, 1], after: [-2, 0, 2] },
        ];
        let bytes = canonical_bytes(&records).unwrap();
        let digest = sha256(&bytes);
        let signing = SigningKey::from_slice(&[7u8; 32]).unwrap();
        let key = VerifyingKey::from(&signing).to_encoded_point(false).as_bytes().to_vec();
        let msg = signature_message(&digest, 2, b"root0-unique-1").unwrap();
        let sig: Signature = signing.sign(&msg);
        (records, SignedCheckpoint {
            digest, epoch: 2, challenge: b"root0-unique-1".to_vec(),
            signature: sig.to_bytes().into()
        }, key, bytes)
    }
    fn assess(records: &[Receipt], checkpoint: &SignedCheckpoint, key: &[u8], retained: &[u8],
        min_epoch: u64, used: &HashSet<Vec<u8>>) -> Verdict {
        verify(records, checkpoint, key, &Pins {
            retained_bytes: retained,
            key_sha256: sha256(key),
            minimum_epoch: min_epoch,
            consumed_challenges: used,
        })
    }
    #[test]
    fn valid_documentary_only() {
        let (r,c,k,b) = fixture();
        let v=assess(&r,&c,&k,&b,1,&HashSet::new());
        assert!(v.consistent && !v.independent_custody && !v.physical_act_allowed);
    }
    #[test]
    fn altered_receipt_denied() {
        let (mut r,c,k,b)=fixture();r[0].after=[-1,0,1];
        assert!(!assess(&r,&c,&k,&b,1,&HashSet::new()).consistent);
    }
    #[test]
    fn altered_retained_copy_denied() {
        let (r,c,k,mut b)=fixture();b[10]^=1;
        assert_eq!(assess(&r,&c,&k,&b,1,&HashSet::new()).reason,"RETAINED_BYTES_MISMATCH");
    }
    #[test]
    fn substituted_digest_denied() {
        let (r,mut c,k,b)=fixture();c.digest=[0;32];
        assert_eq!(assess(&r,&c,&k,&b,1,&HashSet::new()).reason,"DIGEST_MISMATCH");
    }
    #[test]
    fn substituted_signature_denied() {
        let (r,mut c,k,b)=fixture();c.signature=[0;64];
        assert_eq!(assess(&r,&c,&k,&b,1,&HashSet::new()).reason,"INVALID_SIGNATURE");
    }
    #[test]
    fn substituted_pinned_key_denied() {
        let (r,c,_,b)=fixture();
        let other=SigningKey::from_slice(&[8u8;32]).unwrap();
        let other_key=VerifyingKey::from(&other).to_encoded_point(false);
        let original=SigningKey::from_slice(&[7u8;32]).unwrap();
        let original_key=VerifyingKey::from(&original).to_encoded_point(false);
        let v=verify(&r,&c,other_key.as_bytes(),&Pins{
            retained_bytes:&b,key_sha256:sha256(original_key.as_bytes()),
            minimum_epoch:1,consumed_challenges:&HashSet::new()
        });
        assert_eq!(v.reason,"KEY_PIN_MISMATCH");
    }
    #[test]
    fn repeated_challenge_denied() {
        let (r,c,k,b)=fixture();
        let used=HashSet::from([b"root0-unique-1".to_vec()]);
        assert_eq!(assess(&r,&c,&k,&b,1,&used).reason,"CHALLENGE_REPLAY");
    }
    #[test]
    fn rollback_epoch_denied() {
        let (r,c,k,b)=fixture();
        assert_eq!(assess(&r,&c,&k,&b,3,&HashSet::new()).reason,"STALE_EPOCH");
    }
    #[test]
    fn reordered_history_denied() {
        let (mut r,c,k,b)=fixture();r.swap(0,1);
        assert!(!assess(&r,&c,&k,&b,1,&HashSet::new()).consistent);
    }
    #[test]
    fn truncated_history_denied() {
        let (mut r,c,k,b)=fixture();r.pop();
        assert_eq!(assess(&r,&c,&k,&b,1,&HashSet::new()).reason,"RETAINED_BYTES_MISMATCH");
    }
    #[test]
    fn invalid_challenge_denied() {
        let (r,mut c,k,b)=fixture();c.challenge.clear();
        assert_eq!(assess(&r,&c,&k,&b,1,&HashSet::new()).reason,"INVALID_CHALLENGE");
    }
    #[test]
    fn overflow_denied() {
        let (mut r,c,k,b)=fixture();
        r[0].amount=i64::MAX;
        assert!(!assess(&r,&c,&k,&b,1,&HashSet::new()).consistent);
    }
}

/// Durable one-use challenge journal with retained highwater (documentary HOLD).
pub mod one_use_highwater;

/// Read-only external retained checkpoint consistency; no automatic recovery.
pub mod external_recovery;

/// Dual enrolled witness checkpoint verification (documentary HOLD).
pub mod witness_domains;

/// Signed multi-epoch witness succession with exact retained ancestry; HOLD.
pub mod witness_succession;

/// Persistent one-use successor-enrollment receipt journal; documentary HOLD.
pub mod successor_consumption;

/// Signed successor highwater with read-only cross-run checkpoint matching; HOLD.
pub mod signed_successor_highwater;

/// Protected historical-prefix and one-use witness challenge journal; custody HOLD.
pub mod protected_prefix;

/// Read-only signed highwater succession; independent custody HOLD.
pub mod witness_highwater_succession;

/// Persistent signed witness enrollment with retained highwater; custody HOLD.
pub mod durable_witness_enrollment;

/// Signed retained enrollment highwater; read-only documentary verification.
pub mod retained_enrollment_highwater;

/// Two pinned P-256 witness signatures with durable one-use challenge receipts; HOLD.
pub mod dual_witness_enrollment_highwater;

/// Authenticated P-256 custody evidence; documentary only, custody HOLD.
pub mod authenticated_custody_evidence;

/// Signed highwater succession with externally pinned predecessor; HOLD.
pub mod custody_highwater_succession;

/// Durable one-use signed custody succession, documentary HOLD.
pub mod durable_custody_succession;
