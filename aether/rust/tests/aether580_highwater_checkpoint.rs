use aether_evidence::{
    enrollment_consumption_579::{Receipt, GENESIS, SCHEMA as RECEIPT_SCHEMA},
    highwater_checkpoint_580::{self, Highwater, Policy, SignedHighwater, SCHEMA},
    sha256_hex, PublicJwk,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use p256::ecdsa::{signature::Signer, Signature, SigningKey};
use std::{fs, path::PathBuf, sync::atomic::{AtomicUsize, Ordering}};

static NEXT: AtomicUsize = AtomicUsize::new(0);
fn signing() -> SigningKey { SigningKey::from_slice(&[98u8; 32]).unwrap() }
fn jwk() -> PublicJwk {
    let key = signing();
    let point = key.verifying_key().to_encoded_point(false);
    let b = point.as_bytes();
    PublicJwk { kty: "EC".into(), crv: "P-256".into(),
        x: URL_SAFE_NO_PAD.encode(&b[1..33]),
        y: URL_SAFE_NO_PAD.encode(&b[33..65]) }
}
fn receipt(sequence: u64, prev: &str) -> Receipt {
    let mut r = Receipt {
        schema: RECEIPT_SCHEMA.into(), sequence,
        preceding_receipt_sha256: prev.into(),
        enrollment_sha256: sha256_hex(format!("enrollment-{sequence}").as_bytes()),
        witness_sha256: sha256_hex(format!("witness-{sequence}").as_bytes()),
        enrollment_nonce: format!("nonce-{sequence}"),
        receipt_sha256: String::new(),
    };
    r.receipt_sha256 = sha256_hex(&serde_json::to_vec(&(
        &r.schema, r.sequence, &r.preceding_receipt_sha256,
        &r.enrollment_sha256, &r.witness_sha256, &r.enrollment_nonce,
    )).unwrap());
    r
}
struct Fixture {
    dir: PathBuf,
    journal: PathBuf,
    signed: SignedHighwater,
    policy: Policy,
}
impl Drop for Fixture { fn drop(&mut self) { let _ = fs::remove_dir_all(&self.dir); } }
impl Fixture {
    fn assess(&self) -> highwater_checkpoint_580::Verdict {
        highwater_checkpoint_580::assess(&self.journal, &self.signed, &self.policy)
    }
    fn resign(&mut self) {
        let signature: Signature = signing()
            .sign(&serde_json::to_vec(&self.signed.record).unwrap());
        self.signed.signature_hex = hex::encode(signature.to_bytes());
    }
    fn repin(&mut self) {
        self.policy.pinned_highwater_sha256 =
            highwater_checkpoint_580::highwater_hash(&self.signed.record).unwrap();
    }
}
fn fixture() -> Fixture {
    let dir = std::env::temp_dir().join(format!("aether580-{}-{}",
        std::process::id(), NEXT.fetch_add(1, Ordering::SeqCst)));
    fs::create_dir_all(&dir).unwrap();
    let journal = dir.join("consumption.jsonl");
    let first = receipt(1, GENESIS);
    let second = receipt(2, &first.receipt_sha256);
    fs::write(&journal, format!("{}\n{}\n",
        serde_json::to_string(&first).unwrap(),
        serde_json::to_string(&second).unwrap())).unwrap();
    let record = Highwater {
        schema: SCHEMA.into(),
        ledger_id: "synthetic-enrollment-580".into(),
        sequence: 1,
        head_sha256: first.receipt_sha256,
        predecessor_highwater_sha256: "a".repeat(64),
        challenge_nonce: "challenge-580".into(),
        witness_id: "synthetic-witness-holder".into(),
    };
    let signature: Signature =
        signing().sign(&serde_json::to_vec(&record).unwrap());
    let signed = SignedHighwater {
        record: record.clone(), signature_hex: hex::encode(signature.to_bytes()),
    };
    let public = jwk();
    let policy = Policy {
        expected_ledger_id: record.ledger_id.clone(),
        expected_witness_id: record.witness_id.clone(),
        pinned_witness_key_sha256: sha256_hex(&serde_json::to_vec(&public).unwrap()),
        pinned_witness_key: public,
        pinned_highwater_sha256: highwater_checkpoint_580::highwater_hash(&record).unwrap(),
        pinned_predecessor_highwater_sha256: record.predecessor_highwater_sha256.clone(),
        expected_challenge_nonce: record.challenge_nonce.clone(),
        consumed_challenge_nonces: vec![],
    };
    Fixture { dir, journal, signed, policy }
}
fn rejected(f: &Fixture, reason: &str) {
    let result = f.assess();
    assert!(!result.documentary_consistent, "{:?}", result.reasons);
    assert!(result.reasons.iter().any(|r| r == reason), "{:?}", result.reasons);
    assert!(!result.independently_retained_highwater);
    assert_eq!(result.operational_authority, "HOLD");
    assert!(!result.physical_act_allowed && !result.may_recover);
}
#[test] fn matching_historical_highwater_with_successor_is_documentary_only() {
    let f = fixture();
    let r = f.assess();
    assert!(r.documentary_consistent, "{:?}", r.reasons);
    assert_eq!(r.local_sequence, Some(2));
    assert_eq!(r.witnessed_sequence, 1);
    assert!(!r.independently_retained_highwater);
    assert_eq!(r.operational_authority, "HOLD");
}
#[test] fn rollback_below_witnessed_ordinal_rejected() {
    let mut f = fixture();
    f.signed.record.sequence = 3;
    f.resign(); f.repin();
    rejected(&f, "CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
}
#[test] fn historical_prefix_substitution_rejected() {
    let mut f = fixture();
    f.signed.record.head_sha256 = "b".repeat(64);
    f.resign(); f.repin();
    rejected(&f, "HISTORICAL_HIGHWATER_PREFIX_DIVERGENCE");
}
#[test] fn removed_journal_rejected() {
    let f = fixture(); fs::remove_file(&f.journal).unwrap();
    rejected(&f, "CONSUMPTION_ROLLBACK_BELOW_HIGHWATER");
}
#[test] fn torn_journal_rejected() {
    let f = fixture();
    use std::io::Write;
    let mut output = fs::OpenOptions::new().append(true).open(&f.journal).unwrap();
    output.write_all(b"partial").unwrap();
    rejected(&f, "LOCAL_CONSUMPTION_INVALID:CONSUMPTION_TORN_TAIL");
}
#[test] fn tampered_receipt_chain_rejected() {
    let f = fixture();
    let changed = fs::read_to_string(&f.journal).unwrap()
        .replace("nonce-1", "nonce-X");
    fs::write(&f.journal, changed).unwrap();
    rejected(&f, "LOCAL_CONSUMPTION_INVALID:CONSUMPTION_CHAIN_CORRUPTION");
}
#[test] fn forged_highwater_signature_rejected() {
    let mut f = fixture(); f.signed.signature_hex = "00".repeat(64);
    rejected(&f, "HIGHWATER_SIGNATURE_INVALID");
}
#[test] fn wrong_key_pin_rejected() {
    let mut f = fixture(); f.policy.pinned_witness_key_sha256 = "c".repeat(64);
    rejected(&f, "HIGHWATER_WITNESS_KEY_PIN_MISMATCH");
}
#[test] fn replacement_highwater_pin_rejected() {
    let mut f = fixture(); f.policy.pinned_highwater_sha256 = "d".repeat(64);
    rejected(&f, "HIGHWATER_DOCUMENT_PIN_MISMATCH");
}
#[test] fn prior_highwater_substitution_rejected() {
    let mut f = fixture();
    f.signed.record.predecessor_highwater_sha256 = "e".repeat(64);
    f.resign(); f.repin();
    rejected(&f, "HIGHWATER_PREDECESSOR_MISMATCH");
}
#[test] fn replayed_challenge_rejected() {
    let mut f = fixture();
    f.policy.consumed_challenge_nonces.push(f.signed.record.challenge_nonce.clone());
    rejected(&f, "HIGHWATER_NONCE_ABSENT_OR_REPLAYED");
}
#[test] fn wrong_ledger_id_rejected() {
    let mut f = fixture();
    f.signed.record.ledger_id = "replacement-ledger".into();
    f.resign(); f.repin();
    rejected(&f, "HIGHWATER_SCHEMA_OR_LEDGER_MISMATCH");
}
#[test] fn zero_highwater_ordinal_rejected() {
    let mut f = fixture();
    f.signed.record.sequence = 0;
    f.resign(); f.repin();
    rejected(&f, "HIGHWATER_ORDINAL_OR_HEAD_INVALID");
}
